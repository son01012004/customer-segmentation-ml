"""Black-box / edge-case tests for the API (Phase 3 QA).

Covers real-world failure modes that unit tests usually miss:

- malformed, empty or unparsable uploads;
- datasets missing required canonical columns;
- dirty data (negative quantities, zero prices, missing customer ids);
- re-running the pipeline twice must be idempotent (no duplicated rows);
- ingestion of the same batch twice is deduplicated;
- advanced RBAC (forged / expired tokens, marketer mutations);
- two concurrent clustering jobs on different datasets must not race.
"""

from __future__ import annotations

import io
import json
import math
import time
from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from backend.app.auth import create_access_token
from backend.app.db.models import Job as DbJob
from backend.app.db.models import Metric, Run
from backend.app.db.session import session_scope
from backend.app.main import create_app
from backend.app.seed import seed_all
from backend.app.settings import reset_settings
from fastapi.testclient import TestClient
from sqlalchemy import func, select

pytestmark = pytest.mark.integration


@pytest.fixture()
def client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[TestClient]:
    monkeypatch.setenv("CS_BACKEND_HOME", str(tmp_path / "home"))
    monkeypatch.setenv("CS_JWT_SECRET", "test-secret")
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


def _csv(df: pd.DataFrame) -> bytes:
    buf = io.BytesIO()
    df.to_csv(buf, index=False)
    return buf.getvalue()


def _transactions(n: int = 400, customers: int = 40, seed: int = 3) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    return pd.DataFrame(
        {
            "InvoiceNo": [f"INV{i // 3:05d}" for i in range(n)],
            "StockCode": [f"SKU{rng.integers(0, 10):02d}" for _ in range(n)],
            "Description": "Item",
            "Quantity": rng.integers(1, 5, n),
            "InvoiceDate": pd.Timestamp("2026-01-01")
            + pd.to_timedelta(rng.integers(0, 200, n), unit="D"),
            "UnitPrice": rng.uniform(2.0, 40.0, n),
            "CustomerID": rng.integers(1, customers + 1, n),
            "Country": "Vietnam",
        }
    )


def _wait_job(client: TestClient, headers: dict[str, str], job_id: str, timeout: float = 600):
    deadline = time.time() + timeout
    while time.time() < deadline:
        status = client.get(f"/api/jobs/{job_id}", headers=headers).json()
        if status["status"] in {"SUCCEEDED", "FAILED"}:
            return status
        time.sleep(0.3)
    raise AssertionError(f"job {job_id} did not finish")


def _assert_finite_result(result: dict) -> None:
    for row in result["algorithms"]:
        for key, value in row.items():
            if isinstance(value, float):
                assert math.isfinite(value), f"non-finite {key}={value} in {row['algorithm']}"


# ---------------------------------------------------------------------------
# Upload validation (BB-01 .. BB-04)
# ---------------------------------------------------------------------------
def test_empty_upload_returns_400(client: TestClient, admin: dict[str, str]) -> None:
    resp = client.post(
        "/api/datasets/upload", headers=admin, files={"file": ("empty.csv", b"", "text/csv")}
    )
    assert resp.status_code == 400
    assert "empty" in resp.json()["detail"]


def test_unsupported_format_returns_422(client: TestClient, admin: dict[str, str]) -> None:
    resp = client.post(
        "/api/datasets/upload",
        headers=admin,
        files={"file": ("notes.txt", b"a,b\n1,2\n", "text/plain")},
    )
    assert resp.status_code == 422
    assert "unsupported file type" in resp.json()["detail"]


def test_corrupt_file_returns_422_not_crash(client: TestClient, admin: dict[str, str]) -> None:
    resp = client.post(
        "/api/datasets/upload",
        headers=admin,
        files={"file": ("broken.parquet", b"not a parquet file", "application/octet-stream")},
    )
    assert resp.status_code == 422
    assert "failed to parse" in resp.json()["detail"]
    # Server still healthy afterwards.
    assert client.get("/api/health").status_code == 200


def test_invalid_column_mapping_json_returns_422(client: TestClient, admin: dict[str, str]) -> None:
    resp = client.post(
        "/api/datasets/upload",
        headers=admin,
        files={"file": ("tx.csv", _csv(_transactions()), "text/csv")},
        data={"column_mapping": "{not-json"},
    )
    assert resp.status_code == 422


def test_mapping_to_unknown_column_returns_422(client: TestClient, admin: dict[str, str]) -> None:
    resp = client.post(
        "/api/datasets/upload",
        headers=admin,
        files={"file": ("tx.csv", _csv(_transactions()), "text/csv")},
        data={"column_mapping": json.dumps({"CustomerID": "does_not_exist"})},
    )
    assert resp.status_code == 400
    assert "schema mapping failed" in resp.json()["detail"]


