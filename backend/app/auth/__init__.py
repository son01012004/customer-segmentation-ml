"""Authentication and RBAC.

- Passwords are hashed with bcrypt (``bcrypt`` package).
- Sessions are stateless JWT bearer tokens (HS256, ``PyJWT``).
- Two roles: ``admin`` (full access) and ``marketer`` (read-only).

The FastAPI dependencies ``get_current_user`` and ``require_admin`` are the
single place where access control is enforced.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any

import bcrypt
import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.db.models import User
from backend.app.db.session import get_db
from backend.app.settings import get_settings

__all__ = [
    "ALGORITHM",
    "ROLES",
    "create_access_token",
    "decode_token",
    "get_current_user",
    "hash_password",
    "oauth2_scheme",
    "require_admin",
    "verify_password",
]

ALGORITHM = "HS256"
ROLES = ("admin", "marketer")
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/auth/login")


def hash_password(password: str) -> str:
    """Return a bcrypt hash of ``password``."""
    return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")


def verify_password(password: str, password_hash: str) -> bool:
    """Check ``password`` against a bcrypt hash."""
    try:
        return bcrypt.checkpw(password.encode("utf-8"), password_hash.encode("utf-8"))
    except ValueError:
        return False


def create_access_token(
    subject: str, *, role: str, expires_minutes: int | None = None, secret: str | None = None
) -> str:
    """Sign a JWT access token for ``subject`` (username)."""
    settings = get_settings()
    expire = datetime.now(UTC) + timedelta(
        minutes=expires_minutes if expires_minutes is not None else settings.jwt_expire_minutes
    )
    payload: dict[str, Any] = {
        "sub": subject,
        "role": role,
        "exp": expire,
        "iat": datetime.now(UTC),
    }
    return jwt.encode(payload, secret or settings.jwt_secret, algorithm=ALGORITHM)


def decode_token(token: str) -> dict[str, Any]:
    """Decode and validate a JWT; raise 401 on any problem."""
    settings = get_settings()
    try:
        return jwt.decode(token, settings.jwt_secret, algorithms=[ALGORITHM])
    except jwt.ExpiredSignatureError as exc:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "token expired") from exc
    except jwt.InvalidTokenError as exc:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "invalid token") from exc


def get_current_user(token: str = Depends(oauth2_scheme), db: Session = Depends(get_db)) -> User:
    """Resolve the bearer token to a database user (401 when invalid)."""
    payload = decode_token(token)
    username = payload.get("sub")
    user = db.scalar(select(User).where(User.username == username)) if username else None
    if user is None:
        raise HTTPException(
            status.HTTP_401_UNAUTHORIZED,
            "unknown user",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return user


def require_admin(user: User = Depends(get_current_user)) -> User:
    """Allow only the ``admin`` role; ``marketer`` gets 403."""
    if user.role != "admin":
        raise HTTPException(status.HTTP_403_FORBIDDEN, "admin role required")
    return user
