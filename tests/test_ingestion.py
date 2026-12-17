"""Unit tests for automated ingestion: connectors, store and scheduler."""

from __future__ import annotations

import json
import time
from pathlib import Path

import pandas as pd
import pytest

from customer_segmentation.ingestion import (
    IngestionScheduler,
    IngestionStore,
    MockApiConnector,
    ScheduledJob,
    WatchFolderConnector,
    build_connector,
)
from customer_segmentation.ingestion.connectors import ConnectorError


def _tx(source_customer: int = 1, n: int = 3) -> pd.DataFrame:
    """A small raw-schema-compatible transaction frame."""
    return pd.DataFrame(
        {
            "InvoiceNo": [f"INV{source_customer:03d}{i}" for i in range(n)],
            "StockCode": ["SKU1"] * n,
            "Description": ["Widget"] * n,
            "Quantity": [1 + i for i in range(n)],
            "InvoiceDate": pd.to_datetime(["2026-01-01"] * n),
            "UnitPrice": [10.0] * n,
            "CustomerID": [source_customer] * n,
            "Country": ["Vietnam"] * n,
        }
    )


# -- connectors -------------------------------------------------------------
def test_watch_folder_yields_supported_files(tmp_path: Path):
    (tmp_path / "a.csv").write_text(_tx(1).to_csv(index=False), encoding="utf-8")
    _tx(2).to_parquet(tmp_path / "c.parquet", index=False)
    (tmp_path / "ignore.txt").write_text("x", encoding="utf-8")

    connector = WatchFolderConnector(tmp_path)
    names = []
    for name, df in connector.batches():
        names.append(name)
        assert isinstance(df, pd.DataFrame)
    assert names == ["a.csv", "c.parquet"]


def test_watch_folder_wraps_read_errors(tmp_path: Path):
    from customer_segmentation.ingestion.connectors import ConnectorError

    (tmp_path / "broken.parquet").write_bytes(b"not a parquet file")
    with pytest.raises(ConnectorError):
        list(WatchFolderConnector(tmp_path).batches())


def test_watch_folder_skips_seen_files(tmp_path: Path):
    (tmp_path / "a.csv").write_text(_tx().to_csv(index=False), encoding="utf-8")
    connector = WatchFolderConnector(tmp_path)
    first = list(connector.batches())
    second = list(connector.batches())
    assert len(first) == 1
    assert second == []


def test_watch_folder_missing_dir_is_empty(tmp_path: Path):
    connector = WatchFolderConnector(tmp_path / "does-not-exist")
    assert list(connector.batches()) == []


def test_mock_api_connector_paginates(tmp_path: Path):
    for i in range(3):
        records = [{"customer_id": i, "qty": 1}] * 5
        (tmp_path / f"page_{i:04d}.json").write_text(json.dumps(records), encoding="utf-8")
    connector = MockApiConnector(tmp_path, page_size=2)
    batches = list(connector.batches())
    # 3 pages * ceil(5/2)=3 chunks
    assert len(batches) == 9
    assert all(len(df) <= 2 for _, df in batches)


def test_mock_api_connector_provider():
    pages = {0: [{"a": 1}, {"a": 2}], 1: [{"a": 3}]}
    connector = MockApiConnector(provider=lambda page: pages.get(page))
    assert sum(len(df) for _, df in connector.batches()) == 3


def test_mock_api_requires_source():
    with pytest.raises(ConnectorError):
        MockApiConnector()


def test_build_connector_factory(tmp_path: Path):
    assert isinstance(build_connector("watch_folder", folder=tmp_path), WatchFolderConnector)
    assert isinstance(build_connector("mock_api", api_dir=tmp_path), MockApiConnector)
    with pytest.raises(ConnectorError):
        build_connector("ftp")


# -- store ------------------------------------------------------------------
def test_store_ingests_and_deduplicates(tmp_path: Path):
    store = IngestionStore(tmp_path / "lake")
    first = store.ingest(_tx(1), source="s1")
    assert first.ok and first.stored and not first.duplicate
    assert first.sha256

    second = store.ingest(_tx(1), source="s2")
    assert second.ok and second.duplicate and not second.stored
    assert second.sha256 == first.sha256

    third = store.ingest(_tx(2), source="s3")
    assert third.ok and third.stored
    assert store.count_batches() == 2


