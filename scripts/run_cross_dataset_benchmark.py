#!/usr/bin/env python3
"""Run the cross-dataset clustering benchmark and export paper artefacts.

Loads up to three datasets, normalises them through ``SchemaMapper`` onto the
canonical schema, runs the fixed benchmark algorithm set, and writes:

- ``reports/paper_tables/benchmark_<slug>.csv`` / ``.md`` / ``.tex``
- ``reports/paper_tables/benchmark_combined.<ext>``
- ``reports/paper_tables/k_selection.<ext>`` (silhouette / WCSS per k)
- ``reports/paper_figures/*.pdf`` + ``.svg`` + ``.png`` (DPI >= 300)

Examples
--------
::

    # All three datasets (default paths).
    python scripts/run_cross_dataset_benchmark.py

    # A quick run on the synthetic dataset only.
    python scripts/run_cross_dataset_benchmark.py --dataset synthetic=30000

    # Skip figures.
    python scripts/run_cross_dataset_benchmark.py --no-figures
"""

from __future__ import annotations

import argparse
import gc
import json
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

_REPO_ROOT = Path(__file__).resolve().parents[1]
_SRC_ROOT = _REPO_ROOT / "src"
if str(_SRC_ROOT) not in sys.path:
    sys.path.insert(0, str(_SRC_ROOT))

from customer_segmentation.benchmark.cross_dataset import (  # noqa: E402
    ALGORITHMS,
    _k_selection,
    prepare_matrix,
    run_benchmark,
    summarise_records,
)
from customer_segmentation.benchmark.cross_dataset import (  # noqa: E402
    build_customer_features as _build_features,
)
from customer_segmentation.data.adapters import (  # noqa: E402
    load_amazon,
    load_olist,
    load_rees46,
    load_vn_marketplace,
)
from customer_segmentation.data.schema_mapper import SchemaMapper  # noqa: E402

DEFAULT_PRIMARY = _REPO_ROOT / "data" / "raw" / "primary" / "Online Retail.xlsx"
DEFAULT_BACKUP = _REPO_ROOT / "data" / "raw" / "backup" / "online_retail_II.xlsx"
DEFAULT_SYNTHETIC = _REPO_ROOT / "data" / "raw" / "external" / "synthetic_ecommerce.csv"
DEFAULT_OLIST_DIR = _REPO_ROOT / "data" / "raw" / "olist"
DEFAULT_REES46 = _REPO_ROOT / "data" / "raw" / "rees46" / "2019-Nov.csv"
DEFAULT_AMAZON = _REPO_ROOT / "data" / "raw" / "amazon" / "Amazon.csv"
DEFAULT_VN = _REPO_ROOT / "data" / "raw" / "synthetic_vn" / "vn_marketplace_orders.parquet"
DEFAULT_TABLE_DIR = _REPO_ROOT / "reports" / "paper_tables"
DEFAULT_FIGURE_DIR = _REPO_ROOT / "reports" / "paper_figures"

# Paper-table metric columns (order matters for the LaTeX layout).
_TABLE_COLUMNS = [
    "dataset",
    "algorithm",
    "n_samples",
    "n_samples_used",
    "n_features",
    "n_clusters",
    "noise_ratio",
    "silhouette",
    "davies_bouldin",
    "calinski_harabasz",
    "wcss",
    "ari_stability",
    "ami_stability",
    "runtime_seconds",
    "peak_memory_mb",
    "status",
]


# ---------------------------------------------------------------------------
# Dataset loading
# ---------------------------------------------------------------------------


def _load_primary(limit: int | None) -> pd.DataFrame:
    df = pd.read_excel(DEFAULT_PRIMARY)
    return df.head(limit) if limit else df


def _load_backup(limit: int | None) -> pd.DataFrame:
    sheets = pd.read_excel(DEFAULT_BACKUP, sheet_name=None)
    df = pd.concat(list(sheets.values()), ignore_index=True)
    return df.head(limit) if limit else df


def _load_synthetic(limit: int | None) -> pd.DataFrame:
    df = pd.read_csv(DEFAULT_SYNTHETIC)
    return df.head(limit) if limit else df


def _load_olist(limit: int | None) -> tuple[pd.DataFrame, pd.DataFrame]:
    res = load_olist(DEFAULT_OLIST_DIR, limit=limit)
    return res.transactions, res.extras


def _load_rees46(limit: int | None) -> tuple[pd.DataFrame, pd.DataFrame]:
    res = load_rees46(DEFAULT_REES46, limit=limit)
    return res.transactions, res.extras


