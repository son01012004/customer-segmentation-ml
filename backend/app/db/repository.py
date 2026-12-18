"""Database repositories: persist metadata + business entities.

The JSON file stores (``store.py``) remain the source of truth for large
artefacts on disk; these helpers mirror the metadata into PostgreSQL so runs
can be queried, joined and filtered across users.
"""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from sqlalchemy import delete, or_, select
from sqlalchemy.orm import Session

from backend.app.db.models import (
    AuditLog,
    Dataset,
    Job,
    MarketingCampaign,
    Metric,
    Run,
    Segment,
    User,
)

__all__ = [
    "create_dataset",
    "create_job",
    "create_user",
    "delete_dataset_cascade",
    "get_dataset",
    "get_user_by_username",
    "list_audit_logs",
    "list_datasets_db",
    "log_audit_event",
    "persist_run_result",
    "update_job_status",
]


def _now() -> datetime:
    return datetime.now(UTC)


def log_audit_event(
    db: Session,
    *,
    action: str,
    username: str = "",
    user_id: int | None = None,
    target_type: str = "",
    target_id: str | None = None,
    details: dict[str, Any] | None = None,
) -> AuditLog:
    """Append one audit trail entry (caller owns the transaction)."""
    entry = AuditLog(
        user_id=user_id,
        username=username,
        action=action,
        target_type=target_type,
        target_id=None if target_id is None else str(target_id),
        details_json=details or {},
    )
    db.add(entry)
    db.flush()
    return entry


def list_audit_logs(
    db: Session,
    *,
    limit: int = 100,
    action: str | None = None,
    username: str | None = None,
) -> list[AuditLog]:
    """Most recent audit entries first, optionally filtered."""
    stmt = select(AuditLog).order_by(AuditLog.id.desc()).limit(max(1, min(limit, 1000)))
    if action:
        stmt = stmt.where(AuditLog.action == action)
    if username:
        stmt = stmt.where(AuditLog.username == username)
    return list(db.scalars(stmt))


def get_user_by_username(db: Session, username: str) -> User | None:
    return db.scalar(select(User).where(User.username == username))


def create_user(
    db: Session, *, username: str, password_hash: str, role: str, email: str | None = None
) -> User:
    user = User(username=username, password_hash=password_hash, role=role, email=email)
    db.add(user)
    db.flush()
    return user


def create_dataset(
    db: Session,
    *,
    name: str,
    source_type: str,
    file_path: str | None,
    sha256: str | None,
    column_mapping: dict[str, Any] | None,
    row_count: int,
    created_by: int | None,
) -> Dataset:
    dataset = Dataset(
        name=name,
        source_type=source_type,
        file_path=file_path,
        sha256=sha256,
        column_mapping=column_mapping or {},
        row_count=row_count,
        created_by=created_by,
    )
    db.add(dataset)
    db.flush()
    return dataset


def get_dataset(db: Session, dataset_pk: int) -> Dataset | None:
    return db.get(Dataset, dataset_pk)


def list_datasets_db(db: Session) -> list[Dataset]:
    return list(db.scalars(select(Dataset).order_by(Dataset.id)))


def delete_dataset_cascade(db: Session, dataset_pk: int) -> dict[str, Any]:
    """Delete a dataset and every row that depends on it (BUG-04 fix).

    Deletion order follows the foreign-key graph bottom-up:

    ``marketing_campaigns`` -> ``segments`` -> ``metrics`` -> ``runs``
    -> ``jobs`` -> ``datasets``

    Campaigns are selected by *both* ``segment_id_fk`` and ``run_id`` so a
    campaign is removed even when its run is not linked to the dataset.
    Run result files on disk are the caller's responsibility: the returned
    ``result_paths`` lists every run's ``result_path`` (plus run refs) so
    the endpoint can remove the JSON artefacts together with the rows.
    """
    dataset = db.get(Dataset, dataset_pk)
    if dataset is None:
        return {"dataset": None, "run_refs": [], "result_paths": [], "deleted": {}}

    run_ids = list(db.scalars(select(Run.id).where(Run.dataset_id == dataset_pk)))
    job_ids = list(db.scalars(select(Job.id).where(Job.dataset_id == dataset_pk)))
    if job_ids:
        # Runs are also reachable through their job when the run row itself
        # carries a null dataset_id (legacy rows created before the fix).
        run_ids = sorted(
            set(run_ids) | set(db.scalars(select(Run.id).where(Run.job_id.in_(job_ids))))
        )

    runs = list(db.scalars(select(Run).where(Run.id.in_(run_ids)))) if run_ids else []
    run_refs = [r.run_ref for r in runs]
    result_paths = [r.result_path for r in runs if r.result_path]
    job_refs = list(db.scalars(select(Job.job_ref).where(Job.id.in_(job_ids)))) if job_ids else []

    segment_ids = (
        list(db.scalars(select(Segment.id).where(Segment.run_id.in_(run_ids)))) if run_ids else []
    )
    campaign_filter = MarketingCampaign.run_id.in_(run_ids) if run_ids else None
    if segment_ids:
        campaign_filter = (
            or_(MarketingCampaign.segment_id_fk.in_(segment_ids), campaign_filter)
            if campaign_filter is not None
            else MarketingCampaign.segment_id_fk.in_(segment_ids)
        )
    deleted: dict[str, int] = {}
    if campaign_filter is not None:
        deleted["marketing_campaigns"] = int(
            db.execute(delete(MarketingCampaign).where(campaign_filter)).rowcount or 0
        )
    if segment_ids:
        deleted["segments"] = int(
            db.execute(delete(Segment).where(Segment.id.in_(segment_ids))).rowcount or 0
        )
    if run_ids:
        deleted["metrics"] = int(
            db.execute(delete(Metric).where(Metric.run_id.in_(run_ids))).rowcount or 0
        )
        deleted["runs"] = int(db.execute(delete(Run).where(Run.id.in_(run_ids))).rowcount or 0)
    if job_ids:
        deleted["jobs"] = int(db.execute(delete(Job).where(Job.id.in_(job_ids))).rowcount or 0)
    deleted["datasets"] = int(
        db.execute(delete(Dataset).where(Dataset.id == dataset_pk)).rowcount or 0
    )
    db.flush()
    return {
        "dataset": dataset,
        "run_refs": run_refs,
        "result_paths": result_paths,
        "job_refs": job_refs,
        "deleted": deleted,
    }


