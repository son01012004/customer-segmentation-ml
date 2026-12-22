"""Lightweight k-sensitivity validation for the ICISN paper.

Three probes, all on the SAME feature pipeline as the cross-dataset benchmark
(:func:`customer_segmentation.benchmark.cross_dataset.build_customer_features`
+ ``prepare_matrix``):

1. K-Means metric sweep for ``k = 2..6`` on every dataset (Silhouette, DBI,
   CH, WCSS, cluster sizes) -- exported as a Markdown table.
2. k-sensitivity for ``k = 3..5`` (K-Means) on representative datasets.
3. Adjusted Rand Index (ARI) of K-Means labels against the *latent* segment
   label that the synthetic generators drew from -- the generators only export
   transactions, so their seed is replayed here with the identical seed to
   recover the per-customer latent segment.

Nothing is ranked or labelled "best"; the script only prints numbers.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.metrics import adjusted_rand_score

from customer_segmentation.benchmark.cross_dataset import (
    _internal_metrics,
    _k_selection,
    build_customer_features,
    prepare_matrix,
)

_REPO_ROOT = Path(__file__).resolve().parents[1]

# Kept in sync with scripts/run_cross_dataset_benchmark.py
DEFAULT_PRIMARY = _REPO_ROOT / "data" / "raw" / "primary" / "Online Retail.xlsx"
DEFAULT_BACKUP = _REPO_ROOT / "data" / "raw" / "backup" / "online_retail_II.xlsx"
DEFAULT_SYNTHETIC = _REPO_ROOT / "data" / "raw" / "external" / "synthetic_ecommerce.csv"
DEFAULT_OLIST_DIR = _REPO_ROOT / "data" / "raw" / "olist"
DEFAULT_REES46 = _REPO_ROOT / "data" / "raw" / "rees46" / "2019-Nov.csv"
DEFAULT_AMAZON = _REPO_ROOT / "data" / "raw" / "amazon" / "Amazon.csv"
DEFAULT_VN = _REPO_ROOT / "data" / "raw" / "synthetic_vn" / "vn_marketplace_orders.parquet"
DEFAULT_OUT_DIR = _REPO_ROOT / "icisn" / "validation"

# Generator seeds used when the shipped synthetic datasets were produced
# (scripts/generate_synthetic_ecommerce.py / generate_synthetic_vn_marketplace.py
# defaults: --customers 15000 --seed 42; --customers 28000 --seed 2024).
_SYNTHETIC_CUSTOMERS, _SYNTHETIC_SEED = 15_000, 42
_VN_CUSTOMERS, _VN_SEED = 28_000, 2024

_K_VALUES = (2, 3, 4, 5, 6)
_DATASETS = (
    "online_retail",
    "online_retail_ii",
    "synthetic",
    "olist",
    "rees46",
    "amazon",
    "vn_marketplace",
)
_SENSITIVITY_K = (3, 4, 5)
_SENSITIVITY_DATASETS = ("online_retail", "rees46", "synthetic")
_METRIC_CAP = 20_000
_SEED = 42


# ---------------------------------------------------------------------------
# Dataset loading (mirrors run_cross_dataset_benchmark.py)
# ---------------------------------------------------------------------------


def _load_raw_and_extras(name: str) -> tuple[pd.DataFrame, pd.DataFrame | None]:
    """Load one raw frame AND its adapter extras, as the benchmark CLI does."""
    from customer_segmentation.data.adapters import (
        load_amazon,
        load_olist,
        load_rees46,
        load_vn_marketplace,
    )

    if name == "online_retail":
        return pd.read_excel(DEFAULT_PRIMARY), None
    if name == "online_retail_ii":
        return (
            pd.concat(
                list(pd.read_excel(DEFAULT_BACKUP, sheet_name=None).values()), ignore_index=True
            ),
            None,
        )
    if name == "synthetic":
        return pd.read_csv(DEFAULT_SYNTHETIC), None
    if name == "olist":
        result = load_olist(DEFAULT_OLIST_DIR)
        return result.transactions, result.extras
    if name == "rees46":
        result = load_rees46(DEFAULT_REES46)
        return result.transactions, result.extras
    if name == "amazon":
        result = load_amazon(DEFAULT_AMAZON)
        return result.transactions, result.extras
    if name == "vn_marketplace":
        result = load_vn_marketplace(DEFAULT_VN)
        return result.transactions, result.extras
    raise ValueError(name)


def _canonical(raw: pd.DataFrame) -> pd.DataFrame:
    """Same schema normalisation as the benchmark CLI main loop."""
    from customer_segmentation.data.schema_mapper import SchemaMapper

    canonical, _report = SchemaMapper().map_dataframe(raw, strict=False)
    return canonical


def build_benchmark_features(
    name: str, raw: pd.DataFrame, extras: pd.DataFrame | None
) -> pd.DataFrame:
    """Rebuild EXACTLY the feature table used by run_benchmark.

    Source: customer_segmentation.benchmark.cross_dataset.run_benchmark,
    including the adapter-extras merge and median fill step that previous
    validation omitted.
    """
    feats = build_customer_features(_canonical(raw))
    if extras is not None and not extras.empty:
        left = feats.assign(_key=feats["CustomerID"].astype(str))
        right = extras.copy()
        right.index = right.index.astype(str)
        feats = left.merge(right, left_on="_key", right_index=True, how="left").drop(
            columns=["_key"]
        )
        extra_cols = [c for c in extras.columns if c in feats.columns]
        feats[extra_cols] = feats[extra_cols].fillna(feats[extra_cols].median(numeric_only=True))
    return feats


# ---------------------------------------------------------------------------
# Probe 1 + 2: K-Means over k, full metric set
# ---------------------------------------------------------------------------


def _kmeans_row(features: np.ndarray, k: int) -> dict[str, object]:
    """Fit via the benchmark adapter and score with benchmark's metric helpers.

    ``_internal_metrics`` applies the same fixed 20k cap and returns DBI/CH on
    that sample, which is essential for exact Table 2 agreement on large sets.
    """
    table = _k_selection(features, k_values=(k,), seed=_SEED, metric_cap=_METRIC_CAP)
    # Fit a second time only to recover cluster sizes; deterministic under seed.
    from customer_segmentation.clustering.kmeans import KMeansAdapter

    labels = np.asarray(
        KMeansAdapter(n_clusters=k, random_state=_SEED).fit(features).cluster_labels
    )
    metrics = _internal_metrics(features, labels, metric_cap=_METRIC_CAP)
    return {
        "k": k,
        "silhouette": table[k]["silhouette"],
        "davies_bouldin": metrics["davies_bouldin"],
        "calinski_harabasz": metrics["calinski_harabasz"],
        "cluster_sizes": np.bincount(labels).tolist(),
    }


def run_all_datasets() -> pd.DataFrame:
    rows = []
    for name in _DATASETS:
        raw, extras = _load_raw_and_extras(name)
        feats = build_benchmark_features(name, raw, extras)
        del raw, extras
        features, feature_names = prepare_matrix(feats)
        for k in _K_VALUES:
            rows.append(
                {
                    "dataset": name,
                    "n_samples": int(features.shape[0]),
                    "n_features": len(feature_names),
                    **_kmeans_row(features, k),
                }
            )
        print(
            f"[k-sweep] {name}: {features.shape[0]} customers, {len(feature_names)} features",
            flush=True,
        )
    return pd.DataFrame(rows)


def run_sensitivity(table: pd.DataFrame) -> pd.DataFrame:
    subset = table[table["dataset"].isin(_SENSITIVITY_DATASETS) & table["k"].isin(_SENSITIVITY_K)]
    return subset.copy()


# ---------------------------------------------------------------------------
# Probe 3: ARI against the generators' latent segment labels
# ---------------------------------------------------------------------------


def _synthetic_latent() -> pd.Series:
    """Replay the synthetic e-commerce generator's seed to recover segments.

    Only the segment draw is replayed (first RNG consumption in
    ``generate``), so customer ``C{i:06d}`` maps to its latent segment exactly.
    """
    import sys

    sys.path.insert(0, str(_REPO_ROOT / "scripts"))
    import generate_synthetic_ecommerce as gen

    rng = np.random.default_rng(_SYNTHETIC_SEED)
    names = list(gen._SEGMENTS)
    weights = np.array([gen._SEGMENTS[n]["weight"] for n in names], dtype=float)
    weights /= weights.sum()
    segments = rng.choice(names, size=_SYNTHETIC_CUSTOMERS, p=weights)
    return pd.Series(
        segments, index=[f"C{i:06d}" for i in range(_SYNTHETIC_CUSTOMERS)], name="latent"
    )


def _vn_latent() -> pd.Series:
    import sys

    sys.path.insert(0, str(_REPO_ROOT / "scripts"))
    import generate_synthetic_vn_marketplace as gen

    rng = np.random.default_rng(_VN_SEED)
    # _choose_customers is the first RNG consumer that depends on the seed
    # inside generate(); _daily_intensity consumes the same sequence before it,
    # so replay it first to keep the stream aligned.
    dates = pd.date_range(
        pd.Timestamp("2024-01-01").normalize(),
        pd.Timestamp("2024-01-01") + pd.DateOffset(months=15),
        freq="D",
    )
    gen._daily_intensity(dates, rng)
    segments, _cod = gen._choose_customers(_VN_CUSTOMERS, rng)
    return pd.Series(segments, index=[f"C{i:07d}" for i in range(_VN_CUSTOMERS)], name="latent")


def run_latent_ari() -> pd.DataFrame:
    rows = []
    for name, raw, latent_fn in (
        ("synthetic", pd.read_csv(DEFAULT_SYNTHETIC), _synthetic_latent),
        ("vn_marketplace", None, _vn_latent),
    ):
        if raw is None:
            from customer_segmentation.data.adapters import load_vn_marketplace

            raw = load_vn_marketplace(DEFAULT_VN).transactions
        _, extras = _load_raw_and_extras(name)
        feats = build_benchmark_features(name, raw, extras)
        features, _ = prepare_matrix(feats)
        latent = latent_fn()
        aligned = latent.reindex(feats["CustomerID"].astype(str))
        mask = aligned.notna().to_numpy()
        from customer_segmentation.clustering.kmeans import KMeansAdapter

        for k in _K_VALUES:
            labels = np.asarray(
                KMeansAdapter(n_clusters=k, random_state=_SEED).fit(features).cluster_labels
            )
            rows.append(
                {
                    "dataset": name,
                    "k": k,
                    "ari_latent": float(adjusted_rand_score(aligned[mask], labels[mask])),
                    "n_labeled": int(mask.sum()),
                }
            )
        print(f"[latent-ARI] {name}: {mask.sum()} customers with latent label", flush=True)
    return pd.DataFrame(rows)


# ---------------------------------------------------------------------------
# Export
# ---------------------------------------------------------------------------


def _write_markdown(df: pd.DataFrame, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(df.to_markdown(index=False) + "\n", encoding="utf-8")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUT_DIR)
    parser.add_argument("--skip-latent", action="store_true")
    args = parser.parse_args(argv)

    out = args.output_dir
    out.mkdir(parents=True, exist_ok=True)

    table = run_all_datasets()
    table.to_csv(out / "k_sweep_metrics.csv", index=False)
    _write_markdown(
        table.assign(cluster_sizes=table["cluster_sizes"].map(str)).round(4),
        out / "k_sweep_metrics.md",
    )
    sensitivity = run_sensitivity(table)
    sensitivity.to_csv(out / "k_sensitivity_345.csv", index=False)

    if not args.skip_latent:
        ari = run_latent_ari()
        ari.to_csv(out / "ari_vs_latent.csv", index=False)

    (out / "summary.json").write_text(
        json.dumps(
            {
                "k_values": list(_K_VALUES),
                "sensitivity_k": list(_SENSITIVITY_K),
                "sensitivity_datasets": list(_SENSITIVITY_DATASETS),
                "seed": _SEED,
                "metric_cap": _METRIC_CAP,
            },
            indent=2,
        ),
        encoding="utf-8",
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
