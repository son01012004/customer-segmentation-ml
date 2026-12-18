"""v2.0 Phase A: export, run comparison, audit log, production security.

Covers the four enterprise features added on top of v1.0:

- ``GET /api/results/{run_id}/export`` (CSV with UTF-8 BOM, XLSX, filters),
- ``GET /api/runs/compare`` (same dataset -> drift, different -> honest note),
- ``GET /api/audit-logs`` (admin only, survives dataset deletion),
- ``CS_ENV=production`` fail-fast on unsafe JWT/CORS configuration,
- a concurrency test running two uploads + two jobs at the same time.
"""

from __future__ import annotations

import io
import threading
import time
from collections.abc import Iterator
from pathlib import Path

import pytest
from backend.app.db.models import AuditLog
from backend.app.db.session import session_scope
from backend.app.main import create_app
from backend.app.seed import seed_all
from backend.app.settings import Settings, get_settings, reset_settings
from fastapi.testclient import TestClient
from sqlalchemy import select

pytestmark = pytest.mark.integration


@pytest.fixture()
def client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[TestClient]:
    monkeypatch.setenv("CS_BACKEND_HOME", str(tmp_path / "home"))
    monkeypatch.setenv("CS_JWT_SECRET", "test-secret")
    monkeypatch.delenv("CS_ENV", raising=False)
    reset_settings()
    with TestClient(create_app()) as test_client:
        seed_all(with_benchmark=False)
        yield test_client
    reset_settings()


def _headers(client: TestClient, username: str, password: str) -> dict[str, str]:
    resp = client.post("/api/auth/login/json", json={"username": username, "password": password})
    assert resp.status_code == 200, resp.text
    return {"Authorization": f"Bearer {resp.json()['access_token']}"}


@pytest.fixture()
def admin(client: TestClient) -> dict[str, str]:
    return _headers(client, "admin", "admin123")


@pytest.fixture()
def marketer(client: TestClient) -> dict[str, str]:
    return _headers(client, "marketer", "marketer123")


def _wait_job(client: TestClient, headers: dict[str, str], job_id: str, timeout: float = 600):
    deadline = time.time() + timeout
    while time.time() < deadline:
        status = client.get(f"/api/jobs/{job_id}", headers=headers).json()
        if status["status"] in {"SUCCEEDED", "FAILED"}:
            return status
        time.sleep(0.3)
    raise AssertionError(f"job {job_id} did not finish")


def _upload_and_run(client: TestClient, headers: dict[str, str], seed: int = 0) -> dict:
    from tests.backend.test_blackbox_edge_cases import _csv, _transactions

    df = _transactions(n=240, customers=24)
    if seed:
        df = df.assign(Quantity=df["Quantity"] + seed)
    upload = client.post(
        "/api/datasets/upload",
        headers=headers,
        files={"file": (f"tx_{seed}.csv", _csv(df), "text/csv")},
    )
    assert upload.status_code == 200, upload.text
    body = upload.json()
    job = client.post(
        "/api/jobs/run",
        headers=headers,
        json={
            "dataset_id": body["dataset_id"],
            "algorithms": ["kmeans", "gmm"],
            "k_values": [2, 3],
        },
    )
    assert job.status_code == 202, job.text
    status = _wait_job(client, headers, job.json()["job_id"])
    assert status["status"] == "SUCCEEDED", status
    return {"dataset": body, "run_id": status["run_id"]}


def _audit_actions() -> list[str]:
    with session_scope() as db:
        return list(db.scalars(select(AuditLog.action).order_by(AuditLog.id)))


# ---------------------------------------------------------------------------
# Export
# ---------------------------------------------------------------------------
def test_export_csv_has_utf8_bom_and_marketer_can_export(
    client: TestClient, admin: dict[str, str], marketer: dict[str, str]
) -> None:
    run_id = _upload_and_run(client, admin)["run_id"]

    resp = client.get(f"/api/results/{run_id}/export?format=csv", headers=marketer)
    assert resp.status_code == 200, resp.text
    assert resp.content.startswith(b"\xef\xbb\xbf")
    assert "attachment" in resp.headers["content-disposition"]
    header = resp.content.decode("utf-8-sig").splitlines()[0]
    assert header.startswith("Segment,Archetype,Confidence,Customers")
    assert "EXPORT_RESULTS" in _audit_actions()


