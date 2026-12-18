"""Audit trail helpers shared by the API routers.

``record_event`` opens its own transactional scope so any endpoint (or the
login flow, which has no authenticated user yet) can append an entry without
threading a session through. Audit writes must never break the business
request: failures are swallowed after being rolled back by ``session_scope``.
"""

from __future__ import annotations

from typing import Any

from backend.app.db import repository as repo
from backend.app.db.models import User
from backend.app.db.session import session_scope

__all__ = ["ACTIONS", "record_event"]

#: Canonical action names stored in ``audit_logs.action``.
ACTIONS = (
    "LOGIN",
    "LOGIN_FAILED",
    "UPLOAD_DATASET",
    "DELETE_DATASET",
    "RUN_JOB",
    "JOB_FAILED",
    "EXPORT_RESULTS",
    "TOGGLE_INGESTION",
)


def record_event(
    action: str,
    *,
    user: User | None = None,
    username: str | None = None,
    target_type: str = "",
    target_id: str | None = None,
    details: dict[str, Any] | None = None,
) -> None:
    """Append one entry to ``audit_logs`` (best effort, never raises)."""
    try:
        with session_scope() as db:
            repo.log_audit_event(
                db,
                action=action,
                username=username if username is not None else (user.username if user else ""),
                user_id=user.id if user is not None else None,
                target_type=target_type,
                target_id=target_id,
                details=details,
            )
    except Exception:  # noqa: BLE001 - auditing must not break the request
        return
