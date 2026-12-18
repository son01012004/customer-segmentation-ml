#!/usr/bin/env python3
"""Export single-panel paper figures from existing benchmark tables.

This script is deliberately *light*: it never loads a dataset and never runs a
clustering algorithm. It only reads the already-measured tables

- ``benchmark_all_datasets.csv`` (5 algorithms x 7 datasets)
- ``k_selection.csv`` (k-sweep elbow/silhouette values)

and renders one figure per metric into ``figures/individual/`` as
``.png`` (300 DPI), ``.pdf`` and ``.svg``.

Usage::

    python scripts/export_individual_figures.py
    python scripts/export_individual_figures.py --table-dir reports/paper_tables
    python scripts/export_individual_figures.py --which silhouette,runtime
"""

from __future__ import annotations

import argparse
from pathlib import Path

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from matplotlib.patches import Patch  # noqa: E402

_REPO_ROOT = Path(__file__).resolve().parents[1]
_DEFAULT_TABLE_DIR = _REPO_ROOT / "reports" / "paper_tables"
_DEFAULT_FIGURE_DIR = _REPO_ROOT / "docs" / "report_pack" / "06_assets" / "figures" / "individual"

# Single source of truth for algorithm order, labels and colours. Every figure
# reuses these so a colour always means the same algorithm across the paper.
_ALGORITHM_ORDER = ["kmeans", "agglomerative", "dbscan", "gmm", "fuzzy_cmeans"]
_ALGORITHM_LABELS = {
    "kmeans": "K-Means",
    "agglomerative": "Agglomerative",
    "dbscan": "DBSCAN",
    "gmm": "GMM",
    "fuzzy_cmeans": "Fuzzy C-Means",
}
_ALGORITHM_COLORS = {
    "kmeans": "#1f77b4",
    "agglomerative": "#ff7f0e",
    "dbscan": "#2ca02c",
    "gmm": "#d62728",
    "fuzzy_cmeans": "#9467bd",
}

_DATASET_ORDER = [
    "online_retail",
    "online_retail_ii",
    "synthetic",
    "olist",
    "rees46",
    "amazon",
    "vn_marketplace",
]
_DATASET_LABELS = {
    "online_retail": "Online Retail",
    "online_retail_ii": "Online Retail II",
    "synthetic": "Synthetic",
    "olist": "Olist",
    "rees46": "REES46",
    "amazon": "Amazon",
    "vn_marketplace": "VN Marketplace",
}

# metric column -> (figure id, y-axis label, use log scale)
_METRIC_SPECS = {
    "silhouette": (
        "fig_silhouette_by_dataset",
        "Silhouette score (higher is better)",
        False,
    ),
    "davies_bouldin": (
        "fig_dbi_by_dataset",
        "Davies–Bouldin index (lower is better)",
        False,
    ),
    "calinski_harabasz": (
        "fig_ch_by_dataset",
        "Calinski–Harabasz index (log scale, higher is better)",
        True,
    ),
    "ari_stability": (
        "fig_ari_stability_by_dataset",
        "ARI stability across seeds (higher is better)",
        False,
    ),
    "runtime_seconds": (
        "fig_runtime_by_dataset",
        "Runtime in seconds (log scale, lower is better)",
        True,
    ),
}

_STYLE = {
    "figure.dpi": 120,
    "savefig.dpi": 300,
    "savefig.bbox": "tight",
    "font.family": "DejaVu Sans",
    "font.size": 9,
    "axes.titlesize": 11,
    "axes.labelsize": 10,
    "axes.grid": True,
    "grid.alpha": 0.25,
    "grid.linestyle": "--",
    "axes.spines.top": False,
    "axes.spines.right": False,
    "legend.frameon": False,
}


def load_tables(table_dir: Path) -> tuple[pd.DataFrame, pd.DataFrame | None]:
    """Read the benchmark and k-selection tables (``--`` becomes NaN)."""
    bench_path = table_dir / "benchmark_all_datasets.csv"
    if not bench_path.exists():
        raise FileNotFoundError(f"benchmark table not found: {bench_path}")
    bench = pd.read_csv(bench_path, na_values=["--"])

    k_path = table_dir / "k_selection.csv"
    k_sel = pd.read_csv(k_path, na_values=["--"]) if k_path.exists() else None
    return bench, k_sel


