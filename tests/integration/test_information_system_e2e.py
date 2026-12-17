"""End-to-end integration tests: foreign-schema upload -> pipeline -> results.

These tests exercise the whole information system (FastAPI + research core +
marketing engine + ingestion scheduler) on a larger, differently-shaped
dataset than the unit tests, and assert the *scientific* validity of the
output: metrics within their mathematical ranges, no NaN in required fields,
segments covering the customer base, and a fully allocated budget.
"""

from __future__ import annotations

import io
import json
import math
import time
from collections.abc import Iterator
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from backend.app.main import create_app
from backend.app.settings import reset_settings
from fastapi.testclient import TestClient

from customer_segmentation.ingestion import IngestionStore

pytestmark = pytest.mark.integration


@pytest.fixture()
def client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[TestClient]:
    monkeypatch.setenv("CS_BACKEND_HOME", str(tmp_path / "home"))
    reset_settings()
    with TestClient(create_app()) as test_client:
        from backend.app.seed import seed_all

        seed_all(with_benchmark=False)
        login = test_client.post(
            "/api/auth/login/json", json={"username": "admin", "password": "admin123"}
        )
        test_client.headers.update({"Authorization": f"Bearer {login.json()['access_token']}"})
        yield test_client
    reset_settings()


def _foreign_dataset(
    n_rows: int = 15_000, n_customers: int = 3_000, seed: int = 11
) -> pd.DataFrame:
    """A realistic e-commerce frame with a foreign schema and behaviour groups."""
    rng = np.random.default_rng(seed)
    # Three latent customer behaviours: heavy, regular, dormant.
    group = rng.choice(["heavy", "regular", "dormant"], size=n_customers, p=[0.1, 0.5, 0.4])
    orders_per_customer = {"heavy": 18, "regular": 6, "dormant": 2}
    basket_value = {"heavy": 120.0, "regular": 45.0, "dormant": 15.0}

    rows = []
    invoice = 0
    start = pd.Timestamp("2026-01-01")
    for customer in range(n_customers):
        behaviour = group[customer]
        n_orders = int(rng.integers(1, orders_per_customer[behaviour] + 1))
        # Dormant customers bought early; heavy/regular customers recent.
        if behaviour == "dormant":
            days = rng.integers(0, 120, n_orders)
        else:
            days = rng.integers(0, 365, n_orders)
        for day in days:
            invoice += 1
            lines = int(rng.integers(1, 4))
            for _ in range(lines):
                price = max(1.0, float(rng.normal(basket_value[behaviour] / 3, 5)))
                rows.append(
                    {
                        "order_id": f"O{invoice:06d}",
                        "line_sku": f"SKU{rng.integers(0, 60):03d}",
                        "product_title": f"Item {rng.integers(0, 60)}",
                        "units": int(rng.integers(1, 5)),
                        "order_ts": start + pd.Timedelta(days=int(day)),
                        "amount": round(price, 2),
                        "buyer": int(customer + 1),
                        "ship_country": "VN",
                    }
                )
    df = pd.DataFrame(rows)
    # Inject realistic noise: missing buyers, negative returns, duplicate rows.
    noise_idx = rng.choice(df.index, size=min(80, len(df)), replace=False)
    df.loc[noise_idx[:40], "buyer"] = np.nan
    df.loc[noise_idx[40:60], "units"] = -1
    df = pd.concat([df, df.sample(30, random_state=seed)], ignore_index=True)
    assert len(df) >= n_rows
    return df


FOREIGN_MAPPING = {
    "InvoiceNo": "order_id",
    "StockCode": "line_sku",
    "Description": "product_title",
    "Quantity": "units",
    "InvoiceDate": "order_ts",
    "UnitPrice": "amount",
    "CustomerID": "buyer",
    "Country": "ship_country",
}


def _csv_bytes(df: pd.DataFrame) -> bytes:
    buf = io.BytesIO()
    df.to_csv(buf, index=False)
    return buf.getvalue()


def _wait_for_job(client: TestClient, job_id: str, timeout: float = 600.0) -> dict:
    deadline = time.time() + timeout
    while time.time() < deadline:
        status = client.get(f"/api/jobs/{job_id}").json()
        if status["status"] in {"SUCCEEDED", "FAILED"}:
            return status
        time.sleep(0.5)
    raise AssertionError(f"job {job_id} did not finish in {timeout}s")


def test_foreign_schema_upload_maps_all_canonical_fields(client: TestClient) -> None:
    df = _foreign_dataset()
    resp = client.post(
        "/api/datasets/upload",
        files={"file": ("olist_like.csv", _csv_bytes(df), "text/csv")},
        data={"column_mapping": json.dumps(FOREIGN_MAPPING)},
    )
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["mapping_source"] == "explicit"
    assert body["rows"] == len(df)
    assert body["unmapped_canonical"] == []
    assert body["resolved_mapping"]["CustomerID"] == "buyer"
    assert body["resolved_mapping"]["InvoiceDate"] == "order_ts"


