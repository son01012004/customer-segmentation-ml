"""ORM models for the metadata database.

Large artefacts stay on disk; these tables hold metadata and business
entities:

- ``users``               accounts + RBAC role (``admin`` / ``marketer``)
- ``datasets``            uploaded / ingested / benchmark datasets
- ``jobs``                clustering runs requested by a user
- ``runs``                one result per completed job
- ``metrics``             per-algorithm metrics of a run
- ``segments``            cluster profiles of a run
- ``marketing_campaigns`` budget/channel recommendations per segment
- ``audit_logs``          append-only activity trail (login, upload, run, export, ...)

The JSON column is ``sa.JSON`` so the same models work on PostgreSQL
(``jsonb``-free but portable) and SQLite.
"""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

import sqlalchemy as sa
from sqlalchemy.orm import Mapped, mapped_column, relationship

from backend.app.db.base import Base


def _utcnow() -> datetime:
    return datetime.now(UTC)


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(sa.Integer, primary_key=True)
    username: Mapped[str] = mapped_column(sa.String(80), unique=True, index=True)
    email: Mapped[str | None] = mapped_column(sa.String(255), unique=True, nullable=True)
    password_hash: Mapped[str] = mapped_column(sa.String(255))
    role: Mapped[str] = mapped_column(sa.String(20), default="marketer")  # admin | marketer
    created_at: Mapped[datetime] = mapped_column(sa.DateTime(timezone=True), default=_utcnow)

    datasets: Mapped[list[Dataset]] = relationship(back_populates="creator")
    jobs: Mapped[list[Job]] = relationship(back_populates="creator")

    def to_dict(self) -> dict[str, Any]:
        return {"id": self.id, "username": self.username, "email": self.email, "role": self.role}


class Dataset(Base):
    __tablename__ = "datasets"

    id: Mapped[int] = mapped_column(sa.Integer, primary_key=True)
    name: Mapped[str] = mapped_column(sa.String(200), index=True)
    source_type: Mapped[str] = mapped_column(
        sa.String(20), default="upload"
    )  # upload|ingestion|benchmark
    file_path: Mapped[str | None] = mapped_column(sa.String(1024), nullable=True)
    sha256: Mapped[str | None] = mapped_column(sa.String(64), nullable=True)
    column_mapping: Mapped[dict[str, Any]] = mapped_column(sa.JSON, default=dict)
    row_count: Mapped[int] = mapped_column(sa.Integer, default=0)
    created_by: Mapped[int | None] = mapped_column(sa.ForeignKey("users.id"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(sa.DateTime(timezone=True), default=_utcnow)

    creator: Mapped[User | None] = relationship(back_populates="datasets")
    jobs: Mapped[list[Job]] = relationship(back_populates="dataset")

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "name": self.name,
            "source_type": self.source_type,
            "file_path": self.file_path,
            "sha256": self.sha256,
            "column_mapping": self.column_mapping,
            "row_count": self.row_count,
            "created_by": self.created_by,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }


class Job(Base):
    __tablename__ = "jobs"

    id: Mapped[int] = mapped_column(sa.Integer, primary_key=True)
    job_ref: Mapped[str] = mapped_column(sa.String(80), unique=True, index=True)
    dataset_id: Mapped[int | None] = mapped_column(sa.ForeignKey("datasets.id"), nullable=True)
    status: Mapped[str] = mapped_column(sa.String(20), default="PENDING")
    error_message: Mapped[str | None] = mapped_column(sa.Text, nullable=True)
    started_at: Mapped[datetime | None] = mapped_column(sa.DateTime(timezone=True), nullable=True)
    finished_at: Mapped[datetime | None] = mapped_column(sa.DateTime(timezone=True), nullable=True)
    created_by: Mapped[int | None] = mapped_column(sa.ForeignKey("users.id"), nullable=True)

    dataset: Mapped[Dataset | None] = relationship(back_populates="jobs")
    creator: Mapped[User | None] = relationship(back_populates="jobs")
    run: Mapped[Run | None] = relationship(back_populates="job", uselist=False)

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "job_ref": self.job_ref,
            "dataset_id": self.dataset_id,
            "status": self.status,
            "error_message": self.error_message,
            "started_at": self.started_at.isoformat() if self.started_at else None,
            "finished_at": self.finished_at.isoformat() if self.finished_at else None,
            "created_by": self.created_by,
        }


class Run(Base):
    __tablename__ = "runs"

    id: Mapped[int] = mapped_column(sa.Integer, primary_key=True)
    run_ref: Mapped[str] = mapped_column(sa.String(80), unique=True, index=True)
    job_id: Mapped[int | None] = mapped_column(sa.ForeignKey("jobs.id"), nullable=True)
    dataset_id: Mapped[int | None] = mapped_column(sa.ForeignKey("datasets.id"), nullable=True)
    dataset_name: Mapped[str] = mapped_column(sa.String(200), default="")
    chosen_k: Mapped[int] = mapped_column(sa.Integer, default=0)
    result_path: Mapped[str | None] = mapped_column(sa.String(1024), nullable=True)
    created_at: Mapped[datetime] = mapped_column(sa.DateTime(timezone=True), default=_utcnow)

    job: Mapped[Job | None] = relationship(back_populates="run")
    metrics: Mapped[list[Metric]] = relationship(back_populates="run", cascade="all, delete-orphan")
    segments: Mapped[list[Segment]] = relationship(
        back_populates="run", cascade="all, delete-orphan"
    )

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "run_ref": self.run_ref,
            "job_id": self.job_id,
            "dataset_id": self.dataset_id,
            "dataset_name": self.dataset_name,
            "chosen_k": self.chosen_k,
            "result_path": self.result_path,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }


