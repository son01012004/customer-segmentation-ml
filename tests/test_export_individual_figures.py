"""Tests for ``scripts/export_individual_figures.py``.

The script only reads already-measured tables, so tests run on a tiny
in-memory fixture written to a temporary CSV - no dataset, no clustering.
"""

from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest

pytest.importorskip("matplotlib")

_REPO_ROOT = Path(__file__).resolve().parents[1]
_SCRIPT = _REPO_ROOT / "scripts" / "export_individual_figures.py"


def _load_module():
    spec = importlib.util.spec_from_file_location("export_figs", _SCRIPT)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


@pytest.fixture(scope="module")
def module():
    return _load_module()


def _write_tables(tmp_path: Path) -> None:
    (tmp_path / "benchmark_all_datasets.csv").write_text(
        "dataset,algorithm,n_samples,n_samples_used,n_features,n_clusters,"
        "noise_ratio,silhouette,davies_bouldin,calinski_harabasz,wcss,"
        "ari_stability,ami_stability,runtime_seconds,peak_memory_mb,status\n"
        "online_retail,kmeans,100,100,5,2,0.0,0.30,1.2,1200.0,900.0,0.95,0.9,0.01,1.0,SUCCESS\n"
        "online_retail,dbscan,100,100,5,1,0.05,--,--,--,800.0,--,--,2.0,50.0,DEGENERATE\n"
        "synthetic,kmeans,200,200,5,2,0.0,0.40,0.9,2400.0,1800.0,0.97,0.93,0.02,2.0,SUCCESS\n"
        "synthetic,dbscan,200,200,5,3,0.01,0.50,0.6,300.0,1200.0,0.8,0.7,5.0,90.0,SUCCESS\n",
        encoding="utf-8",
    )
    (tmp_path / "k_selection.csv").write_text(
        "dataset,k,silhouette,wcss\n"
        "online_retail,2,0.30,900.0\n"
        "online_retail,3,0.25,700.0\n"
        "synthetic,2,0.40,1800.0\n"
        "synthetic,3,0.33,1400.0\n",
        encoding="utf-8",
    )


def test_load_tables_parses_missing_as_nan(module, tmp_path: Path) -> None:
    _write_tables(tmp_path)
    bench, k_sel = module.load_tables(tmp_path)
    assert len(bench) == 4
    assert k_sel is not None and len(k_sel) == 4
    dbscan_row = bench[(bench.algorithm == "dbscan")].iloc[0]
    assert dbscan_row["silhouette"] != dbscan_row["silhouette"]  # NaN


def test_load_tables_missing_benchmark_raises(module, tmp_path: Path) -> None:
    with pytest.raises(FileNotFoundError):
        module.load_tables(tmp_path)


def test_main_writes_all_formats(module, tmp_path: Path) -> None:
    _write_tables(tmp_path)
    out_dir = tmp_path / "figures"
    exit_code = module.main(
        [
            "--table-dir",
            str(tmp_path),
            "--figure-dir",
            str(out_dir),
            "--which",
            "silhouette,dbscan_noise,k_selection",
        ]
    )
    assert exit_code == 0
    expected = {
        "fig_silhouette_by_dataset",
        "fig_dbscan_noise_comparison",
        "fig_k_selection_curves",
    }
    for name in expected:
        for suffix in (".png", ".pdf", ".svg"):
            assert (out_dir / f"{name}{suffix}").exists(), name + suffix
    # Only the requested figures were rendered.
    assert not (out_dir / "fig_runtime_by_dataset.png").exists()


def test_main_skips_k_selection_when_table_absent(module, tmp_path: Path) -> None:
    _write_tables(tmp_path)
    (tmp_path / "k_selection.csv").unlink()
    out_dir = tmp_path / "figures"
    assert module.main(["--table-dir", str(tmp_path), "--figure-dir", str(out_dir)]) == 0
    assert not (out_dir / "fig_k_selection_curves.png").exists()
