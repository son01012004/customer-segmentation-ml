"""Phase E2 edge-case tests: encoding, token tampering, delete cleanup, dedupe.

These complement ``test_blackbox_edge_cases.py`` with real-world situations
that were not yet covered:

- a UTF-8 **BOM** CSV with **Vietnamese** column names and free text
  (``utf-8-sig`` round-trip through upload -> SchemaMapper -> clustering);
- a **tampered** JWT (valid token with one signature character flipped);
- deleting a dataset that already has a job / run / metrics / segments /
  marketing campaigns attached (no foreign-key error, no orphan rows);
- ingestion of the same file twice: the SHA-256 index must still hold a
  single batch (idempotency at the store level, not only the API counter).
"""

from __future__ import annotations

import io
import time
from collections.abc import Iterator
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from backend.app.db.models import (
    Dataset,
    MarketingCampaign,
    Metric,
    Run,
    Segment,
)
from backend.app.db.models import (
    Job as DbJob,
)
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


def _wait_job(client: TestClient, headers: dict[str, str], job_id: str, timeout: float = 600):
    deadline = time.time() + timeout
    while time.time() < deadline:
        status = client.get(f"/api/jobs/{job_id}", headers=headers).json()
        if status["status"] in {"SUCCEEDED", "FAILED"}:
            return status
        time.sleep(0.3)
    raise AssertionError(f"job {job_id} did not finish")


def _vietnamese_bom_csv(n: int = 400, customers: int = 40) -> bytes:
    """CSV encoded ``utf-8-sig`` with Vietnamese headers and free text."""
    rng = np.random.default_rng(7)
    df = pd.DataFrame(
        {
            "Mã đơn": [f"ĐƠN-{i // 3:05d}" for i in range(n)],
            "Mã sản phẩm": [f"SP{rng.integers(0, 10):02d}" for _ in range(n)],
            "Tên sản phẩm": "Áo dài lụa Hà Đông",
            "Số lượng": rng.integers(1, 5, n),
            "Ngày đặt": pd.Timestamp("2026-01-01")
            + pd.to_timedelta(rng.integers(0, 200, n), unit="D"),
            "Đơn giá": rng.uniform(2.0, 40.0, n),
            "Mã khách": rng.integers(1, customers + 1, n),
            "Quốc gia": "Việt Nam",
        }
    )
    buffer = io.BytesIO()
    df.to_csv(buffer, index=False, encoding="utf-8-sig")
    return buffer.getvalue()


# ---------------------------------------------------------------------------
# E2-01: UTF-8 BOM + Vietnamese text
# ---------------------------------------------------------------------------
def test_vietnamese_utf8_bom_csv_uploads_and_clusters(
    client: TestClient, admin: dict[str, str]
) -> None:
    content = _vietnamese_bom_csv()
    assert content.startswith(b"\xef\xbb\xbf")  # the BOM is really there

    mapping = {
        "InvoiceNo": "Mã đơn",
        "StockCode": "Mã sản phẩm",
        "Description": "Tên sản phẩm",
        "Quantity": "Số lượng",
        "InvoiceDate": "Ngày đặt",
        "UnitPrice": "Đơn giá",
        "CustomerID": "Mã khách",
        "Country": "Quốc gia",
    }
    upload = client.post(
        "/api/datasets/upload",
        headers=admin,
        files={"file": ("don_hang_tieng_viet.csv", content, "text/csv")},
        data={"column_mapping": __import__("json").dumps(mapping)},
    )
    assert upload.status_code == 200, upload.text
    body = upload.json()
    assert body["rows"] == 400
    assert body["mapping_source"] == "explicit"
    assert body["unmapped_canonical"] == []

    job = client.post(
        "/api/jobs/run",
        headers=admin,
        json={
            "dataset_id": body["dataset_id"],
            "algorithms": ["kmeans", "fuzzy_cmeans"],
            "k_values": [2, 3],
        },
    )
    assert job.status_code == 202, job.text
    status = _wait_job(client, admin, job.json()["job_id"])
    assert status["status"] == "SUCCEEDED", status

    result = client.get(f"/api/results/{status['run_id']}", headers=admin).json()
    assert [row["algorithm"] for row in result["algorithms"]] == ["kmeans", "fuzzy_cmeans"]
    for row in result["algorithms"]:
        assert row["status"] == "SUCCESS"
        assert np.isfinite(row["silhouette"])


# ---------------------------------------------------------------------------
# E2-02: tampered JWT signature
# ---------------------------------------------------------------------------
def test_tampered_token_signature_returns_401(client: TestClient) -> None:
    token = client.post(
        "/api/auth/login/json", json={"username": "admin", "password": "admin123"}
    ).json()["access_token"]

    header, payload, signature = token.split(".")
    tampered = f"{header}.{payload}.{signature[:-1]}{'A' if signature[-1] != 'A' else 'B'}"

    for path in ("/api/datasets", "/api/auth/me"):
        resp = client.get(path, headers={"Authorization": f"Bearer {tampered}"})
        assert resp.status_code == 401, path
    # The genuine token still works (we only changed the signature).
    assert (
        client.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"}).status_code == 200
    )


