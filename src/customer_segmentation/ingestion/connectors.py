"""Source connectors for automated ingestion.

A :class:`Connector` yields raw transaction batches as pandas DataFrames. Two
concrete connectors are provided:

``WatchFolderConnector``
    Scans a directory for new ``.csv`` / ``.xlsx`` / ``.parquet`` files and
    yields each one once (files already ingested are skipped by the store's
    SHA-256 deduplication, and by an in-memory seen-set within a run).

``MockApiConnector``
    Simulates a paginated e-commerce REST API. It serves JSON pages from a
    local directory (``<api_dir>/page_*.json``) or a callable provider, so the
    ingestion path is testable end-to-end without network access. A real HTTP
    implementation would only need to replace :meth:`_fetch_page`.
"""

from __future__ import annotations

import json
from abc import ABC, abstractmethod
from collections.abc import Callable, Iterator
from pathlib import Path
from typing import Any

import pandas as pd

__all__ = [
    "Connector",
    "ConnectorError",
    "MockApiConnector",
    "WatchFolderConnector",
    "build_connector",
]

_SUPPORTED_SUFFIXES = {".csv", ".xlsx", ".xls", ".parquet", ".json"}


class ConnectorError(RuntimeError):
    """Raised when a connector cannot read a source."""


class Connector(ABC):
    """Abstract source connector."""

    name: str = "connector"

    @abstractmethod
    def batches(self) -> Iterator[tuple[str, pd.DataFrame]]:
        """Yield ``(source_label, dataframe)`` pairs."""

    def __iter__(self) -> Iterator[tuple[str, pd.DataFrame]]:
        return self.batches()


class WatchFolderConnector(Connector):
    """Read every supported file in a directory (non-recursive by default)."""

    name = "watch_folder"

    def __init__(self, folder: str | Path, *, pattern: str = "*", recursive: bool = False) -> None:
        self.folder = Path(folder)
        self.pattern = pattern
        self.recursive = recursive
        self._seen: set[str] = set()

    def _files(self) -> list[Path]:
        if not self.folder.exists():
            return []
        globber = self.folder.rglob if self.recursive else self.folder.glob
        return sorted(
            p
            for p in globber(self.pattern)
            if p.is_file() and p.suffix.lower() in _SUPPORTED_SUFFIXES
        )

    def _read(self, path: Path) -> pd.DataFrame:
        suffix = path.suffix.lower()
        try:
            if suffix == ".csv":
                return pd.read_csv(path)
            if suffix in {".xlsx", ".xls"}:
                return pd.read_excel(path)
            if suffix == ".parquet":
                return pd.read_parquet(path)
            if suffix == ".json":
                return pd.read_json(path)
        except Exception as exc:  # noqa: BLE001 - wrap with context
            raise ConnectorError(f"failed to read {path}: {exc}") from exc
        raise ConnectorError(f"unsupported file type: {path}")

    def batches(self) -> Iterator[tuple[str, pd.DataFrame]]:
        for path in self._files():
            key = str(path.resolve())
            if key in self._seen:
                continue
            self._seen.add(key)
            yield path.name, self._read(path)


class MockApiConnector(Connector):
    """Paginated mock API.

    Parameters
    ----------
    api_dir : pathlib.Path or str or None
        Directory containing ``page_*.json`` files (each a list of records or
        a dict with a ``data`` key). Pages are served in sorted order.
    provider : callable or None
        Alternative to ``api_dir``: ``provider(page: int) -> list[dict] | None``.
        Returning ``None`` (or an empty list) stops pagination.
    page_size : int
        Records per page when the source page is larger (chunking).
    """

    name = "mock_api"

    def __init__(
        self,
        api_dir: str | Path | None = None,
        *,
        provider: Callable[[int], list[dict[str, Any]] | None] | None = None,
        page_size: int = 1000,
    ) -> None:
        if api_dir is None and provider is None:
            raise ConnectorError("MockApiConnector needs api_dir or provider.")
        self.api_dir = Path(api_dir) if api_dir is not None else None
        self.provider = provider
        self.page_size = int(page_size)

    def _pages(self) -> list[Path]:
        if self.api_dir is None or not self.api_dir.exists():
            return []
        return sorted(self.api_dir.glob("page_*.json"))

    def _fetch_page(self, page_index: int) -> list[dict[str, Any]] | None:
        if self.provider is not None:
            return self.provider(page_index)
        pages = self._pages()
        if page_index >= len(pages):
            return None
        payload = json.loads(pages[page_index].read_text(encoding="utf-8"))
        if isinstance(payload, dict):
            payload = payload.get("data", [])
        if not isinstance(payload, list):
            raise ConnectorError(f"page {page_index} is not a list of records.")
        return payload

    def batches(self) -> Iterator[tuple[str, pd.DataFrame]]:
        page_index = 0
        while True:
            records = self._fetch_page(page_index)
            if not records:
                break
            for start in range(0, len(records), self.page_size):
                chunk = records[start : start + self.page_size]
                yield f"page_{page_index:04d}_{start:06d}", pd.DataFrame(chunk)
            page_index += 1


def build_connector(kind: str, **kwargs: Any) -> Connector:
    """Factory for connectors: ``"watch_folder"`` or ``"mock_api"``."""
    if kind == "watch_folder":
        return WatchFolderConnector(**kwargs)
    if kind == "mock_api":
        return MockApiConnector(**kwargs)
    raise ConnectorError(f"unknown connector kind {kind!r}; expected 'watch_folder' or 'mock_api'.")
