"""Cross-dataset clustering benchmark harness.

Runs the fixed benchmark algorithm set (K-Means, Agglomerative, DBSCAN, GMM,
Fuzzy C-Means) on several datasets, on the SAME feature pipeline, and records
per (dataset, algorithm) metrics: silhouette, Davies-Bouldin, Calinski-Harabasz,
WCSS, ARI/AMI stability, runtime and peak memory.

Design notes
------------
- Algorithms are the real project adapters
  (:mod:`customer_segmentation.clustering`), not re-implementations.
- The feature pipeline is a generic RFM-extended aggregation over *any*
  canonical transaction frame (produced by ``SchemaMapper``), so the same code
  runs on Online Retail, Online Retail II and the synthetic dataset.
- Transformation reuses the project helpers: median imputation,
  Yeo-Johnson power transform, RobustScaler.
- DBSCAN is run on an optional PCA projection (dimensionality reduction is a
  documented mitigation for the "100% noise" failure mode); the projection is
  reported alongside the metrics.
- Memory uses :func:`tracemalloc.get_traced_memory` peak (Python allocations).
- This harness produces numbers only; it does not rank or label a "best"
  algorithm. Interpretation belongs to the evaluation report.

Reference date
--------------
Recency is measured from ``max(InvoiceDate) + 1 day`` of each dataset, not a
fixed calendar date, so the benchmark is self-contained per dataset.
"""

from __future__ import annotations

import gc
import time
import tracemalloc
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

import numpy as np
import pandas as pd
from sklearn.metrics import (
    adjusted_mutual_info_score,
    adjusted_rand_score,
    calinski_harabasz_score,
    davies_bouldin_score,
    silhouette_score,
)
from sklearn.model_selection import train_test_split

from customer_segmentation.clustering.agglomerative import AgglomerativeAdapter
from customer_segmentation.clustering.dbscan import DBSCANAdapter
from customer_segmentation.clustering.dbscan_tuning import (
    grid_search,
    k_distance_graph,
    reduce_for_dbscan,
    suggest_eps_from_quantile,
)
from customer_segmentation.clustering.fuzzy_cmeans import FuzzyCMeansAdapter
from customer_segmentation.clustering.gmm import GMMAdapter
from customer_segmentation.clustering.kmeans import KMeansAdapter
from customer_segmentation.transformation.fill_strategy import apply_imputation
from customer_segmentation.transformation.scaling import apply_scaling
from customer_segmentation.transformation.skewness import apply_yeo_johnson

__all__ = [
    "ALGORITHMS",
    "BenchmarkRecord",
    "build_customer_features",
    "prepare_matrix",
    "run_benchmark",
    "summarise_records",
]

# Fixed benchmark algorithm set (methodology: K-Means, Agglomerative, DBSCAN,
# GMM, Fuzzy C-Means). One working configuration each; the sweep over k is
# done separately (``k_selection``) so this table stays comparable.
ALGORITHMS: tuple[str, ...] = (
    "kmeans",
    "agglomerative",
    "dbscan",
    "gmm",
    "fuzzy_cmeans",
)


# ---------------------------------------------------------------------------
# Feature pipeline (generic over the canonical schema)
# ---------------------------------------------------------------------------


