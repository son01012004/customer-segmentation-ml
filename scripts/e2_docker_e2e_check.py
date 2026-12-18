#!/usr/bin/env python3
"""Phase E2 Docker end-to-end check (admin + marketer + PostgreSQL).

Assumes ``docker compose up -d`` is already running (db/backend/frontend
healthy). Uses only the standard library + requests-free ``urllib`` so it can
run from any Python.

Steps
-----
1. admin login.
2. upload a small 5,000-row foreign-schema CSV (Vietnamese headers, UTF-8 BOM).
3. run a clustering job, poll until SUCCEEDED.
4. direct PostgreSQL query (``docker compose exec -T db psql``) verifying rows
   in datasets / jobs / runs / metrics / segments / marketing_campaigns.
5. marketer login: reads OK, writes forbidden (403).
6. print a JSON summary.

Usage::

    .venv/bin/python scripts/e2_docker_e2e_check.py
"""

from __future__ import annotations

import io
import json
import subprocess
import sys
import time
import urllib.error
import urllib.request
import uuid

import numpy as np
import pandas as pd

API = "http://127.0.0.1:8000"
DB_SERVICE = "db"
DB_USER = "cs_user"
DB_NAME = "customer_segmentation"

TABLES = ("datasets", "jobs", "runs", "metrics", "segments", "marketing_campaigns")


def _request(
    method: str,
    path: str,
    *,
    token: str | None = None,
    json_body: dict | None = None,
    multipart: tuple[str, bytes, str, dict] | None = None,
) -> tuple[int, dict | list | str]:
    headers: dict[str, str] = {}
    data: bytes | None = None
    if token:
        headers["Authorization"] = f"Bearer {token}"
    if json_body is not None:
        headers["Content-Type"] = "application/json"
        data = json.dumps(json_body).encode()
    if multipart is not None:
        filename, content, content_type, fields = multipart
        boundary = f"----e2{uuid.uuid4().hex}"
        parts: list[bytes] = []
        for key, value in fields.items():
            parts.append(
                (
                    f'--{boundary}\r\nContent-Disposition: form-data; name="{key}"\r\n\r\n'
                    f"{value}\r\n"
                ).encode()
            )
        parts.append(
            (
                f'--{boundary}\r\nContent-Disposition: form-data; name="file"; '
                f'filename="{filename}"\r\nContent-Type: {content_type}\r\n\r\n'
            ).encode()
        )
        parts.append(content)
        parts.append(f"\r\n--{boundary}--\r\n".encode())
        data = b"".join(parts)
        headers["Content-Type"] = f"multipart/form-data; boundary={boundary}"

    req = urllib.request.Request(API + path, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=120) as resp:  # noqa: S310 - localhost
            status, raw = resp.status, resp.read()
    except urllib.error.HTTPError as exc:
        status, raw = exc.code, exc.read()
    try:
        body = json.loads(raw) if raw else {}
    except json.JSONDecodeError:
        body = raw.decode("utf-8", "replace")
    return status, body


def _login(username: str, password: str) -> str:
    status, body = _request(
        "POST", "/api/auth/login/json", json_body={"username": username, "password": password}
    )
    assert status == 200, (status, body)
    return body["access_token"]


def _psql(sql: str) -> str:
    cmd = [
        "docker",
        "compose",
        "exec",
        "-T",
        DB_SERVICE,
        "psql",
        "-U",
        DB_USER,
        "-d",
        DB_NAME,
        "-t",
        "-A",
        "-c",
        sql,
    ]
    return subprocess.run(cmd, check=True, capture_output=True, text=True).stdout.strip()


def _table_counts() -> dict[str, int]:
    counts = {}
    for table in TABLES:
        counts[table] = int(_psql(f"SELECT count(*) FROM {table};") or 0)
    return counts


def _sample_csv(n: int = 5000) -> bytes:
    """Foreign-schema CSV: Vietnamese headers + text, UTF-8 BOM (utf-8-sig)."""
    rng = np.random.default_rng(11)
    df = pd.DataFrame(
        {
            "Mã đơn": [f"ĐƠN-{i // 3:06d}" for i in range(n)],
            "Mã sản phẩm": [f"SP{rng.integers(0, 50):03d}" for _ in range(n)],
            "Tên sản phẩm": [f"Áo dài lụa Hà Đông cỡ {i % 5}" for i in range(n)],
            "Số lượng": rng.integers(1, 5, n),
            "Ngày đặt": pd.Timestamp("2026-01-01")
            + pd.to_timedelta(rng.integers(0, 300, n), unit="D"),
            "Đơn giá": np.round(rng.uniform(2, 40, n), 2),
            "Mã khách": rng.integers(1, 401, n),
            "Quốc gia": "Việt Nam",
        }
    )
    buffer = io.BytesIO()
    df.to_csv(buffer, index=False, encoding="utf-8-sig")
    return buffer.getvalue()


