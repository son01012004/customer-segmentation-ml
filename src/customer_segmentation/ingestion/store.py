"""Append-only Parquet ingestion store with SHA-256 deduplication.

Layout of the lake::

    <root>/
        _index.json            # batch_id -> metadata (append-only map)
        audit.jsonl            # one JSON line per ingest attempt
        batches/
            <sha256>/data.parquet

Each incoming DataFrame is:
1. validated against the canonical transaction schema (via SchemaMapper,
   using the configured column mapping),
2. serialised deterministically and hashed (SHA-256 of the Parquet bytes),
3. rejected if the hash already exists (idempotent ingestion),
4. otherwise written under ``batches/<sha256>/data.parquet`` and indexed.

The store never overwrites or deletes a batch.
"""

from __future__ import annotations

import hashlib
import io
import json
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pandas as pd

from customer_segmentation.data.schema_mapper import SchemaMapper

__all__ = ["IngestionStore", "IngestionResult"]


@dataclass(frozen=True)
class IngestionResult:
    """Outcome of ingesting one batch."""

    source: str
    rows: int
    columns: int
    sha256: str
    stored: bool
    duplicate: bool
    batch_path: str | None
    error: str | None = None

    @property
    def ok(self) -> bool:
        return self.error is None

    def to_dict(self) -> dict[str, Any]:
        return {
            "source": self.source,
            "rows": self.rows,
            "columns": self.columns,
            "sha256": self.sha256,
            "stored": self.stored,
            "duplicate": self.duplicate,
            "batch_path": self.batch_path,
            "error": self.error,
        }


class IngestionStore:
    """Content-addressed Parquet lake."""

    def __init__(
        self,
        root: str | Path,
        *,
        mapper: SchemaMapper | None = None,
        strict_schema: bool = False,
    ) -> None:
        self.root = Path(root)
        self.batches_dir = self.root / "batches"
        self.index_path = self.root / "_index.json"
        self.audit_path = self.root / "audit.jsonl"
        self.mapper = mapper if mapper is not None else SchemaMapper()
        self.strict_schema = strict_schema
        self.batches_dir.mkdir(parents=True, exist_ok=True)

    # -- index -------------------------------------------------------------
    def _load_index(self) -> dict[str, Any]:
        if not self.index_path.exists():
            return {}
        try:
            return json.loads(self.index_path.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            # A corrupt index must not silently lose data: surface it.
            raise

    def _save_index(self, index: dict[str, Any]) -> None:
        tmp = self.index_path.with_suffix(".json.tmp")
        tmp.write_text(json.dumps(index, indent=2, sort_keys=True), encoding="utf-8")
        tmp.replace(self.index_path)

    def _audit(self, record: dict[str, Any]) -> None:
        line = json.dumps({**record, "ts": datetime.now(UTC).isoformat()}, sort_keys=True)
        with self.audit_path.open("a", encoding="utf-8") as fh:
            fh.write(line + "\n")

    # -- ingest ------------------------------------------------------------
    @staticmethod
    def _hash_frame(df: pd.DataFrame) -> tuple[str, bytes]:
        buffer = io.BytesIO()
        df.to_parquet(buffer, index=False, engine="pyarrow")
        payload = buffer.getvalue()
        return hashlib.sha256(payload).hexdigest(), payload

    def ingest(self, df: pd.DataFrame, *, source: str = "unknown") -> IngestionResult:
        """Validate, hash and store one batch (idempotent)."""
        if not isinstance(df, pd.DataFrame):
            raise TypeError(f"expected DataFrame; got {type(df).__name__}")
        try:
            canonical, _report = self.mapper.map_dataframe(df, strict=self.strict_schema)
        except Exception as exc:  # noqa: BLE001 - record, do not crash ingestion
            result = IngestionResult(
                source=source,
                rows=len(df),
                columns=df.shape[1],
                sha256="",
                stored=False,
                duplicate=False,
                batch_path=None,
                error=f"schema mapping failed: {exc}",
            )
            self._audit(result.to_dict())
            return result

        sha, payload = self._hash_frame(canonical)
        index = self._load_index()
        if sha in index:
            result = IngestionResult(
                source=source,
                rows=len(canonical),
                columns=canonical.shape[1],
                sha256=sha,
                stored=False,
                duplicate=True,
                batch_path=index[sha]["path"],
            )
            self._audit(result.to_dict())
            return result

        batch_dir = self.batches_dir / sha
        batch_dir.mkdir(parents=True, exist_ok=True)
        data_path = batch_dir / "data.parquet"
        data_path.write_bytes(payload)

        index[sha] = {
            "path": str(data_path.relative_to(self.root)),
            "source": source,
            "rows": int(len(canonical)),
            "columns": int(canonical.shape[1]),
            "ingested_utc": datetime.now(UTC).isoformat(),
        }
        self._save_index(index)
        result = IngestionResult(
            source=source,
            rows=len(canonical),
            columns=canonical.shape[1],
            sha256=sha,
            stored=True,
            duplicate=False,
            batch_path=index[sha]["path"],
        )
        self._audit(result.to_dict())
        return result

    # -- read --------------------------------------------------------------
    def list_batches(self) -> list[dict[str, Any]]:
        index = self._load_index()
        return [{"sha256": sha, **meta} for sha, meta in sorted(index.items())]

    def load_batch(self, sha256: str) -> pd.DataFrame:
        index = self._load_index()
        if sha256 not in index:
            raise KeyError(f"unknown batch {sha256!r}")
        return pd.read_parquet(self.root / index[sha256]["path"])

    def load_all(self) -> pd.DataFrame:
        """Concatenate every stored batch (empty frame if none)."""
        frames = [self.load_batch(b["sha256"]) for b in self.list_batches()]
        if not frames:
            return pd.DataFrame()
        return pd.concat(frames, ignore_index=True)

    def count_batches(self) -> int:
        return len(self._load_index())
