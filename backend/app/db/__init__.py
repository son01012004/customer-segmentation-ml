"""Metadata database package (SQLAlchemy 2.0 + Alembic).

PostgreSQL is the production store (see ``docker-compose.yml``); SQLite is
supported for local development and tests. Large artefacts (raw uploads,
canonical Parquet, feature matrices, result JSON) stay on disk -- the database
only holds metadata and business entities.
"""

from __future__ import annotations

from backend.app.db.base import Base
from backend.app.db.models import (
    Dataset,
    Job,
    MarketingCampaign,
    Metric,
    Run,
    Segment,
    User,
)
from backend.app.db.session import (
    SessionLocal,
    get_db,
    get_engine,
    init_engine,
    session_scope,
)

__all__ = [
    "Base",
    "Dataset",
    "Job",
    "MarketingCampaign",
    "Metric",
    "Run",
    "Segment",
    "SessionLocal",
    "User",
    "get_db",
    "get_engine",
    "init_engine",
    "session_scope",
]
