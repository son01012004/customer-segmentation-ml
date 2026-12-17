#!/usr/bin/env python3
"""Official end-to-end pipeline entry point.

Runs the full research pipeline in one command::

    Preprocessing -> Feature Engineering -> Clustering -> Evaluation
    -> Segmentation/Profiling -> Marketing -> Visualization -> Export

The orchestration itself is delegated to
:func:`customer_segmentation.prototype.end_to_end.pipeline.run_end_to_end_pipeline`
(DEV-09) so there is exactly one implementation of stage sequencing.
This script only adds:

- raw ``.xlsx`` ingestion (converted to CSV in a temp dir, since the
  prototype importer accepts CSV/Parquet only);
- a final ``EXPORT`` step that writes paper-friendly artefacts
  (stage-status CSV/Markdown, copied manifests) under
  ``reports/pipeline_export/<e2e_run_id>/``.

Examples
--------
::

    # Run from the primary UCI dataset (Excel is converted automatically).
    python scripts/run_pipeline.py \\
        --source-file "data/raw/primary/Online Retail.xlsx"

    # Run from an already-imported DEV-02 dataset.
    python scripts/run_pipeline.py --dataset-id ds_c35975c40d0e1e105090fbb1

    # Export into a custom directory.
    python scripts/run_pipeline.py \\
        --source-file data/synthetic/customers.csv \\
        --export-dir reports/pipeline_export/demo
"""

from __future__ import annotations

import argparse
import contextlib
import csv
import json
import shutil
import sys
import tempfile
from collections.abc import Sequence
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[1]
_SRC_ROOT = _REPO_ROOT / "src"
if str(_SRC_ROOT) not in sys.path:
    sys.path.insert(0, str(_SRC_ROOT))

from customer_segmentation.prototype.end_to_end.exceptions import (  # noqa: E402
    Dev09ConfigError,
    Dev09Error,
    Dev09InputError,
    Dev09StoragePathError,
)
from customer_segmentation.prototype.end_to_end.pipeline import (  # noqa: E402
    E2E_FAILED,
    E2E_SUCCESS,
    run_end_to_end_pipeline,
)

__all__ = ["build_parser", "main", "export_run_summary"]


def build_parser() -> argparse.ArgumentParser:
    """Build the CLI parser."""
    parser = argparse.ArgumentParser(
        prog="run_pipeline",
        description=(
            "Official end-to-end pipeline: Preprocessing -> Feature "
            "Engineering -> Clustering -> Evaluation -> Segmentation -> "
            "Marketing -> Visualization -> Export."
        ),
    )
    src = parser.add_mutually_exclusive_group(required=True)
    src.add_argument(
        "--source-file",
        type=Path,
        default=None,
        help="CSV / Parquet / XLSX transaction file to import.",
    )
    src.add_argument(
        "--dataset-id",
        type=str,
        default=None,
        help="Reuse an existing DEV-02 dataset id (skips import).",
    )
    parser.add_argument("--name", type=str, default=None, help="Display name forwarded to DEV-02.")
    parser.add_argument(
        "--algorithm",
        type=str,
        default=None,
        choices=["kmeans", "agglomerative", "dbscan", "gmm", "fuzzy_cmeans"],
        help="Clustering algorithm (default: from DEV-09 config).",
    )
    parser.add_argument("--seed", type=int, default=None, help="Random seed override.")
    parser.add_argument(
        "--allow-external-source",
        action="store_true",
        help="Permit sources outside the repository (forwarded to DEV-02).",
    )
    parser.add_argument("--skip-marketing", action="store_true", help="Skip the marketing stage.")
    parser.add_argument(
        "--skip-visualization", action="store_true", help="Skip the visualization stage."
    )
    parser.add_argument(
        "--config",
        type=Path,
        default=None,
        help="DEV-09 config YAML (default: configs/dev09_end_to_end.yaml).",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=None,
        help="Directory for the e2e_run.json summary (default: storage root).",
    )
    parser.add_argument(
        "--log-dir", type=Path, default=None, help="Directory for the per-stage log."
    )
    parser.add_argument(
        "--export-dir",
        type=Path,
        default=None,
        help=(
            "Directory for the EXPORT artefacts. Default: " "reports/pipeline_export/<e2e_run_id>/."
        ),
    )
    parser.add_argument(
        "--no-export",
        action="store_true",
        help="Skip the EXPORT step (run the pipeline only).",
    )
    return parser


