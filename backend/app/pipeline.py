"""Run a clustering + marketing job on an uploaded dataset.

This module is the backend's computation core. It reuses the research code
directly (no re-implementation):

- :mod:`customer_segmentation.benchmark.cross_dataset` -- feature pipeline,
  algorithm comparison, metrics, stability;
- :mod:`customer_segmentation.marketing.engine` -- MKT-01..05 brief.

The output is a plain JSON-serialisable dict persisted by the API layer.
"""

from __future__ import annotations

import time
from datetime import UTC, datetime
from typing import Any

import numpy as np
import pandas as pd

from customer_segmentation.benchmark.cross_dataset import (
    _choose_k,
    _k_selection,
    build_customer_features,
    prepare_matrix,
    run_benchmark,
    summarise_records,
)
from customer_segmentation.marketing.engine import build_marketing_brief

__all__ = ["build_result_payload", "segmentation_manifest_from_labels"]


def _rfm_profiles(
    customer_features: pd.DataFrame, labels: np.ndarray
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Per-segment sizes + RFM mean profiles (DEV-06 manifest shape).

    Noise points (``-1``) are reported in ``segment_sizes`` with
    ``is_noise=True`` and excluded from ``profiles``, mirroring DEV-06.
    """
    frame = customer_features.reset_index(drop=True).copy()
    frame["_label"] = labels
    n = len(frame)
    sizes = []
    profiles = []
    for label in sorted(frame["_label"].unique().tolist()):
        subset = frame[frame["_label"] == label]
        is_noise = int(label) == -1
        sizes.append(
            {
                "segment_id": int(label),
                "count": int(len(subset)),
                "percentage": round(100.0 * len(subset) / n, 4) if n else 0.0,
                "is_noise": is_noise,
            }
        )
        if is_noise:
            continue
        for feature in ("Recency", "Frequency", "Monetary"):
            if feature in subset.columns:
                profiles.append(
                    {
                        "segment_id": int(label),
                        "feature_name": feature,
                        "statistics": {"mean": float(subset[feature].mean())},
                    }
                )
    return sizes, profiles


def segmentation_manifest_from_labels(
    customer_features: pd.DataFrame, labels: np.ndarray
) -> dict[str, Any]:
    """Minimal DEV-06-shaped manifest consumed by the marketing engine."""
    sizes, profiles = _rfm_profiles(customer_features, labels)
    return {"segment_sizes": sizes, "profiles": profiles}


def build_result_payload(
    *,
    run_id: str,
    dataset_id: str,
    dataset_name: str,
    raw: pd.DataFrame,
    algorithms: list[str],
    k_values: list[int],
    total_budget: float,
    seed: int,
) -> dict[str, Any]:
    """Run the benchmark + marketing engine and return the API result payload."""
    t0 = time.perf_counter()
    # Validate customer attribution up front: with no CustomerID the benchmark
    # would fail deep inside the transformation step with an opaque NaN error.
    if "CustomerID" not in raw.columns or raw["CustomerID"].isna().all():
        raise ValueError(
            "No customer could be identified: every row has a missing or "
            "unmapped CustomerID. Provide a column mapping for CustomerID."
        )
    records = run_benchmark(
        {dataset_name: raw},
        k_values=tuple(k_values),
        seed=seed,
        algorithms=tuple(algorithms),
        do_stability=True,
    )
    table = summarise_records(records)

    # Segmentation for the marketing brief comes from K-Means (the reference
    # partition used by k selection); DBSCAN semantics stay in the metrics table.
    feats = build_customer_features(raw)
    X, feature_columns = prepare_matrix(feats)
    k_table = _k_selection(X, k_values=tuple(k_values), seed=seed)
    chosen_k = _choose_k(k_table)

    from customer_segmentation.clustering.kmeans import KMeansAdapter

    labels = np.asarray(KMeansAdapter(n_clusters=chosen_k, random_state=seed).fit(X).cluster_labels)
    manifest = segmentation_manifest_from_labels(feats, labels)
    brief = build_marketing_brief(manifest, total_budget=total_budget)

    algorithm_rows = []
    for row in table.to_dict(orient="records"):
        row = {k: (None if isinstance(v, float) and np.isnan(v) else v) for k, v in row.items()}
        algorithm_rows.append(
            {
                key: row.get(key)
                for key in (
                    "dataset",
                    "algorithm",
                    "status",
                    "n_samples",
                    "n_features",
                    "n_clusters",
                    "n_noise",
                    "noise_ratio",
                    "silhouette",
                    "davies_bouldin",
                    "calinski_harabasz",
                    "wcss",
                    "ari_stability",
                    "ami_stability",
                    "runtime_seconds",
                    "peak_memory_mb",
                    "etl_peak_memory_mb",
                    "eps",
                    "min_samples",
                    "pca_components",
                    "note",
                )
            }
        )

    segments = []
    for seg in brief["segments"]:
        campaign = seg["campaign"]
        segments.append(
            {
                "segment_id": seg["segment_id"],
                "size": seg["segment_size"],
                "size_pct": seg["segment_size_pct"],
                "archetype": seg["archetype"],
                "confidence": seg["confidence"],
                "budget": seg["budget"],
                "campaign_objective": campaign["objective"],
                "channels": campaign["channels"],
                "offer": campaign["offer"],
                "message_angle": campaign["message_angle"],
                "kpi_targets": seg["kpi_targets"],
            }
        )

    return {
        "run_id": run_id,
        "dataset_id": dataset_id,
        "dataset_name": dataset_name,
        "created_utc": datetime.now(UTC).isoformat(),
        "chosen_k": chosen_k,
        "feature_columns": feature_columns,
        "algorithms": algorithm_rows,
        "segments": segments,
        "marketing": brief,
        "artifacts": {"runtime_seconds": round(time.perf_counter() - t0, 3)},
    }
