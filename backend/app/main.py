"""FastAPI application: REST API for the segmentation information system.

Every endpoint except ``/api/health`` and ``/api/auth/*`` requires a bearer
token. Write operations require the ``admin`` role; ``marketer`` users can
only read.

Endpoints
---------
GET  /api/health
POST /api/auth/login                OAuth2 form login -> JWT
POST /api/auth/login/json           JSON login -> JWT
GET  /api/auth/me                   current user profile
POST /api/datasets/upload            [admin] upload CSV/Parquet/XLSX/JSON + column_mapping
GET  /api/datasets                   list uploaded datasets
POST /api/jobs/run                   [admin] start an async clustering + marketing job
GET  /api/jobs/{job_id}              job status
GET  /api/results/{run_id}           full run result (metrics, segments, marketing)
GET  /api/results/{run_id}/export    customer/campaign list export (csv utf-8-sig | xlsx)
GET  /api/results                    list runs
GET  /api/runs/compare               compare two runs (metrics, shares, drift)
GET  /api/audit-logs                 [admin] activity trail
POST /api/ingestion/schedule         [admin] enable/disable the automated ingestion job
GET  /api/ingestion/status           scheduler job summaries
"""

from __future__ import annotations

import json
import shutil
from contextlib import asynccontextmanager
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pandas as pd
from fastapi import Depends, FastAPI, File, Form, HTTPException, Query, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app import __version__
from backend.app.audit import record_event
from backend.app.auth import get_current_user, require_admin
from backend.app.auth.router import router as auth_router
from backend.app.compare import compare_runs
from backend.app.datasets import UploadError, load_upload, persist_dataset
from backend.app.db import repository as repo
from backend.app.db.models import Dataset, Job, User
from backend.app.db.session import get_db, init_engine, session_scope
from backend.app.export import ExportFormat, build_export, export_filename, filter_segments
from backend.app.jobs import JobManager
from backend.app.pipeline import build_result_payload
from backend.app.schemas import (
    DatasetUploadResponse,
    HealthResponse,
    IngestionScheduleRequest,
    IngestionScheduleResponse,
    JobRunRequest,
    JobStatus,
    RunResult,
)
from backend.app.settings import get_settings
from backend.app.store import DatasetStore, ResultStore, new_id, safe_slug

__all__ = ["app", "create_app"]


def _now() -> str:
    return datetime.now(UTC).isoformat()


require_user = get_current_user


def _bootstrap_database() -> None:
    """Bind the engine to settings and create tables when missing.

    Inside Docker ``alembic upgrade head`` already ran; ``create_all`` is a
    no-op then. For local dev / tests it guarantees the schema exists.
    """
    from backend.app.db.base import Base

    settings = get_settings()
    engine = init_engine(settings.resolved_database_url)
    Base.metadata.create_all(bind=engine)


