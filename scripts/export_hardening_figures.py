#!/usr/bin/env python3
"""Export the four peer-review hardening figures from existing tables.

Light script: it never loads a dataset and never re-runs a clustering
algorithm. It only reads the hardening tables already produced in
``docs/report_pack/06_assets/tables/``:

- ``cluster_size_distribution.csv``  -> ``fig_cluster_size_balance``
- ``ablation_study.csv``             -> ``fig_ablation_c7_vs_standard``
- ``ablation_study.csv``             -> ``fig_ablation_dbscan_tuning``
- ``multiseed_summary.csv``          -> ``fig_multiseed_stability``

Each figure is written as ``.png`` (300 DPI), ``.pdf`` and ``.svg`` into
``docs/report_pack/06_assets/figures/individual/``.

Usage::

    python scripts/export_hardening_figures.py
    python scripts/export_hardening_figures.py --which cluster_size,multiseed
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
_DEFAULT_TABLE_DIR = _REPO_ROOT / "docs" / "report_pack" / "06_assets" / "tables"
_DEFAULT_FIGURE_DIR = _REPO_ROOT / "docs" / "report_pack" / "06_assets" / "figures" / "individual"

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
_FIGURES = ("cluster_size", "ablation_c7", "ablation_dbscan", "multiseed")


def _style() -> None:
    plt.rcParams.update(
        {
            "font.size": 9,
            "axes.titlesize": 10,
            "axes.labelsize": 9,
            "legend.fontsize": 7.5,
            "figure.dpi": 300,
            "savefig.bbox": "tight",
        }
    )


def _save(fig: plt.Figure, figure_dir: Path, name: str) -> list[Path]:
    figure_dir.mkdir(parents=True, exist_ok=True)
    written = []
    for suffix in ("png", "pdf", "svg"):
        path = figure_dir / f"{name}.{suffix}"
        fig.savefig(path, dpi=300 if suffix == "png" else None)
        written.append(path)
    plt.close(fig)
    return written


# ---------------------------------------------------------------------------
# 1. Cluster size balance: 100% stacked bars, dataset x algorithm
# ---------------------------------------------------------------------------
def fig_cluster_size_balance(table_dir: Path, figure_dir: Path) -> list[Path]:
    df = pd.read_csv(table_dir / "cluster_size_distribution.csv")
    df = df[df["status"] == "SUCCESS"].copy()
    df["dataset"] = pd.Categorical(df["dataset"], _DATASET_ORDER, ordered=True)
    df["algorithm"] = pd.Categorical(df["algorithm"], _ALGORITHM_ORDER, ordered=True)
    df = df.sort_values(["dataset", "algorithm"])

    labels, big, small = [], [], []
    for _, row in df.iterrows():
        labels.append(f"{_DATASET_LABELS[row.dataset]}\n{_ALGORITHM_LABELS[row.algorithm]}")
        big.append(float(row.pct_largest_cluster) * 100)
        small.append(float(row.pct_smallest_cluster) * 100)

    x = np.arange(len(labels))
    fig, ax = plt.subplots(figsize=(13, 4.2))
    ax.bar(x, big, color="#2563eb", label="Largest cluster (%)")
    ax.bar(x, small, bottom=big, color="#f59e0b", label="Remaining clusters (%)")
    ax.set_xticks(x, labels, rotation=90, fontsize=6.5)
    ax.set_ylabel("Share of assigned customers (%)")
    ax.set_ylim(0, 100)
    ax.set_title(
        "Cluster size balance per dataset and algorithm (SUCCESS runs only) "
        "· balanced ≈ 50/50, imbalanced ≥ 99/1 is a degenerate partition"
    )
    ax.axhline(95, color="#b91c1c", linestyle="--", linewidth=0.8)
    ax.text(
        len(labels) - 0.5,
        95.8,
        "95% imbalance threshold",
        ha="right",
        fontsize=6.5,
        color="#b91c1c",
    )
    for index in range(len(df)):
        if float(df.iloc[index].pct_largest_cluster) * 100 >= 95:
            ax.annotate(
                f"{big[index]:.1f}%",
                (index, 99),
                ha="center",
                va="top",
                fontsize=5.6,
                rotation=90,
                color="white",
            )
    handles = [
        Patch(color="#2563eb", label="Largest cluster (%)"),
        Patch(color="#f59e0b", label="Remaining clusters (%)"),
    ]
    ax.legend(handles=handles, loc="upper left", ncol=2, framealpha=0.9)
    ax.grid(axis="y", alpha=0.25)
    ax.spines[["top", "right"]].set_visible(False)
    return _save(fig, figure_dir, "fig_cluster_size_balance")


# ---------------------------------------------------------------------------
# 2. Ablation: StandardScaler vs C7 on three metrics
# ---------------------------------------------------------------------------
def fig_ablation_c7_vs_standard(table_dir: Path, figure_dir: Path) -> list[Path]:
    df = pd.read_csv(table_dir / "ablation_study.csv")
    df = df[df["experiment"] == "preprocessing_pipeline"].copy()
    metrics = [
        ("silhouette", "Silhouette ↑", None),
        ("davies_bouldin", "Davies–Bouldin ↓", None),
        ("calinski_harabasz", "Calinski–Harabasz ↑ (log)", "log"),
    ]
    datasets = [d for d in _DATASET_ORDER if d in set(df.dataset)]
    variants = ["StandardScaler", "C7 (Median+YJ+Robust)"]
    variant_colors = ["#94a3b8", "#7c3aed"]

    fig, axes = plt.subplots(1, 3, figsize=(13, 4.0))
    width = 0.36
    x = np.arange(len(datasets))
    for ax, (metric, title, scale) in zip(axes, metrics, strict=True):
        for offset, (variant, color) in enumerate(zip(variants, variant_colors, strict=True)):
            values = []
            for dataset in datasets:
                row = df[(df.dataset == dataset) & (df.variant == variant)]
                values.append(float(row[metric].iloc[0]) if len(row) else np.nan)
            bars = ax.bar(
                x + (offset - 0.5) * width,
                values,
                width,
                color=color,
                label=_short_variant(variant),
            )
            for bar, value in zip(bars, values, strict=True):
                if not np.isnan(value):
                    ax.annotate(
                        f"{value:.2f}" if abs(value) < 100 else f"{value:,.0f}",
                        (bar.get_x() + bar.get_width() / 2, value),
                        ha="center",
                        va="bottom",
                        fontsize=6,
                        rotation=90,
                    )
        if scale == "log":
            ax.set_yscale("log")
        ax.set_xticks(
            x, [_DATASET_LABELS[d] for d in datasets], rotation=30, ha="right", fontsize=7
        )
        ax.set_title(title)
        ax.grid(axis="y", alpha=0.25)
        ax.spines[["top", "right"]].set_visible(False)
    axes[0].legend(loc="lower left")
    fig.suptitle(
        "Ablation · preprocessing pipeline: StandardScaler vs C7 (Median + Yeo-Johnson + Robust)",
        fontsize=10,
    )
    fig.tight_layout()
    return _save(fig, figure_dir, "fig_ablation_c7_vs_standard")


def _short_variant(variant: str) -> str:
    return "StandardScaler" if variant == "StandardScaler" else "C7 (Median+YJ+Robust)"


# ---------------------------------------------------------------------------
# 3. Ablation: DBSCAN default vs tuned
# ---------------------------------------------------------------------------
def fig_ablation_dbscan_tuning(table_dir: Path, figure_dir: Path) -> list[Path]:
    df = pd.read_csv(table_dir / "ablation_study.csv")
    df = df[df["experiment"] == "dbscan_tuning"].copy()
    datasets = [d for d in _DATASET_ORDER if d in set(df.dataset)]
    variants = ["DBSCAN default (eps=0.5, full dims)", "DBSCAN tuned (PCA 3D + k-distance + grid)"]
    labels = ["Default (eps=0.5, full dims)", "Tuned (PCA 3D + k-distance + grid)"]
    colors = ["#dc2626", "#16a34a"]

    fig, axes = plt.subplots(1, 3, figsize=(13, 4.0))
    metrics = [
        ("noise_pct", "Noise % ↓", None),
        ("n_clusters", "# clusters", None),
        ("silhouette", "Silhouette ↑", None),
    ]
    x = np.arange(len(datasets))
    width = 0.36
    for ax, (metric, title, scale) in zip(axes, metrics, strict=True):
        for offset, (variant, label, color) in enumerate(
            zip(variants, labels, colors, strict=True)
        ):
            values = []
            for dataset in datasets:
                row = df[(df.dataset == dataset) & (df.variant == variant)]
                values.append(
                    float(row[metric].iloc[0])
                    if len(row) and not row[metric].isna().all()
                    else np.nan
                )
            bars = ax.bar(x + (offset - 0.5) * width, values, width, color=color, label=label)
            for bar, value in zip(bars, values, strict=True):
                if not np.isnan(value):
                    ax.annotate(
                        f"{value:.2f}" if abs(value) < 100 else f"{value:,.0f}",
                        (bar.get_x() + bar.get_width() / 2, value),
                        ha="center",
                        va="bottom",
                        fontsize=6,
                        rotation=90,
                    )
        if scale == "log":
            ax.set_yscale("log")
        ax.set_xticks(
            x, [_DATASET_LABELS[d] for d in datasets], rotation=30, ha="right", fontsize=7
        )
        ax.set_title(title)
        ax.grid(axis="y", alpha=0.25)
        ax.spines[["top", "right"]].set_visible(False)
    axes[0].legend(loc="upper right", fontsize=6.5)
    fig.suptitle(
        "Ablation · DBSCAN tuning: noise collapses from 68.86%/65.86% to 1.08%/1.31% "
        "(Online Retail / Retail II)",
        fontsize=10,
    )
    fig.tight_layout()
    return _save(fig, figure_dir, "fig_ablation_dbscan_tuning")


# ---------------------------------------------------------------------------
# 4. Multi-seed stability: ARI mean ± std over 5 seeds
# ---------------------------------------------------------------------------
def fig_multiseed_stability(table_dir: Path, figure_dir: Path) -> list[Path]:
    df = pd.read_csv(table_dir / "multiseed_summary.csv")
    algorithms = ["kmeans", "gmm", "fuzzy_cmeans"]
    datasets = [d for d in _DATASET_ORDER if d in set(df.dataset)]

    fig, axes = plt.subplots(1, 2, figsize=(13, 4.0), gridspec_kw={"width_ratios": [2, 1]})
    x = np.arange(len(datasets))
    width = 0.26
    ax = axes[0]
    for offset, algorithm in enumerate(algorithms):
        values, errors = [], []
        for dataset in datasets:
            row = df[(df.dataset == dataset) & (df.algorithm == algorithm)]
            values.append(float(row.ari_mean.iloc[0]) if len(row) else np.nan)
            errors.append(float(row.ari_std.iloc[0]) if len(row) else np.nan)
        ax.bar(
            x + (offset - 1) * width,
            values,
            width,
            yerr=errors,
            capsize=2,
            color=_ALGORITHM_COLORS[algorithm],
            label=_ALGORITHM_LABELS[algorithm],
            error_kw={"elinewidth": 0.8},
        )
    ax.set_ylim(0.95, 1.005)
    ax.set_xticks(x, [_DATASET_LABELS[d] for d in datasets], rotation=25, ha="right", fontsize=7.5)
    ax.set_ylabel("ARI mean over 5 seeds")
    ax.set_title("Adjusted Rand Index stability (5 seeds) · min ARI = 0.9809 (GMM, Synthetic)")
    ax.legend(loc="lower right", ncol=3)
    ax.grid(axis="y", alpha=0.25)
    ax.spines[["top", "right"]].set_visible(False)

    ax = axes[1]
    max_std = df.groupby("algorithm", observed=True).ari_std.max().reindex(algorithms)
    bars = ax.bar(
        [_ALGORITHM_LABELS[a] for a in algorithms],
        max_std.values,
        color=[_ALGORITHM_COLORS[a] for a in algorithms],
    )
    for bar, value in zip(bars, max_std.values, strict=True):
        ax.annotate(
            f"{value:.4f}",
            (bar.get_x() + bar.get_width() / 2, value),
            ha="center",
            va="bottom",
            fontsize=7,
        )
    ax.set_ylabel("max ARI std across datasets")
    ax.set_title("Worst-case seed dispersion")
    ax.grid(axis="y", alpha=0.25)
    ax.spines[["top", "right"]].set_visible(False)
    fig.tight_layout()
    return _save(fig, figure_dir, "fig_multiseed_stability")


_BUILDERS = {
    "cluster_size": fig_cluster_size_balance,
    "ablation_c7": fig_ablation_c7_vs_standard,
    "ablation_dbscan": fig_ablation_dbscan_tuning,
    "multiseed": fig_multiseed_stability,
}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--table-dir", type=Path, default=_DEFAULT_TABLE_DIR)
    parser.add_argument("--figure-dir", type=Path, default=_DEFAULT_FIGURE_DIR)
    parser.add_argument(
        "--which",
        default=",".join(_FIGURES),
        help=f"comma-separated subset of {','.join(_FIGURES)}",
    )
    args = parser.parse_args(argv)
    _style()
    written: list[Path] = []
    for name in [n.strip() for n in args.which.split(",") if n.strip()]:
        if name not in _BUILDERS:
            parser.error(f"unknown figure {name!r}; choose from {', '.join(_FIGURES)}")
        written.extend(_BUILDERS[name](args.table_dir, args.figure_dir))
    for path in written:
        print(f"[figure] {path.relative_to(_REPO_ROOT)}")
    print(f"[done] {len(written)} file(s)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
