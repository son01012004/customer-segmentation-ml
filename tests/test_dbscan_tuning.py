"""Tests for DBSCAN tuning diagnostics (k-distance + grid search)."""

from __future__ import annotations

import numpy as np
import pytest

from customer_segmentation.clustering.dbscan_tuning import (
    DBSCANGridResult,
    grid_search,
    k_distance_graph,
    reduce_for_dbscan,
    suggest_eps_from_quantile,
    tune_dbscan,
)


def _blobs(seed: int = 0) -> np.ndarray:
    rng = np.random.default_rng(seed)
    centers = np.array([[0, 0], [10, 0], [0, 10]])
    return np.vstack([c + rng.normal(scale=0.3, size=(100, 2)) for c in centers])


def test_k_distance_graph_shape_and_sorted() -> None:
    X = _blobs()
    res = k_distance_graph(X, k=5)
    assert res.k == 5
    assert res.distances_sorted.size == X.shape[0]
    assert np.all(np.diff(res.distances_sorted) >= 0)
    assert 0 <= res.knee_index < X.shape[0]
    assert res.knee_distance > 0


def test_k_distance_invalid_k() -> None:
    X = _blobs()
    with pytest.raises(ValueError):
        k_distance_graph(X, k=0)
    with pytest.raises(ValueError):
        k_distance_graph(X, k=X.shape[0])


def test_suggest_eps_quantile() -> None:
    X = _blobs()
    res = k_distance_graph(X, k=5)
    eps = suggest_eps_from_quantile(res, q=0.9)
    # 90th percentile is at least the median of the curve.
    assert eps >= float(np.quantile(res.distances_sorted, 0.5))
    assert eps <= res.distances_sorted[-1]
    with pytest.raises(ValueError):
        suggest_eps_from_quantile(res, q=1.5)


def test_grid_search_separates_blobs() -> None:
    X = _blobs()
    grid = grid_search(X, eps_values=[1.0], min_samples_values=[5])
    assert len(grid.points) == 1
    p = grid.points[0]
    assert p.n_clusters == 3
    assert not p.degenerate
    assert p.silhouette is not None and p.silhouette > 0.5


def test_grid_search_flags_all_noise() -> None:
    X = _blobs()
    grid = grid_search(X, eps_values=[1e-4], min_samples_values=[5])
    p = grid.points[0]
    assert p.degenerate
    assert p.degenerate_reason == "all_noise"


def test_grid_search_flags_single_cluster() -> None:
    X = _blobs()
    grid = grid_search(X, eps_values=[50.0], min_samples_values=[5])
    p = grid.points[0]
    assert p.degenerate
    assert p.degenerate_reason == "single_cluster"


def test_grid_search_to_dataframe_and_usable() -> None:
    X = _blobs()
    grid = grid_search(X, eps_values=[1.0, 1e-4], min_samples_values=[5])
    assert isinstance(grid, DBSCANGridResult)
    df = grid.to_dataframe()
    assert set(df.columns) >= {"eps", "min_samples", "n_clusters", "noise_ratio", "silhouette"}
    assert len(grid.usable()) == 1


def test_grid_search_empty_inputs_raise() -> None:
    X = _blobs()
    with pytest.raises(ValueError):
        grid_search(X, eps_values=[], min_samples_values=[5])
    with pytest.raises(ValueError):
        grid_search(X, eps_values=[1.0], min_samples_values=[])


def test_reduce_for_dbscan_identity_and_pca() -> None:
    X = _blobs()
    assert np.array_equal(reduce_for_dbscan(X, n_components=None), X)
    reduced = reduce_for_dbscan(X, n_components=2, whiten=True)
    assert reduced.shape == X.shape
    reduced1 = reduce_for_dbscan(np.hstack([X, X * 2]), n_components=1)
    assert reduced1.shape == (X.shape[0], 1)


def test_tune_dbscan_returns_grid() -> None:
    X = _blobs()
    grid = tune_dbscan(X, k=5, min_samples_values=[5, 10])
    assert len(grid.points) > 0
    assert all(p.eps > 0 for p in grid.points)