def create_app() -> FastAPI:
    """Build the FastAPI app (factory so tests can isolate state)."""

    @asynccontextmanager
    async def lifespan(app: FastAPI):  # noqa: ANN202 - context manager
        settings = get_settings()
        app.state.settings = settings
        app.state.datasets = DatasetStore(settings.datasets_dir)
        app.state.results = ResultStore(settings.results_dir)
        app.state.jobs = JobManager(settings.jobs_dir, workers=settings.job_workers)
        app.state.scheduler = _build_scheduler(settings)
        _bootstrap_database()
        yield
        app.state.jobs.shutdown(wait=False)
        app.state.scheduler.stop(wait=False)

    app = FastAPI(
        title="Customer Segmentation API",
        description="Upload e-commerce transactions, run clustering, get segments + marketing briefs.",
        version=__version__,
        lifespan=lifespan,
    )
    settings = get_settings()
    app.add_middleware(
        CORSMiddleware,
        allow_origins=list(settings.cors_origins),
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.include_router(auth_router)

    # -- health -------------------------------------------------------------
    @app.get("/api/health", response_model=HealthResponse)
    def health() -> HealthResponse:
        return HealthResponse(version=__version__)

    # -- datasets -----------------------------------------------------------
    @app.post("/api/datasets/upload", response_model=DatasetUploadResponse)
    async def upload_dataset(
        file: UploadFile = File(...),
        column_mapping: str | None = Form(default=None),
        user: User = Depends(require_admin),
        db: Session = Depends(get_db),
    ) -> DatasetUploadResponse:
        settings = app.state.settings
        content = await file.read()
        if not content:
            raise HTTPException(400, "empty upload")
        if len(content) > settings.max_upload_mb * 1024 * 1024:
            raise HTTPException(413, f"upload exceeds {settings.max_upload_mb} MB")
        mapping: dict[str, str | None] | None = None
        if column_mapping:
            try:
                mapping = json.loads(column_mapping)
            except json.JSONDecodeError as exc:
                raise HTTPException(422, f"column_mapping is not valid JSON: {exc}") from exc
            if not isinstance(mapping, dict):
                raise HTTPException(422, "column_mapping must be a JSON object")

        filename = file.filename or "upload.csv"
        try:
            df = load_upload(filename, content)
        except UploadError as exc:
            raise HTTPException(422, str(exc)) from exc

        dataset_id = new_id("ds", when=_now()) + "_" + safe_slug(Path(filename).stem)[:12]
        dataset_dir = app.state.datasets.dataset_dir(dataset_id)
        try:
            meta = persist_dataset(
                dataset_dir=dataset_dir,
                filename=filename,
                content=content,
                df=df,
                column_mapping=mapping,
            )
        except Exception as exc:  # noqa: BLE001 - mapping errors are client errors
            raise HTTPException(400, f"schema mapping failed: {exc}") from exc

        meta.update(dataset_id=dataset_id, created_utc=_now())
        app.state.datasets.save(dataset_id, meta)
        db_dataset = repo.create_dataset(
            db,
            name=filename,
            source_type="upload",
            file_path=str(dataset_dir / meta["canonical_parquet"]),
            sha256=meta.get("sha256"),
            column_mapping=mapping,
            row_count=int(meta.get("rows") or 0),
            created_by=user.id,
        )
        db.commit()
        # Persist the DB primary key next to the file metadata so jobs and
        # deletes can link file-based artefacts to their DB rows (BUG-04).
        meta["dataset_pk"] = db_dataset.id
        app.state.datasets.save(dataset_id, meta)
        record_event(
            "UPLOAD_DATASET",
            user=user,
            target_type="dataset",
            target_id=dataset_id,
            details={
                "filename": filename,
                "rows": int(meta.get("rows") or 0),
                "sha256": meta.get("sha256"),
            },
        )
        return DatasetUploadResponse(**{k: meta[k] for k in DatasetUploadResponse.model_fields})

    @app.get("/api/datasets")
    def list_datasets(user: User = Depends(require_user)) -> list[dict[str, Any]]:
        return app.state.datasets.list()

    @app.delete("/api/datasets/{dataset_id}", status_code=204)
    def delete_dataset(dataset_id: str, user: User = Depends(require_admin)) -> None:
        """Delete a dataset, its dependants and every related artefact (BUG-04).

        Order: DB rows (campaigns -> segments -> metrics -> runs -> jobs ->
        dataset) by foreign key, then run result JSONs, then job status JSONs,
        then the dataset directory on disk.
        """
        datasets: DatasetStore = app.state.datasets
        if not datasets.exists(dataset_id):
            raise HTTPException(404, f"unknown dataset {dataset_id!r}")

        meta = datasets.load(dataset_id)
        with session_scope() as db:
            dataset_pk = meta.get("dataset_pk")
            if dataset_pk is None:
                row = db.scalar(select(Dataset).where(Dataset.file_path.like(f"%{dataset_id}%")))
                dataset_pk = row.id if row is not None else None
            outcome = (
                repo.delete_dataset_cascade(db, int(dataset_pk))
                if dataset_pk is not None
                else {"run_refs": [], "result_paths": [], "job_refs": []}
            )

        results: ResultStore = app.state.results
        for run_ref in outcome["run_refs"]:
            shutil.rmtree(results.run_dir(run_ref), ignore_errors=True)
        jobs: JobManager = app.state.jobs
        for job_ref in outcome["job_refs"]:
            shutil.rmtree(jobs.jobs_dir / job_ref, ignore_errors=True)
        shutil.rmtree(datasets.dataset_dir(dataset_id), ignore_errors=True)
        record_event(
            "DELETE_DATASET",
            user=user,
            target_type="dataset",
            target_id=dataset_id,
            details={"deleted": outcome.get("deleted", {}), "runs": outcome["run_refs"]},
        )

    # -- jobs ---------------------------------------------------------------
    @app.post("/api/jobs/run", response_model=JobStatus, status_code=202)
    def run_job(
        request: JobRunRequest,
        user: User = Depends(require_admin),
        db: Session = Depends(get_db),
    ) -> JobStatus:
        datasets: DatasetStore = app.state.datasets
        if not datasets.exists(request.dataset_id):
            raise HTTPException(404, f"unknown dataset {request.dataset_id!r}")
        meta = datasets.load(request.dataset_id)
        parquet = datasets.dataset_dir(request.dataset_id) / meta["canonical_parquet"]
        if not parquet.exists():
            raise HTTPException(410, "dataset payload missing on disk")

        job_id = new_id("job", when=_now())
        run_id = new_id("run", when=_now())

        with session_scope() as db:
            # Link the job to the real dataset row (never None): this is what
            # lets a dataset delete cascade to its jobs/runs (BUG-04).
            dataset_pk = meta.get("dataset_pk")
            if dataset_pk is None:
                row = db.scalar(
                    select(Dataset).where(Dataset.file_path.like(f"%{request.dataset_id}%"))
                )
                dataset_pk = row.id if row is not None else None
            db_job = repo.create_job(
                db,
                job_ref=job_id,
                dataset_id=int(dataset_pk) if dataset_pk is not None else None,
                created_by=user.id,
                status="PENDING",
            )
            db_job_id = db_job.id

        def work() -> dict[str, Any]:
            raw = pd.read_parquet(parquet)
            payload = build_result_payload(
                run_id=run_id,
                dataset_id=request.dataset_id,
                dataset_name=meta["filename"],
                raw=raw,
                algorithms=request.algorithms,
                k_values=request.k_values,
                total_budget=request.total_budget,
                seed=request.seed,
            )
            app.state.results.save(run_id, payload)
            with session_scope() as db:
                db_job = db.get(Job, db_job_id)
                if db_job is not None:
                    repo.update_job_status(db, db_job, status="SUCCEEDED", finished=True)
                repo.persist_run_result(
                    db,
                    run_ref=run_id,
                    job=db_job,
                    dataset_id=int(dataset_pk) if dataset_pk is not None else None,
                    dataset_name=meta["filename"],
                    chosen_k=int(payload.get("chosen_k") or 0),
                    result_path=str(app.state.results.run_dir(run_id) / "result.json"),
                    algorithms=list(payload.get("algorithms") or []),
                    segments=list(payload.get("segments") or []),
                )
                repo.log_audit_event(
                    db,
                    action="RUN_JOB",
                    user_id=user.id,
                    username=user.username,
                    target_type="run",
                    target_id=run_id,
                    details={
                        "dataset_id": request.dataset_id,
                        "job_id": job_id,
                        "chosen_k": int(payload.get("chosen_k") or 0),
                    },
                )
            return {"run_id": run_id, "progress": "result persisted"}

        try:
            status = app.state.jobs.submit(job_id, dataset_id=request.dataset_id, work=work)
        except Exception as exc:
            with session_scope() as db:
                db_job = db.get(Job, db_job_id)
                if db_job is not None:
                    repo.update_job_status(
                        db, db_job, status="FAILED", error_message=str(exc), finished=True
                    )
                repo.log_audit_event(
                    db,
                    action="JOB_FAILED",
                    user_id=user.id,
                    username=user.username,
                    target_type="job",
                    target_id=job_id,
                    details={"dataset_id": request.dataset_id, "error": str(exc)},
                )
            raise
        return JobStatus(**{k: status[k] for k in JobStatus.model_fields})

    @app.get("/api/jobs/{job_id}", response_model=JobStatus)
    def job_status(job_id: str, user: User = Depends(require_user)) -> JobStatus:
        try:
            status = app.state.jobs.get(job_id)
        except KeyError as exc:
            raise HTTPException(404, str(exc)) from exc
        return JobStatus(**{k: status.get(k) for k in JobStatus.model_fields})

    @app.get("/api/jobs")
    def list_jobs(user: User = Depends(require_user)) -> list[dict[str, Any]]:
        return app.state.jobs.list()

    # -- results ------------------------------------------------------------
    @app.get("/api/results", response_model=list[dict[str, Any]])
    def list_results(user: User = Depends(require_user)) -> list[dict[str, Any]]:
        return app.state.results.list()

    @app.get("/api/results/{run_id}", response_model=RunResult)
    def get_result(run_id: str, user: User = Depends(require_user)) -> RunResult:
        try:
            payload = app.state.results.load(run_id)
        except KeyError as exc:
            raise HTTPException(404, str(exc)) from exc
        return RunResult(**payload)

    @app.get("/api/results/{run_id}/export")
    def export_result(
        run_id: str,
        format: str = Query("csv", pattern="^(csv|xlsx)$"),  # noqa: A002 - public API name
        archetype: str | None = Query(None),
        user: User = Depends(require_user),
    ) -> Response:
        """Export the customer / campaign list of a run (admin and marketer).

        ``csv`` is encoded ``utf-8-sig`` (BOM) so Excel on Windows shows
        Vietnamese text correctly; ``xlsx`` is written with openpyxl.
        """
        try:
            payload = app.state.results.load(run_id)
        except KeyError as exc:
            raise HTTPException(404, f"unknown run {run_id!r}") from exc
        segments = filter_segments(list(payload.get("segments") or []), archetype)
        if archetype and not segments:
            known = sorted({str(s.get("archetype")) for s in payload.get("segments") or []})
            raise HTTPException(404, f"no segment with archetype {archetype!r}; known: {known}")
        fmt: ExportFormat = "xlsx" if format == "xlsx" else "csv"
        content = build_export(segments, fmt, sheet_title=f"Run {run_id[-8:]}")
        media = (
            "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
            if fmt == "xlsx"
            else "text/csv; charset=utf-8"
        )
        record_event(
            "EXPORT_RESULTS",
            user=user,
            target_type="run",
            target_id=run_id,
            details={"format": fmt, "archetype": archetype, "rows": len(segments)},
        )
        return Response(
            content=content,
            media_type=media,
            headers={
                "Content-Disposition": (
                    f'attachment; filename="{export_filename(run_id, fmt, archetype)}"'
                )
            },
        )

    @app.get("/api/runs/compare")
    def compare_two_runs(
        run_a: str = Query(...),
        run_b: str = Query(...),
        user: User = Depends(require_user),
    ) -> dict[str, Any]:
        """Compare two runs: metrics, segment shares, and drift when possible."""
        if not run_a or not run_b:
            raise HTTPException(400, "run_a and run_b are required")
        if run_a == run_b:
            raise HTTPException(400, "run_a and run_b must be different runs")
        payloads = {}
        for label, run_id in (("run_a", run_a), ("run_b", run_b)):
            try:
                payloads[label] = app.state.results.load(run_id)
            except KeyError as exc:
                raise HTTPException(404, f"unknown run {run_id!r}") from exc
        return compare_runs(payloads["run_a"], payloads["run_b"])

    @app.get("/api/audit-logs")
    def audit_logs(
        limit: int = Query(100, ge=1, le=1000),
        action: str | None = Query(None),
        username: str | None = Query(None),
        user: User = Depends(require_admin),
        db: Session = Depends(get_db),
    ) -> list[dict[str, Any]]:
        """Recent audit trail entries (admin only)."""
        rows = repo.list_audit_logs(db, limit=limit, action=action, username=username)
        return [row.to_dict() for row in rows]

    # -- ingestion ----------------------------------------------------------
    @app.post("/api/ingestion/schedule", response_model=IngestionScheduleResponse)
    def schedule_ingestion(
        request: IngestionScheduleRequest, user: User = Depends(require_admin)
    ) -> IngestionScheduleResponse:
        scheduler = app.state.scheduler
        job_id = f"ingest_{request.connector}"
        job = scheduler.get_job(job_id)
        if job is None:
            if request.action == "disable":
                raise HTTPException(404, f"no scheduled job {job_id!r}")
            if not request.source_path:
                raise HTTPException(422, "source_path is required to create an ingestion job")
            job = _make_ingestion_job(
                app.state.settings,
                job_id,
                request.connector,
                request.source_path,
                request.interval_seconds,
            )
            scheduler.add_job(job)
        if request.action == "enable":
            summary = scheduler.enable(job_id)
        else:
            summary = scheduler.disable(job_id)
        record_event(
            "TOGGLE_INGESTION",
            user=user,
            target_type="ingestion",
            target_id=job_id,
            details={"action": request.action, "connector": request.connector},
        )
        return IngestionScheduleResponse(
            job_id=job_id,
            action=request.action,
            backend=scheduler.backend,
            enabled=bool(summary["enabled"]),
            interval_seconds=float(summary["interval_seconds"]),
            last_run_utc=summary.get("last_run_utc"),
            batches=job.store.count_batches(),
        )

    @app.get("/api/ingestion/status")
    def ingestion_status(user: User = Depends(require_user)) -> dict[str, Any]:
        scheduler = app.state.scheduler
        return {"backend": scheduler.backend, "jobs": scheduler.list_jobs()}

    return app


def _build_scheduler(settings):  # noqa: ANN001, ANN202 - internal helper
    from customer_segmentation.ingestion import IngestionScheduler

    return IngestionScheduler(use_apscheduler=True)


def _make_ingestion_job(
    settings, job_id, connector_kind, source_path, interval
):  # noqa: ANN001, ANN202
    from customer_segmentation.ingestion import IngestionStore, ScheduledJob, build_connector

    if connector_kind == "watch_folder":
        connector = build_connector("watch_folder", folder=source_path)
    else:
        connector = build_connector("mock_api", api_dir=source_path)
    store = IngestionStore(settings.ingestion_dir / job_id)
    return ScheduledJob(
        job_id=job_id,
        connector=connector,
        store=store,
        interval_seconds=float(interval),
    )


app = create_app()
