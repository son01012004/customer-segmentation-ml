"""Dataset upload handling: read, validate, canonicalise, persist.

The uploaded file is parsed into a pandas DataFrame, run through
:class:`customer_segmentation.data.schema_mapper.SchemaMapper` (explicit
``column_mapping`` wins, alias detection otherwise), validated, and stored as
Parquet next to its metadata. The original bytes are kept for reproducibility
and hashed with SHA-256.
"""

from __future__ import annotations

import hashlib
import io
import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pandas as pd

from customer_segmentation.data.schema import RAW_TRANSACTION_COLUMNS
from customer_segmentation.data.schema_mapper import SchemaMapper

__all__ = ["SUPPORTED_SUFFIXES", "load_upload", "persist_dataset"]

SUPPORTED_SUFFIXES = {".csv", ".xlsx", ".xls", ".parquet", ".json"}


class UploadError(ValueError):
    """Raised when an uploaded file cannot be parsed."""


def load_upload(filename: str, content: bytes) -> pd.DataFrame:
    """Parse uploaded bytes by file extension."""
    suffix = Path(filename).suffix.lower()
    if suffix not in SUPPORTED_SUFFIXES:
        raise UploadError(
            f"unsupported file type {suffix!r}; expected {sorted(SUPPORTED_SUFFIXES)}"
        )
    buffer = io.BytesIO(content)
    try:
        if suffix == ".csv":
            return pd.read_csv(buffer)
        if suffix in {".xlsx", ".xls"}:
            return pd.read_excel(buffer)
        if suffix == ".parquet":
            return pd.read_parquet(buffer)
        return pd.read_json(buffer)
    except Exception as exc:  # noqa: BLE001 - wrap parser errors with context
        raise UploadError(f"failed to parse {filename}: {exc}") from exc


def persist_dataset(
    *,
    dataset_dir: Path,
    filename: str,
    content: bytes,
    df: pd.DataFrame,
    column_mapping: dict[str, str | None] | None,
) -> dict[str, Any]:
    """Map to the canonical schema, write files, and return the metadata dict."""
    dataset_dir.mkdir(parents=True, exist_ok=True)

    mapper = SchemaMapper(mapping=column_mapping or {})
    # Strict mapping: reject frames that cannot provide the required canonical
    # columns (Quantity / InvoiceDate / ...) instead of persisting NA columns.
    canonical, report = mapper.map_dataframe(df, strict=True)

    raw_path = dataset_dir / f"raw{Path(filename).suffix.lower()}"
    raw_path.write_bytes(content)
    parquet_path = dataset_dir / "canonical.parquet"
    canonical.to_parquet(parquet_path, index=False)

    mapping_path = dataset_dir / "column_mapping.json"
    mapping_path.write_text(json.dumps(column_mapping or {}, indent=2), encoding="utf-8")

    return {
        "filename": filename,
        "sha256": hashlib.sha256(content).hexdigest(),
        "canonical_sha256": hashlib.sha256(parquet_path.read_bytes()).hexdigest(),
        "rows": int(len(canonical)),
        "columns": int(canonical.shape[1]),
        "source_rows": int(len(df)),
        "source_columns": int(df.shape[1]),
        "mapping_source": "explicit" if column_mapping else "alias",
        "resolved_mapping": dict(getattr(report, "resolved", {}) or {}),
        "derived_fields": dict(getattr(report, "derived", {}) or {}),
        "unmapped_canonical": sorted(
            set(RAW_TRANSACTION_COLUMNS)
            - set(getattr(report, "resolved", {}) or {})
            - set(getattr(report, "derived", {}) or {})
        ),
        "warnings": [],
        "raw_path": str(raw_path.name),
        "canonical_parquet": str(parquet_path.name),
        "column_mapping": column_mapping or {},
        "created_utc": datetime.now(UTC).isoformat(),
    }
