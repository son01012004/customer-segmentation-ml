#!/usr/bin/env python3
"""Generate a non-binding marketing brief from a segmentation manifest.

Reads a DEV-06 ``segmentation_manifest.json`` (or a run directory containing
one), runs the MKT-01..MKT-05 engine, and writes JSON + Markdown briefs.

The output is decision support for humans: it never modifies the DEV-07
research manifest and is labelled ``PROPOSAL`` / ``binding=False``.

Example::

    python scripts/run_marketing_engine.py \
        --segmentation-manifest /tmp/cs_e2e/out5/segmentation_manifest.json \
        --budget 10000 \
        --output-dir reports/marketing
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[1]
_SRC_ROOT = _REPO_ROOT / "src"
if str(_SRC_ROOT) not in sys.path:
    sys.path.insert(0, str(_SRC_ROOT))

from customer_segmentation.marketing.engine import build_marketing_brief  # noqa: E402


def _resolve_manifest(path: Path) -> Path:
    if path.is_dir():
        candidate = path / "segmentation_manifest.json"
        if candidate.exists():
            return candidate
    return path


def _to_markdown(brief: dict) -> str:
    lines = [
        "# Marketing brief (PROPOSAL - non-binding)",
        "",
        f"- Segments: {brief['n_segments']}",
        f"- Total budget: {brief['total_budget']:.2f}",
        f"- Allocated: {brief['allocated_budget']:.2f}",
        "",
        "| Segment | Size | Archetype | Confidence | Budget | Objective | Channels |",
        "| --- | --- | --- | --- | --- | --- | --- |",
    ]
    for seg in brief["segments"]:
        camp = seg["campaign"]
        lines.append(
            f"| {seg['segment_id']} | {seg['segment_size']} "
            f"({seg['segment_size_pct']:.2%}) | {seg['archetype']} | {seg['confidence']} "
            f"| {seg['budget']:.2f} | {camp['objective']} | {', '.join(camp['channels'])} |"
        )
    lines += ["", "## Per-segment detail", ""]
    for seg in brief["segments"]:
        camp = seg["campaign"]
        lines += [
            f"### Segment {seg['segment_id']} -- {seg['archetype']} ({seg['confidence']})",
            "",
            f"- Rationale: {seg['rationale']}",
            f"- Offer: {camp['offer']}",
            f"- Message: {camp['message_angle']}",
            f"- Urgency: {camp['urgency']}",
            "- KPI targets: "
            + ", ".join(f"{k['kpi']} (+{k['target_uplift']:.0%})" for k in seg["kpi_targets"]),
            "",
        ]
    lines += ["## Assumptions", ""] + [f"- {a}" for a in brief["assumptions"]]
    lines += ["", "## Limitations", ""] + [f"- {item}" for item in brief["limitations"]]
    return "\n".join(lines) + "\n"


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="Marketing optimisation engine (MKT-01..05).")
    p.add_argument(
        "--segmentation-manifest",
        type=Path,
        required=True,
        help="Path to segmentation_manifest.json (or a run directory containing one).",
    )
    p.add_argument("--budget", type=float, default=10_000.0, help="Total marketing budget.")
    p.add_argument("--output-dir", type=Path, default=_REPO_ROOT / "reports" / "marketing")
    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    manifest_path = _resolve_manifest(Path(args.segmentation_manifest))
    if not manifest_path.exists():
        print(f"error: segmentation manifest not found: {manifest_path}", file=sys.stderr)
        return 2
    data = json.loads(manifest_path.read_text(encoding="utf-8"))
    brief = build_marketing_brief(data, total_budget=args.budget)

    out_dir = Path(args.output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    json_path = out_dir / "marketing_brief.json"
    md_path = out_dir / "marketing_brief.md"
    json_path.write_text(json.dumps(brief, indent=2, ensure_ascii=False), encoding="utf-8")
    md_path.write_text(_to_markdown(brief), encoding="utf-8")

    print(f"status      : {brief['status']} (binding={brief['binding']})")
    print(f"segments    : {brief['n_segments']}")
    print(f"archetypes  : {brief['archetype_counts']}")
    print(f"budget      : {brief['allocated_budget']:.2f} / {brief['total_budget']:.2f}")
    print(f"JSON brief  : {json_path}")
    print(f"MD brief    : {md_path}")
    return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