def _materialise_source(source_file: Path, tmp_dir: Path) -> Path:
    """Return a CSV/Parquet path the prototype importer can read.

    ``.xlsx`` files are converted to CSV inside ``tmp_dir`` because the
    DEV-02 importer accepts CSV/Parquet only. Every other suffix is
    forwarded unchanged.
    """
    if source_file.suffix.lower() not in {".xlsx", ".xls"}:
        return source_file
    import pandas as pd

    frame = pd.read_excel(source_file)
    csv_path = tmp_dir / (source_file.stem.replace(" ", "_") + ".csv")
    frame.to_csv(csv_path, index=False)
    return csv_path


def export_run_summary(run_dir: Path, export_dir: Path) -> dict[str, Path]:
    """Export paper-friendly artefacts from an end-to-end run directory.

    Writes ``stage_status.csv`` and ``stage_status.md`` and copies the
    per-stage manifests next to the original ``e2e_run.json``.

    Returns a mapping of artefact name to written path.
    """
    summary_path = run_dir / "e2e_run.json"
    summary = json.loads(summary_path.read_text(encoding="utf-8"))
    export_dir.mkdir(parents=True, exist_ok=True)
    written: dict[str, Path] = {}

    rows = [
        {
            "stage": s["stage"],
            "status": s["status"],
            "note": s.get("note", ""),
            "error_type": s.get("error_type", ""),
            "error_message": s.get("error_message", ""),
        }
        for s in summary.get("stages", [])
    ]

    csv_path = export_dir / "stage_status.csv"
    with csv_path.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(
            fh, fieldnames=["stage", "status", "note", "error_type", "error_message"]
        )
        writer.writeheader()
        writer.writerows(rows)
    written["stage_status_csv"] = csv_path

    md_lines = [
        f"# Pipeline run `{summary.get('e2e_run_id', '')}`",
        "",
        f"- Overall status: **{summary.get('overall_status', '')}**",
        f"- Dataset: `{summary.get('dataset_id', '')}`",
        f"- Algorithm: `{summary.get('algorithm', '')}`",
        f"- Created: {summary.get('created_utc', '')}",
        "",
        "| Stage | Status | Note |",
        "| --- | --- | --- |",
    ]
    for r in rows:
        note = str(r["note"])
        err = str(r["error_message"])
        if err:
            note = f"{note} :: {err}" if note else err
        note = note.replace("|", "\\|")
        md_lines.append(f"| {r['stage']} | {r['status']} | {note} |")
    md_path = export_dir / "stage_status.md"
    md_path.write_text("\n".join(md_lines) + "\n", encoding="utf-8")
    written["stage_status_md"] = md_path

    copied_json = export_dir / "e2e_run.json"
    shutil.copy2(summary_path, copied_json)
    written["e2e_run_json"] = copied_json

    return written


def main(argv: Sequence[str] | None = None) -> int:
    """CLI entry point. Returns a process exit code."""
    args = build_parser().parse_args(argv)

    with contextlib.ExitStack() as stack:
        source_file = args.source_file
        if source_file is not None:
            source_file = Path(source_file).resolve()
            if not source_file.exists():
                print(f"error: source file not found: {source_file}", file=sys.stderr)
                return 2
            tmp_dir = Path(stack.enter_context(tempfile.TemporaryDirectory()))
            source_file = _materialise_source(source_file, tmp_dir)

        try:
            summary = run_end_to_end_pipeline(
                source_file=source_file,
                dataset_id=args.dataset_id,
                name=args.name,
                algorithm=args.algorithm,
                seed=args.seed,
                allow_external_source=args.allow_external_source,
                config_path=args.config,
                output_dir=args.output_dir,
                skip_marketing=True if args.skip_marketing else None,
                skip_visualization=True if args.skip_visualization else None,
                log_dir=args.log_dir,
            )
        except Dev09InputError as exc:
            print(f"input error: {exc}", file=sys.stderr)
            return 2
        except Dev09ConfigError as exc:
            print(f"config error: {exc}", file=sys.stderr)
            return 3
        except Dev09StoragePathError as exc:
            print(f"storage error: {exc}", file=sys.stderr)
            return 4
        except Dev09Error as exc:
            print(f"pipeline error: {exc}", file=sys.stderr)
            return 1

    print(f"overall status : {summary.overall_status}")
    print(f"run dir        : {summary.run_dir}")
    for stage in summary.stages:
        print(f"  {stage.stage:<22} {stage.status:<16} {stage.note[:100]}")

    if not args.no_export:
        export_dir = args.export_dir or (
            _REPO_ROOT / "reports" / "pipeline_export" / summary.e2e_run_id
        )
        written = export_run_summary(Path(summary.run_dir), Path(export_dir))
        print("\nEXPORT")
        for name, path in written.items():
            print(f"  {name:<20} {path}")

    return (
        0
        if summary.overall_status in {E2E_SUCCESS}
        else (1 if summary.overall_status == E2E_FAILED else 0)
    )


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())
