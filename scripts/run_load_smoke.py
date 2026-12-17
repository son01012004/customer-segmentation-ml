"""Performance / smoke-load measurements for the Phase 3 test report.

Runs against an in-process FastAPI app (TestClient) so it needs no server and
is reproducible anywhere. It measures:

1. Read-endpoint latency (GET /api/datasets, GET /api/results) -- mean and p95
   over ``--requests`` calls, plus a small concurrent burst.
2. Upload + clustering of a large foreign-schema file (>= 30,000 rows) --
   wall time, and peak memory of the whole process (tracemalloc + RSS).

Output is JSON on stdout (and ``--out`` if given) so the report generator can
embed the numbers::

    .venv/bin/python scripts/run_load_smoke.py --out reports/testing/load_smoke.json
"""

from __future__ import annotations

import argparse
import io
import json
import os
import resource
import statistics
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

__all__ = ["generate_foreign_dataset", "measure_read_latency", "measure_upload_and_run", "run"]


def _csv(df: pd.DataFrame) -> bytes:
    buf = io.BytesIO()
    df.to_csv(buf, index=False)
    return buf.getvalue()


def generate_foreign_dataset(
    n_rows: int = 30_000, n_customers: int = 6_000, seed: int = 7
) -> pd.DataFrame:
    """E-commerce frame with a foreign schema, >= ``n_rows`` rows."""
    rng = np.random.default_rng(seed)
    groups = rng.choice(["heavy", "regular", "dormant"], n_customers, p=[0.1, 0.5, 0.4])
    orders = {"heavy": 18, "regular": 6, "dormant": 2}
    rows = []
    invoice = 0
    start = pd.Timestamp("2026-01-01")
    for customer in range(n_customers):
        behaviour = groups[customer]
        for _ in range(int(rng.integers(1, orders[behaviour] + 1))):
            invoice += 1
            day = int(rng.integers(0, 365))
            for _ in range(int(rng.integers(1, 4))):
                rows.append(
                    {
                        "order_id": f"O{invoice:06d}",
                        "line_sku": f"SKU{rng.integers(0, 80):03d}",
                        "product_title": f"Item {rng.integers(0, 80)}",
                        "units": int(rng.integers(1, 5)),
                        "order_date": start + pd.Timedelta(days=day),
                        "amount": round(max(1.0, float(rng.normal(25, 8))), 2),
                        "buyer_id": int(customer + 1),
                        "ship_country": "VN",
                    }
                )
    df = pd.DataFrame(rows)
    if len(df) < n_rows:  # deterministic padding for small customer draws
        df = pd.concat([df, df.sample(n_rows - len(df), replace=True, random_state=seed)])
    return df.reset_index(drop=True)


def _percentile(values: list[float], pct: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    k = max(0, min(len(ordered) - 1, round(pct / 100 * (len(ordered) - 1))))
    return ordered[k]


def measure_read_latency(client, headers: dict[str, str], n_requests: int = 200) -> dict[str, Any]:
    """Mean / p95 latency for the read endpoints (sequential + burst)."""
    out: dict[str, Any] = {}
    for path in ("/api/datasets", "/api/results"):
        timings = []
        for _ in range(n_requests):
            t0 = time.perf_counter()
            resp = client.get(path, headers=headers)
            timings.append((time.perf_counter() - t0) * 1000)
            assert resp.status_code == 200, resp.text
        with ThreadPoolExecutor(max_workers=8) as pool:
            t0 = time.perf_counter()
            list(pool.map(lambda _, p=path: client.get(p, headers=headers), range(40)))
            burst = time.perf_counter() - t0
        out[path] = {
            "n": n_requests,
            "mean_ms": round(statistics.mean(timings), 2),
            "p95_ms": round(_percentile(timings, 95), 2),
            "max_ms": round(max(timings), 2),
            "burst_40_requests_s": round(burst, 3),
        }
    return out


def measure_upload_and_run(client, headers: dict[str, str], df: pd.DataFrame) -> dict[str, Any]:
    """Time + peak RSS for upload + a full clustering run.

    Peak memory uses ``resource.getrusage(RUSAGE_SELF).ru_maxrss`` (kernel RSS
    high-water mark) because tracemalloc does not reliably account for the
    large native allocations made by numpy / pandas / scikit-learn.
    """
    payload = _csv(df)
    t0 = time.perf_counter()
    upload = client.post(
        "/api/datasets/upload",
        headers=headers,
        files={"file": ("load_30k.csv", payload, "text/csv")},
    )
    upload_s = time.perf_counter() - t0
    assert upload.status_code == 200, upload.text

    t1 = time.perf_counter()
    job = client.post(
        "/api/jobs/run",
        headers=headers,
        json={
            "dataset_id": upload.json()["dataset_id"],
            "algorithms": ["kmeans", "agglomerative", "dbscan", "gmm", "fuzzy_cmeans"],
            "k_values": [2, 3, 4, 5],
            "total_budget": 10_000,
        },
    )
    assert job.status_code == 202, job.text
    job_id = job.json()["job_id"]
    while True:
        status = client.get(f"/api/jobs/{job_id}", headers=headers).json()
        if status["status"] in {"SUCCEEDED", "FAILED"}:
            break
        time.sleep(0.2)
    run_s = time.perf_counter() - t1
    assert status["status"] == "SUCCEEDED", status

    result = client.get(f"/api/results/{status['run_id']}", headers=headers).json()
    return {
        "rows": len(df),
        "upload_s": round(upload_s, 3),
        "pipeline_s": round(run_s, 3),
        "rss_peak_mb": round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024, 1),
        "algorithms": len(result["algorithms"]),
        "segments": len(result["segments"]),
        "chosen_k": result["chosen_k"],
    }


def run(n_rows: int = 30_000, n_requests: int = 200) -> dict[str, Any]:
    home = tempfile.mkdtemp(prefix="cs_load_")
    os.environ["CS_BACKEND_HOME"] = home
    from backend.app.main import create_app
    from backend.app.seed import seed_all
    from backend.app.settings import reset_settings
    from fastapi.testclient import TestClient

    reset_settings()
    with TestClient(create_app()) as client:
        seed_all(with_benchmark=False)
        token = client.post(
            "/api/auth/login/json", json={"username": "admin", "password": "admin123"}
        ).json()["access_token"]
        headers = {"Authorization": f"Bearer {token}"}
        latency = measure_read_latency(client, headers, n_requests=n_requests)
        df = generate_foreign_dataset(n_rows=n_rows)
        pipeline = measure_upload_and_run(client, headers, df)
    reset_settings()
    return {"read_latency": latency, "upload_and_run": pipeline}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--rows", type=int, default=30_000)
    parser.add_argument("--requests", type=int, default=200)
    parser.add_argument("--out", type=Path, default=None)
    args = parser.parse_args(argv)
    report = run(n_rows=args.rows, n_requests=args.requests)
    text = json.dumps(report, indent=2)
    print(text)
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(text, encoding="utf-8")
    return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
