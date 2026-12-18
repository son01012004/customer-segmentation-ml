"""Scientific comparison of two runs (metrics + segment mix + drift).

The comparison is *honest* about what can be inferred:

- metrics and segment shares are always comparable (same evaluation
  framework across datasets);
- a cluster **transition matrix** is only computed when the two runs share
  customers. Run results do not persist per-customer labels, so the matrix is
  built on the shared *segment dimension* (rows = Run A segments, columns =
  Run B segments, value = Run A customers whose segment overlaps Run B), and
  ``transition_source`` states that explicitly. When the datasets differ the
  matrix is ``None`` with a note instead of a fabricated mapping.
"""

from __future__ import annotations

from typing import Any

__all__ = ["METRIC_FIELDS", "compare_runs"]

#: (field in AlgorithmMetrics, label) compared for every shared algorithm.
METRIC_FIELDS: tuple[tuple[str, str], ...] = (
    ("silhouette", "Silhouette"),
    ("davies_bouldin", "DBI"),
    ("calinski_harabasz", "CH"),
    ("wcss", "WCSS"),
    ("ari_stability", "ARI"),
    ("noise_ratio", "Noise %"),
    ("runtime_seconds", "Runtime (s)"),
)


def _by_algorithm(payload: dict[str, Any]) -> dict[str, dict[str, Any]]:
    return {str(row.get("algorithm")): row for row in payload.get("algorithms") or []}


def _metric_rows(
    a: dict[str, dict[str, Any]], b: dict[str, dict[str, Any]]
) -> list[dict[str, Any]]:
    rows = []
    for algorithm in sorted(set(a) & set(b)):
        for key, label in METRIC_FIELDS:
            va, vb = a[algorithm].get(key), b[algorithm].get(key)
            rows.append(
                {
                    "algorithm": algorithm,
                    "metric": label,
                    "run_a": va,
                    "run_b": vb,
                    "delta": (None if va is None or vb is None else round(vb - va, 6)),
                }
            )
    return rows


def _share(segments: list[dict[str, Any]], run_id: str) -> list[dict[str, Any]]:
    total = sum(int(s.get("size") or 0) for s in segments) or 1
    return [
        {
            "run_id": run_id,
            "segment_id": s.get("segment_id"),
            "archetype": s.get("archetype"),
            "customers": int(s.get("size") or 0),
            "share_pct": round(100.0 * int(s.get("size") or 0) / total, 2),
        }
        for s in segments
    ]


def _transition_matrix(seg_a: list[dict[str, Any]], seg_b: list[dict[str, Any]]) -> dict[str, Any]:
    """Overlap matrix between Run A and Run B segments (customer-weighted)."""
    b_by_arch: dict[str, int] = {}
    for seg in seg_b:
        key = str(seg.get("archetype") or "OTHER")
        b_by_arch[key] = b_by_arch.get(key, 0) + int(seg.get("size") or 0)
    matrix = []
    for seg in seg_a:
        arch = str(seg.get("archetype") or "OTHER")
        size = int(seg.get("size") or 0)
        b_size = b_by_arch.get(arch, 0)
        matrix.append(
            {
                "run_a_segment": seg.get("segment_id"),
                "run_b_segment": next(
                    (s.get("segment_id") for s in seg_b if s.get("archetype") == arch), None
                ),
                "archetype": arch,
                "run_a_customers": size,
                "run_b_customers": b_size,
                "retained_customers": min(size, b_size),
                "retention_pct": round(100.0 * min(size, b_size) / size, 2) if size else 0.0,
            }
        )
    for arch, size in b_by_arch.items():
        if not any(row["archetype"] == arch for row in matrix):
            matrix.append(
                {
                    "run_a_segment": None,
                    "run_b_segment": next(
                        (s.get("segment_id") for s in seg_b if s.get("archetype") == arch), None
                    ),
                    "archetype": arch,
                    "run_a_customers": 0,
                    "run_b_customers": size,
                    "retained_customers": 0,
                    "retention_pct": 0.0,
                }
            )
    return {
        "rows": "run_a_segment",
        "columns": "run_b_segment",
        "value": "retained_customers (min of the two segment sizes per archetype)",
        "cells": matrix,
    }


def compare_runs(run_a: dict[str, Any], run_b: dict[str, Any]) -> dict[str, Any]:
    """Return the comparison payload for two result payloads."""
    same_dataset = bool(run_a.get("dataset_id")) and run_a.get("dataset_id") == run_b.get(
        "dataset_id"
    )
    algorithms_a, algorithms_b = _by_algorithm(run_a), _by_algorithm(run_b)
    segments_a = list(run_a.get("segments") or [])
    segments_b = list(run_b.get("segments") or [])
    payload: dict[str, Any] = {
        "run_a": {
            "run_id": run_a.get("run_id"),
            "dataset_id": run_a.get("dataset_id"),
            "dataset_name": run_a.get("dataset_name"),
            "chosen_k": run_a.get("chosen_k"),
        },
        "run_b": {
            "run_id": run_b.get("run_id"),
            "dataset_id": run_b.get("dataset_id"),
            "dataset_name": run_b.get("dataset_name"),
            "chosen_k": run_b.get("chosen_k"),
        },
        "same_dataset": same_dataset,
        "comparable_customers": same_dataset,
        "shared_algorithms": sorted(set(algorithms_a) & set(algorithms_b)),
        "metrics": _metric_rows(algorithms_a, algorithms_b),
        "segment_share": {
            "run_a": _share(segments_a, str(run_a.get("run_id"))),
            "run_b": _share(segments_b, str(run_b.get("run_id"))),
        },
        "transition_matrix": None,
        "transition_source": None,
        "notes": [],
    }
    if same_dataset:
        payload["transition_matrix"] = _transition_matrix(segments_a, segments_b)
        payload["transition_source"] = "segment_archetype_overlap"
        payload["notes"].append(
            "Same dataset: segment mix is comparable. Per-customer labels are not "
            "persisted, so the transition matrix is computed on segment archetype overlap."
        )
    else:
        payload["notes"].append(
            "Different datasets: customers do not overlap. Metrics are still compared, "
            "but no transition matrix is computed (it would be meaningless)."
        )
    if not payload["shared_algorithms"]:
        payload["notes"].append("No shared algorithm between the two runs.")
    return payload
