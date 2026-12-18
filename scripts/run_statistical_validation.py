#!/usr/bin/env python3
"""Peer-review hardening (Phase 1): statistical validation of the benchmark.

Four independent analyses, all reusing the project's own adapters and
clustering core (:mod:`customer_segmentation.clustering`,
:mod:`customer_segmentation.benchmark.cross_dataset`):

A. **Cluster size distribution** -- for all 7 datasets x 5 algorithms:
   actual cluster count (noise excluded), share of customers in the largest
   and smallest cluster, noise share, and the exact per-cluster size array.
   This audits whether a high silhouette is an artefact of one dominant
   cluster plus a few outliers.

B. **Multi-seed validation** -- K-Means, GMM and Fuzzy C-Means are re-run on
   fixed seeds and ``Silhouette`` / ``DBI`` / ``CH`` are reported as
   ``mean +/- std``, together with the pairwise Adjusted Rand Index (ARI)
   between seeds (partition agreement).

C. **Statistical tests** -- Friedman test across datasets for each algorithm
   ranking (Silhouette and DBI), then pairwise Wilcoxon signed-rank tests
   with alpha = 0.05.

D. **Ablation study** -- on three representative datasets:
   * ``StandardScaler`` vs ``C7`` (median imputation + Yeo-Johnson +
     RobustScaler) with K-Means;
   * default DBSCAN (``eps=0.5``, all dimensions) vs tuned DBSCAN
     (PCA 3-D + k-distance seeding + grid search).

Resource control mirrors the benchmark harness: Agglomerative is capped at
5,000 points, DBSCAN tuning at 10,000, the O(n^2) silhouette metric at
20,000, and memory is released after every dataset.

Outputs (written to ``reports/paper_tables`` and mirrored to
``docs/report_pack/06_assets/tables``):

- ``cluster_size_distribution.{csv,md}``
- ``multiseed_summary.{csv,md,tex}``
- ``statistical_tests.{csv,md}``
- ``ablation_study.{csv,md,tex}``

Usage
-----
::

    python scripts/run_statistical_validation.py
    python scripts/run_statistical_validation.py --seeds 42,101,202
    python scripts/run_statistical_validation.py --skip-ablation
"""

from __future__ import annotations

import argparse
import gc
import itertools
import sys
import time
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

_REPO_ROOT = Path(__file__).resolve().parents[1]
_SRC_ROOT = _REPO_ROOT / "src"
if str(_SRC_ROOT) not in sys.path:
    sys.path.insert(0, str(_SRC_ROOT))

from scipy.stats import friedmanchisquare, wilcoxon  # noqa: E402
from sklearn.metrics import (  # noqa: E402
    adjusted_rand_score,
    calinski_harabasz_score,
    davies_bouldin_score,
    silhouette_score,
)

from customer_segmentation.benchmark.cross_dataset import (  # noqa: E402
    _choose_k,
    _dbscan_params,
    _k_selection,
    build_customer_features,
    prepare_matrix,
)
from customer_segmentation.clustering.agglomerative import AgglomerativeAdapter  # noqa: E402
from customer_segmentation.clustering.dbscan import DBSCANAdapter  # noqa: E402
from customer_segmentation.clustering.dbscan_tuning import reduce_for_dbscan  # noqa: E402
from customer_segmentation.clustering.fuzzy_cmeans import FuzzyCMeansAdapter  # noqa: E402
from customer_segmentation.clustering.gmm import GMMAdapter  # noqa: E402
from customer_segmentation.clustering.kmeans import KMeansAdapter  # noqa: E402
from customer_segmentation.data.adapters import (  # noqa: E402
    load_amazon,
    load_olist,
    load_rees46,
    load_vn_marketplace,
)
from customer_segmentation.data.schema_mapper import SchemaMapper  # noqa: E402
from customer_segmentation.transformation.fill_strategy import apply_imputation  # noqa: E402
from customer_segmentation.transformation.scaling import apply_scaling  # noqa: E402

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

