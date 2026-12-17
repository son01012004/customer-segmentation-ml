"""API tests for the FastAPI backend.

Each test gets an isolated ``CS_BACKEND_HOME`` (tmp dir) so uploaded datasets,
jobs and results never leak between tests or into the repo.
"""

from __future__ import annotations

import io
import json
import time
from collections.abc import Iterator
from pathlib import Path

import pandas as pd
import pytest
from backend.app.main import create_app
from backend.app.settings import reset_settings
from fastapi.testclient import TestClient


@pytest.fixture()
def client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[TestClient]:
    monkeypatch.setenv("CS_BACKEND_HOME", str(tmp_path / "home"))
    reset_settings()
    with TestClient(create_app()) as test_client:
        from backend.app.seed import seed_all

        seed_all(with_benchmark=False)
        yield test_client
    reset_settings()


@pytest.fixture()
def admin_headers(client: TestClient) -> dict[str, str]:
    resp = client.post("/api/auth/login/json", json={"username": "admin", "password": "admin123"})
    assert resp.status_code == 200, resp.text
    return {"Authorization": f"Bearer {resp.json()['access_token']}"}


def _transactions(n: int = 600, customers: int = 40, seed: int = 0) -> pd.DataFrame:
    import numpy as np

    rng = np.random.default_rng(seed)
    rows = []
    for i in range(n):
        rows.append(
            {
                "InvoiceNo": f"INV{i // 3:05d}",
                "StockCode": f"SKU{rng.integers(0, 12):02d}",
                "Description": "Item",
                "Quantity": int(rng.integers(1, 5)),
                "InvoiceDate": pd.Timestamp("2026-01-01")
                + pd.Timedelta(days=int(rng.integers(0, 180))),
                "UnitPrice": float(rng.uniform(2.0, 40.0)),
                "CustomerID": int(rng.integers(1, customers + 1)),
                "Country": "Vietnam",
            }
        )
    return pd.DataFrame(rows)


def _csv_bytes(df: pd.DataFrame) -> bytes:
    buf = io.BytesIO()
    df.to_csv(buf, index=False)
    return buf.getvalue()


def test_health(client: TestClient) -> None:
    resp = client.get("/api/health")
    assert resp.status_code == 200
    assert resp.json()["status"] == "ok"


def test_upload_canonical_dataset(client: TestClient, admin_headers: dict[str, str]) -> None:
    content = _csv_bytes(_transactions())
    resp = client.post(
        "/api/datasets/upload",
        headers=admin_headers,
        files={"file": ("tx.csv", content, "text/csv")},
    )
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["rows"] == 600
    assert body["mapping_source"] == "alias"
    assert body["sha256"]
    assert body["unmapped_canonical"] == []
    # Listed afterwards.
    listed = client.get("/api/datasets", headers=admin_headers).json()
    assert [d["dataset_id"] for d in listed] == [body["dataset_id"]]


def test_upload_with_explicit_mapping_for_foreign_schema(
    client: TestClient, admin_headers: dict[str, str]
) -> None:
    df = (
        _transactions()
        .rename(
            columns={
                "InvoiceNo": "order_id",
                "StockCode": "sku",
                "Quantity": "qty",
                "InvoiceDate": "order_ts",
                "UnitPrice": "price",
                "CustomerID": "buyer",
            }
        )
        .drop(columns=["Description", "Country"])
    )
    mapping = {
        "InvoiceNo": "order_id",
        "StockCode": "sku",
        "Quantity": "qty",
        "InvoiceDate": "order_ts",
        "UnitPrice": "price",
        "CustomerID": "buyer",
    }
    resp = client.post(
        "/api/datasets/upload",
        headers=admin_headers,
        files={"file": ("foreign.csv", _csv_bytes(df), "text/csv")},
        data={"column_mapping": json.dumps(mapping)},
    )
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["mapping_source"] == "explicit"
    assert body["resolved_mapping"]["CustomerID"] == "buyer"


def test_upload_parquet(client: TestClient, tmp_path: Path, admin_headers: dict[str, str]) -> None:
    path = tmp_path / "tx.parquet"
    _transactions().to_parquet(path, index=False)
    resp = client.post(
        "/api/datasets/upload",
        headers=admin_headers,
        files={"file": ("tx.parquet", path.read_bytes(), "application/octet-stream")},
    )
    assert resp.status_code == 200, resp.text