def test_store_load_all_concatenates(tmp_path: Path):
    store = IngestionStore(tmp_path / "lake")
    store.ingest(_tx(1, n=3))
    store.ingest(_tx(2, n=4))
    combined = store.load_all()
    assert len(combined) == 7
    assert set(combined["CustomerID"]) == {1, 2}


def test_store_writes_audit_log(tmp_path: Path):
    store = IngestionStore(tmp_path / "lake")
    store.ingest(_tx(1))
    store.ingest(_tx(1))
    lines = (tmp_path / "lake" / "audit.jsonl").read_text(encoding="utf-8").splitlines()
    assert len(lines) == 2
    assert all("ts" in json.loads(line) for line in lines)


def test_store_records_mapping_error_without_crashing(tmp_path: Path):
    store = IngestionStore(tmp_path / "lake", strict_schema=True)
    bad = pd.DataFrame({"totally": ["unknown"], "columns": [1]})
    result = store.ingest(bad, source="bad")
    assert not result.ok
    assert result.error
    assert store.count_batches() == 0


def test_store_is_append_only(tmp_path: Path):
    store = IngestionStore(tmp_path / "lake")
    r1 = store.ingest(_tx(1))
    store.ingest(_tx(2))
    # Reload and verify the first batch still exists and is readable.
    assert store.load_batch(r1.sha256).shape[0] == 3
    with pytest.raises(KeyError):
        store.load_batch("0" * 64)


def test_store_persists_across_instances(tmp_path: Path):
    root = tmp_path / "lake"
    IngestionStore(root).ingest(_tx(1))
    reopened = IngestionStore(root)
    assert reopened.count_batches() == 1
    assert len(reopened.load_all()) == 3


def test_store_rejects_non_dataframe(tmp_path: Path):
    with pytest.raises(TypeError):
        IngestionStore(tmp_path / "lake").ingest("not a frame")  # type: ignore[arg-type]


# -- scheduler --------------------------------------------------------------
def _job(tmp_path: Path, interval: float = 3600) -> ScheduledJob:
    folder = tmp_path / "inbox"
    folder.mkdir(exist_ok=True)
    return ScheduledJob(
        job_id="job1",
        connector=WatchFolderConnector(folder),
        store=IngestionStore(tmp_path / "lake"),
        interval_seconds=interval,
    )


def test_scheduler_register_and_run_now(tmp_path: Path):
    scheduler = IngestionScheduler(use_apscheduler=False)
    try:
        job = _job(tmp_path)
        scheduler.add_job(job)
        (tmp_path / "inbox" / "a.csv").write_text(_tx(1).to_csv(index=False), encoding="utf-8")
        summary = scheduler.run_now("job1")
        assert summary["run_count"] == 1
        assert summary["last_stored"] == 1
        assert scheduler.backend == "thread"
    finally:
        scheduler.stop()


def test_scheduler_enable_runs_immediately_and_schedules(tmp_path: Path):
    scheduler = IngestionScheduler(use_apscheduler=False)
    try:
        scheduler.add_job(_job(tmp_path, interval=0.05))
        (tmp_path / "inbox" / "a.csv").write_text(_tx(1).to_csv(index=False), encoding="utf-8")
        scheduler.enable("job1")
        # A second file arrives later and must be picked up by the timer.
        time.sleep(0.02)
        (tmp_path / "inbox" / "b.csv").write_text(_tx(2).to_csv(index=False), encoding="utf-8")
        assert scheduler.wait_until(lambda: scheduler.get_job("job1").run_count >= 2, timeout=5.0)
        assert scheduler.get_job("job1").store.count_batches() == 2
        scheduler.disable("job1")
        assert scheduler.get_job("job1").enabled is False
    finally:
        scheduler.stop()


def test_scheduler_unknown_job_raises(tmp_path: Path):
    scheduler = IngestionScheduler(use_apscheduler=False)
    try:
        with pytest.raises(KeyError):
            scheduler.run_now("nope")
    finally:
        scheduler.stop()


def test_scheduler_list_jobs(tmp_path: Path):
    scheduler = IngestionScheduler(use_apscheduler=False)
    try:
        scheduler.add_job(_job(tmp_path))
        jobs = scheduler.list_jobs()
        assert len(jobs) == 1
        assert jobs[0]["job_id"] == "job1"
        assert jobs[0]["enabled"] is False
    finally:
        scheduler.stop()
