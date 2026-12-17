"""Automated ingestion: connectors + scheduler for e-commerce data.

This package implements the data-collection layer of the information system:

- :mod:`connectors` -- pull transaction batches from a source (watch folder,
  mock e-commerce API) into a pandas DataFrame.
- :mod:`store` -- append-only Parquet lake with SHA-256 content addressing
  and duplicate rejection.
- :mod:`scheduler` -- periodic ingestion jobs (APScheduler-backed, with a
  dependency-free fallback timer).

The layer is deliberately small: it validates the schema, hashes every batch,
never stores the same batch twice, and records a JSONL audit trail.
"""

from customer_segmentation.ingestion.connectors import (
    Connector,
    MockApiConnector,
    WatchFolderConnector,
    build_connector,
)
from customer_segmentation.ingestion.scheduler import (
    IngestionScheduler,
    ScheduledJob,
)
from customer_segmentation.ingestion.store import IngestionResult, IngestionStore

__all__ = [
    "Connector",
    "MockApiConnector",
    "WatchFolderConnector",
    "build_connector",
    "IngestionStore",
    "IngestionResult",
    "IngestionScheduler",
    "ScheduledJob",
]