DEFAULT_SEEDS: tuple[int, ...] = (42, 101, 202, 303, 404)
ALGORITHMS: tuple[str, ...] = ("kmeans", "agglomerative", "dbscan", "gmm", "fuzzy_cmeans")
STOCHASTIC_ALGORITHMS: tuple[str, ...] = ("kmeans", "gmm", "fuzzy_cmeans")
ABLATION_DATASETS: tuple[str, ...] = ("online_retail", "online_retail_ii", "vn_marketplace")
K_VALUES: tuple[int, ...] = (2, 3, 4, 5, 6)
ALPHA = 0.05

# Resource caps (identical to the benchmark harness).
AGGLOMERATIVE_CAP = 5_000
DBSCAN_TUNE_CAP = 10_000
METRIC_CAP = 20_000
DEFAULT_DBSCAN_EPS = 0.5
DEFAULT_DBSCAN_MIN_SAMPLES = 5

DEFAULT_TABLE_DIR = _REPO_ROOT / "reports" / "paper_tables"
DEFAULT_MIRROR_DIR = _REPO_ROOT / "docs" / "report_pack" / "06_assets" / "tables"

_DATASET_ROOT = _REPO_ROOT / "data" / "raw"

_DATASET_PATHS: dict[str, Path] = {
    "online_retail": _DATASET_ROOT / "primary" / "Online Retail.xlsx",
    "online_retail_ii": _DATASET_ROOT / "backup" / "online_retail_II.xlsx",
    "synthetic": _DATASET_ROOT / "external" / "synthetic_ecommerce.csv",
    "olist": _DATASET_ROOT / "olist",
    "rees46": _DATASET_ROOT / "rees46" / "2019-Nov.csv",
    "amazon": _DATASET_ROOT / "amazon" / "Amazon.csv",
    "vn_marketplace": _DATASET_ROOT / "synthetic_vn" / "vn_marketplace_orders.parquet",
}


# ---------------------------------------------------------------------------
# Dataset loading (same sources as the benchmark script)
# ---------------------------------------------------------------------------


def load_dataset(name: str) -> tuple[pd.DataFrame, pd.DataFrame | None]:
    """Load one raw dataset and return ``(canonical_frame, extras)``."""
    path = _DATASET_PATHS[name]
    extras: pd.DataFrame | None = None
    if name == "online_retail":
        raw = pd.read_excel(path)
    elif name == "online_retail_ii":
        sheets = pd.read_excel(path, sheet_name=None)
        raw = pd.concat(list(sheets.values()), ignore_index=True)
    elif name == "synthetic":
        raw = pd.read_csv(path)
    elif name == "olist":
        res = load_olist(path)
        raw, extras = res.transactions, res.extras
    elif name == "rees46":
        res = load_rees46(path)
        raw, extras = res.transactions, res.extras
    elif name == "amazon":
        res = load_amazon(path)
        raw, extras = res.transactions, res.extras
    elif name == "vn_marketplace":
        res = load_vn_marketplace(path)
        raw, extras = res.transactions, res.extras
    else:  # pragma: no cover - guarded by argparse choices
        raise ValueError(f"unknown dataset {name!r}")

    canonical, _report = SchemaMapper().map_dataframe(raw, strict=False)
    del raw
    return canonical, extras


def _customer_matrix(
    canonical: pd.DataFrame, extras: pd.DataFrame | None
) -> tuple[np.ndarray, list[str], pd.DataFrame]:
    """Feature table -> (imputed+transformed+robust-scaled matrix) as the harness."""
    feats = build_customer_features(canonical)
    if extras is not None and not extras.empty:
        left = feats.assign(_key=feats["CustomerID"].astype(str))
        right = extras.copy()
        right.index = right.index.astype(str)
        feats = left.merge(right, left_on="_key", right_index=True, how="left").drop(
            columns=["_key"]
        )
        extra_cols = [c for c in extras.columns if c in feats.columns]
        feats[extra_cols] = feats[extra_cols].fillna(feats[extra_cols].median(numeric_only=True))
    X, feature_names = prepare_matrix(feats)
    return X, feature_names, feats


# ---------------------------------------------------------------------------
# Metrics helpers
# ---------------------------------------------------------------------------


def _sample(X: np.ndarray, labels: np.ndarray, *, cap: int, seed: int = 42) -> tuple:
    if len(X) <= cap:
        return X, labels
    rng = np.random.default_rng(seed)
    idx = np.sort(rng.choice(len(X), size=cap, replace=False))
    return X[idx], labels[idx]