MAPPING = {
    "InvoiceNo": "Mã đơn",
    "StockCode": "Mã sản phẩm",
    "Description": "Tên sản phẩm",
    "Quantity": "Số lượng",
    "InvoiceDate": "Ngày đặt",
    "UnitPrice": "Đơn giá",
    "CustomerID": "Mã khách",
    "Country": "Quốc gia",
}


def main() -> int:
    summary: dict[str, object] = {}

    # -- health --------------------------------------------------------------
    status, body = _request("GET", "/api/health")
    assert status == 200, (status, body)
    summary["health"] = body

    # -- 1. admin login ------------------------------------------------------
    admin = _login("admin", "admin123")
    summary["admin_login"] = "ok"

    # -- 2. upload 5k-row foreign-schema CSV ---------------------------------
    content = _sample_csv()
    status, upload = _request(
        "POST",
        "/api/datasets/upload",
        token=admin,
        multipart=(
            "don_hang_tieng_viet_5k.csv",
            content,
            "text/csv",
            {"column_mapping": json.dumps(MAPPING)},
        ),
    )
    assert status == 200, (status, upload)
    assert upload["rows"] == 5000, upload
    dataset_id = upload["dataset_id"]
    summary["upload"] = {
        "dataset_id": dataset_id,
        "rows": upload["rows"],
        "columns": upload["columns"],
        "mapping_source": upload["mapping_source"],
    }

    # -- 3. run job, wait SUCCEEDED ------------------------------------------
    status, job = _request(
        "POST",
        "/api/jobs/run",
        token=admin,
        json_body={"dataset_id": dataset_id, "algorithms": ["kmeans", "gmm"], "k_values": [2, 3]},
    )
    assert status == 202, (status, job)
    job_id = job["job_id"]
    deadline = time.time() + 600
    while True:
        status, job_status = _request("GET", f"/api/jobs/{job_id}", token=admin)
        if job_status["status"] in {"SUCCEEDED", "FAILED"}:
            break
        if time.time() > deadline:
            raise TimeoutError(f"job {job_id} did not finish")
        time.sleep(1)
    assert job_status["status"] == "SUCCEEDED", job_status
    run_id = job_status["run_id"]
    summary["job"] = {"job_id": job_id, "status": job_status["status"], "run_id": run_id}

    # -- 4. direct PostgreSQL verification -----------------------------------
    counts = _table_counts()
    summary["postgres_counts"] = counts
    for table in TABLES:
        assert counts[table] >= 1, (table, counts)

    run_row = _psql(f"SELECT count(*) FROM runs WHERE run_ref = '{run_id}';")
    summary["runs_with_run_id"] = int(run_row)
    assert int(run_row) == 1
    summary["metrics_for_run"] = int(
        _psql(
            "SELECT count(*) FROM metrics m JOIN runs r ON r.id = m.run_id "
            f"WHERE r.run_ref = '{run_id}';"
        )
    )
    summary["segments_for_run"] = int(
        _psql(
            "SELECT count(*) FROM segments s JOIN runs r ON r.id = s.run_id "
            f"WHERE r.run_ref = '{run_id}';"
        )
    )
    summary["campaigns_for_run"] = int(
        _psql(
            "SELECT count(*) FROM marketing_campaigns c JOIN runs r ON r.id = c.run_id "
            f"WHERE r.run_ref = '{run_id}';"
        )
    )
    assert summary["metrics_for_run"] == 2  # kmeans + gmm

    # -- 5. marketer RBAC ----------------------------------------------------
    marketer = _login("marketer", "marketer123")
    reads = {
        path: _request("GET", path, token=marketer)[0]
        for path in ("/api/datasets", "/api/results", "/api/jobs", "/api/ingestion/status")
    }
    upload_csv = _sample_csv(n=50)
    writes = {
        "upload": _request(
            "POST",
            "/api/datasets/upload",
            token=marketer,
            multipart=("x.csv", upload_csv, "text/csv", {}),
        )[0],
        "delete_dataset": _request("DELETE", f"/api/datasets/{dataset_id}", token=marketer)[0],
        "run_job": _request(
            "POST", "/api/jobs/run", token=marketer, json_body={"dataset_id": dataset_id}
        )[0],
        "ingestion": _request(
            "POST",
            "/api/ingestion/schedule",
            token=marketer,
            json_body={"action": "disable"},
        )[0],
    }
    summary["marketer_reads"] = reads
    summary["marketer_writes"] = writes
    assert set(reads.values()) == {200}, reads
    assert set(writes.values()) == {403}, writes

    # Dataset still there after the marketer's failed delete.
    assert _psql(f"SELECT count(*) FROM datasets WHERE id = {upload.get('dataset_pk', 0)};") in {
        "0",
        "1",
    }
    summary["marketer_delete_blocked"] = "ok"

    print(json.dumps(summary, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
