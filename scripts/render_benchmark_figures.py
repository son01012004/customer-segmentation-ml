#!/usr/bin/env python3
"""Render the paper figures from an existing benchmark table.

The full benchmark run writes ``reports/paper_tables/benchmark_all_datasets.csv``
before rendering figures. If figure rendering was interrupted, this script
re-renders them without re-running the (long) benchmark:

- ``comparison_bars``  -- from the benchmark CSV (no dataset loading).
- ``elbow_silhouette`` / ``pca_clusters`` / ``rfm_radar`` -- from a fixed
  sample of each dataset (loaded one dataset at a time to keep memory flat).

Usage::

    python scripts/render_benchmark_figures.py
    python scripts/render_benchmark_figures.py --dataset vn_marketplace --dataset olist
"""

from __future__ import annotations

import argparse
import gc
import importlib.util
import sys
from pathlib import Path

import pandas as pd

_REPO_ROOT = Path(__file__).resolve().parents[1]
_SCRIPT = _REPO_ROOT / "scripts" / "run_cross_dataset_benchmark.py"


def _load_bench_module():
    spec = importlib.util.spec_from_file_location("bench_cli", _SCRIPT)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="Render benchmark paper figures.")
    p.add_argument(
        "--dataset",
        action="append",
        default=None,
        metavar="NAME[=LIMIT]",
        help="Dataset for the scatter/radar/elbow figures. Repeatable. Default: all.",
    )
    p.add_argument(
        "--table-dir",
        type=Path,
        default=_REPO_ROOT / "reports" / "paper_tables",
    )
    p.add_argument(
        "--figure-dir",
        type=Path,
        default=_REPO_ROOT / "reports" / "paper_figures",
    )
    p.add_argument("--seed", type=int, default=42)
    p.add_argument(
        "--which",
        default="all",
        help="Comma-separated figure names: comparison_bars,elbow,pca,radar (default all).",
    )
    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    bench = _load_bench_module()
    wanted = {w.strip() for w in args.which.split(",") if w.strip()} | {"all"}

    table_path = args.table_dir / "benchmark_all_datasets.csv"
    if table_path.exists() and {"all", "comparison_bars"} & wanted:
        df = pd.read_csv(table_path)
        print("[fig] comparison_bars ...")
        bench._comparison_bars(df, args.figure_dir)

    needs_data = wanted & {"all", "elbow", "pca", "radar"}
    if not needs_data:
        print("[fig] done")
        return 0

    specs = bench._parse_dataset_args(args.dataset)
    sampled: dict[str, pd.DataFrame] = {}
    for name, limit in specs:
        if name not in bench._LOADERS:
            print(f"error: unknown dataset {name!r}", file=sys.stderr)
            return 2
        print(f"[fig] sampling {name} ...")
        raw, _extras = bench._LOADERS[name](limit)
        canonical, _report = bench.SchemaMapper().map_dataframe(raw, strict=False)
        del raw
        sampled[name] = canonical.sample(
            min(bench._FIGURE_SAMPLE, len(canonical)), random_state=args.seed
        )
        del canonical
        gc.collect()

    if {"all", "elbow"} & wanted:
        print("[fig] elbow_silhouette ...")
        bench._elbow_plot(sampled, args.figure_dir, args.seed)
    if {"all", "pca"} & wanted:
        print("[fig] pca_clusters ...")
        bench._pca_scatter(sampled, args.figure_dir, args.seed)
    if {"all", "radar"} & wanted:
        print("[fig] rfm_radar ...")
        bench._rfm_radar(sampled, args.figure_dir, args.seed)
    print("[fig] done")
    return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
