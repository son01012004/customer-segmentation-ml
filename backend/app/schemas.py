"""Pydantic request/response schemas for the REST API."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field

__all__ = [
    "AlgorithmMetrics",
    "DatasetUploadResponse",
    "HealthResponse",
    "IngestionScheduleRequest",
    "IngestionScheduleResponse",
    "JobRunRequest",
    "JobStatus",
    "ResultSegment",
    "RunResult",
]


class HealthResponse(BaseModel):
    status: Literal["ok"] = "ok"
    version: str


class DatasetUploadResponse(BaseModel):
    dataset_id: str
    filename: str
    rows: int
    columns: int
    sha256: str
    mapping_source: str = Field(
        description="'explicit' when column_mapping was supplied, else 'alias'."
    )
    resolved_mapping: dict[str, str | None]
    unmapped_canonical: list[str]
    warnings: list[str] = []


class JobRunRequest(BaseModel):
    dataset_id: str
    algorithms: list[str] = Field(
        default=["kmeans", "agglomerative", "dbscan", "gmm", "fuzzy_cmeans"]
    )
    k_values: list[int] = [2, 3, 4, 5, 6]  # noqa: RUF012 - pydantic copies defaults
    total_budget: float = 10_000.0
    seed: int = 42


class JobStatus(BaseModel):
    job_id: str
    dataset_id: str
    status: Literal["QUEUED", "RUNNING", "SUCCEEDED", "FAILED"]
    submitted_utc: str
    started_utc: str | None = None
    finished_utc: str | None = None
    run_id: str | None = None
    error: str | None = None
    progress: str = ""


class AlgorithmMetrics(BaseModel):
    dataset: str
    algorithm: str
    status: str
    n_samples: int
    n_features: int
    n_clusters: int
    n_noise: int
    noise_ratio: float
    silhouette: float | None = None
    davies_bouldin: float | None = None
    calinski_harabasz: float | None = None
    wcss: float | None = None
    ari_stability: float | None = None
    ami_stability: float | None = None
    runtime_seconds: float
    peak_memory_mb: float
    etl_peak_memory_mb: float
    eps: float | None = None
    min_samples: int | None = None
    pca_components: int | None = None
    note: str = ""


class ResultSegment(BaseModel):
    segment_id: int
    size: int
    size_pct: float
    archetype: str
    confidence: str
    budget: float
    campaign_objective: str
    channels: list[str]
    offer: str
    message_angle: str
    kpi_targets: list[dict[str, Any]] = []


class IngestionScheduleRequest(BaseModel):
    action: Literal["enable", "disable"]
    connector: Literal["watch_folder", "mock_api"] = "watch_folder"
    source_path: str | None = Field(
        default=None, description="Folder watched (watch_folder) or JSON pages dir (mock_api)."
    )
    interval_seconds: float = Field(default=3600.0, gt=0)


class IngestionScheduleResponse(BaseModel):
    job_id: str
    action: str
    backend: str
    enabled: bool
    interval_seconds: float
    last_run_utc: str | None = None
    batches: int = 0


class RunResult(BaseModel):
    run_id: str
    dataset_id: str
    dataset_name: str
    created_utc: str
    chosen_k: int
    feature_columns: list[str]
    algorithms: list[AlgorithmMetrics]
    segments: list[ResultSegment]
    marketing: dict[str, Any]
    artifacts: dict[str, Any] = {}