def _pivot(bench: pd.DataFrame, metric: str) -> pd.DataFrame:
    table = bench.pivot(index="dataset", columns="algorithm", values=metric)
    datasets = [d for d in _DATASET_ORDER if d in table.index]
    algorithms = [a for a in _ALGORITHM_ORDER if a in table.columns]
    return table.loc[datasets, algorithms]


def _grouped_bars(
    bench: pd.DataFrame,
    metric: str,
    *,
    title: str,
    log_scale: bool = False,
    ylabel: str | None = None,
) -> plt.Figure:
    table = _pivot(bench, metric)
    datasets = list(table.index)
    algorithms = list(table.columns)
    n_alg = len(algorithms)
    x = np.arange(len(datasets))
    width = 0.8 / max(n_alg, 1)

    fig, ax = plt.subplots(figsize=(16, 6.8), layout="constrained")
    for i, algorithm in enumerate(algorithms):
        values = table[algorithm].to_numpy(dtype=float)
        heights = np.nan_to_num(values, nan=0.0)
        offset = (i - (n_alg - 1) / 2) * width
        bars = ax.bar(
            x + offset,
            heights,
            width=width * 0.92,
            label=_ALGORITHM_LABELS[algorithm],
            color=_ALGORITHM_COLORS[algorithm],
            edgecolor="white",
            linewidth=0.4,
        )
        for bar, value in zip(bars, values, strict=True):
            if np.isnan(value):
                ax.annotate(
                    "n/a",
                    xy=(bar.get_x() + bar.get_width() / 2, 0),
                    xytext=(0, 3),
                    textcoords="offset points",
                    ha="center",
                    va="bottom",
                    fontsize=6,
                    rotation=90,
                    color="#555555",
                )

    if log_scale:
        ax.set_yscale("log")
    ax.set_xticks(x)
    ax.set_xticklabels([_DATASET_LABELS[d] for d in datasets])
    ax.set_ylabel(ylabel or metric)
    ax.set_title(title)
    ax.legend(ncol=n_alg, loc="upper center", bbox_to_anchor=(0.5, -0.1))
    return fig


def _dbscan_noise_figure(bench: pd.DataFrame) -> plt.Figure:
    rows = bench[bench["algorithm"] == "dbscan"].set_index("dataset")
    datasets = [d for d in _DATASET_ORDER if d in rows.index]
    noise_pct = [float(rows.loc[d, "noise_ratio"]) * 100 for d in datasets]
    status = [str(rows.loc[d, "status"]) for d in datasets]
    colors = ["#d62728" if s == "DEGENERATE" else "#2ca02c" for s in status]

    fig, ax = plt.subplots(figsize=(10, 5.2), layout="constrained")
    bars = ax.bar(
        range(len(datasets)),
        noise_pct,
        color=colors,
        edgecolor="white",
        linewidth=0.5,
    )
    for bar, pct, st in zip(bars, noise_pct, status, strict=True):
        label = f"{pct:.2f}%"
        if st == "DEGENERATE":
            label += "\n(1 cluster)"
        ax.annotate(
            label,
            xy=(bar.get_x() + bar.get_width() / 2, bar.get_height()),
            xytext=(0, 3),
            textcoords="offset points",
            ha="center",
            va="bottom",
            fontsize=8,
        )
    ax.set_xticks(range(len(datasets)))
    ax.set_xticklabels([_DATASET_LABELS[d] for d in datasets])
    ax.set_ylabel("Noise points assigned label -1 (%)")
    ax.set_title(
        "DBSCAN noise ratio per dataset\n"
        "(red = DEGENERATE: single cluster, internal metrics undefined)"
    )
    ax.legend(
        handles=[
            Patch(color="#2ca02c", label="SUCCESS (>= 2 clusters)"),
            Patch(color="#d62728", label="DEGENERATE (1 cluster)"),
        ],
        loc="upper right",
    )
    ax.set_ylim(0, max(noise_pct + [0.1]) * 1.4)
    return fig


