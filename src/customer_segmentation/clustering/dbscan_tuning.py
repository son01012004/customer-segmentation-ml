"""DBSCAN hyperparameter diagnostics: k-distance graph + grid search.

This module supplies *diagnostic* helpers for choosing ``eps`` and
``min_samples``. It does NOT pick a winner: :func:`grid_search` returns every
candidate with its diagnostics so the caller (EPO experiment runner / report)
can inspect the trade-off. No "best/recommended/optimal" language is used.

Two tools
---------
k_distance_graph
    Sort every point's distance to its k-th nearest neighbour and return the
    sorted curve. The classic "elbow" heuristic reads ``eps`` at the knee.
    We report the curve plus a knee estimate (maximum distance to the chord),
    not a decision.

grid_search
    Evaluate a grid of ``(eps, min_samples)`` pairs with
    ``sklearn.cluster.DBSCAN`` on a fixed matrix and record, for each pair:
    ``n_clusters``, ``n_noise``, ``noise_ratio``, ``silhouette`` (noise
    excluded), ``davies_bouldin`` and ``calinski_harabasz`` (noise excluded),
    and whether the pair is *degenerate* (all noise / single cluster).

Both helpers never mutate the input matrix.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

import numpy as np
from sklearn.cluster import DBSCAN
from sklearn.metrics import (
    calinski_harabasz_score,
    davies_bouldin_score,
    silhouette_score,
)
from sklearn.neighbors import NearestNeighbors

__all__ = [
    "KDistanceResult",
    "DBSCANGridPoint",
    "DBSCANGridResult",
    "k_distance_graph",
    "grid_search",
    "suggest_eps_from_k_distance",
    "suggest_eps_from_quantile",
    "tune_dbscan",
    "reduce_for_dbscan",
]


@dataclass(frozen=True)
class KDistanceResult:
    """Sorted k-distance curve and a knee estimate."""

    k: int
    distances_sorted: np.ndarray
    knee_index: int
    knee_distance: float

    def to_dict(self) -> dict[str, Any]:
        return {
            "k": self.k,
            "n_points": int(self.distances_sorted.size),
            "knee_index": int(self.knee_index),
            "knee_distance": float(self.knee_distance),
            "quantiles": {
                str(q): float(np.quantile(self.distances_sorted, q / 100.0))
                for q in (50, 90, 95, 99)
            },
        }


def k_distance_graph(X: np.ndarray, *, k: int = 5, metric: str = "euclidean") -> KDistanceResult:
    """Return the sorted k-distance curve for ``X``.

    ``k`` is the neighbour rank (min_samples is commonly set to ``k``).
    The knee is estimated as the point of maximum perpendicular distance
    to the chord joining the first and last points of the curve.
    """
    X = np.asarray(X, dtype=np.float64)
    if X.ndim != 2:
        raise ValueError(f"X must be 2-D; got ndim={X.ndim}.")
    n = X.shape[0]
    if k < 1 or k >= n:
        raise ValueError(f"k must be in [1, n_samples)={n}; got {k}.")
    nn = NearestNeighbors(n_neighbors=k + 1, metric=metric).fit(X)
    distances, _ = nn.kneighbors(X)
    # Column 0 is the point itself (distance 0); column k is the k-th neighbour.
    kth = np.sort(distances[:, k])

    # Knee via max distance to the chord.
    x = np.linspace(0.0, 1.0, n)
    y = (kth - kth.min()) / (kth.max() - kth.min() + 1e-12)
    chord_y = y[0] + (y[-1] - y[0]) * x
    knee_index = int(np.argmax(y - chord_y))
    return KDistanceResult(
        k=int(k),
        distances_sorted=kth,
        knee_index=knee_index,
        knee_distance=float(kth[knee_index]),
    )


def suggest_eps_from_k_distance(result: KDistanceResult) -> float:
    """Return the knee distance as an ``eps`` *starting point*.

    This is a heuristic seed value, not a decision. Callers should still
    sweep around it (see :func:`grid_search`).
    """
    return float(result.knee_distance)


@dataclass(frozen=True)
class DBSCANGridPoint:
    """One ``(eps, min_samples)`` evaluation."""

    eps: float
    min_samples: int
    n_clusters: int
    n_noise: int
    noise_ratio: float
    silhouette: float | None
    davies_bouldin: float | None
    calinski_harabasz: float | None
    degenerate: bool
    degenerate_reason: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "eps": self.eps,
            "min_samples": self.min_samples,
            "n_clusters": self.n_clusters,
            "n_noise": self.n_noise,
            "noise_ratio": self.noise_ratio,
            "silhouette": self.silhouette,
            "davies_bouldin": self.davies_bouldin,
            "calinski_harabasz": self.calinski_harabasz,
            "degenerate": self.degenerate,
            "degenerate_reason": self.degenerate_reason,
        }


@dataclass(frozen=True)
class DBSCANGridResult:
    """Full grid result; ordered as given by the caller."""

    points: list[DBSCANGridPoint] = field(default_factory=list)

    def to_dataframe(self):
        import pandas as pd

        return pd.DataFrame([p.to_dict() for p in self.points])

    def usable(self) -> list[DBSCANGridPoint]:
        """Return non-degenerate points (no ranking; caller decides)."""
        return [p for p in self.points if not p.degenerate]


def _safe_scores(
    X: np.ndarray, labels: np.ndarray
) -> tuple[float | None, float | None, float | None]:
    mask = labels != -1
    Xn = X[mask]
    ln = labels[mask]
    n_labels = len(set(ln.tolist()))
    if ln.size < 3 or n_labels < 2:
        return (None, None, None)
    try:
        sil = float(silhouette_score(Xn, ln))
    except Exception:  # noqa: BLE001 - metric can fail on degenerate input
        sil = None
    try:
        dbi = float(davies_bouldin_score(Xn, ln))
    except Exception:  # noqa: BLE001
        dbi = None
    try:
        ch = float(calinski_harabasz_score(Xn, ln))
    except Exception:  # noqa: BLE001
        ch = None
    return (sil, dbi, ch)


def grid_search(
    X: np.ndarray,
    *,
    eps_values: list[float],
    min_samples_values: list[int],
    metric: str = "euclidean",
    max_noise_ratio: float = 0.95,
) -> DBSCANGridResult:
    """Evaluate every ``(eps, min_samples)`` pair and record diagnostics.

    A pair is flagged ``degenerate`` when it yields zero clusters (all
    noise), a single cluster, or more than ``max_noise_ratio`` of points
    as noise. Degenerate pairs are kept in the result (for the table) but
    excluded by :meth:`DBSCANGridResult.usable`.
    """
    X = np.asarray(X, dtype=np.float64)
    if X.ndim != 2:
        raise ValueError(f"X must be 2-D; got ndim={X.ndim}.")
    if not eps_values:
        raise ValueError("eps_values must be non-empty.")
    if not min_samples_values:
        raise ValueError("min_samples_values must be non-empty.")

    points: list[DBSCANGridPoint] = []
    n = X.shape[0]
    for eps in eps_values:
        if eps <= 0:
            continue
        for ms in min_samples_values:
            if ms < 1:
                continue
            labels = DBSCAN(eps=float(eps), min_samples=int(ms), metric=metric).fit_predict(X)
            labels = np.asarray(labels, dtype=np.int64)
            n_noise = int((labels == -1).sum())
            n_clusters = len({int(v) for v in np.unique(labels) if v != -1})
            noise_ratio = float(n_noise) / float(n) if n else 0.0
            sil, dbi, ch = _safe_scores(X, labels)

            degenerate = False
            reason = ""
            if n_clusters == 0:
                degenerate, reason = True, "all_noise"
            elif n_clusters == 1:
                degenerate, reason = True, "single_cluster"
            elif noise_ratio > max_noise_ratio:
                degenerate, reason = True, "noise_ratio_too_high"

            points.append(
                DBSCANGridPoint(
                    eps=float(eps),
                    min_samples=int(ms),
                    n_clusters=n_clusters,
                    n_noise=n_noise,
                    noise_ratio=noise_ratio,
                    silhouette=sil,
                    davies_bouldin=dbi,
                    calinski_harabasz=ch,
                    degenerate=degenerate,
                    degenerate_reason=reason,
                )
            )
    return DBSCANGridResult(points=points)


def suggest_eps_from_quantile(result: KDistanceResult, q: float = 0.90) -> float:
    """Return a robust ``eps`` seed = ``q``-quantile of the k-distance curve.

    The elbow (knee) heuristic is unstable on high-dimensional data where the
    curve is nearly linear; the 90th percentile is a more robust seed. This is
    still only a starting point for :func:`tune_dbscan`, not a decision.
    """
    if not 0.0 < q < 1.0:
        raise ValueError(f"q must be in (0, 1); got {q}.")
    return float(np.quantile(result.distances_sorted, q))


def reduce_for_dbscan(
    X: np.ndarray,
    *,
    n_components: int | None = None,
    whiten: bool = True,
    random_state: int = 42,
) -> np.ndarray:
    """Optional PCA reduction to mitigate the curse of dimensionality.

    DBSCAN uses a single global ``eps``; in many dimensions distances
    concentrate and every point looks equidistant, so almost everything is
    labelled noise. Projecting onto the leading principal components (with
    whitening) restores contrast. ``n_components=None`` keeps the input.
    """
    X = np.asarray(X, dtype=np.float64)
    if n_components is None or n_components >= X.shape[1]:
        return X
    from sklearn.decomposition import PCA

    return PCA(
        n_components=int(n_components), whiten=whiten, random_state=random_state
    ).fit_transform(X)


def tune_dbscan(
    X: np.ndarray,
    *,
    k: int = 5,
    min_samples_values: list[int] | None = None,
    eps_factors: tuple[float, ...] = (0.5, 0.75, 1.0, 1.25, 1.5, 2.0),
    quantile: float = 0.90,
    metric: str = "euclidean",
    max_noise_ratio: float = 0.5,
) -> DBSCANGridResult:
    """Seed ``eps`` from the k-distance curve and evaluate a small grid.

    Convenience wrapper around :func:`k_distance_graph` and
    :func:`grid_search`: derives ``eps`` candidates around the ``quantile`` of
    the k-distance curve and sweeps ``min_samples``. Returns the full grid
    (with degenerate flags) and never ranks or picks.
    """
    kd = k_distance_graph(X, k=k, metric=metric)
    eps0 = suggest_eps_from_quantile(kd, q=quantile)
    eps_values = sorted({round(eps0 * f, 6) for f in eps_factors})
    ms_values = min_samples_values or [k, max(k, 10)]
    return grid_search(
        X,
        eps_values=eps_values,
        min_samples_values=ms_values,
        metric=metric,
        max_noise_ratio=max_noise_ratio,
    )