def build_customer_features(df: pd.DataFrame) -> pd.DataFrame:
    """Aggregate a canonical transaction frame into customer-level RFM+ features.

    ``df`` must contain the canonical columns (InvoiceNo, Quantity,
    InvoiceDate, UnitPrice, CustomerID, ...). Rows with missing CustomerID are
    dropped (they cannot be attributed to a customer).
    """
    required = {"InvoiceNo", "Quantity", "InvoiceDate", "UnitPrice", "CustomerID"}
    missing = required - set(df.columns)
    if missing:
        raise ValueError(f"transaction frame is missing canonical columns {sorted(missing)}.")

    work = df.copy()
    work["InvoiceDate"] = pd.to_datetime(work["InvoiceDate"], errors="coerce")
    work["Quantity"] = pd.to_numeric(work["Quantity"], errors="coerce")
    work["UnitPrice"] = pd.to_numeric(work["UnitPrice"], errors="coerce")
    work = work.dropna(subset=["CustomerID", "InvoiceDate"])
    work["CustomerID"] = work["CustomerID"].astype(str)
    work["LineRevenue"] = work["Quantity"].fillna(0) * work["UnitPrice"].fillna(0)
    # Positive purchase lines only for the RFM core (returns/cancellations
    # are captured by their own features).
    work["IsCancellation"] = work["InvoiceNo"].astype(str).str.startswith("C")
    work["IsReturn"] = work["Quantity"] < 0
    purch = work[~work["IsCancellation"] & (work["Quantity"] > 0) & (work["UnitPrice"] > 0)]

    reference = work["InvoiceDate"].max() + pd.Timedelta(days=1)
    key = "CustomerID"

    g = purch.groupby(key, observed=True)
    base = pd.DataFrame(
        {
            "Recency": (reference - g["InvoiceDate"].max()).dt.days,
            "Frequency": g["InvoiceNo"].nunique(),
            "Monetary": g["LineRevenue"].sum(),
            "TotalQuantity": g["Quantity"].sum(),
            "DistinctProducts": g["StockCode"].nunique() if "StockCode" in purch.columns else pd.NA,
            "AverageTransactionValue": g["LineRevenue"].sum() / g["InvoiceNo"].nunique(),
        }
    )
    first = g["InvoiceDate"].min()
    last = g["InvoiceDate"].max()
    base["TenureDays"] = (last - first).dt.days
    base["ActiveDays"] = purch.groupby(key, observed=True)["InvoiceDate"].apply(
        lambda s: s.dt.normalize().nunique()
    )
    base["PurchaseInterval"] = (base["TenureDays"] / base["Frequency"].clip(lower=1)).fillna(0)
    base["AverageBasketSize"] = base["TotalQuantity"] / base["Frequency"].clip(lower=1)
    base["AvgUnitPrice"] = base["Monetary"] / base["TotalQuantity"].clip(lower=1)

    # Behaviour extras from the full (signed) history.
    gul = work.groupby(key, observed=True)
    base["CancellationCount"] = gul["IsCancellation"].sum()
    base["ReturnCount"] = gul["IsReturn"].sum()
    base["CancellationRatio"] = base["CancellationCount"] / (
        base["CancellationCount"] + base["Frequency"]
    ).clip(lower=1)
    base["DistinctInvoiceCount"] = gul["InvoiceNo"].nunique()

    base = base.reset_index()
    # A few monotone derived features (log-compressed) to enrich the space,
    # mirroring the project's 14-feature extended RFM set.
    for col in ("Frequency", "Monetary", "TotalQuantity", "AverageTransactionValue"):
        base[f"log1p_{col}"] = np.log1p(base[col].clip(lower=0).astype(float))

    base = base.dropna(subset=["Recency", "Frequency", "Monetary"])
    base = base[base["Frequency"] > 0].reset_index(drop=True)
    return base


def prepare_matrix(
    customer_features: pd.DataFrame,
    *,
    feature_columns: list[str] | None = None,
    scaler: str = "robust",
    apply_power: bool = True,
) -> tuple[np.ndarray, list[str]]:
    """Impute -> (Yeo-Johnson) -> scale. Returns ``(X, feature_names)``."""
    feats = customer_features.copy()
    if feature_columns is None:
        feature_columns = [
            c
            for c in feats.columns
            if c != "CustomerID" and pd.api.types.is_numeric_dtype(feats[c])
        ]
    feature_columns = list(feature_columns)
    feats[feature_columns] = feats[feature_columns].astype(float)
    feats = apply_imputation(feats, feature_columns, method="median").df
    if apply_power:
        feats, _pt, _lambdas = apply_yeo_johnson(feats, feature_columns)
    scaled = apply_scaling(feats, feature_columns, scaler)
    X = scaled.df[feature_columns].to_numpy(dtype=np.float64)
    return X, feature_columns


# ---------------------------------------------------------------------------
# Records
# ---------------------------------------------------------------------------