def _k_selection_figure(k_sel: pd.DataFrame) -> plt.Figure:
    datasets = [d for d in _DATASET_ORDER if d in set(k_sel["dataset"])]
    cmap = plt.get_cmap("tab10")

    fig, (ax_wcss, ax_sil) = plt.subplots(1, 2, figsize=(15, 5.6), layout="constrained")
    for i, dataset in enumerate(datasets):
        sub = k_sel[k_sel["dataset"] == dataset].sort_values("k")
        color = cmap(i % 10)
        ax_wcss.plot(
            sub["k"],
            sub["wcss"],
            marker="o",
            markersize=4,
            linewidth=1.6,
            color=color,
            label=_DATASET_LABELS[dataset],
        )
        ax_sil.plot(
            sub["k"],
            sub["silhouette"],
            marker="s",
            markersize=4,
            linewidth=1.6,
            color=color,
            label=_DATASET_LABELS[dataset],
        )

    ax_wcss.set_yscale("log")
    ax_wcss.set_title("Elbow: within-cluster sum of squares vs k (log scale)")
    ax_wcss.set_xlabel("Number of clusters k")
    ax_wcss.set_ylabel("WCSS / inertia (log scale)")

    ax_sil.set_title("Silhouette score vs k")
    ax_sil.set_xlabel("Number of clusters k")
    ax_sil.set_ylabel("Silhouette score (higher is better)")
    ax_sil.legend(ncol=2, fontsize=8)

    ax_wcss.set_xticks(sorted(k_sel["k"].unique()))
    ax_sil.set_xticks(sorted(k_sel["k"].unique()))
    return fig


def save_figure(fig: plt.Figure, out_dir: Path, name: str) -> list[Path]:
    """Save one figure as PNG (300 DPI), PDF and SVG; return written paths."""
    out_dir.mkdir(parents=True, exist_ok=True)
    written = []
    for suffix in (".png", ".pdf", ".svg"):
        path = out_dir / f"{name}{suffix}"
        fig.savefig(path)
        written.append(path)
    plt.close(fig)
    return written


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Export individual benchmark figures from existing tables."
    )
    parser.add_argument(
        "--table-dir",
        type=Path,
        default=_DEFAULT_TABLE_DIR,
        help="Directory holding benchmark_all_datasets.csv and k_selection.csv.",
    )
    parser.add_argument(
        "--figure-dir",
        type=Path,
        default=_DEFAULT_FIGURE_DIR,
        help="Output directory for the individual figures.",
    )
    parser.add_argument(
        "--which",
        default="all",
        help=("Comma-separated figure ids (or metric names) to render. " "Default: all."),
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    plt.rcParams.update(_STYLE)

    bench, k_sel = load_tables(args.table_dir)
    wanted = {w.strip() for w in args.which.split(",") if w.strip()}

    def _selected(name: str, metric: str) -> bool:
        if "all" in wanted:
            return True
        # Accept exact ids, metric names, or distinctive substrings
        # (e.g. "runtime", "dbscan_noise", "k_selection").
        return any(w in {name, metric} or w in name or w in metric for w in wanted)

    written: list[Path] = []
    for metric, (fig_id, ylabel, log_scale) in _METRIC_SPECS.items():
        if not _selected(fig_id, metric):
            continue
        title = {
            "silhouette": "Silhouette score by dataset and algorithm",
            "davies_bouldin": "Davies–Bouldin index by dataset and algorithm",
            "calinski_harabasz": ("Calinski–Harabasz index by dataset and algorithm (log scale)"),
            "ari_stability": ("Cluster-assignment stability (ARI) by dataset and algorithm"),
            "runtime_seconds": "Runtime by dataset and algorithm (log scale)",
        }[metric]
        fig = _grouped_bars(
            bench,
            metric,
            title=title,
            log_scale=log_scale,
            ylabel=ylabel,
        )
        written += save_figure(fig, args.figure_dir, fig_id)
        print(f"[fig] {fig_id}")

    if _selected("fig_dbscan_noise_comparison", "noise_ratio"):
        written += save_figure(
            _dbscan_noise_figure(bench),
            args.figure_dir,
            "fig_dbscan_noise_comparison",
        )
        print("[fig] fig_dbscan_noise_comparison")

    if k_sel is not None and _selected("fig_k_selection_curves", "k_selection"):
        written += save_figure(
            _k_selection_figure(k_sel),
            args.figure_dir,
            "fig_k_selection_curves",
        )
        print("[fig] fig_k_selection_curves")
    elif k_sel is None:
        print("[fig] k_selection.csv not found - skipping k-selection curves")

    print(f"[fig] done: {len(written)} files -> {args.figure_dir}")
    return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