def _load_amazon(limit: int | None) -> tuple[pd.DataFrame, pd.DataFrame]:
    res = load_amazon(DEFAULT_AMAZON, limit=limit)
    return res.transactions, res.extras


def _load_vn(limit: int | None) -> tuple[pd.DataFrame, pd.DataFrame]:
    res = load_vn_marketplace(DEFAULT_VN, limit=limit)
    return res.transactions, res.extras


def _plain(fn):
    """Wrap an Excel/CSV loader as ``(frame, extras=None)``."""

    def _wrapped(limit: int | None) -> tuple[pd.DataFrame, None]:
        return fn(limit), None

    return _wrapped


_LOADERS = {
    "online_retail": _plain(_load_primary),
    "online_retail_ii": _plain(_load_backup),
    "synthetic": _plain(_load_synthetic),
    "olist": _load_olist,
    "rees46": _load_rees46,
    "amazon": _load_amazon,
    "vn_marketplace": _load_vn,
}

# Memory-bound algorithms get a fixed subsample above this customer count.
_AGGLOMERATIVE_CAP = 5_000
# Rows kept per dataset for the paper figures.
_FIGURE_SAMPLE = 20_000


def _parse_dataset_args(values: list[str] | None) -> list[tuple[str, int | None]]:
    """Parse ``name`` or ``name=limit`` specs; default to all three datasets."""
    if not values:
        return [(name, None) for name in _LOADERS]
    out: list[tuple[str, int | None]] = []
    for spec in values:
        if "=" in spec:
            name, raw_limit = spec.split("=", 1)
            out.append((name, int(raw_limit) if raw_limit else None))
        else:
            out.append((spec, None))
    return out


# ---------------------------------------------------------------------------
# Export helpers
# ---------------------------------------------------------------------------


def _fmt(value: object) -> object:
    if value is None:
        return "--"
    if isinstance(value, float):
        if np.isnan(value) or np.isinf(value):
            return "--"
        return round(value, 4)
    return value


def _to_paper_table(df: pd.DataFrame) -> pd.DataFrame:
    cols = [c for c in _TABLE_COLUMNS if c in df.columns]
    table = df[cols].copy()
    for col in table.columns:
        table[col] = table[col].map(_fmt)
    return table


