"""In-process background job manager.

Jobs run on a small thread pool (no external broker) and their state is
persisted as ``<jobs_dir>/<job_id>/job.json`` so status survives a restart.
The API process is single-node by design; for multi-node deployments this
module would be swapped for a queue-backed implementation.
"""

from __future__ import annotations

import json
import os
import threading
import time
import traceback
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

__all__ = ["JobManager"]

_TERMINAL = {"SUCCEEDED", "FAILED"}


class JobManager:
    """Thread-pool job runner with JSON-persisted status."""

    def __init__(self, jobs_dir: Path, *, workers: int = 2) -> None:
        self.jobs_dir = Path(jobs_dir)
        self.jobs_dir.mkdir(parents=True, exist_ok=True)
        self._pool = ThreadPoolExecutor(max_workers=max(1, workers), thread_name_prefix="cs-job")
        self._lock = threading.Lock()

    # -- persistence -------------------------------------------------------
    def _path(self, job_id: str) -> Path:
        return self.jobs_dir / job_id / "job.json"

    def _write(self, status: dict[str, Any]) -> None:
        path = self._path(status["job_id"])
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(".json.tmp")
        tmp.write_text(json.dumps(status, indent=2), encoding="utf-8")
        os.replace(tmp, path)

    def get(self, job_id: str) -> dict[str, Any]:
        path = self._path(job_id)
        if not path.exists():
            raise KeyError(f"unknown job {job_id!r}")
        return json.loads(path.read_text(encoding="utf-8"))

    def list(self) -> list[dict[str, Any]]:
        out = []
        for path in sorted(self.jobs_dir.glob("*/job.json")):
            try:
                out.append(json.loads(path.read_text(encoding="utf-8")))
            except json.JSONDecodeError:
                continue
        return out

    # -- execution ---------------------------------------------------------
    def submit(
        self,
        job_id: str,
        *,
        dataset_id: str,
        work: Callable[[], dict[str, Any]],
    ) -> dict[str, Any]:
        """Queue ``work`` and return the initial QUEUED status.

        ``work`` must return ``{"run_id": ..., "progress": ...}``; its result is
        merged into the persisted status on success.
        """
        now = datetime.now(UTC).isoformat()
        status: dict[str, Any] = {
            "job_id": job_id,
            "dataset_id": dataset_id,
            "status": "QUEUED",
            "submitted_utc": now,
            "started_utc": None,
            "finished_utc": None,
            "run_id": None,
            "error": None,
            "progress": "queued",
        }
        with self._lock:
            self._write(status)
        self._pool.submit(self._run, status, work)
        return status

    def _run(self, status: dict[str, Any], work: Callable[[], dict[str, Any]]) -> None:
        status = dict(status)
        status.update(
            status="RUNNING", started_utc=datetime.now(UTC).isoformat(), progress="running"
        )
        with self._lock:
            self._write(status)
        try:
            outcome = work()
            status.update(
                status="SUCCEEDED",
                finished_utc=datetime.now(UTC).isoformat(),
                run_id=outcome.get("run_id"),
                progress=outcome.get("progress", "done"),
            )
        except Exception as exc:  # noqa: BLE001 - job failure must be recorded, not raised
            status.update(
                status="FAILED",
                finished_utc=datetime.now(UTC).isoformat(),
                error=f"{type(exc).__name__}: {exc}",
                progress="failed",
            )
            status["traceback"] = traceback.format_exc(limit=5)
        with self._lock:
            self._write(status)

    # -- lifecycle ---------------------------------------------------------
    def wait(self, job_id: str, *, timeout: float = 600.0, poll: float = 0.1) -> dict[str, Any]:
        """Block until the job reaches a terminal state (test/CLI helper)."""
        deadline = time.monotonic() + timeout
        while True:
            status = self.get(job_id)
            if status["status"] in _TERMINAL or time.monotonic() >= deadline:
                return status
            time.sleep(poll)

    def shutdown(self, *, wait: bool = True) -> None:
        self._pool.shutdown(wait=wait)
