"""Engine and session management.

``init_engine(url)`` (re)binds the process-wide engine; tests call it with a
temporary SQLite path. The URL comes from ``Settings.resolved_database_url``
unless one is passed explicitly.
"""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Any

from sqlalchemy import create_engine
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

_engine: Engine | None = None
_Session: sessionmaker[Session] | None = None


def _make_engine(url: str) -> Engine:
    kwargs: dict[str, Any] = {"pool_pre_ping": True, "future": True}
    if url.startswith("sqlite"):
        # Allow SQLite file paths and TestClient's cross-thread access.
        target = url.split("sqlite:///", 1)[-1]
        if target and target != ":memory:":
            Path(target).expanduser().parent.mkdir(parents=True, exist_ok=True)
        kwargs["connect_args"] = {"check_same_thread": False}
    return create_engine(url, **kwargs)


def init_engine(url: str) -> Engine:
    """Create a new engine bound to ``url`` and reset the session factory."""
    global _engine, _Session
    if _engine is not None:
        _engine.dispose()
    _engine = _make_engine(url)
    _Session = sessionmaker(bind=_engine, expire_on_commit=False, future=True)
    return _engine


def get_engine() -> Engine:
    """Return the current engine, initialising it from settings if needed."""
    if _engine is None:
        from backend.app.settings import get_settings

        init_engine(get_settings().resolved_database_url)
    assert _engine is not None
    return _engine


def SessionLocal() -> Session:  # noqa: N802 - session factory name
    """Create a new ORM session bound to the current engine."""
    if _Session is None:
        get_engine()
    assert _Session is not None
    return _Session()


def get_db() -> Iterator[Session]:
    """FastAPI dependency yielding a session (closed after the request)."""
    session = SessionLocal()
    try:
        yield session
    finally:
        session.close()


@contextmanager
def session_scope() -> Iterator[Session]:
    """Transactional scope: commit on success, rollback on error."""
    session = SessionLocal()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()
