"""Persistent metadata stores for datasets and runs (JSON files on disk).

The backend keeps human-inspectable JSON metadata next to the uploaded files
instead of a database: one ``meta.json`` per dataset and one ``result.json``
per run. Writes are atomic (temp file + ``os.replace``) so a crash cannot
leave a half-written record.
"""

from __future__ import annotations

import json
import os
import re
from pathlib import Path
from typing import Any

__all__ = ["DatasetStore", "ResultStore", "new_id", "safe_slug"]

_ID_RE = re.compile(r"^[A-Za-z0-9_-]{1,80}$")


def new_id(prefix: str, *, when: str) -> str:
    """Deterministic-looking unique id: ``<prefix>_<compact timestamp>_<rand>``."""
    compact = re.sub(r"[^0-9]", "", when)[:14]
    rand = os.urandom(3).hex()
    return f"{prefix}_{compact}_{rand}"


def safe_slug(name: str) -> str:
    """Lower-case, dash-separated slug safe for a directory name."""
    slug = re.sub(r"[^a-zA-Z0-9]+", "-", name).strip("-").lower()
    return slug[:60] or "dataset"


def _check_id(value: str) -> str:
    if not _ID_RE.match(value):
        raise ValueError(f"invalid id {value!r}")
    return value


def _atomic_write_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    os.replace(tmp, path)


class DatasetStore:
    """Dataset metadata under ``<datasets_dir>/<dataset_id>/meta.json``."""

    def __init__(self, root: Path) -> None:
        self.root = Path(root)

    def dataset_dir(self, dataset_id: str) -> Path:
        return self.root / _check_id(dataset_id)

    def save(self, dataset_id: str, meta: dict[str, Any]) -> Path:
        path = self.dataset_dir(dataset_id) / "meta.json"
        _atomic_write_json(path, meta)
        return path

    def load(self, dataset_id: str) -> dict[str, Any]:
        path = self.dataset_dir(dataset_id) / "meta.json"
        if not path.exists():
            raise KeyError(f"unknown dataset {dataset_id!r}")
        return json.loads(path.read_text(encoding="utf-8"))

    def exists(self, dataset_id: str) -> bool:
        return (self.dataset_dir(dataset_id) / "meta.json").exists()

    def list(self) -> list[dict[str, Any]]:
        if not self.root.exists():
            return []
        out = []
        for meta in sorted(self.root.glob("*/meta.json")):
            try:
                out.append(json.loads(meta.read_text(encoding="utf-8")))
            except json.JSONDecodeError:
                continue
        return out


class ResultStore:
    """Run results under ``<results_dir>/<run_id>/result.json``."""

    def __init__(self, root: Path) -> None:
        self.root = Path(root)

    def run_dir(self, run_id: str) -> Path:
        return self.root / _check_id(run_id)

    def save(self, run_id: str, payload: dict[str, Any]) -> Path:
        path = self.run_dir(run_id) / "result.json"
        _atomic_write_json(path, payload)
        return path

    def load(self, run_id: str) -> dict[str, Any]:
        path = self.run_dir(run_id) / "result.json"
        if not path.exists():
            raise KeyError(f"unknown run {run_id!r}")
        return json.loads(path.read_text(encoding="utf-8"))

    def list(self) -> list[dict[str, Any]]:
        if not self.root.exists():
            return []
        out = []
        for result in sorted(self.root.glob("*/result.json")):
            try:
                data = json.loads(result.read_text(encoding="utf-8"))
            except json.JSONDecodeError:
                continue
            out.append(
                {
                    "run_id": data.get("run_id"),
                    "dataset_id": data.get("dataset_id"),
                    "created_utc": data.get("created_utc"),
                    "chosen_k": data.get("chosen_k"),
                }
            )
        return out
