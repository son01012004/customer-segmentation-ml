"""Runtime settings for the backend (paths + defaults).

Everything is overridable through environment variables so the same code
runs locally, in CI and inside a container:

===============================  ==============================  ===============
Env var                          Default                         Purpose
===============================  ==============================  ===============
``CS_BACKEND_HOME``              ``backend/var``                 Data root
``CS_CORS_ORIGINS``              ``http://localhost:5173``       Allowed FE origins
``CS_MAX_UPLOAD_MB``             ``256``                         Upload size cap
``CS_JOB_WORKERS``               ``2``                           Concurrent jobs
``CS_DATABASE_URL``              ``sqlite:///backend/var/app.db`` Metadata database
``CS_JWT_SECRET``                ``dev-only-change-me``          JWT signing key
``CS_JWT_EXPIRE_MINUTES``        ``720``                         Token lifetime
``CS_ADMIN_PASSWORD``            ``admin123``                    Demo admin password
``CS_MARKETER_PASSWORD``         ``marketer123``                 Demo marketer password
===============================  ==============================  ===============
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[2]


def _env_path(name: str, default: Path) -> Path:
    raw = os.environ.get(name)
    return Path(raw).expanduser() if raw else default


@dataclass(frozen=True)
class Settings:
    """Immutable backend configuration."""

    home: Path = field(
        default_factory=lambda: _env_path("CS_BACKEND_HOME", _REPO_ROOT / "backend" / "var")
    )
    max_upload_mb: int = field(
        default_factory=lambda: int(os.environ.get("CS_MAX_UPLOAD_MB", "256"))
    )
    job_workers: int = field(default_factory=lambda: int(os.environ.get("CS_JOB_WORKERS", "2")))
    cors_origins: tuple[str, ...] = field(
        default_factory=lambda: tuple(
            origin.strip()
            for origin in os.environ.get("CS_CORS_ORIGINS", "http://localhost:5173").split(",")
            if origin.strip()
        )
    )
    database_url: str = field(default_factory=lambda: os.environ.get("CS_DATABASE_URL", ""))
    jwt_secret: str = field(
        default_factory=lambda: os.environ.get("CS_JWT_SECRET", "dev-only-change-me")
    )
    jwt_expire_minutes: int = field(
        default_factory=lambda: int(os.environ.get("CS_JWT_EXPIRE_MINUTES", "720"))
    )
    admin_password: str = field(
        default_factory=lambda: os.environ.get("CS_ADMIN_PASSWORD", "admin123")
    )
    marketer_password: str = field(
        default_factory=lambda: os.environ.get("CS_MARKETER_PASSWORD", "marketer123")
    )

    # -- derived paths -------------------------------------------------------
    @property
    def datasets_dir(self) -> Path:
        return self.home / "datasets"

    @property
    def jobs_dir(self) -> Path:
        return self.home / "jobs"

    @property
    def results_dir(self) -> Path:
        return self.home / "results"

    @property
    def ingestion_dir(self) -> Path:
        return self.home / "ingestion"

    @property
    def resolved_database_url(self) -> str:
        """Explicit URL, or a SQLite file under the backend home."""
        if self.database_url:
            return self.database_url
        return f"sqlite:///{self.home / 'app.db'}"

    def ensure_dirs(self) -> None:
        for path in (self.datasets_dir, self.jobs_dir, self.results_dir, self.ingestion_dir):
            path.mkdir(parents=True, exist_ok=True)


_settings: Settings | None = None


def get_settings() -> Settings:
    """Return the process-wide settings singleton."""
    global _settings
    if _settings is None:
        _settings = Settings()
        _settings.ensure_dirs()
    return _settings


def reset_settings() -> None:
    """Clear the singleton (tests point CS_BACKEND_HOME at a tmp dir)."""
    global _settings
    _settings = None