class Metric(Base):
    __tablename__ = "metrics"

    id: Mapped[int] = mapped_column(sa.Integer, primary_key=True)
    run_id: Mapped[int] = mapped_column(sa.ForeignKey("runs.id"), index=True)
    algorithm: Mapped[str] = mapped_column(sa.String(40))
    status: Mapped[str] = mapped_column(sa.String(20), default="SUCCESS")
    n_samples: Mapped[int] = mapped_column(sa.Integer, default=0)
    n_features: Mapped[int] = mapped_column(sa.Integer, default=0)
    n_clusters: Mapped[int] = mapped_column(sa.Integer, default=0)
    noise_ratio: Mapped[float] = mapped_column(sa.Float, default=0.0)
    silhouette: Mapped[float | None] = mapped_column(sa.Float, nullable=True)
    davies_bouldin: Mapped[float | None] = mapped_column(sa.Float, nullable=True)
    calinski_harabasz: Mapped[float | None] = mapped_column(sa.Float, nullable=True)
    wcss: Mapped[float | None] = mapped_column(sa.Float, nullable=True)
    ari_stability: Mapped[float | None] = mapped_column(sa.Float, nullable=True)
    runtime_seconds: Mapped[float] = mapped_column(sa.Float, default=0.0)
    peak_memory_mb: Mapped[float] = mapped_column(sa.Float, default=0.0)

    run: Mapped[Run] = relationship(back_populates="metrics")

    def to_dict(self) -> dict[str, Any]:
        return {
            "algorithm": self.algorithm,
            "status": self.status,
            "n_samples": self.n_samples,
            "n_features": self.n_features,
            "n_clusters": self.n_clusters,
            "noise_ratio": self.noise_ratio,
            "silhouette": self.silhouette,
            "davies_bouldin": self.davies_bouldin,
            "calinski_harabasz": self.calinski_harabasz,
            "wcss": self.wcss,
            "ari_stability": self.ari_stability,
            "runtime_seconds": self.runtime_seconds,
            "peak_memory_mb": self.peak_memory_mb,
        }


class Segment(Base):
    __tablename__ = "segments"

    id: Mapped[int] = mapped_column(sa.Integer, primary_key=True)
    run_id: Mapped[int] = mapped_column(sa.ForeignKey("runs.id"), index=True)
    segment_id: Mapped[int] = mapped_column(sa.Integer, default=0)
    size: Mapped[int] = mapped_column(sa.Integer, default=0)
    size_pct: Mapped[float] = mapped_column(sa.Float, default=0.0)
    archetype: Mapped[str] = mapped_column(sa.String(60), default="OTHER")
    confidence: Mapped[str] = mapped_column(sa.String(20), default="LOW")
    profile: Mapped[dict[str, Any]] = mapped_column(sa.JSON, default=dict)

    run: Mapped[Run] = relationship(back_populates="segments")
    campaigns: Mapped[list[MarketingCampaign]] = relationship(
        back_populates="segment", cascade="all, delete-orphan"
    )

    def to_dict(self) -> dict[str, Any]:
        return {
            "segment_id": self.segment_id,
            "size": self.size,
            "size_pct": self.size_pct,
            "archetype": self.archetype,
            "confidence": self.confidence,
            "profile": self.profile,
        }


class MarketingCampaign(Base):
    __tablename__ = "marketing_campaigns"

    id: Mapped[int] = mapped_column(sa.Integer, primary_key=True)
    segment_id_fk: Mapped[int] = mapped_column(sa.ForeignKey("segments.id"), index=True)
    run_id: Mapped[int | None] = mapped_column(sa.ForeignKey("runs.id"), nullable=True)
    budget: Mapped[float] = mapped_column(sa.Float, default=0.0)
    objective: Mapped[str] = mapped_column(sa.String(200), default="")
    channels: Mapped[list[str]] = mapped_column(sa.JSON, default=list)
    offer: Mapped[str] = mapped_column(sa.Text, default="")
    message_angle: Mapped[str] = mapped_column(sa.Text, default="")
    kpi_targets: Mapped[list[dict[str, Any]]] = mapped_column(sa.JSON, default=list)

    segment: Mapped[Segment] = relationship(back_populates="campaigns")

    def to_dict(self) -> dict[str, Any]:
        return {
            "budget": self.budget,
            "objective": self.objective,
            "channels": self.channels,
            "offer": self.offer,
            "message_angle": self.message_angle,
            "kpi_targets": self.kpi_targets,
        }


class AuditLog(Base):
    """Append-only activity trail of the information system.

    ``target_id`` is a plain string snapshot (dataset id, run id, ...), not a
    foreign key: deleting a dataset must never delete or block its history.
    """

    __tablename__ = "audit_logs"

    id: Mapped[int] = mapped_column(sa.Integer, primary_key=True)
    user_id: Mapped[int | None] = mapped_column(sa.ForeignKey("users.id"), nullable=True)
    username: Mapped[str] = mapped_column(sa.String(80), default="")
    action: Mapped[str] = mapped_column(sa.String(40), index=True)
    target_type: Mapped[str] = mapped_column(sa.String(20), default="")
    target_id: Mapped[str | None] = mapped_column(sa.String(120), nullable=True)
    details_json: Mapped[dict[str, Any]] = mapped_column(sa.JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(sa.DateTime(timezone=True), default=_utcnow)

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "user_id": self.user_id,
            "username": self.username,
            "action": self.action,
            "target_type": self.target_type,
            "target_id": self.target_id,
            "details": self.details_json,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }
