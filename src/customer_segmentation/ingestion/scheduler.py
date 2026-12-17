"""Periodic ingestion scheduler.

Wraps APScheduler (BackgroundScheduler) when available, and falls back to a
minimal thread-based timer otherwise, so the information system can schedule
ingestion jobs without a hard dependency.

A :class:`ScheduledJob` binds a connector + store + interval. Enabling a job
runs it immediately (``run_now``) and then every ``interval_seconds``.

The scheduler keeps an in-memory registry of jobs and their last result; it is
not a distributed scheduler (single-process, suitable for the dashboard
backend).
"""

from __future__ import annotations

import contextlib
import threading
import time
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any

from customer_segmentation.ingestion.connectors import Connector
from customer_segmentation.ingestion.store import IngestionResult, IngestionStore

__all__ = ["ScheduledJob", "IngestionScheduler", "APScheduler_AVAILABLE"]

try:  # pragma: no cover - import availability only
    from apscheduler.schedulers.background import BackgroundScheduler

    APScheduler_AVAILABLE = True
except Exception:  # noqa: BLE001
    BackgroundScheduler = None  # type: ignore[assignment]
    APScheduler_AVAILABLE = False


@dataclass
class ScheduledJob:
    """One scheduled ingestion job."""

    job_id: str
    connector: Connector
    store: IngestionStore
    interval_seconds: float = 3600.0
    enabled: bool = False
    last_run_utc: str | None = None
    last_results: list[IngestionResult] = field(default_factory=list)
    run_count: int = 0

    def run_once(self) -> list[IngestionResult]:
        """Pull every available batch from the connector into the store."""
        results: list[IngestionResult] = []
        for source, df in self.connector.batches():
            results.append(self.store.ingest(df, source=f"{self.job_id}:{source}"))
        self.last_results = results
        self.run_count += 1
        self.last_run_utc = datetime.now(UTC).isoformat()
        return results

    def summary(self) -> dict[str, Any]:
        stored = sum(1 for r in self.last_results if r.stored)
        dup = sum(1 for r in self.last_results if r.duplicate)
        err = sum(1 for r in self.last_results if not r.ok)
        return {
            "job_id": self.job_id,
            "enabled": self.enabled,
            "interval_seconds": self.interval_seconds,
            "run_count": self.run_count,
            "last_run_utc": self.last_run_utc,
            "last_batches": len(self.last_results),
            "last_stored": stored,
            "last_duplicates": dup,
            "last_errors": err,
        }


class IngestionScheduler:
    """Thread-safe registry + timer for scheduled ingestion jobs."""

    def __init__(self, *, use_apscheduler: bool = True) -> None:
        self.use_apscheduler = bool(use_apscheduler and APScheduler_AVAILABLE)
        self._jobs: dict[str, ScheduledJob] = {}
        self._lock = threading.RLock()
        self._timers: dict[str, threading.Timer] = {}
        self._stopped = False
        self._backend = "apscheduler"
        if self.use_apscheduler:
            self._scheduler = BackgroundScheduler(daemon=True)  # type: ignore[misc]
            self._scheduler.start()
        else:
            self._backend = "thread"
            self._scheduler = None

    @property
    def backend(self) -> str:
        """Backend actually in use: ``"apscheduler"`` or ``"thread"``."""
        return self._backend

    # -- registry ----------------------------------------------------------
    def add_job(self, job: ScheduledJob) -> ScheduledJob:
        with self._lock:
            self._jobs[job.job_id] = job
        return job

    def get_job(self, job_id: str) -> ScheduledJob | None:
        return self._jobs.get(job_id)

    def list_jobs(self) -> list[dict[str, Any]]:
        with self._lock:
            return [j.summary() for j in self._jobs.values()]

    # -- control -----------------------------------------------------------
    def enable(self, job_id: str) -> dict[str, Any]:
        """Enable (or re-schedule) a job and run it immediately."""
        job = self._require(job_id)
        job.enabled = True
        job.run_once()
        self._schedule(job)
        return job.summary()

    def disable(self, job_id: str) -> dict[str, Any]:
        job = self._require(job_id)
        job.enabled = False
        timer = self._timers.pop(job_id, None)
        if timer is not None:
            timer.cancel()
        if self.use_apscheduler and self._scheduler is not None:
            with contextlib.suppress(Exception):  # job may not exist
                self._scheduler.remove_job(job_id)
        return job.summary()

    def run_now(self, job_id: str) -> dict[str, Any]:
        job = self._require(job_id)
        job.run_once()
        return job.summary()

    def _require(self, job_id: str) -> ScheduledJob:
        job = self._jobs.get(job_id)
        if job is None:
            raise KeyError(f"unknown job {job_id!r}")
        return job

    def _schedule(self, job: ScheduledJob) -> None:
        if self.use_apscheduler and self._scheduler is not None:
            with contextlib.suppress(Exception):
                self._scheduler.remove_job(job.job_id)
            self._scheduler.add_job(
                job.run_once,
                "interval",
                seconds=job.interval_seconds,
                id=job.job_id,
                max_instances=1,
                coalesce=True,
            )
            return
        # Thread fallback: re-arm a timer after each run.
        prev = self._timers.pop(job.job_id, None)
        if prev is not None:
            prev.cancel()

        def _tick() -> None:
            if self._stopped or not job.enabled:
                return
            try:
                job.run_once()
            finally:
                if not self._stopped and job.enabled:
                    timer = threading.Timer(job.interval_seconds, _tick)
                    timer.daemon = True
                    self._timers[job.job_id] = timer
                    timer.start()

        timer = threading.Timer(job.interval_seconds, _tick)
        timer.daemon = True
        self._timers[job.job_id] = timer
        timer.start()

    def stop(self, *, wait: bool = False) -> None:
        """Stop every timer / scheduler."""
        self._stopped = True
        with self._lock:
            for job in self._jobs.values():
                job.enabled = False
            for timer in self._timers.values():
                timer.cancel()
            self._timers.clear()
        if self.use_apscheduler and self._scheduler is not None:
            with contextlib.suppress(Exception):
                self._scheduler.shutdown(wait=wait)

    def wait_until(self, predicate, *, timeout: float = 10.0, poll: float = 0.05) -> bool:
        """Poll ``predicate`` until true or timeout (test helper)."""
        deadline = time.time() + timeout
        while time.time() < deadline:
            if predicate():
                return True
            time.sleep(poll)
        return bool(predicate())