def _internal_metrics(X: np.ndarray, labels: np.ndarray) -> dict[str, float | None]:
    """Silhouette / DBI / CH on non-noise points (None when undefined)."""
    mask = labels != -1
    Xn, ln = X[mask], labels[mask]
    n_labels = len(set(ln.tolist()))
    out: dict[str, float | None] = {
        "silhouette": None,
        "davies_bouldin": None,
        "calinski_harabasz": None,
    }
    if ln.size < 3 or n_labels < 2 or n_labels == ln.size:
        return out
    Xm, lm = _sample(Xn, ln, cap=METRIC_CAP)
    if len(set(lm.tolist())) < 2:
        Xm, lm = Xn, ln
    for key, fn in (
        ("silhouette", silhouette_score),
        ("davies_bouldin", davies_bouldin_score),
        ("calinski_harabasz", calinski_harabasz_score),
    ):
        try:
            out[key] = float(fn(Xm, lm))
        except Exception:  # noqa: BLE001 - metric may be undefined
            out[key] = None
    return out


def _fit_algorithm(
    algo: str,
    X: np.ndarray,
    *,
    k: int,
    seed: int,
    eps: float | None = None,
    min_samples: int | None = None,
) -> np.ndarray:
    if algo == "kmeans":
        adapter = KMeansAdapter(n_clusters=k, random_state=seed)
    elif algo == "agglomerative":
        adapter = AgglomerativeAdapter(n_clusters=k, linkage="ward")
    elif algo == "gmm":
        adapter = GMMAdapter(n_components=k, random_state=seed)
    elif algo == "fuzzy_cmeans":
        adapter = FuzzyCMeansAdapter(n_clusters=k, random_state=seed)
    elif algo == "dbscan":
        adapter = DBSCANAdapter(eps=float(eps), min_samples=int(min_samples))
    else:  # pragma: no cover
        raise ValueError(algo)
    return np.asarray(adapter.fit(X).cluster_labels, dtype=np.int64)


def _cluster_sizes(labels: np.ndarray) -> list[int]:
    """Sizes of real clusters (noise excluded), sorted descending."""
    real = labels[labels != -1]
    if real.size == 0:
        return []
    _, counts = np.unique(real, return_counts=True)
    return sorted((int(c) for c in counts), reverse=True)


# ---------------------------------------------------------------------------
# Part A: cluster size distribution
# ---------------------------------------------------------------------------


def part_a_cluster_sizes(
    datasets: dict[str, tuple[pd.DataFrame, pd.DataFrame | None]],
    *,
    seed: int = 42,
) -> pd.DataFrame:
    rows: list[dict[str, Any]] = []
    for ds_name, (canonical, extras) in datasets.items():
        gc.collect()
        X, _names, _feats = _customer_matrix(canonical, extras)
        n = len(X)
        k = _choose_k(_k_selection(X, k_values=K_VALUES, seed=seed, metric_cap=METRIC_CAP))
        X_db = reduce_for_dbscan(X, n_components=3, whiten=True)
        eps, ms, _info = _dbscan_params(X_db, pca_components=3, tune_cap=DBSCAN_TUNE_CAP, seed=seed)
        for algo in ALGORITHMS:
            X_fit = X
            e = m = None
            if algo == "dbscan":
                X_fit, e, m = X_db, eps, ms
            elif algo == "agglomerative" and n > AGGLOMERATIVE_CAP:
                rng = np.random.default_rng(seed)
                idx = np.sort(rng.choice(n, size=AGGLOMERATIVE_CAP, replace=False))
                X_fit = X[idx]
            try:
                labels = _fit_algorithm(algo, X_fit, k=k, seed=seed, eps=e, min_samples=m)
            except Exception as exc:  # noqa: BLE001 - record failure, continue
                rows.append(
                    _size_row(
                        ds_name,
                        algo,
                        len(X_fit),
                        k,
                        None,
                        status="FAILED",
                        note=f"{type(exc).__name__}: {exc}",
                    )
                )
                continue
            metrics = _internal_metrics(X_fit, labels)
            sizes = _cluster_sizes(labels)
            n_noise = int((labels == -1).sum())
            status = "SUCCESS"
            if not sizes or len(sizes) == 1:
                status = "DEGENERATE"
            rows.append(
                _size_row(
                    ds_name,
                    algo,
                    len(X_fit),
                    k,
                    metrics,
                    sizes=sizes,
                    n_noise=n_noise,
                    eps=e,
                    min_samples=m,
                    status=status,
                )
            )
            print(
                f"[A] {ds_name:<16} {algo:<14} n={len(X_fit):>6} clusters={len(sizes):>2} "
                f"largest={_pct(sizes[0], len(X_fit) - n_noise) if sizes else 0:.1%} "
                f"noise={n_noise / max(len(X_fit), 1):.2%} sil={metrics['silhouette']}",
                flush=True,
            )
        del X, X_db
        gc.collect()
    return pd.DataFrame(rows)


