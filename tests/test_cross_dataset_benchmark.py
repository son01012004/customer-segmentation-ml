"""Tests for the cross-dataset benchmark harness and its export helpers."""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from customer_segmentation.benchmark.cross_dataset import (
    _choose_k,
    _internal_metrics,
    _wcss,
    build_customer_features,
    prepare_matrix,
    run_benchmark,
    summarise_records,
)

_SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "run_cross_dataset_benchmark.py"


def _transactions(n_customers: int = 60, seed: int = 0) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    rows = []
    start = pd.Timestamp("2022-01-01")
    for cid in range(n_customers):
        n_orders = int(rng.integers(1, 8))
        for o in range(n_orders):
            ts = start + pd.Timedelta(
                days=int(rng.integers(0, 300)), hours=int(rng.integers(0, 24))
            )
            rows.append(
                {
                    "InvoiceNo": f"INV{cid}-{o}",
                    "StockCode": f"S{int(rng.integers(0, 10))}",
                    "Description": "item",
                    "Quantity": int(rng.integers(1, 6)),
                    "InvoiceDate": ts,
                    "UnitPrice": float(rng.uniform(1, 50)),
                    "CustomerID": cid,
                    "Country": "UK",
                }
            )
    return pd.DataFrame(rows)


def test_build_customer_features_shape() -> None:
    feats = build_customer_features(_transactions())
    assert "CustomerID" in feats.columns
    assert {"Recency", "Frequency", "Monetary", "TenureDays", "ActiveDays"} <= set(feats.columns)
    assert (feats["Frequency"] > 0).all()


def test_build_customer_features_missing_columns_raises() -> None:
    df = pd.DataFrame({"InvoiceNo": ["a"], "Quantity": [1]})
    with pytest.raises(ValueError, match="missing canonical"):
        build_customer_features(df)


def test_prepare_matrix_no_nan() -> None:
    feats = build_customer_features(_transactions())
    X, cols = prepare_matrix(feats)
    assert X.ndim == 2
    assert X.shape[1] == len(cols)
    assert np.isfinite(X).all()


def test_wcss_and_internal_metrics() -> None:
    rng = np.random.default_rng(1)
    X = np.vstack([rng.normal(0, 0.1, (50, 2)), rng.normal(5, 0.1, (50, 2))])
    labels = np.array([0] * 50 + [1] * 50)
    assert _wcss(X, labels) > 0
    m = _internal_metrics(X, labels)
    assert m["silhouette"] is not None and m["silhouette"] > 0.5
    assert m["davies_bouldin"] is not None
    assert m["calinski_harabasz"] is not None


def test_internal_metrics_single_cluster_returns_none() -> None:
    X = np.random.default_rng(0).normal(size=(20, 3))
    m = _internal_metrics(X, np.zeros(20, dtype=int))
    assert m["silhouette"] is None


def test_choose_k_prefers_max_silhouette() -> None:
    table = {
        2: {"silhouette": 0.5, "wcss": 10},
        3: {"silhouette": 0.7, "wcss": 5},
        4: {"silhouette": 0.6, "wcss": 3},
    }
    assert _choose_k(table) == 3


def test_choose_k_fallback_when_empty() -> None:
    assert _choose_k({2: {"silhouette": None, "wcss": None}}) == 4


@pytest.mark.parametrize("algorithm", ["kmeans", "gmm", "fuzzy_cmeans", "dbscan"])
def test_run_benchmark_smoke(algorithm: str) -> None:
    records = run_benchmark(
        {"toy": _transactions()},
        k_values=(2, 3),
        dbscan_pca_components=2,
        do_stability=False,
        algorithms=(algorithm,),
    )
    assert len(records) == 1
    rec = records[0]
    assert rec.dataset == "toy"
    assert rec.algorithm == algorithm
    assert rec.status in {"SUCCESS", "DEGENERATE", "FAILED"}
    assert rec.runtime_seconds >= 0
    assert rec.peak_memory_mb >= 0


