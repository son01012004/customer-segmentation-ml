"""Tests for the official end-to-end entry point ``scripts/run_pipeline.py``."""

from __future__ import annotations

import csv
import importlib.util
import json
from pathlib import Path

import pytest

_SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "run_pipeline.py"


def _load_module():
    spec = importlib.util.spec_from_file_location("run_pipeline_script", _SCRIPT)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


def test_parser_requires_source_or_dataset_id() -> None:
    module = _load_module()
    parser = module.build_parser()
    with pytest.raises(SystemExit):
        parser.parse_args([])


def test_parser_accepts_source_file() -> None:
    module = _load_module()
    parser = module.build_parser()
    args = parser.parse_args(["--source-file", "x.csv"])
    assert str(args.source_file) == "x.csv"
    assert args.dataset_id is None


def test_parser_rejects_both_sources() -> None:
    module = _load_module()
    parser = module.build_parser()
    with pytest.raises(SystemExit):
        parser.parse_args(["--source-file", "x.csv", "--dataset-id", "ds_x"])


def test_materialise_source_passes_through_csv(tmp_path: Path) -> None:
    module = _load_module()
    csv_in = tmp_path / "in.csv"
    csv_in.write_text("a,b\n1,2\n", encoding="utf-8")
    out = module._materialise_source(csv_in, tmp_path)
    assert out == csv_in


def test_materialise_source_converts_xlsx(tmp_path: Path) -> None:
    pd = pytest.importorskip("pandas")
    module = _load_module()
    xlsx = tmp_path / "My Data.xlsx"
    pd.DataFrame({"a": [1, 2], "b": [3, 4]}).to_excel(xlsx, index=False)
    out = module._materialise_source(xlsx, tmp_path)
    assert out.suffix == ".csv"
    assert out.name == "My_Data.csv"
    assert out.exists()


def test_export_run_summary_writes_artefacts(tmp_path: Path) -> None:
    module = _load_module()
    run_dir = tmp_path / "run"
    run_dir.mkdir()
    summary = {
        "e2e_run_id": "e2e_" + "a" * 24,
        "overall_status": "SUCCESS",
        "dataset_id": "ds_x",
        "algorithm": "kmeans",
        "created_utc": "2026-01-01T00:00:00Z",
        "stages": [
            {"stage": "UPLOAD", "status": "SUCCESS", "note": "ok"},
            {
                "stage": "MARKETING",
                "status": "FAILED",
                "note": "boom",
                "error_type": "ValueError",
                "error_message": "bad | value",
            },
        ],
    }
    (run_dir / "e2e_run.json").write_text(json.dumps(summary), encoding="utf-8")

    export_dir = tmp_path / "export"
    written = module.export_run_summary(run_dir, export_dir)

    assert written["stage_status_csv"].exists()
    assert written["stage_status_md"].exists()
    assert written["e2e_run_json"].exists()
    with written["stage_status_csv"].open(newline="", encoding="utf-8") as fh:
        rows = list(csv.DictReader(fh))
    assert [r["stage"] for r in rows] == ["UPLOAD", "MARKETING"]
    assert rows[1]["error_type"] == "ValueError"
    md = written["stage_status_md"].read_text(encoding="utf-8")
    assert "| MARKETING | FAILED |" in md
    # Pipe in the note must be escaped so the table stays valid.
    assert "bad \\| value" in md