@dataclass
class BenchmarkRecord:
    """Metrics for one ``(dataset, algorithm)`` run."""

    dataset: str
    algorithm: str
    n_samples: int
    n_features: int
    n_clusters: int
    n_noise: int
    noise_ratio: float
    silhouette: float | None
    davies_bouldin: float | None
    calinski_harabasz: float | None
    wcss: float | None
    ari_stability: float | None
    ami_stability: float | None
    runtime_seconds: float
    peak_memory_mb: float
    etl_peak_memory_mb: float
    eps: float | None = None
    min_samples: int | None = None
    pca_components: int | None = None
    status: str = "SUCCESS"
    note: str = ""
    extra: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "dataset": self.dataset,
            "algorithm": self.algorithm,
            "n_samples": self.n_samples,
            "n_features": self.n_features,
            "n_clusters": self.n_clusters,
            "n_noise": self.n_noise,
            "noise_ratio": self.noise_ratio,
            "silhouette": self.silhouette,
            "davies_bouldin": self.davies_bouldin,
            "calinski_harabasz": self.calinski_harabasz,
            "wcss": self.wcss,
            "ari_stability": self.ari_stability,
            "ami_stability": self.ami_stability,
            "runtime_seconds": self.runtime_seconds,
            "peak_memory_mb": self.peak_memory_mb,
            "etl_peak_memory_mb": self.etl_peak_memory_mb,
            "eps": self.eps,
            "min_samples": self.min_samples,
            "pca_components": self.pca_components,
            "status": self.status,
            "note": self.note,
        }


def _wcss(X: np.ndarray, labels: np.ndarray) -> float | None:
    mask = labels != -1
    X, labels = X[mask], labels[mask]
    total = 0.0
    for lbl in np.unique(labels):
        pts = X[labels == lbl]
        if pts.size:
            total += float(((pts - pts.mean(axis=0)) ** 2).sum())
    return total


def _metric_sample(
    X: np.ndarray, labels: np.ndarray, *, cap: int, seed: int = 42
) -> tuple[np.ndarray, np.ndarray]:
    """Deterministic subsample used before O(n^2) metrics (silhouette)."""
    if len(X) <= cap:
        return X, labels
    rng = np.random.default_rng(seed)
    idx = np.sort(rng.choice(len(X), size=cap, replace=False))
    return X[idx], labels[idx]


def _internal_metrics(
    X: np.ndarray, labels: np.ndarray, *, metric_cap: int | None = None
) -> dict[str, float | None]:
    """Metrics on non-noise points; None when undefined (e.g. 1 cluster).

    Silhouette is O(n^2); when ``metric_cap`` is set and there are more
    points than the cap, a fixed random subsample is scored instead.
    """
    mask = labels != -1
    Xn, ln = X[mask], labels[mask]
    n_labels = len(set(ln.tolist()))
    out: dict[str, float | None] = {
        "silhouette": None,
        "davies_bouldin": None,
        "calinski_harabasz": None,
        "wcss": _wcss(X, labels),
    }
    if ln.size >= 3 and n_labels >= 2 and n_labels < ln.size:
        Xm, lm = (Xn, ln) if metric_cap is None else _metric_sample(Xn, ln, cap=metric_cap)
        if len(set(lm.tolist())) < 2:
            Xm, lm = Xn, ln
        try:
            out["silhouette"] = float(silhouette_score(Xm, lm))
        except Exception:  # noqa: BLE001
            pass
        try:
            out["davies_bouldin"] = float(davies_bouldin_score(Xm, lm))
        except Exception:  # noqa: BLE001
            pass
        try:
            out["calinski_harabasz"] = float(calinski_harabasz_score(Xm, lm))
        except Exception:  # noqa: BLE001
            pass
    return out


def _stability(
    fit: Callable[[np.ndarray], np.ndarray], X: np.ndarray, *, seed: int, n_splits: int = 3
) -> tuple[float | None, float | None]:
    """ARI/AMI between the full-data labels and labels on random subsamples.

    Subsampled labels are compared only on the sampled indices (aligned by
    position), which is a standard partition-stability proxy.
    """
    full = fit(X)
    aris, amis = [], []
    for i in range(n_splits):
        idx, _ = train_test_split(np.arange(X.shape[0]), test_size=0.8, random_state=seed + i)
        idx = np.sort(idx)
        try:
            sub = fit(X[idx])
        except Exception:  # noqa: BLE001
            continue
        # Compare on the subsample only.
        a = full[idx]
        b = sub
        keep = (a != -1) & (b != -1)
        if keep.sum() < 10 or len(set(a[keep].tolist())) < 2 or len(set(b[keep].tolist())) < 2:
            continue
        aris.append(adjusted_rand_score(a[keep], b[keep]))
        amis.append(adjusted_mutual_info_score(a[keep], b[keep]))
    return (
        float(np.mean(aris)) if aris else None,
        float(np.mean(amis)) if amis else None,
    )