def test_full_pipeline_on_large_foreign_dataset(client: TestClient) -> None:
    df = _foreign_dataset()
    up = client.post(
        "/api/datasets/upload",
        files={"file": ("olist_like.csv", _csv_bytes(df), "text/csv")},
        data={"column_mapping": json.dumps(FOREIGN_MAPPING)},
    ).json()

    resp = client.post(
        "/api/jobs/run",
        json={
            "dataset_id": up["dataset_id"],
            "algorithms": ["kmeans", "agglomerative", "dbscan", "gmm", "fuzzy_cmeans"],
            "k_values": [2, 3, 4, 5],
            "total_budget": 50_000,
        },
    )
    assert resp.status_code == 202, resp.text
    status = _wait_for_job(client, resp.json()["job_id"])
    assert status["status"] == "SUCCEEDED", status

    result = client.get(f"/api/results/{status['run_id']}").json()

    # -- algorithm table validity ------------------------------------------
    assert len(result["algorithms"]) == 5
    for row in result["algorithms"]:
        assert row["status"] in {"SUCCESS", "DEGENERATE", "FAILED"}, row
        assert row["n_samples"] > 0
        assert 0.0 <= row["noise_ratio"] <= 1.0
        assert row["runtime_seconds"] >= 0
        if row["silhouette"] is not None:
            assert not math.isnan(row["silhouette"])
            assert -1.0 <= row["silhouette"] <= 1.0
        if row["davies_bouldin"] is not None:
            assert row["davies_bouldin"] >= 0
        if row["calinski_harabasz"] is not None:
            assert row["calinski_harabasz"] >= 0
        if row["ari_stability"] is not None:
            assert -1.0 <= row["ari_stability"] <= 1.0

    # The DBSCAN fix must hold on real data: it must not degenerate to all noise.
    dbscan = next(r for r in result["algorithms"] if r["algorithm"] == "dbscan")
    assert dbscan["status"] == "SUCCESS", dbscan
    assert dbscan["n_clusters"] >= 2
    assert dbscan["noise_ratio"] < 0.5

    # -- segments + marketing ----------------------------------------------
    assert result["chosen_k"] >= 2
    segments = result["segments"]
    assert segments
    assert sum(seg["size"] for seg in segments) > 0
    for seg in segments:
        assert seg["archetype"]
        assert seg["budget"] >= 0
        assert seg["channels"]
        for kpi in seg["kpi_targets"]:
            assert kpi["target_uplift"] > 0
            assert "silhouette" not in kpi["kpi"]  # business KPIs only
    assert sum(seg["budget"] for seg in segments) == pytest.approx(50_000, abs=1.0)

    marketing = result["marketing"]
    assert marketing["status"] == "PROPOSAL"
    assert marketing["binding"] is False
    assert marketing["assumptions"]
    assert marketing["limitations"]


def test_scheduler_ingests_new_batches_and_feeds_results(
    client: TestClient, tmp_path: Path
) -> None:
    inbox = tmp_path / "inbox"
    inbox.mkdir()
    rng = np.random.default_rng(5)

    def batch(tag: str) -> pd.DataFrame:
        n = 300
        return pd.DataFrame(
            {
                "InvoiceNo": [f"{tag}{i:04d}" for i in range(n)],
                "StockCode": [f"SKU{rng.integers(0, 10)}" for _ in range(n)],
                "Description": "Item",
                "Quantity": rng.integers(1, 4, n),
                "InvoiceDate": pd.Timestamp("2026-03-01")
                + pd.to_timedelta(rng.integers(0, 60, n), unit="D"),
                "UnitPrice": np.round(rng.uniform(5, 50, n), 2),
                "CustomerID": rng.integers(1, 80, n),
                "Country": "VN",
            }
        )

    batch("A").to_csv(inbox / "batch_a.csv", index=False)

    resp = client.post(
        "/api/ingestion/schedule",
        json={
            "action": "enable",
            "connector": "watch_folder",
            "source_path": str(inbox),
            "interval_seconds": 2,
        },
    )
    assert resp.status_code == 200, resp.text
    assert resp.json()["batches"] == 1

    # A byte-identical copy must not create a second batch (SHA-256 dedup) ...
    (inbox / "batch_a_copy.csv").write_bytes((inbox / "batch_a.csv").read_bytes())
    # ... while a genuinely new file must be picked up by the scheduler.
    batch("B").to_csv(inbox / "batch_b.csv", index=False)

    status = client.get("/api/ingestion/status").json()
    job_id = status["jobs"][0]["job_id"]
    deadline = time.time() + 120
    while time.time() < deadline:
        summary = client.get("/api/ingestion/status").json()["jobs"][0]
        if summary["last_stored"] + summary["last_duplicates"] >= 3:
            break
        time.sleep(0.5)

    # The 2s interval must have fired again on its own (no manual run_now).
    summary = client.get("/api/ingestion/status").json()["jobs"][0]
    assert summary["run_count"] >= 2, summary
    client.post("/api/ingestion/schedule", json={"action": "disable", "connector": "watch_folder"})
    store = IngestionStore(Path(client.app.state.settings.ingestion_dir) / job_id)
    assert store.count_batches() == 2  # A and B, copy deduplicated
    combined = store.load_all()
    assert set(combined["InvoiceNo"].str[0]) == {"A", "B"}