def test_run_benchmark_stability_populates() -> None:
    records = run_benchmark(
        {"toy": _transactions()},
        k_values=(2, 3),
        do_stability=True,
        algorithms=("kmeans",),
    )
    rec = records[0]
    assert rec.ari_stability is not None
    assert -1.0 <= rec.ari_stability <= 1.0


def test_summarise_records_dataframe() -> None:
    records = run_benchmark(
        {"toy": _transactions()},
        k_values=(2,),
        do_stability=False,
        algorithms=("kmeans", "gmm"),
    )
    df = summarise_records(records)
    assert len(df) == 2
    assert set(df["algorithm"]) == {"kmeans", "gmm"}
    assert "silhouette" in df.columns


# ---------------------------------------------------------------------------
# Export helpers from the CLI script
# ---------------------------------------------------------------------------


def _load_script():
    spec = importlib.util.spec_from_file_location("bench_cli", _SCRIPT)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


def test_fmt_handles_none_and_nan() -> None:
    mod = _load_script()
    assert mod._fmt(None) == "--"
    assert mod._fmt(float("nan")) == "--"
    assert mod._fmt(1.23456) == 1.2346


def test_write_all_formats(tmp_path: Path) -> None:
    mod = _load_script()
    df = pd.DataFrame({"dataset": ["d1"], "algorithm": ["kmeans"], "silhouette": [0.5]})
    mod._write_all_formats(df, "tbl", tmp_path, caption="cap", label="tab:tbl")
    assert (tmp_path / "tbl.csv").exists()
    assert (tmp_path / "tbl.md").exists()
    tex = (tmp_path / "tbl.tex").read_text(encoding="utf-8")
    assert r"\begin{table}" in tex
    assert r"\label{tab:tbl}" in tex
    assert r"\textbf{dataset}" in tex


def test_latex_escape() -> None:
    mod = _load_script()
    out = mod._latex_escape("a_b & c%")
    assert r"\_" in out and r"\&" in out and r"\%" in out


def test_parse_dataset_args_default_and_limits() -> None:
    mod = _load_script()
    assert mod._parse_dataset_args(None) == [
        ("online_retail", None),
        ("online_retail_ii", None),
        ("synthetic", None),
        ("olist", None),
        ("rees46", None),
        ("amazon", None),
        ("vn_marketplace", None),
    ]
    assert mod._parse_dataset_args(["synthetic=1000"]) == [("synthetic", 1000)]
    assert mod._parse_dataset_args(["online_retail"]) == [("online_retail", None)]


def test_run_benchmark_subsample_records_n_samples_used() -> None:
    records = run_benchmark(
        {"toy": _transactions(n_customers=80)},
        k_values=(2,),
        do_stability=False,
        algorithms=("kmeans",),
        subsample={"toy": 20},
        subsample_algorithms=("kmeans",),
    )
    rec = records[0]
    assert rec.extra["n_samples_used"] == 20
    assert rec.extra["subsampled"] is True
    df = summarise_records(records)
    assert "n_samples_used" in df.columns
    assert int(df["n_samples_used"].iloc[0]) == 20


def test_run_benchmark_merges_extra_features() -> None:
    tx = _transactions()
    feats = build_customer_features(tx)
    extras = pd.DataFrame(
        {"behaviour_ratio": np.linspace(0, 1, len(feats))},
        index=pd.Index(feats["CustomerID"].to_numpy(), name="CustomerID"),
    )
    records = run_benchmark(
        {"toy": tx},
        k_values=(2,),
        do_stability=False,
        algorithms=("kmeans",),
        extras={"toy": extras},
    )
    base_records = run_benchmark(
        {"toy": tx}, k_values=(2,), do_stability=False, algorithms=("kmeans",)
    )
    assert records[0].n_features == base_records[0].n_features + 1


def test_benchmark_run_json_is_serialisable() -> None:
    records = run_benchmark(
        {"toy": _transactions()}, k_values=(2,), do_stability=False, algorithms=("kmeans",)
    )
    payload = {"records": [r.to_dict() for r in records]}
    text = json.dumps(payload, default=str)
    assert "kmeans" in text