def _pct(value: int, total: int) -> float:
    return value / total if total else 0.0


def _size_row(
    dataset: str,
    algorithm: str,
    n: int,
    k_requested: int,
    metrics: dict[str, float | None] | None,
    *,
    sizes: list[int] | None = None,
    n_noise: int = 0,
    eps: float | None = None,
    min_samples: int | None = None,
    status: str = "SUCCESS",
    note: str = "",
) -> dict[str, Any]:
    metrics = metrics or {"silhouette": None, "davies_bouldin": None, "calinski_harabasz": None}
    sizes = sizes or []
    n_clustered = n - n_noise
    return {
        "dataset": dataset,
        "algorithm": algorithm,
        "n_samples": n,
        "k_requested": k_requested,
        "n_clusters_actual": len(sizes),
        "pct_largest_cluster": round(_pct(sizes[0], n_clustered), 4) if sizes else 0.0,
        "pct_smallest_cluster": round(_pct(sizes[-1], n_clustered), 4) if sizes else 0.0,
        "noise_pct": round(n_noise / n, 4) if n else 0.0,
        "cluster_sizes": str(sizes),
        "eps": eps,
        "min_samples": min_samples,
        "silhouette": _r(metrics["silhouette"]),
        "davies_bouldin": _r(metrics["davies_bouldin"]),
        "calinski_harabasz": _r(metrics["calinski_harabasz"]),
        "status": status,
        "note": note,
    }


def _r(value: float | None, ndigits: int = 4) -> float | None:
    if value is None:
        return None
    if isinstance(value, float) and (np.isnan(value) or np.isinf(value)):
        return None
    return round(float(value), ndigits)


# ---------------------------------------------------------------------------
# Part B: multi-seed validation
# ---------------------------------------------------------------------------


def part_b_multiseed(
    datasets: dict[str, tuple[pd.DataFrame, pd.DataFrame | None]],
    *,
    seeds: tuple[int, ...],
) -> pd.DataFrame:
    rows: list[dict[str, Any]] = []
    primary = seeds[0]
    for ds_name, (canonical, extras) in datasets.items():
        gc.collect()
        X, _names, _feats = _customer_matrix(canonical, extras)
        k = _choose_k(_k_selection(X, k_values=K_VALUES, seed=primary, metric_cap=METRIC_CAP))
        for algo in STOCHASTIC_ALGORITHMS:
            per_seed: list[dict[str, Any]] = []
            labels_by_seed: list[np.ndarray] = []
            for seed in seeds:
                try:
                    labels = _fit_algorithm(algo, X, k=k, seed=seed)
                except Exception:  # noqa: BLE001
                    continue
                metrics = _internal_metrics(X, labels)
                per_seed.append(metrics)
                labels_by_seed.append(labels)
            if not per_seed:
                continue
            pairwise_ari = [
                float(adjusted_rand_score(a, b))
                for a, b in itertools.combinations(labels_by_seed, 2)
            ]
            row: dict[str, Any] = {
                "dataset": ds_name,
                "algorithm": algo,
                "k": k,
                "n_seeds": len(per_seed),
            }
            for metric in ("silhouette", "davies_bouldin", "calinski_harabasz"):
                values = [m[metric] for m in per_seed if m[metric] is not None]
                row[f"{metric}_mean"] = _r(float(np.mean(values))) if values else None
                row[f"{metric}_std"] = _r(float(np.std(values, ddof=1))) if len(values) > 1 else 0.0
            row["ari_mean"] = _r(float(np.mean(pairwise_ari))) if pairwise_ari else None
            row["ari_std"] = (
                _r(float(np.std(pairwise_ari, ddof=1))) if len(pairwise_ari) > 1 else 0.0
            )
            row["ari_min"] = _r(min(pairwise_ari)) if pairwise_ari else None
            rows.append(row)
            print(
                f"[B] {ds_name:<16} {algo:<14} k={k} "
                f"sil={row['silhouette_mean']}+/-{row['silhouette_std']} "
                f"dbi={row['davies_bouldin_mean']}+/-{row['davies_bouldin_std']} "
                f"ARI={row['ari_mean']}",
                flush=True,
            )
        del X
        gc.collect()
    return pd.DataFrame(rows)