def test_dataset_without_required_columns_is_rejected(
    client: TestClient, admin: dict[str, str]
) -> None:
    """A frame with no recognised transaction columns must not be persisted."""
    df = pd.DataFrame({"foo": [1, 2, 3], "bar": ["a", "b", "c"]})
    resp = client.post(
        "/api/datasets/upload",
        headers=admin,
        files={"file": ("missing.csv", _csv(df), "text/csv")},
    )
    assert resp.status_code == 400
    assert "schema mapping failed" in resp.json()["detail"]
    assert client.get("/api/datasets", headers=admin).json() == []


def test_upload_with_revenue_only_derives_unit_price(
    client: TestClient, admin: dict[str, str]
) -> None:
    """A source with ``amount`` but no price still maps (UnitPrice derived)."""
    df = pd.DataFrame(
        {
            "order_id": ["O1", "O2", "O3"],
            "sku": ["S1", "S2", "S1"],
            "units": [2, 1, 3],
            "order_date": pd.Timestamp("2026-01-01"),
            "amount": [20.0, 10.0, 30.0],
            "buyer": [1, 2, 1],
        }
    )
    resp = client.post(
        "/api/datasets/upload", headers=admin, files={"file": ("rev.csv", _csv(df), "text/csv")}
    )
    assert resp.status_code == 200, resp.text
    assert resp.json()["mapping_source"] == "alias"


# ---------------------------------------------------------------------------
# Dirty data (BB-05 .. BB-07)
# ---------------------------------------------------------------------------
def _dirty_frame(n: int = 300) -> pd.DataFrame:
    return pd.DataFrame(
        {
            "InvoiceNo": [f"I{i // 3}" for i in range(n)],
            "StockCode": "SKU1",
            "Description": "x",
            "Quantity": [-1] * 100 + [2] * 200,  # returns
            "InvoiceDate": pd.Timestamp("2026-01-01"),
            "UnitPrice": [0.0] * 100 + [10.0] * 200,  # free items
            "CustomerID": [None] * 50 + [(i % 20) + 1 for i in range(50, n)],
            "Country": "VN",
        }
    )


def test_dirty_data_pipeline_has_finite_metrics(client: TestClient, admin: dict[str, str]) -> None:
    upload = client.post(
        "/api/datasets/upload",
        headers=admin,
        files={"file": ("dirty.csv", _csv(_dirty_frame()), "text/csv")},
    )
    assert upload.status_code == 200, upload.text
    resp = client.post(
        "/api/jobs/run",
        headers=admin,
        json={
            "dataset_id": upload.json()["dataset_id"],
            "algorithms": ["kmeans", "dbscan"],
            "k_values": [2, 3],
            "total_budget": 500,
        },
    )
    assert resp.status_code == 202
    status = _wait_job(client, admin, resp.json()["job_id"])
    assert status["status"] == "SUCCEEDED", status
    result = client.get(f"/api/results/{status['run_id']}", headers=admin).json()
    _assert_finite_result(result)
    assert result["segments"]


def test_rerun_same_dataset_is_idempotent(client: TestClient, admin: dict[str, str]) -> None:
    """Running twice must not duplicate metrics or corrupt the stored result."""
    upload = client.post(
        "/api/datasets/upload",
        headers=admin,
        files={"file": ("tx.csv", _csv(_transactions()), "text/csv")},
    ).json()
    run_ids = []
    for _ in range(2):
        job = client.post(
            "/api/jobs/run",
            headers=admin,
            json={"dataset_id": upload["dataset_id"], "algorithms": ["kmeans"], "k_values": [2, 3]},
        ).json()
        status = _wait_job(client, admin, job["job_id"])
        assert status["status"] == "SUCCEEDED", status
        run_ids.append(status["run_id"])
    assert len(set(run_ids)) == 2  # distinct runs, no overwrite
    with session_scope() as db:
        for run_ref in run_ids:
            run = db.scalar(select(Run).where(Run.run_ref == run_ref))
            assert run is not None
            n = db.scalar(select(func.count()).select_from(Metric).where(Metric.run_id == run.id))
            assert n == 1  # exactly one metric row per algorithm, no duplicates
        assert db.scalar(select(func.count()).select_from(DbJob)) == 2