def create_job(
    db: Session,
    *,
    job_ref: str,
    dataset_id: int | None,
    created_by: int | None,
    status: str = "PENDING",
) -> Job:
    job = Job(job_ref=job_ref, dataset_id=dataset_id, created_by=created_by, status=status)
    db.add(job)
    db.flush()
    return job


def update_job_status(
    db: Session,
    job: Job,
    *,
    status: str,
    error_message: str | None = None,
    started: bool = False,
    finished: bool = False,
) -> Job:
    job.status = status
    if error_message is not None:
        job.error_message = error_message
    if started and job.started_at is None:
        job.started_at = _now()
    if finished:
        job.finished_at = _now()
    db.flush()
    return job


def persist_run_result(
    db: Session,
    *,
    run_ref: str,
    job: Job | None,
    dataset_id: int | None,
    dataset_name: str,
    chosen_k: int,
    result_path: str | None,
    algorithms: list[dict[str, Any]],
    segments: list[dict[str, Any]],
) -> Run:
    """Store a completed result: run + metrics + segments + campaigns."""
    run = Run(
        run_ref=run_ref,
        job_id=job.id if job is not None else None,
        dataset_id=dataset_id,
        dataset_name=dataset_name,
        chosen_k=chosen_k,
        result_path=result_path,
    )
    db.add(run)
    db.flush()
    for row in algorithms:
        db.add(
            Metric(
                run_id=run.id,
                algorithm=str(row.get("algorithm", "")),
                status=str(row.get("status", "SUCCESS")),
                n_samples=int(row.get("n_samples") or 0),
                n_features=int(row.get("n_features") or 0),
                n_clusters=int(row.get("n_clusters") or 0),
                noise_ratio=float(row.get("noise_ratio") or 0.0),
                silhouette=_opt_float(row.get("silhouette")),
                davies_bouldin=_opt_float(row.get("davies_bouldin")),
                calinski_harabasz=_opt_float(row.get("calinski_harabasz")),
                wcss=_opt_float(row.get("wcss")),
                ari_stability=_opt_float(row.get("ari_stability")),
                runtime_seconds=float(row.get("runtime_seconds") or 0.0),
                peak_memory_mb=float(row.get("peak_memory_mb") or 0.0),
            )
        )
    for seg in segments:
        segment = Segment(
            run_id=run.id,
            segment_id=int(seg.get("segment_id") or 0),
            size=int(seg.get("size") or 0),
            size_pct=float(seg.get("size_pct") or 0.0),
            archetype=str(seg.get("archetype") or "OTHER"),
            confidence=str(seg.get("confidence") or "LOW"),
            profile={
                "channels": seg.get("channels", []),
                "offer": seg.get("offer", ""),
            },
        )
        db.add(segment)
        db.flush()
        db.add(
            MarketingCampaign(
                segment_id_fk=segment.id,
                run_id=run.id,
                budget=float(seg.get("budget") or 0.0),
                objective=str(seg.get("campaign_objective") or ""),
                channels=list(seg.get("channels") or []),
                offer=str(seg.get("offer") or ""),
                message_angle=str(seg.get("message_angle") or ""),
                kpi_targets=list(seg.get("kpi_targets") or []),
            )
        )
    db.flush()
    return run


def _opt_float(value: Any) -> float | None:
    try:
        return None if value is None else float(value)
    except (TypeError, ValueError):
        return None