# ---------------------------------------------------------------------------
# Part C: Friedman + Wilcoxon
# ---------------------------------------------------------------------------


def part_c_statistical_tests(multiseed: pd.DataFrame) -> pd.DataFrame:
    rows: list[dict[str, Any]] = []
    algorithms = list(STOCHASTIC_ALGORITHMS)
    for metric in ("silhouette", "davies_bouldin"):
        col = f"{metric}_mean"
        pivot = multiseed.pivot_table(index="dataset", columns="algorithm", values=col)
        available = [a for a in algorithms if a in pivot.columns]
        pivot = pivot[available].dropna(how="any")
        n_datasets = len(pivot)

        # ---- Friedman --------------------------------------------------
        if n_datasets >= 3 and len(available) >= 3:
            samples = [pivot[a].to_numpy() for a in available]
            try:
                stat, p_value = friedmanchisquare(*samples)
                ranks = pivot.rank(axis=1).mean(axis=0)
                rank_text = "; ".join(f"{a}={ranks[a]:.2f}" for a in available)
                rows.append(
                    {
                        "analysis": "friedman",
                        "metric": metric,
                        "comparison": " vs ".join(available),
                        "n_datasets": n_datasets,
                        "statistic": _r(float(stat)),
                        "p_value": _r(float(p_value), 6),
                        "significant_at_0.05": bool(p_value < ALPHA),
                        "mean_rank": rank_text,
                        "note": _significance_note(p_value),
                    }
                )
            except Exception as exc:  # noqa: BLE001
                rows.append(
                    _failed_test("friedman", metric, " vs ".join(available), n_datasets, exc)
                )

        # ---- pairwise Wilcoxon ----------------------------------------
        for a, b in itertools.combinations(available, 2):
            pair = pivot[[a, b]].dropna()
            if len(pair) < 5:
                rows.append(
                    {
                        "analysis": "wilcoxon",
                        "metric": metric,
                        "comparison": f"{a} vs {b}",
                        "n_datasets": len(pair),
                        "statistic": None,
                        "p_value": None,
                        "significant_at_0.05": None,
                        "mean_rank": "",
                        "note": "insufficient_pairs_or_identical_values",
                    }
                )
                continue
            diff = pair[a].to_numpy() - pair[b].to_numpy()
            if np.allclose(diff, 0.0):
                rows.append(
                    {
                        "analysis": "wilcoxon",
                        "metric": metric,
                        "comparison": f"{a} vs {b}",
                        "n_datasets": len(pair),
                        "statistic": None,
                        "p_value": 1.0,
                        "significant_at_0.05": False,
                        "mean_rank": "",
                        "note": "identical_values",
                    }
                )
                continue
            try:
                res = wilcoxon(pair[a].to_numpy(), pair[b].to_numpy())
                rows.append(
                    {
                        "analysis": "wilcoxon",
                        "metric": metric,
                        "comparison": f"{a} vs {b}",
                        "n_datasets": len(pair),
                        "statistic": _r(float(res.statistic)),
                        "p_value": _r(float(res.pvalue), 6),
                        "significant_at_0.05": bool(res.pvalue < ALPHA),
                        "mean_rank": "",
                        "note": _significance_note(res.pvalue),
                    }
                )
            except Exception as exc:  # noqa: BLE001
                rows.append(_failed_test("wilcoxon", metric, f"{a} vs {b}", len(pair), exc))
    return pd.DataFrame(rows)


