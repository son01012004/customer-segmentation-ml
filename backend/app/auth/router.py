"""Auth request/response schemas and the login/me router."""

from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.audit import record_event
from backend.app.auth import create_access_token, get_current_user, verify_password
from backend.app.db.models import User
from backend.app.db.session import get_db

__all__ = ["LoginResponse", "UserOut", "router"]


class UserOut(BaseModel):
    id: int
    username: str
    role: Literal["admin", "marketer"]
    email: str | None = None


class LoginResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut


class LoginPayload(BaseModel):
    username: str
    password: str


router = APIRouter(prefix="/api/auth", tags=["auth"])


def _authenticate(db: Session, username: str, password: str) -> User:
    user = db.scalar(select(User).where(User.username == username))
    if user is None or not verify_password(password, user.password_hash):
        record_event(
            "LOGIN_FAILED",
            username=username,
            target_type="auth",
            target_id=username,
            details={"reason": "bad_credentials"},
        )
        raise HTTPException(
            status.HTTP_401_UNAUTHORIZED,
            "incorrect username or password",
            headers={"WWW-Authenticate": "Bearer"},
        )
    record_event(
        "LOGIN",
        user=user,
        target_type="auth",
        target_id=user.username,
        details={"role": user.role},
    )
    return user


@router.post("/login", response_model=LoginResponse)
@router.post("/login/form", response_model=LoginResponse, include_in_schema=False)
def login(
    form: OAuth2PasswordRequestForm = Depends(), db: Session = Depends(get_db)
) -> LoginResponse:
    """OAuth2 password grant: returns a bearer JWT and the user profile."""
    user = _authenticate(db, form.username, form.password)
    token = create_access_token(user.username, role=user.role)
    return LoginResponse(
        access_token=token,
        user=UserOut(id=user.id, username=user.username, role=user.role, email=user.email),
    )


@router.post("/login/json", response_model=LoginResponse)
def login_json(payload: LoginPayload, db: Session = Depends(get_db)) -> LoginResponse:
    """JSON variant of the login endpoint (used by the React dashboard)."""
    user = _authenticate(db, payload.username, payload.password)
    token = create_access_token(user.username, role=user.role)
    return LoginResponse(
        access_token=token,
        user=UserOut(id=user.id, username=user.username, role=user.role, email=user.email),
    )


@router.get("/me", response_model=UserOut)
def me(user: User = Depends(get_current_user)) -> UserOut:
    """Return the profile of the authenticated user."""
    return UserOut(id=user.id, username=user.username, role=user.role, email=user.email)