def test_export_xlsx_opens_with_openpyxl(client: TestClient, admin: dict[str, str]) -> None:
    from openpyxl import load_workbook

    run_id = _upload_and_run(client, admin)["run_id"]
    resp = client.get(f"/api/results/{run_id}/export?format=xlsx", headers=admin)
    assert resp.status_code == 200, resp.text
    assert "spreadsheetml" in resp.headers["content-type"]
    sheet = load_workbook(io.BytesIO(resp.content)).active
    assert sheet.max_row >= 2
    assert sheet.cell(row=1, column=1).value == "Segment"
    assert sheet.cell(row=1, column=1).font.bold


def test_export_unknown_archetype_is_404(client: TestClient, admin: dict[str, str]) -> None:
    run_id = _upload_and_run(client, admin)["run_id"]
    resp = client.get(f"/api/results/{run_id}/export?archetype=DOES_NOT_EXIST", headers=admin)
    assert resp.status_code == 404
    assert "known" in resp.json()["detail"]
    resp = client.get("/api/results/run_missing/export", headers=admin)
    assert resp.status_code == 404


# ---------------------------------------------------------------------------
# Compare runs
# ---------------------------------------------------------------------------
def test_compare_same_dataset_is_comparable(client: TestClient, admin: dict[str, str]) -> None:
    from tests.backend.test_blackbox_edge_cases import _csv, _transactions

    upload = client.post(
        "/api/datasets/upload",
        headers=admin,
        files={"file": ("same.csv", _csv(_transactions(n=240, customers=24)), "text/csv")},
    ).json()
    run_ids = []
    for k_values in ([2, 3], [3, 4]):
        job = client.post(
            "/api/jobs/run",
            headers=admin,
            json={
                "dataset_id": upload["dataset_id"],
                "algorithms": ["kmeans"],
                "k_values": k_values,
            },
        )
        status = _wait_job(client, admin, job.json()["job_id"])
        assert status["status"] == "SUCCEEDED", status
        run_ids.append(status["run_id"])
    payload = client.get(
        f"/api/runs/compare?run_a={run_ids[0]}&run_b={run_ids[1]}", headers=admin
    ).json()
    assert payload["same_dataset"] is True
    assert payload["comparable_customers"] is True
    assert payload["transition_matrix"] is not None
    assert payload["metrics"], "metric rows must be present"
    assert {"Silhouette", "DBI", "CH", "WCSS", "ARI", "Noise %", "Runtime (s)"} <= {
        row["metric"] for row in payload["metrics"]
    }


def test_compare_different_dataset_not_comparable(
    client: TestClient, admin: dict[str, str]
) -> None:
    first = _upload_and_run(client, admin, seed=0)
    second = _upload_and_run(client, admin, seed=7)
    assert first["dataset"]["dataset_id"] != second["dataset"]["dataset_id"]
    payload = client.get(
        f"/api/runs/compare?run_a={first['run_id']}&run_b={second['run_id']}", headers=admin
    ).json()
    assert payload["comparable_customers"] is False
    assert payload["transition_matrix"] is None
    assert any("Different datasets" in note for note in payload["notes"])


def test_compare_validation_and_missing_run(client: TestClient, admin: dict[str, str]) -> None:
    run_id = _upload_and_run(client, admin)["run_id"]
    assert (
        client.get(f"/api/runs/compare?run_a={run_id}&run_b={run_id}", headers=admin).status_code
        == 400
    )
    assert client.get("/api/runs/compare?run_a=x", headers=admin).status_code == 422
    assert (
        client.get(f"/api/runs/compare?run_a={run_id}&run_b=nope", headers=admin).status_code == 404
    )
    # marketer may read the comparison
    marketer_headers = _headers(client, "marketer", "marketer123")
    assert (
        client.get(
            f"/api/runs/compare?run_a={run_id}&run_b=nope", headers=marketer_headers
        ).status_code
        == 404
    )


# ---------------------------------------------------------------------------
# Audit log
# ---------------------------------------------------------------------------
def test_audit_log_records_activity_and_survives_dataset_delete(
    client: TestClient, admin: dict[str, str], marketer: dict[str, str]
) -> None:
    outcome = _upload_and_run(client, admin)
    run_id = outcome["run_id"]
    client.get(f"/api/results/{run_id}/export", headers=admin)
    assert (
        client.delete(
            f"/api/datasets/{outcome['dataset']['dataset_id']}", headers=admin
        ).status_code
        == 204
    )

    actions = _audit_actions()
    for expected in ("LOGIN", "UPLOAD_DATASET", "RUN_JOB", "EXPORT_RESULTS", "DELETE_DATASET"):
        assert expected in actions, (expected, actions)

    rows = client.get("/api/audit-logs", headers=admin).json()
    assert any(row["action"] == "DELETE_DATASET" for row in rows)
    # History is kept after the cascade delete (target_id is not a FK).
    assert any(row["action"] == "UPLOAD_DATASET" for row in rows)
    filtered = client.get("/api/audit-logs?action=LOGIN&limit=5", headers=admin).json()
    assert filtered and all(row["action"] == "LOGIN" for row in filtered)

    assert client.get("/api/audit-logs", headers=marketer).status_code == 403