def _significance_note(p_value: float) -> str:
    return (
        "significant_difference (reject H0 at alpha=0.05)"
        if p_value < ALPHA
        else "not_significant (fail to reject H0 at alpha=0.05)"
    )


def _failed_test(
    analysis: str, metric: str, comparison: str, n: int, exc: Exception
) -> dict[str, Any]:
    return {
        "analysis": analysis,
        "metric": metric,
        "comparison": comparison,
        "n_datasets": n,
        "statistic": None,
        "p_value": None,
        "significant_at_0.05": None,
        "mean_rank": "",
        "note": f"FAILED: {type(exc).__name__}: {exc}",
    }


# ---------------------------------------------------------------------------
# Part D: ablation study
# ---------------------------------------------------------------------------


def _prepare_standard(canonical: pd.DataFrame, extras: pd.DataFrame | None) -> np.ndarray:
    """Baseline ablation: median imputation + StandardScaler (no power transform)."""
    feats = build_customer_features(canonical)
    if extras is not None and not extras.empty:
        left = feats.assign(_key=feats["CustomerID"].astype(str))
        right = extras.copy()
        right.index = right.index.astype(str)
        feats = left.merge(right, left_on="_key", right_index=True, how="left").drop(
            columns=["_key"]
        )
        extra_cols = [c for c in extras.columns if c in feats.columns]
        feats[extra_cols] = feats[extra_cols].fillna(feats[extra_cols].median(numeric_only=True))
    feature_columns = [
        c for c in feats.columns if c != "CustomerID" and pd.api.types.is_numeric_dtype(feats[c])
    ]
    feats[feature_columns] = feats[feature_columns].astype(float)
    feats = apply_imputation(feats, feature_columns, method="median").df
    scaled = apply_scaling(feats, feature_columns, "standard")
    return scaled.df[feature_columns].to_numpy(dtype=np.float64)


def _prepare_c7(canonical: pd.DataFrame, extras: pd.DataFrame | None) -> np.ndarray:
    """C7 pipeline: median imputation + Yeo-Johnson + RobustScaler."""
    X, _names, _feats = _customer_matrix(canonical, extras)
    return X


def part_d_ablation(
    datasets: dict[str, tuple[pd.DataFrame, pd.DataFrame | None]],
    *,
    seed: int = 42,
) -> pd.DataFrame:
    rows: list[dict[str, Any]] = []
    for ds_name in ABLATION_DATASETS:
        canonical, extras = datasets[ds_name]
        gc.collect()
        X_std = _prepare_standard(canonical, extras)
        X_c7 = _prepare_c7(canonical, extras)

        # ---- D1: StandardScaler vs C7 with K-Means ----------------------
        for pipeline_name, X in (("StandardScaler", X_std), ("C7 (Median+YJ+Robust)", X_c7)):
            k = _choose_k(_k_selection(X, k_values=K_VALUES, seed=seed, metric_cap=METRIC_CAP))
            labels = _fit_algorithm("kmeans", X, k=k, seed=seed)
            metrics = _internal_metrics(X, labels)
            rows.append(
                {
                    "dataset": ds_name,
                    "experiment": "preprocessing_pipeline",
                    "variant": pipeline_name,
                    "algorithm": "kmeans",
                    "k": k,
                    "n_clusters": len(_cluster_sizes(labels)),
                    "noise_pct": 0.0,
                    "silhouette": _r(metrics["silhouette"]),
                    "davies_bouldin": _r(metrics["davies_bouldin"]),
                    "calinski_harabasz": _r(metrics["calinski_harabasz"]),
                }
            )

        # ---- D2: default DBSCAN vs tuned DBSCAN -------------------------
        dbscan_variants: list[tuple[str, np.ndarray, float, int]] = [
            (
                "DBSCAN default (eps=0.5, full dims)",
                X_c7,
                DEFAULT_DBSCAN_EPS,
                DEFAULT_DBSCAN_MIN_SAMPLES,
            )
        ]
        X_db = reduce_for_dbscan(X_c7, n_components=3, whiten=True)
        eps, ms, _info = _dbscan_params(X_db, pca_components=3, tune_cap=DBSCAN_TUNE_CAP, seed=seed)
        dbscan_variants.append(("DBSCAN tuned (PCA 3D + k-distance + grid)", X_db, eps, ms))
        for variant, X, e, m in dbscan_variants:
            labels = _fit_algorithm("dbscan", X, k=0, seed=seed, eps=e, min_samples=m)
            metrics = _internal_metrics(X, labels)
            sizes = _cluster_sizes(labels)
            n_noise = int((labels == -1).sum())
            rows.append(
                {
                    "dataset": ds_name,
                    "experiment": "dbscan_tuning",
                    "variant": variant,
                    "algorithm": "dbscan",
                    "k": None,
                    "n_clusters": len(sizes),
                    "noise_pct": round(n_noise / len(X), 4),
                    "silhouette": _r(metrics["silhouette"]),
                    "davies_bouldin": _r(metrics["davies_bouldin"]),
                    "calinski_harabasz": _r(metrics["calinski_harabasz"]),
                }
            )
            print(
                f"[D] {ds_name:<16} {variant:<42} clusters={len(sizes)} "
                f"noise={n_noise / len(X):.2%} sil={metrics['silhouette']}",
                flush=True,
            )
        del X_std, X_c7, X_db
        gc.collect()
    return pd.DataFrame(rows)