def test_upload_rejects_bad_mapping_json(client: TestClient, admin_headers: dict[str, str]) -> None:
    resp = client.post(
        "/api/datasets/upload",
        headers=admin_headers,
        files={"file": ("tx.csv", _csv_bytes(_transactions()), "text/csv")},
        data={"column_mapping": "{not json"},
    )
    assert resp.status_code == 422


def test_upload_rejects_unsupported_type(client: TestClient, admin_headers: dict[str, str]) -> None:
    resp = client.post(
        "/api/datasets/upload",
        headers=admin_headers,
        files={"file": ("tx.txt", b"a,b\n1,2\n", "text/plain")},
    )
    assert resp.status_code == 422


def test_upload_rejects_empty(client: TestClient, admin_headers: dict[str, str]) -> None:
    resp = client.post(
        "/api/datasets/upload", headers=admin_headers, files={"file": ("tx.csv", b"", "text/csv")}
    )
    assert resp.status_code == 400


def test_run_job_unknown_dataset(client: TestClient, admin_headers: dict[str, str]) -> None:
    resp = client.post("/api/jobs/run", headers=admin_headers, json={"dataset_id": "ds_nope"})
    assert resp.status_code == 404


def test_unknown_job_and_result_are_404(client: TestClient, admin_headers: dict[str, str]) -> None:
    assert client.get("/api/jobs/job_nope", headers=admin_headers).status_code == 404
    assert client.get("/api/results/run_nope", headers=admin_headers).status_code == 404


def test_full_job_flow(client: TestClient, admin_headers: dict[str, str]) -> None:
    up = client.post(
        "/api/datasets/upload",
        headers=admin_headers,
        files={"file": ("tx.csv", _csv_bytes(_transactions()), "text/csv")},
    ).json()
    resp = client.post(
        "/api/jobs/run",
        headers=admin_headers,
        json={
            "dataset_id": up["dataset_id"],
            "algorithms": ["kmeans", "dbscan", "gmm"],
            "k_values": [2, 3, 4],
            "total_budget": 1000,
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
    assert status["run_id"]

    result = client.get(f"/api/results/{status['run_id']}", headers=admin_headers).json()
    assert result["chosen_k"] >= 2
    assert len(result["algorithms"]) == 3
    for row in result["algorithms"]:
        if row["silhouette"] is not None:
            assert -1.0 <= row["silhouette"] <= 1.0
        assert 0.0 <= row["noise_ratio"] <= 1.0
        assert row["status"] in {"SUCCESS", "DEGENERATE", "FAILED"}
    assert result["segments"]
    budgets = [seg["budget"] for seg in result["segments"]]
    assert sum(budgets) == pytest.approx(1000, abs=0.5)
    assert result["marketing"]["binding"] is False
    for seg in result["segments"]:
        assert seg["channels"]
        assert seg["offer"]
        assert seg["kpi_targets"]


def test_ingestion_schedule_enable_disable(
    client: TestClient, tmp_path: Path, admin_headers: dict[str, str]
) -> None:
    inbox = tmp_path / "inbox"
    inbox.mkdir()
    _transactions().to_csv(inbox / "batch1.csv", index=False)

    resp = client.post(
        "/api/ingestion/schedule",
        headers=admin_headers,
        json={
            "action": "enable",
            "connector": "watch_folder",
            "source_path": str(inbox),
            "interval_seconds": 3600,
        },
    )
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["enabled"] is True
    assert body["batches"] == 1

    status = client.get("/api/ingestion/status", headers=admin_headers).json()
    assert status["backend"] in {"apscheduler", "thread"}
    assert status["jobs"][0]["job_id"] == body["job_id"]

    resp = client.post(
        "/api/ingestion/schedule",
        headers=admin_headers,
        json={"action": "disable", "connector": "watch_folder"},
    )
    assert resp.status_code == 200
    assert resp.json()["enabled"] is False


def test_ingestion_schedule_requires_source(
    client: TestClient, admin_headers: dict[str, str]
) -> None:
    resp = client.post(
        "/api/ingestion/schedule",
        headers=admin_headers,
        json={"action": "enable", "connector": "mock_api"},
    )
    assert resp.status_code == 422