def test_ingestion_twice_deduplicates_batches(
    client: TestClient, admin: dict[str, str], tmp_path: Path
) -> None:
    inbox = tmp_path / "inbox"
    inbox.mkdir()
    _transactions().to_csv(inbox / "batch1.csv", index=False)

    payload = {
        "action": "enable",
        "connector": "watch_folder",
        "source_path": str(inbox),
        "interval_seconds": 3600,
    }
    first = client.post("/api/ingestion/schedule", headers=admin, json=payload)
    assert first.status_code == 200, first.text
    assert first.json()["batches"] == 1

    # Same file still in the inbox -> must not create a second batch (SHA-256 dedupe).
    second = client.post("/api/ingestion/schedule", headers=admin, json=payload)
    assert second.status_code == 200, second.text
    assert second.json()["batches"] == 1


# ---------------------------------------------------------------------------
# Advanced RBAC (BB-08 .. BB-10)
# ---------------------------------------------------------------------------
def test_forged_token_returns_401(client: TestClient) -> None:
    forged = create_access_token("admin", role="admin", secret="wrong-secret")
    assert (
        client.get("/api/datasets", headers={"Authorization": f"Bearer {forged}"}).status_code
        == 401
    )


def test_expired_token_returns_401(client: TestClient) -> None:
    expired = create_access_token("admin", role="admin", expires_minutes=-5, secret="test-secret")
    assert (
        client.get("/api/datasets", headers={"Authorization": f"Bearer {expired}"}).status_code
        == 401
    )


def test_token_for_deleted_user_returns_401(client: TestClient) -> None:
    token = create_access_token("ghost", role="admin", secret="test-secret")
    assert (
        client.get("/api/datasets", headers={"Authorization": f"Bearer {token}"}).status_code == 401
    )


def test_marketer_mutations_all_forbidden(
    client: TestClient, marketer: dict[str, str], admin: dict[str, str]
) -> None:
    dataset = client.post(
        "/api/datasets/upload",
        headers=admin,
        files={"file": ("tx.csv", _csv(_transactions()), "text/csv")},
    ).json()
    cases = [
        client.post(
            "/api/datasets/upload",
            headers=marketer,
            files={"file": ("tx.csv", _csv(_transactions()), "text/csv")},
        ),
        client.delete(f"/api/datasets/{dataset['dataset_id']}", headers=marketer),
        client.post("/api/jobs/run", headers=marketer, json={"dataset_id": dataset["dataset_id"]}),
        client.post("/api/ingestion/schedule", headers=marketer, json={"action": "disable"}),
    ]
    assert [c.status_code for c in cases] == [403, 403, 403, 403]


def test_marketer_reads_results(client: TestClient, marketer: dict[str, str]) -> None:
    for path in ("/api/datasets", "/api/results", "/api/jobs", "/api/ingestion/status"):
        assert client.get(path, headers=marketer).status_code == 200, path


def test_dataset_without_customer_id_fails_job_with_clear_error(
    client: TestClient, admin: dict[str, str]
) -> None:
    """No CustomerID column -> the job fails with an actionable message."""
    df = _transactions().drop(columns=["CustomerID"])
    upload = client.post(
        "/api/datasets/upload", headers=admin, files={"file": ("nocust.csv", _csv(df), "text/csv")}
    )
    assert upload.status_code == 200, upload.text
    job = client.post(
        "/api/jobs/run",
        headers=admin,
        json={"dataset_id": upload.json()["dataset_id"], "algorithms": ["kmeans"], "k_values": [2]},
    ).json()
    status = _wait_job(client, admin, job["job_id"])
    assert status["status"] == "FAILED"
    assert "CustomerID" in status["error"]


# ---------------------------------------------------------------------------
# Concurrency (BB-11)
# ---------------------------------------------------------------------------
def test_two_concurrent_jobs_do_not_race(client: TestClient, admin: dict[str, str]) -> None:
    datasets = [
        client.post(
            "/api/datasets/upload",
            headers=admin,
            files={"file": (f"tx{i}.csv", _csv(_transactions(seed=i + 10)), "text/csv")},
        ).json()["dataset_id"]
        for i in range(2)
    ]

    def submit(dataset_id: str) -> str:
        return client.post(
            "/api/jobs/run",
            headers=admin,
            json={"dataset_id": dataset_id, "algorithms": ["kmeans"], "k_values": [2, 3]},
        ).json()["job_id"]

    with ThreadPoolExecutor(max_workers=2) as pool:
        job_ids = list(pool.map(submit, datasets))

    statuses = [_wait_job(client, admin, job_id) for job_id in job_ids]
    assert [s["status"] for s in statuses] == ["SUCCEEDED", "SUCCEEDED"]
    run_ids = {s["run_id"] for s in statuses}
    assert len(run_ids) == 2  # no result file overwritten

    for status in statuses:
        result = client.get(f"/api/results/{status['run_id']}", headers=admin).json()
        assert result["run_id"] == status["run_id"]
        assert result["dataset_id"] in datasets
        _assert_finite_result(result)