def test_login_failed_is_audited(client: TestClient) -> None:
    resp = client.post("/api/auth/login/json", json={"username": "admin", "password": "wrong"})
    assert resp.status_code == 401
    with session_scope() as db:
        row = db.scalar(select(AuditLog).where(AuditLog.action == "LOGIN_FAILED"))
        assert row is not None
        assert row.username == "admin"
        assert row.user_id is None


# ---------------------------------------------------------------------------
# Production security
# ---------------------------------------------------------------------------
def test_production_requires_real_jwt_secret(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("CS_ENV", "production")
    monkeypatch.setenv("CS_JWT_SECRET", "dev-only-change-me")
    with pytest.raises(RuntimeError, match="CS_JWT_SECRET"):
        Settings().validate()
    monkeypatch.setenv("CS_JWT_SECRET", "")
    with pytest.raises(RuntimeError, match="CS_JWT_SECRET"):
        Settings().validate()
    monkeypatch.setenv("CS_JWT_SECRET", "a-strong-random-secret")
    monkeypatch.setenv("CS_CORS_ORIGINS", "https://app.example.com")
    Settings().validate()  # no raise


def test_production_rejects_wildcard_cors(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("CS_ENV", "production")
    monkeypatch.setenv("CS_JWT_SECRET", "a-strong-random-secret")
    monkeypatch.setenv("CS_CORS_ORIGINS", "*")
    with pytest.raises(RuntimeError, match="CORS"):
        Settings().validate()


def test_cors_defaults_to_localhost_not_wildcard(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("CS_CORS_ORIGINS", raising=False)
    monkeypatch.delenv("CS_ENV", raising=False)
    settings = Settings()
    assert settings.cors_origins == ("http://localhost:5173", "http://localhost:8080")
    assert "*" not in settings.cors_origins
    # configured origins only
    monkeypatch.setenv("CS_CORS_ORIGINS", "https://a.example,https://b.example")
    assert Settings().cors_origins == ("https://a.example", "https://b.example")


def test_dev_environment_allows_default_secret(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("CS_ENV", raising=False)
    monkeypatch.delenv("CS_JWT_SECRET", raising=False)
    Settings().validate()  # development: default secret tolerated
    assert get_settings().env == "development"


# ---------------------------------------------------------------------------
# Concurrency: two parallel uploads + jobs must not overwrite each other
# ---------------------------------------------------------------------------
def test_two_parallel_jobs_keep_separate_results(client: TestClient, admin: dict[str, str]) -> None:
    from tests.backend.test_blackbox_edge_cases import _csv, _transactions

    uploads: dict[str, dict] = {}

    def upload(tag: int) -> None:
        df = _transactions(n=180, customers=18).assign(Quantity=lambda d: d["Quantity"] + tag)
        uploads[str(tag)] = client.post(
            "/api/datasets/upload",
            headers=admin,
            files={"file": (f"par_{tag}.csv", _csv(df), "text/csv")},
        ).json()

    threads = [threading.Thread(target=upload, args=(tag,)) for tag in (0, 1)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    assert len(uploads) == 2
    assert len({u["dataset_id"] for u in uploads.values()}) == 2

    jobs = []
    for tag in ("0", "1"):
        resp = client.post(
            "/api/jobs/run",
            headers=admin,
            json={
                "dataset_id": uploads[tag]["dataset_id"],
                "algorithms": ["kmeans"],
                "k_values": [2, 3],
            },
        )
        assert resp.status_code == 202, resp.text
        jobs.append(resp.json())

    statuses = [_wait_job(client, admin, job["job_id"]) for job in jobs]
    assert all(status["status"] == "SUCCEEDED" for status in statuses), statuses
    run_ids = [status["run_id"] for status in statuses]
    assert len(set(run_ids)) == 2
    for run_id in run_ids:
        payload = client.get(f"/api/results/{run_id}", headers=admin).json()
        assert payload["run_id"] == run_id