# ---------------------------------------------------------------------------
# Runner
# ---------------------------------------------------------------------------


def _dbscan_params(
    X: np.ndarray,
    *,
    k: int = 5,
    max_noise_ratio: float = 0.5,
    pca_components: int | None,
    tune_cap: int = 10_000,
    seed: int = 42,
) -> tuple[float, int, dict[str, Any]]:
    """Choose eps/min_samples by k-distance seeding + grid search.

    Selection rule (documented, deterministic, not "best"): among the
    non-degenerate grid points, take the one with the highest silhouette
    *subject to* noise ratio <= ``max_noise_ratio``. If none is usable, fall
    back to the largest eps with >= 2 clusters.

    Parameter *selection* runs on a fixed subsample of at most ``tune_cap``
    points (silhouette is O(n^2)); the returned parameters are then used to
    fit DBSCAN on the full data.
    """
    Xt = X
    if len(Xt) > tune_cap:
        rng = np.random.default_rng(seed)
        Xt = Xt[np.sort(rng.choice(len(Xt), size=tune_cap, replace=False))]
    kd = k_distance_graph(Xt, k=k)
    eps0 = suggest_eps_from_quantile(kd, q=0.90)
    eps_values = sorted({round(eps0 * f, 6) for f in (0.5, 0.75, 1.0, 1.25, 1.5, 2.0)})
    ms_values = [k, max(k, 10)]
    grid = grid_search(
        Xt, eps_values=eps_values, min_samples_values=ms_values, max_noise_ratio=max_noise_ratio
    )
    usable = [
        p
        for p in grid.points
        if not p.degenerate and p.n_clusters >= 2 and p.silhouette is not None
    ]
    info = {"knee_eps": kd.knee_distance, "eps_seed_q90": eps0, "tune_points": int(len(Xt))}
    if usable:
        chosen = max(usable, key=lambda p: p.silhouette or -9)
        return chosen.eps, chosen.min_samples, info
    # Fallback: largest eps with at least two clusters.
    multi = [p for p in grid.points if p.n_clusters >= 2]
    if multi:
        chosen = max(multi, key=lambda p: p.eps)
        return chosen.eps, chosen.min_samples, info
    return eps0, k, info