# ---------------------------------------------------------------------------
# Export helpers
# ---------------------------------------------------------------------------


def _fmt_cell(value: object) -> object:
    if value is None:
        return "--"
    if isinstance(value, float):
        if np.isnan(value) or np.isinf(value):
            return "--"
        return round(value, 4)
    if isinstance(value, (np.integer,)):
        return int(value)
    if isinstance(value, (np.floating,)):
        return round(float(value), 4)
    return value


def _formatted(df: pd.DataFrame) -> pd.DataFrame:
    return df.apply(lambda col: col.map(_fmt_cell))


def _write_markdown(df: pd.DataFrame, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(_formatted(df).to_markdown(index=False) + "\n", encoding="utf-8")


def _latex_escape(value: object) -> str:
    text = str(value)
    for old, new in {
        "\\": r"\textbackslash{}",
        "&": r"\&",
        "%": r"\%",
        "$": r"\$",
        "#": r"\#",
        "_": r"\_",
        "{": r"\{",
        "}": r"\}",
        "~": r"\textasciitilde{}",
        "^": r"\textasciicircum{}",
    }.items():
        text = text.replace(old, new)
    return text


def _write_latex(df: pd.DataFrame, path: Path, caption: str, label: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fmt = _formatted(df)
    colspec = "l" * len(fmt.columns)
    lines = [
        r"\begin{table}[htbp]",
        r"\centering",
        rf"\caption{{{_latex_escape(caption)}}}",
        rf"\label{{{label}}}",
        r"\small",
        rf"\begin{{tabular}}{{{colspec}}}",
        r"\hline",
        " & ".join(rf"\textbf{{{_latex_escape(c)}}}" for c in fmt.columns) + r" \\",
        r"\hline",
    ]
    for _, row in fmt.iterrows():
        lines.append(" & ".join(_latex_escape(v) for v in row.tolist()) + r" \\")
    lines += [r"\hline", r"\end{tabular}", r"\end{table}", ""]
    path.write_text("\n".join(lines), encoding="utf-8")


def _export(
    df: pd.DataFrame,
    stem: str,
    table_dir: Path,
    mirror_dir: Path,
    *,
    latex: bool = False,
    caption: str = "",
    label: str = "",
) -> list[Path]:
    written: list[Path] = []
    for out_dir in (table_dir, mirror_dir):
        out_dir.mkdir(parents=True, exist_ok=True)
        csv_path = out_dir / f"{stem}.csv"
        df.to_csv(csv_path, index=False)
        written.append(csv_path)
        _write_markdown(df, out_dir / f"{stem}.md")
        written.append(out_dir / f"{stem}.md")
        if latex:
            _write_latex(df, out_dir / f"{stem}.tex", caption=caption, label=label)
            written.append(out_dir / f"{stem}.tex")
    return written


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument(
        "--datasets",
        default="all",
        help="comma-separated dataset names, or 'all' (default).",
    )
    parser.add_argument(
        "--seeds",
        default=",".join(str(s) for s in DEFAULT_SEEDS),
        help="comma-separated seeds for the multi-seed validation.",
    )
    parser.add_argument("--table-dir", type=Path, default=DEFAULT_TABLE_DIR)
    parser.add_argument("--mirror-dir", type=Path, default=DEFAULT_MIRROR_DIR)
    parser.add_argument("--skip-a", action="store_true", help="skip cluster size distribution")
    parser.add_argument("--skip-b", action="store_true", help="skip multi-seed validation")
    parser.add_argument("--skip-c", action="store_true", help="skip statistical tests")
    parser.add_argument("--skip-ablation", action="store_true", help="skip ablation study")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    seeds = tuple(int(s) for s in args.seeds.split(",") if s.strip())
    names = (
        list(_DATASET_PATHS)
        if args.datasets == "all"
        else [n.strip() for n in args.datasets.split(",") if n.strip()]
    )
    unknown = [n for n in names if n not in _DATASET_PATHS]
    if unknown:
        print(f"error: unknown dataset(s) {unknown}", file=sys.stderr)
        return 2

    t_start = time.perf_counter()
    datasets: dict[str, tuple[pd.DataFrame, pd.DataFrame | None]] = {}
    for name in names:
        print(f"[load] {name} ...", flush=True)
        try:
            datasets[name] = load_dataset(name)
        except Exception as exc:  # noqa: BLE001 - report and continue
            print(f"[load]   FAILED: {type(exc).__name__}: {exc}", file=sys.stderr, flush=True)

    written: list[Path] = []
    multiseed_df: pd.DataFrame | None = None

    if not args.skip_a:
        print("[A] cluster size distribution ...", flush=True)
        a_df = part_a_cluster_sizes(datasets)
        written += _export(
            a_df,
            "cluster_size_distribution",
            args.table_dir,
            args.mirror_dir,
            caption="Cluster size distribution per dataset and algorithm (Peer-Review Hardening Phase 1)",
            label="tab:cluster_size_distribution",
        )

    if not args.skip_b:
        print("[B] multi-seed validation ...", flush=True)
        multiseed_df = part_b_multiseed(datasets, seeds=seeds)
        written += _export(
            multiseed_df,
            "multiseed_summary",
            args.table_dir,
            args.mirror_dir,
            latex=True,
            caption=f"Multi-seed mean $\\pm$ std over seeds {list(seeds)} (K-Means, GMM, Fuzzy C-Means)",
            label="tab:multiseed_summary",
        )

    if not args.skip_c:
        if multiseed_df is None:
            cached = args.table_dir / "multiseed_summary.csv"
            if not cached.exists():
                print("[C] no multi-seed table available; run Part B first.", file=sys.stderr)
                return 3
            multiseed_df = pd.read_csv(cached)
        print("[C] Friedman / Wilcoxon tests ...", flush=True)
        c_df = part_c_statistical_tests(multiseed_df)
        written += _export(
            c_df,
            "statistical_tests",
            args.table_dir,
            args.mirror_dir,
            caption="Friedman and pairwise Wilcoxon signed-rank tests (alpha = 0.05)",
            label="tab:statistical_tests",
        )

    if not args.skip_ablation:
        print("[D] ablation study ...", flush=True)
        missing = [d for d in ABLATION_DATASETS if d not in datasets]
        if missing:
            print(f"[D] missing datasets {missing}; skipping ablation.", file=sys.stderr)
        else:
            d_df = part_d_ablation(datasets)
            written += _export(
                d_df,
                "ablation_study",
                args.table_dir,
                args.mirror_dir,
                latex=True,
                caption="Ablation study: preprocessing pipeline (StandardScaler vs C7) and DBSCAN tuning",
                label="tab:ablation_study",
            )

    elapsed = time.perf_counter() - t_start
    print(f"\n[done] {len(written)} files written in {elapsed:.1f}s", flush=True)
    for path in written:
        print(f"  - {path.relative_to(_REPO_ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