# ---------------------------------------------------------------------------
# E2-03: delete a dataset that has job / run / metrics / segments / campaigns
# ---------------------------------------------------------------------------
def _dependent_counts(run_ref: str) -> dict[str, int]:
    with session_scope() as db:
        run = db.scalar(select(Run).where(Run.run_ref == run_ref))
        return {
            "datasets": db.scalar(select(func.count()).select_from(Dataset)),
            "jobs": db.scalar(select(func.count()).select_from(DbJob)),
            "runs": db.scalar(select(func.count()).select_from(Run)),
            "metrics": db.scalar(select(func.count()).select_from(Metric)),
            "segments": db.scalar(select(func.count()).select_from(Segment)),
            "campaigns": db.scalar(select(func.count()).select_from(MarketingCampaign)),
            "run_linked_to_dataset": int(run is not None and run.dataset_id is not None),
        }


def test_delete_dataset_with_dependents_does_not_raise(
    client: TestClient, admin: dict[str, str]
) -> None:
    """Deleting a dataset that already produced a run must not raise an FK error."""
    from tests.backend.test_blackbox_edge_cases import _csv, _transactions

    upload = client.post(
        "/api/datasets/upload",
        headers=admin,
        files={"file": ("tx.csv", _csv(_transactions()), "text/csv")},
    ).json()
    job = client.post(
        "/api/jobs/run",
        headers=admin,
        json={"dataset_id": upload["dataset_id"], "algorithms": ["kmeans"], "k_values": [2, 3]},
    ).json()
    status = _wait_job(client, admin, job["job_id"])
    assert status["status"] == "SUCCEEDED", status
    before = _dependent_counts(status["run_id"])
    assert before["jobs"] == 1 and before["runs"] == 1
    assert before["metrics"] >= 1 and before["segments"] >= 1 and before["campaigns"] >= 1

    resp = client.delete(f"/api/datasets/{upload['dataset_id']}", headers=admin)
    assert resp.status_code == 204, resp.text
    # Deleting again is a clean 404, not a crash.
    assert client.delete(f"/api/datasets/{upload['dataset_id']}", headers=admin).status_code == 404


def test_delete_dataset_cascades_dependents(client: TestClient, admin: dict[str, str]) -> None:
    """BB-21 (BUG-04 fixed): delete cascades the DB rows and the JSON artefacts."""
    from tests.backend.test_blackbox_edge_cases import _csv, _transactions

    upload = client.post(
        "/api/datasets/upload",
        headers=admin,
        files={"file": ("tx.csv", _csv(_transactions()), "text/csv")},
    ).json()
    job = client.post(
        "/api/jobs/run",
        headers=admin,
        json={"dataset_id": upload["dataset_id"], "algorithms": ["kmeans"], "k_values": [2, 3]},
    ).json()
    status = _wait_job(client, admin, job["job_id"])
    assert status["status"] == "SUCCEEDED", status
    run_ref = status["run_id"]

    # The job/run rows must be linked to the dataset row (not None).
    before = _dependent_counts(run_ref)
    assert before["run_linked_to_dataset"] == 1

    # The run result JSON exists on disk before the delete.
    results_dir = Path(client.app.state.settings.results_dir)
    assert (results_dir / run_ref / "result.json").exists()

    assert client.delete(f"/api/datasets/{upload['dataset_id']}", headers=admin).status_code == 204

    after = _dependent_counts(run_ref)
    assert after["jobs"] == 0
    assert after["runs"] == 0
    assert after["metrics"] == 0
    assert after["segments"] == 0
    assert after["campaigns"] == 0
    assert after["datasets"] == 0
    assert client.get("/api/datasets", headers=admin).json() == []
    assert client.get("/api/results", headers=admin).json() == []
    assert client.get(f"/api/results/{run_ref}", headers=admin).status_code == 404
    # No orphan JSON left on disk either.
    assert not (results_dir / run_ref).exists()


# ---------------------------------------------------------------------------
# E2-04: ingestion twice -> single batch in the SHA-256 index
# ---------------------------------------------------------------------------
def test_ingestion_twice_keeps_single_sha256_batch(
    client: TestClient, admin: dict[str, str], tmp_path: Path
) -> None:
    import json

    inbox = tmp_path / "inbox"
    inbox.mkdir()
    from tests.backend.test_blackbox_edge_cases import _transactions

    content = _transactions()
    content.to_csv(inbox / "batch1.csv", index=False)
    # Same rows under a different file name: only SHA-256 can catch this one
    # (the connector's in-memory seen-set is keyed by path, not content).
    content.to_csv(inbox / "batch1_copy.csv", index=False)

    payload = {
        "action": "enable",
        "connector": "watch_folder",
        "source_path": str(inbox),
        "interval_seconds": 3600,
    }
    first = client.post("/api/ingestion/schedule", headers=admin, json=payload)
    assert first.status_code == 200, first.text
    assert first.json()["batches"] == 1
    # Re-run the same ingestion job: a new connector pass, same SHA-256 content.
    again = client.post(
        "/api/ingestion/schedule", headers=admin, json={**payload, "action": "enable"}
    )
    assert again.status_code == 200, again.text
    assert again.json()["batches"] == 1

    lake = Path(client.app.state.settings.ingestion_dir) / "ingest_watch_folder"
    index = json.loads((lake / "_index.json").read_text(encoding="utf-8"))
    assert len(index) == 1
    ((sha, meta),) = index.items()
    assert len(sha) == 64 and meta["rows"] > 0
    assert len(list((lake / "batches").glob("*/data.parquet"))) == 1

    # The audit log records both attempts: first stored, second a duplicate.
    audit = [
        json.loads(line) for line in (lake / "audit.jsonl").read_text(encoding="utf-8").splitlines()
    ]
    assert [record["duplicate"] for record in audit] == [False, True]
