"""Tests for JWT auth, RBAC and the metadata database (Phase 2)."""

from __future__ import annotations

import io
from collections.abc import Iterator
from datetime import UTC, datetime, timedelta

import pandas as pd
import pytest
from backend.app.auth import create_access_token, hash_password, verify_password
from backend.app.db.models import Metric, Run, User
from backend.app.db.session import SessionLocal, session_scope
from backend.app.main import create_app
from backend.app.seed import seed_all, seed_benchmark, seed_users
from backend.app.settings import reset_settings
from fastapi.testclient import TestClient
from sqlalchemy import func, select

ADMIN = {"username": "admin", "password": "admin123"}
MARKETER = {"username": "marketer", "password": "marketer123"}


@pytest.fixture()
def client(tmp_path, monkeypatch) -> Iterator[TestClient]:
    monkeypatch.setenv("CS_BACKEND_HOME", str(tmp_path / "home"))
    monkeypatch.setenv("CS_JWT_SECRET", "test-secret")
    reset_settings()
    with TestClient(create_app()) as test_client:
        seed_all(with_benchmark=False)
        yield test_client
    reset_settings()


def _login(client: TestClient, creds: dict[str, str]) -> dict[str, str]:
    resp = client.post("/api/auth/login/json", json=creds)
    assert resp.status_code == 200, resp.text
    return {"Authorization": f"Bearer {resp.json()['access_token']}"}


@pytest.fixture()
def admin_headers(client: TestClient) -> dict[str, str]:
    return _login(client, ADMIN)


@pytest.fixture()
def marketer_headers(client: TestClient) -> dict[str, str]:
    return _login(client, MARKETER)


def _csv_bytes(df: pd.DataFrame) -> bytes:
    buf = io.BytesIO()
    df.to_csv(buf, index=False)
    return buf.getvalue()


def _transactions(n: int = 300, customers: int = 30) -> pd.DataFrame:
    import numpy as np

    rng = np.random.default_rng(0)
    return pd.DataFrame(
        {
            "InvoiceNo": [f"INV{i // 3:05d}" for i in range(n)],
            "StockCode": [f"SKU{rng.integers(0, 8):02d}" for _ in range(n)],
            "Description": "Item",
            "Quantity": rng.integers(1, 5, n),
            "InvoiceDate": pd.Timestamp("2026-01-01")
            + pd.to_timedelta(rng.integers(0, 120, n), unit="D"),
            "UnitPrice": rng.uniform(2.0, 40.0, n),
            "CustomerID": rng.integers(1, customers + 1, n),
            "Country": "Vietnam",
        }
    )


# ---------------------------------------------------------------------------
# Password hashing / tokens
# ---------------------------------------------------------------------------
def test_password_hash_roundtrip() -> None:
    hashed = hash_password("s3cret")
    assert hashed != "s3cret"
    assert verify_password("s3cret", hashed)
    assert not verify_password("wrong", hashed)


def test_token_roundtrip_and_expiry(client: TestClient) -> None:
    from backend.app.auth import decode_token

    token = create_access_token("admin", role="admin", expires_minutes=5)
    payload = decode_token(token)
    assert payload["sub"] == "admin" and payload["role"] == "admin"

    expired = create_access_token("admin", role="admin", expires_minutes=-1, secret="test-secret")
    resp = client.get("/api/auth/me", headers={"Authorization": f"Bearer {expired}"})
    assert resp.status_code == 401


# ---------------------------------------------------------------------------
# Login
# ---------------------------------------------------------------------------
def test_login_success_and_me(client: TestClient) -> None:
    resp = client.post("/api/auth/login/json", json=ADMIN)
    assert resp.status_code == 200
    body = resp.json()
    assert body["token_type"] == "bearer"
    assert body["user"]["role"] == "admin"
    me = client.get("/api/auth/me", headers={"Authorization": f"Bearer {body['access_token']}"})
    assert me.status_code == 200
    assert me.json()["username"] == "admin"


def test_login_form_endpoint(client: TestClient) -> None:
    resp = client.post("/api/auth/login", data=MARKETER)
    assert resp.status_code == 200
    assert resp.json()["user"]["role"] == "marketer"


def test_login_wrong_password_401(client: TestClient) -> None:
    resp = client.post("/api/auth/login/json", json={"username": "admin", "password": "wrong"})
    assert resp.status_code == 401


def test_login_unknown_user_401(client: TestClient) -> None:
    resp = client.post("/api/auth/login/json", json={"username": "ghost", "password": "x"})
    assert resp.status_code == 401


def test_missing_or_invalid_token_401(client: TestClient) -> None:
    assert client.get("/api/datasets").status_code == 401
    assert (
        client.get("/api/datasets", headers={"Authorization": "Bearer not-a-jwt"}).status_code
        == 401
    )


