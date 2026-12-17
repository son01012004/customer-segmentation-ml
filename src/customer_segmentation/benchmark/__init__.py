"""Cross-dataset benchmarking (paper experiment harness)."""

from customer_segmentation.benchmark.cross_dataset import (
    ALGORITHMS,
    BenchmarkRecord,
    build_customer_features,
    prepare_matrix,
    run_benchmark,
    summarise_records,
)

__all__ = [
    "ALGORITHMS",
    "BenchmarkRecord",
    "build_customer_features",
    "prepare_matrix",
    "run_benchmark",
    "summarise_records",
]