def _write_markdown(df: pd.DataFrame, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(df.to_markdown(index=False) + "\n", encoding="utf-8")


def _latex_escape(value: object) -> str:
    text = str(value)
    replacements = {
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
    }
    for old, new in replacements.items():
        text = text.replace(old, new)
    return text


def _write_latex(df: pd.DataFrame, path: Path, caption: str, label: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    colspec = "l" * len(df.columns)
    lines = [
        r"\begin{table}[htbp]",
        r"\centering",
        rf"\caption{{{_latex_escape(caption)}}}",
        rf"\label{{{label}}}",
        r"\small",
        rf"\begin{{tabular}}{{{colspec}}}",
        r"\hline",
        " & ".join(rf"\textbf{{{_latex_escape(c)}}}" for c in df.columns) + r" \\",
        r"\hline",
    ]
    for _, row in df.iterrows():
        lines.append(" & ".join(_latex_escape(v) for v in row.tolist()) + r" \\")
    lines += [r"\hline", r"\end{tabular}", r"\end{table}", ""]
    path.write_text("\n".join(lines), encoding="utf-8")


def _write_all_formats(
    df: pd.DataFrame, stem: str, table_dir: Path, caption: str, label: str
) -> None:
    table_dir.mkdir(parents=True, exist_ok=True)
    df.to_csv(table_dir / f"{stem}.csv", index=False)
    _write_markdown(df, table_dir / f"{stem}.md")
    _write_latex(df, table_dir / f"{stem}.tex", caption=caption, label=label)


# ---------------------------------------------------------------------------
# Figures
# ---------------------------------------------------------------------------


def _setup_matplotlib():
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    plt.rcParams.update(
        {
            "figure.dpi": 120,
            "savefig.dpi": 300,
            "font.size": 9,
            "axes.titlesize": 10,
            "axes.labelsize": 9,
            "figure.autolayout": True,
        }
    )
    return plt


def _save_figure(fig, stem: str, figure_dir: Path) -> list[Path]:
    figure_dir.mkdir(parents=True, exist_ok=True)
    paths = []
    for ext in ("pdf", "svg", "png"):
        p = figure_dir / f"{stem}.{ext}"
        fig.savefig(p, dpi=300 if ext == "png" else None, bbox_inches="tight")
        paths.append(p)
    return paths


def _comparison_bars(df: pd.DataFrame, figure_dir: Path) -> list[Path]:
    plt = _setup_matplotlib()
    metrics = ["silhouette", "davies_bouldin", "calinski_harabasz"]
    datasets = list(df["dataset"].unique())
    algos = list(df["algorithm"].unique())
    fig, axes = plt.subplots(
        len(metrics), len(datasets), figsize=(3.2 * len(datasets), 7.0), squeeze=False
    )
    for r, metric in enumerate(metrics):
        for c, ds in enumerate(datasets):
            ax = axes[r][c]
            sub = df[df["dataset"] == ds]
            means = [
                float(pd.to_numeric(sub[sub["algorithm"] == a][metric], errors="coerce").mean())
                for a in algos
            ]
            xs = np.arange(len(algos))
            vals = [0.0 if np.isnan(v) else v for v in means]
            ax.bar(xs, vals, width=0.8, color="#4C72B0")
            ax.set_xticks(xs)
            ax.set_xticklabels(algos, rotation=45, ha="right", fontsize=6)
            if r == 0:
                ax.set_title(ds)
            if c == 0:
                ax.set_ylabel(metric)
    fig.suptitle("Algorithm comparison across datasets")
    paths = _save_figure(fig, "comparison_bars", figure_dir)
    plt.close(fig)
    return paths


def _elbow_plot(
    datasets: dict[str, pd.DataFrame], figure_dir: Path, seed: int, metric_cap: int | None = None
) -> list[Path]:
    plt = _setup_matplotlib()
    k_values = tuple(range(2, 11))
    fig, axes = plt.subplots(1, 2, figsize=(9.0, 3.2))
    for name, raw in datasets.items():
        feats = _build_features(raw)
        X, _ = prepare_matrix(feats)
        table = _k_selection(X, k_values=k_values, seed=seed, metric_cap=metric_cap)
        ks = sorted(table)
        sils = [table[k]["silhouette"] for k in ks]
        wcss = [table[k]["wcss"] for k in ks]
        axes[0].plot(ks, sils, marker="o", label=name)
        axes[1].plot(ks, wcss, marker="o", label=name)
    axes[0].set_title("Silhouette vs k")
    axes[0].set_xlabel("k")
    axes[1].set_title("Elbow (WCSS) vs k")
    axes[1].set_xlabel("k")
    for ax in axes:
        ax.grid(alpha=0.3)
        ax.legend(fontsize=7)
    paths = _save_figure(fig, "elbow_silhouette", figure_dir)
    plt.close(fig)
    return paths


def _pca_scatter(
    datasets: dict[str, pd.DataFrame], figure_dir: Path, seed: int, metric_cap: int | None = None
) -> list[Path]:
    plt = _setup_matplotlib()
    from sklearn.decomposition import PCA

    from customer_segmentation.clustering.kmeans import KMeansAdapter

    n = len(datasets)
    fig, axes = plt.subplots(1, n, figsize=(4.0 * n, 3.6), squeeze=False)
    for i, (name, raw) in enumerate(datasets.items()):
        feats = _build_features(raw)
        X, _ = prepare_matrix(feats)
        table = _k_selection(X, k_values=(2, 3, 4, 5, 6), seed=seed, metric_cap=metric_cap)
        from customer_segmentation.benchmark.cross_dataset import _choose_k

        k = _choose_k(table)
        labels = np.asarray(KMeansAdapter(n_clusters=k, random_state=seed).fit(X).cluster_labels)
        coords = PCA(n_components=2, random_state=seed).fit_transform(X)
        ax = axes[0][i]
        scatter = ax.scatter(coords[:, 0], coords[:, 1], c=labels, cmap="tab10", s=6, alpha=0.7)
        ax.set_title(f"{name} (K-Means, k={k})")
        ax.set_xlabel("PC1")
        ax.set_ylabel("PC2")
        legend = ax.legend(*scatter.legend_elements(), title="cluster", fontsize=6, loc="best")
        ax.add_artist(legend)
    paths = _save_figure(fig, "pca_clusters", figure_dir)
    plt.close(fig)
    return paths


def _rfm_radar(
    datasets: dict[str, pd.DataFrame], figure_dir: Path, seed: int, metric_cap: int | None = None
) -> list[Path]:
    plt = _setup_matplotlib()
    from customer_segmentation.clustering.kmeans import KMeansAdapter

    dims = ["Recency", "Frequency", "Monetary"]
    angles = np.linspace(0, 2 * np.pi, len(dims), endpoint=False).tolist()
    angles += angles[:1]

    n = len(datasets)
    fig, axes = plt.subplots(
        1, n, figsize=(3.8 * n, 3.8), subplot_kw={"polar": True}, squeeze=False
    )
    for i, (name, raw) in enumerate(datasets.items()):
        feats = _build_features(raw)
        X, _ = prepare_matrix(feats)
        table = _k_selection(X, k_values=(2, 3, 4, 5, 6), seed=seed, metric_cap=metric_cap)
        from customer_segmentation.benchmark.cross_dataset import _choose_k

        k = _choose_k(table)
        labels = np.asarray(KMeansAdapter(n_clusters=k, random_state=seed).fit(X).cluster_labels)
        work = feats.copy()
        work["cluster"] = labels
        profile = work.groupby("cluster")[dims].mean()
        profile = (profile - profile.min()) / (profile.max() - profile.min() + 1e-9)
        ax = axes[0][i]
        for cl, row in profile.iterrows():
            values = row.tolist() + [row.tolist()[0]]
            ax.plot(angles, values, label=f"c{cl}", linewidth=1)
            ax.fill(angles, values, alpha=0.08)
        ax.set_xticks(angles[:-1])
        ax.set_xticklabels(dims, fontsize=7)
        ax.set_title(name, fontsize=9)
        ax.legend(fontsize=6, loc="upper right", bbox_to_anchor=(1.2, 1.1))
    paths = _save_figure(fig, "rfm_radar", figure_dir)
    plt.close(fig)
    return paths


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="Cross-dataset clustering benchmark.")
    p.add_argument(
        "--dataset",
        action="append",
        default=None,
        metavar="NAME[=LIMIT]",
        help="Dataset to include: online_retail | online_retail_ii | synthetic | "
        "olist | rees46 | amazon | vn_marketplace, optionally with a row limit. "
        "Repeatable. Default: all datasets (full).",
    )
    p.add_argument("--k-values", type=str, default="2,3,4,5,6")
    p.add_argument("--seed", type=int, default=42)
    p.add_argument("--dbscan-pca", type=int, default=3)
    p.add_argument(
        "--metric-cap",
        type=int,
        default=20_000,
        help="Max points scored by O(n^2) metrics (silhouette); 0 = no cap.",
    )
    p.add_argument("--no-stability", action="store_true")
    p.add_argument(
        "--algorithms",
        type=str,
        default=",".join(ALGORITHMS),
        help=f"Comma-separated subset of {ALGORITHMS}.",
    )
    p.add_argument("--table-dir", type=Path, default=DEFAULT_TABLE_DIR)
    p.add_argument("--figure-dir", type=Path, default=DEFAULT_FIGURE_DIR)
    p.add_argument("--no-figures", action="store_true")
    p.add_argument(
        "--figures-only",
        action="store_true",
        help="Skip the benchmark and only re-render the figures.",
    )
    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    dataset_specs = _parse_dataset_args(args.dataset)
    k_values = tuple(int(v) for v in args.k_values.split(",") if v.strip())
    algorithms = tuple(a.strip() for a in args.algorithms.split(",") if a.strip())

    mapper = SchemaMapper()
    records: list = []
    k_rows = []
    dataset_sizes: dict[str, int] = {}
    extras_info: dict[str, dict] = {}
    plotted: dict[str, pd.DataFrame] = {}  # canonical frame kept for figures
    t0 = time.perf_counter()

    # Process one dataset at a time and free it afterwards: holding all raw
    # frames at once does not fit in RAM (UCI Excel + Olist + REES46 + VN).
    for name, limit in dataset_specs:
        if name not in _LOADERS:
            print(
                f"error: unknown dataset {name!r}; choose from {sorted(_LOADERS)}", file=sys.stderr
            )
            return 2
        print(f"[bench] loading {name}" + (f" (limit {limit})" if limit else "") + " ...")
        raw, ds_extras = _LOADERS[name](limit)
        canonical, report = mapper.map_dataframe(raw, strict=False)
        del raw
        print(
            f"[bench]   {len(canonical):,} rows -> {len(report.resolved)} resolved, "
            f"{len(report.derived)} derived"
            + (f", extras: {ds_extras.shape}" if ds_extras is not None else "")
        )
        dataset_sizes[name] = int(len(canonical))
        if ds_extras is not None:
            extras_info[name] = {"rows": int(len(ds_extras)), "columns": list(ds_extras.columns)}

        if args.figures_only:
            if not args.no_figures:
                plotted[name] = canonical.sample(
                    min(_FIGURE_SAMPLE, len(canonical)), random_state=args.seed
                )
            del canonical
            gc.collect()
            continue

        print(f"[bench] benchmarking {name} ...", flush=True)
        records.extend(
            run_benchmark(
                {name: canonical},
                k_values=k_values,
                seed=args.seed,
                dbscan_pca_components=args.dbscan_pca or None,
                do_stability=not args.no_stability,
                algorithms=algorithms,
                extras={name: ds_extras} if ds_extras is not None else None,
                subsample={name: _AGGLOMERATIVE_CAP},
                metric_cap=args.metric_cap or None,
            )
        )

        feats = _build_features(canonical)
        X, _ = prepare_matrix(feats)
        for k, vals in _k_selection(
            X, k_values=k_values, seed=args.seed, metric_cap=args.metric_cap or None
        ).items():
            k_rows.append({"dataset": name, "k": k, **vals})
        if not args.no_figures:
            # Keep only a small sample for plotting: holding full frames of
            # every dataset at once does not fit in RAM.
            plotted[name] = canonical.sample(
                min(_FIGURE_SAMPLE, len(canonical)), random_state=args.seed
            )
        del canonical, feats, X
        gc.collect()

    elapsed = time.perf_counter() - t0

    if args.figures_only:
        print("[bench] rendering figures only ...")
        cap = args.metric_cap or None
        _elbow_plot(plotted, args.figure_dir, args.seed, metric_cap=cap)
        _pca_scatter(plotted, args.figure_dir, args.seed, metric_cap=cap)
        _rfm_radar(plotted, args.figure_dir, args.seed, metric_cap=cap)
        print(f"Figures: {args.figure_dir}")
        return 0

    df = summarise_records(records)
    table = _to_paper_table(df)
    _write_all_formats(
        table,
        "benchmark_all_datasets",
        args.table_dir,
        caption="Cross-dataset clustering benchmark (one run per dataset and algorithm).",
        label="tab:benchmark-all-datasets",
    )
    _write_all_formats(
        table,
        "benchmark_combined",
        args.table_dir,
        caption="Cross-dataset clustering benchmark (alias of benchmark_all_datasets).",
        label="tab:benchmark-combined",
    )
    for ds in table["dataset"].unique():
        sub = table[table["dataset"] == ds]
        _write_all_formats(
            sub,
            f"benchmark_{ds}",
            args.table_dir,
            caption=f"Clustering benchmark on dataset {ds}.",
            label=f"tab:benchmark-{ds}",
        )

    # k-selection table (silhouette / WCSS per k) for every dataset.
    if k_rows:
        k_df = pd.DataFrame(k_rows)
        _write_all_formats(
            k_df.round(4),
            "k_selection",
            args.table_dir,
            caption="K-Means silhouette and WCSS as a function of k.",
            label="tab:k-selection",
        )

    if not args.no_figures:
        print("[bench] rendering figures ...")
        cap = args.metric_cap or None
        _comparison_bars(df, args.figure_dir)
        _elbow_plot(plotted, args.figure_dir, args.seed, metric_cap=cap)
        _pca_scatter(plotted, args.figure_dir, args.seed, metric_cap=cap)
        _rfm_radar(plotted, args.figure_dir, args.seed, metric_cap=cap)

    metadata = {
        "algorithms": list(algorithms),
        "k_values": list(k_values),
        "seed": args.seed,
        "dbscan_pca_components": args.dbscan_pca,
        "agglomerative_subsample_cap": _AGGLOMERATIVE_CAP,
        "metric_cap": args.metric_cap or None,
        "datasets": dataset_sizes,
        "extras": extras_info,
        "records": [r.to_dict() for r in records],
        "elapsed_seconds": elapsed,
        "libraries": _library_versions(),
    }
    args.table_dir.mkdir(parents=True, exist_ok=True)
    (args.table_dir / "benchmark_run.json").write_text(
        json.dumps(metadata, indent=2, default=str), encoding="utf-8"
    )

    print(f"[bench] done in {elapsed:.1f}s")
    print(table.to_string(index=False))
    print(f"\nTables : {args.table_dir}")
    if not args.no_figures:
        print(f"Figures: {args.figure_dir}")
    failures = df[df["status"] == "FAILED"]
    if len(failures):
        print(f"\n[bench] {len(failures)} algorithm run(s) FAILED; see benchmark_run.json")
    return 0


def _library_versions() -> dict[str, str]:
    libs = {}
    for mod in ("pandas", "numpy", "sklearn", "matplotlib"):
        try:
            m = __import__(mod)
            libs[mod] = str(getattr(m, "__version__", "unknown"))
        except Exception:  # noqa: BLE001
            libs[mod] = "unavailable"
    return libs


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