# ---------------------------------------------------------------------------
# RBAC
# ---------------------------------------------------------------------------
def test_marketer_can_read(client: TestClient, marketer_headers: dict[str, str]) -> None:
    assert client.get("/api/datasets", headers=marketer_headers).status_code == 200
    assert client.get("/api/results", headers=marketer_headers).status_code == 200
    assert client.get("/api/ingestion/status", headers=marketer_headers).status_code == 200


def test_marketer_write_operations_forbidden(
    client: TestClient, marketer_headers: dict[str, str]
) -> None:
    upload = client.post(
        "/api/datasets/upload",
        headers=marketer_headers,
        files={"file": ("tx.csv", _csv_bytes(_transactions()), "text/csv")},
    )
    assert upload.status_code == 403
    assert (
        client.post(
            "/api/jobs/run", headers=marketer_headers, json={"dataset_id": "ds_x"}
        ).status_code
        == 403
    )
    assert client.delete("/api/datasets/ds_x", headers=marketer_headers).status_code == 403
    assert (
        client.post(
            "/api/ingestion/schedule", headers=marketer_headers, json={"action": "disable"}
        ).status_code
        == 403
    )


def test_admin_writes_persist_to_database(
    client: TestClient, admin_headers: dict[str, str]
) -> None:
    upload = client.post(
        "/api/datasets/upload",
        headers=admin_headers,
        files={"file": ("tx.csv", _csv_bytes(_transactions()), "text/csv")},
    )
    assert upload.status_code == 200, upload.text
    dataset_id = upload.json()["dataset_id"]

    with SessionLocal() as db:
        from backend.app.db.models import Dataset

        row = db.scalar(select(Dataset).order_by(Dataset.id.desc()))
        assert row is not None
        assert row.created_by == 1
        assert row.row_count == 300
        assert row.sha256 == upload.json()["sha256"]

    # Delete is admin-only and removes the dataset.
    assert client.delete(f"/api/datasets/{dataset_id}", headers=admin_headers).status_code == 204
    assert client.get("/api/datasets", headers=admin_headers).json() == []


def test_admin_job_creates_run_and_metrics(
    client: TestClient, admin_headers: dict[str, str]
) -> None:
    import time

    upload = client.post(
        "/api/datasets/upload",
        headers=admin_headers,
        files={"file": ("tx.csv", _csv_bytes(_transactions()), "text/csv")},
    ).json()
    resp = client.post(
        "/api/jobs/run",
        headers=admin_headers,
        json={
            "dataset_id": upload["dataset_id"],
            "algorithms": ["kmeans", "gmm"],
            "k_values": [2, 3],
            "total_budget": 500,
        },
    )
    assert resp.status_code == 202, resp.text
    job_id = resp.json()["job_id"]

    status = {}
    deadline = time.time() + 300
    while time.time() < deadline:
        status = client.get(f"/api/jobs/{job_id}", headers=admin_headers).json()
        if status["status"] in {"SUCCEEDED", "FAILED"}:
            break
        time.sleep(0.5)
    assert status["status"] == "SUCCEEDED", status

    with session_scope() as db:
        run = db.scalar(select(Run).where(Run.run_ref == status["run_id"]))
        assert run is not None
        n_metrics = db.scalar(
            select(func.count()).select_from(Metric).where(Metric.run_id == run.id)
        )
        assert n_metrics == 2


# ---------------------------------------------------------------------------
# Seed / database
# ---------------------------------------------------------------------------
def test_seed_is_idempotent(client: TestClient) -> None:
    first = seed_all(with_benchmark=False)
    second = seed_all(with_benchmark=False)
    assert first["users"] == second["users"] == {"admin": 1, "marketer": 2}
    with session_scope() as db:
        assert db.scalar(select(func.count()).select_from(User)) == 2


def test_seed_imports_benchmark_csv(client: TestClient) -> None:
    assert seed_benchmark() == 7  # 7 datasets in benchmark_all_datasets.csv
    assert seed_benchmark() == 0  # idempotent
    with session_scope() as db:
        assert db.scalar(select(func.count()).select_from(Run)) == 7
        assert db.scalar(select(func.count()).select_from(Metric)) == 35  # 7 x 5 algorithms


def test_seed_users_roles(client: TestClient) -> None:
    ids = seed_users()
    with session_scope() as db:
        roles = {u.username: u.role for u in db.scalars(select(User))}
    assert roles == {"admin": "admin", "marketer": "marketer"}
    assert ids == {"admin": 1, "marketer": 2}


def test_expired_token_rejected_directly() -> None:
    import jwt
    from backend.app.settings import get_settings

    settings = get_settings()
    payload = {
        "sub": "admin",
        "role": "admin",
        "exp": datetime.now(UTC) - timedelta(minutes=1),
    }
    token = jwt.encode(payload, settings.jwt_secret, algorithm="HS256")
    from backend.app.auth import decode_token
    from fastapi import HTTPException

    with pytest.raises(HTTPException) as exc:
        decode_token(token)
    assert exc.value.status_code == 401