def run_benchmark(
    datasets: dict[str, pd.DataFrame],
    *,
    k_values: tuple[int, ...] = (2, 3, 4, 5, 6),
    seed: int = 42,
    dbscan_pca_components: int | None = 3,
    do_stability: bool = True,
    algorithms: tuple[str, ...] = ALGORITHMS,
    feature_columns: list[str] | None = None,
    extras: dict[str, pd.DataFrame] | None = None,
    subsample: dict[str, int] | None = None,
    subsample_algorithms: tuple[str, ...] = ("agglomerative",),
    metric_cap: int | None = 20_000,
) -> list[BenchmarkRecord]:
    """Run every algorithm on every dataset and return flat records.

    ``datasets`` maps a dataset name to a **canonical transaction frame**.
    ``extras`` maps a dataset name to a customer-level frame (index
    ``CustomerID``) whose numeric columns are merged into the feature table.
    ``subsample`` maps a dataset name to a maximum sample count applied to
    the algorithms listed in ``subsample_algorithms`` (``n_samples_used`` is
    recorded in ``extra``); it is meant for memory-bound algorithms
    (Agglomerative is O(n^2)).
    ``metric_cap`` caps the points used for the O(n^2) silhouette metric
    (fixed random subsample); ``None`` scores every point.
    """
    records: list[BenchmarkRecord] = []
    extras = extras or {}
    subsample = subsample or {}
    for dataset_name, raw in datasets.items():
        # ---- ETL (measured) ------------------------------------------------
        gc.collect()
        tracemalloc.start()
        t0 = time.perf_counter()
        feats = build_customer_features(raw)
        ds_extras = extras.get(dataset_name)
        if ds_extras is not None and not ds_extras.empty:
            # Align key dtypes: UCI CustomerID is numeric, adapter extras are str.
            left = feats.assign(_key=feats["CustomerID"].astype(str))
            right = ds_extras.copy()
            right.index = right.index.astype(str)
            feats = left.merge(right, left_on="_key", right_index=True, how="left").drop(
                columns=["_key"]
            )
            extra_cols = [c for c in ds_extras.columns if c in feats.columns]
            feats[extra_cols] = feats[extra_cols].fillna(
                feats[extra_cols].median(numeric_only=True)
            )
        X, feature_names = prepare_matrix(feats, feature_columns=feature_columns)
        etl_runtime = time.perf_counter() - t0
        _cur, etl_peak = tracemalloc.get_traced_memory()
        tracemalloc.stop()
        etl_peak_mb = etl_peak / (1024 * 1024)
        n_samples, n_features = X.shape

        # ---- k selection (silhouette over k, K-Means) ----------------------
        k_table = _k_selection(X, k_values=k_values, seed=seed, metric_cap=metric_cap)
        chosen_k = _choose_k(k_table)
        X_dbscan = reduce_for_dbscan(X, n_components=dbscan_pca_components, whiten=True)
        cap = subsample.get(dataset_name)

        for algo in algorithms:
            gc.collect()
            tracemalloc.start()
            t0 = time.perf_counter()
            status, note = "SUCCESS", ""
            eps = ms = None
            pca_used = None
            try:
                X_fit = X
                if algo == "dbscan":
                    eps, ms, _info = _dbscan_params(X_dbscan, pca_components=dbscan_pca_components)
                    X_fit = X_dbscan
                    pca_used = dbscan_pca_components
                    adapter = DBSCANAdapter(eps=eps, min_samples=ms)
                elif algo == "kmeans":
                    adapter = KMeansAdapter(n_clusters=chosen_k, random_state=seed)
                elif algo == "agglomerative":
                    adapter = AgglomerativeAdapter(n_clusters=chosen_k, linkage="ward")
                elif algo == "gmm":
                    adapter = GMMAdapter(n_components=chosen_k, random_state=seed)
                elif algo == "fuzzy_cmeans":
                    adapter = FuzzyCMeansAdapter(n_clusters=chosen_k, random_state=seed)
                else:  # pragma: no cover - guarded by caller
                    raise ValueError(f"unknown algorithm {algo!r}")

                n_used = int(len(X_fit))
                if cap is not None and algo in subsample_algorithms and n_used > cap:
                    # Fixed random subsample (memory-bound algorithm). The
                    # sample size is recorded in `extra["n_samples_used"]`.
                    rng = np.random.default_rng(seed)
                    idx = np.sort(rng.choice(n_used, size=cap, replace=False))
                    X_fit = X_fit[idx]
                    n_used = cap

                result = adapter.fit(X_fit)
                labels = np.asarray(result.cluster_labels, dtype=np.int64)
            except Exception as exc:  # noqa: BLE001 - record, do not abort
                runtime = time.perf_counter() - t0
                _cur, peak = tracemalloc.get_traced_memory()
                tracemalloc.stop()
                records.append(
                    BenchmarkRecord(
                        dataset=dataset_name,
                        algorithm=algo,
                        n_samples=n_samples,
                        n_features=n_features,
                        n_clusters=0,
                        n_noise=0,
                        noise_ratio=0.0,
                        silhouette=None,
                        davies_bouldin=None,
                        calinski_harabasz=None,
                        wcss=None,
                        ari_stability=None,
                        ami_stability=None,
                        runtime_seconds=runtime,
                        peak_memory_mb=peak / (1024 * 1024),
                        etl_peak_memory_mb=etl_peak_mb,
                        eps=eps,
                        min_samples=ms,
                        pca_components=pca_used,
                        status="FAILED",
                        note=f"{type(exc).__name__}: {exc}",
                    )
                )
                continue

            runtime = time.perf_counter() - t0
            _cur, peak = tracemalloc.get_traced_memory()
            tracemalloc.stop()

            metrics = _internal_metrics(X_fit, labels, metric_cap=metric_cap)
            n_noise = int((labels == -1).sum())
            n_clusters = len({int(v) for v in np.unique(labels) if v != -1})

            ari = ami = None
            if do_stability and n_clusters >= 2:
                fit_fn = _make_fit_fn(algo, X_fit, chosen_k, seed, eps, ms)
                X_stab = X_fit
                if metric_cap is not None and len(X_stab) > metric_cap:
                    rng = np.random.default_rng(seed)
                    idx = np.sort(rng.choice(len(X_stab), size=metric_cap, replace=False))
                    X_stab = X_stab[idx]
                ari, ami = _stability(fit_fn, X_stab, seed=seed)

            if n_clusters == 0:
                status, note = "DEGENERATE", "all_noise"
            elif n_clusters == 1:
                status, note = "DEGENERATE", "single_cluster"

            records.append(
                BenchmarkRecord(
                    dataset=dataset_name,
                    algorithm=algo,
                    n_samples=n_samples,
                    n_features=n_features,
                    n_clusters=n_clusters,
                    n_noise=n_noise,
                    noise_ratio=float(n_noise) / n_samples if n_samples else 0.0,
                    silhouette=metrics["silhouette"],
                    davies_bouldin=metrics["davies_bouldin"],
                    calinski_harabasz=metrics["calinski_harabasz"],
                    wcss=metrics["wcss"],
                    ari_stability=ari,
                    ami_stability=ami,
                    runtime_seconds=runtime,
                    peak_memory_mb=peak / (1024 * 1024),
                    etl_peak_memory_mb=etl_peak_mb,
                    eps=eps,
                    min_samples=ms,
                    pca_components=pca_used,
                    status=status,
                    note=note,
                    extra={
                        "etl_runtime_seconds": etl_runtime,
                        "k_table": k_table if algo == "kmeans" else {},
                        "n_samples_used": n_used,
                        "subsampled": n_used != n_samples,
                    },
                )
            )
    return records


def _make_fit_fn(
    algo: str,
    X: np.ndarray,
    k: int,
    seed: int,
    eps: float | None,
    ms: int | None,
) -> Callable[[np.ndarray], np.ndarray]:
    def _fit(Xsub: np.ndarray) -> np.ndarray:
        if algo == "kmeans":
            a = KMeansAdapter(n_clusters=k, random_state=seed)
        elif algo == "agglomerative":
            a = AgglomerativeAdapter(n_clusters=k, linkage="ward")
        elif algo == "gmm":
            a = GMMAdapter(n_components=k, random_state=seed)
        elif algo == "fuzzy_cmeans":
            a = FuzzyCMeansAdapter(n_clusters=k, random_state=seed)
        elif algo == "dbscan":
            a = DBSCANAdapter(eps=float(eps), min_samples=int(ms))
        else:  # pragma: no cover
            raise ValueError(algo)
        return np.asarray(a.fit(Xsub).cluster_labels, dtype=np.int64)

    return _fit


def _k_selection(
    X: np.ndarray, *, k_values: tuple[int, ...], seed: int, metric_cap: int | None = None
) -> dict[int, dict[str, float | None]]:
    table: dict[int, dict[str, float | None]] = {}
    for k in k_values:
        if k >= X.shape[0]:
            continue
        try:
            labels = KMeansAdapter(n_clusters=k, random_state=seed).fit(X).cluster_labels
            labels = np.asarray(labels)
        except Exception:  # noqa: BLE001
            table[k] = {"silhouette": None, "wcss": None}
            continue
        sil = None
        if len(set(labels.tolist())) >= 2:
            Xm, lm = (
                (X, labels) if metric_cap is None else _metric_sample(X, labels, cap=metric_cap)
            )
            if len(set(lm.tolist())) < 2:
                Xm, lm = X, labels
            try:
                sil = float(silhouette_score(Xm, lm))
            except Exception:  # noqa: BLE001
                sil = None
        table[k] = {"silhouette": sil, "wcss": _wcss(X, labels)}
    return table


def _choose_k(k_table: dict[int, dict[str, float | None]]) -> int:
    """Deterministic k choice: max silhouette; ties -> smallest k."""
    scored = [(k, v["silhouette"]) for k, v in k_table.items() if v.get("silhouette") is not None]
    if not scored:
        return 4
    scored.sort(key=lambda kv: (-kv[1], kv[0]))
    return int(scored[0][0])


def summarise_records(records: list[BenchmarkRecord]) -> pd.DataFrame:
    """Return a tidy DataFrame (one row per record).

    ``extra`` keys (e.g. ``n_samples_used``, ``subsampled``) are flattened
    into top-level columns so they can be exported in the paper tables.
    """
    rows = [
        {**r.to_dict(), **{k: v for k, v in r.extra.items() if not isinstance(v, dict)}}
        for r in records
    ]
    return pd.DataFrame(rows)
