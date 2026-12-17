"""Idempotent database bootstrap: create tables and seed demo data.

Usage::

    python -m backend.app.seed                # tables + demo users + benchmark
    python -m backend.app.seed --no-benchmark # users only

Demo credentials come from ``CS_ADMIN_PASSWORD`` / ``CS_MARKETER_PASSWORD``
(dev defaults ``admin123`` / ``marketer123``).

When ``reports/paper_tables/benchmark_all_datasets.csv`` exists, its 35 rows
(7 datasets x 5 algorithms) are imported into ``runs`` / ``metrics`` so the
dashboard shows real results right after login.
"""

from __future__ import annotations

import argparse
from pathlib import Path

import pandas as pd
from sqlalchemy import func, select

from backend.app.auth import hash_password
from backend.app.db.base import Base
from backend.app.db.models import Dataset, Metric, Run
from backend.app.db.repository import create_user, get_user_by_username
from backend.app.db.session import get_engine, session_scope
from backend.app.settings import get_settings

_REPO_ROOT = Path(__file__).resolve().parents[2]
BENCHMARK_CSV = _REPO_ROOT / "reports" / "paper_tables" / "benchmark_all_datasets.csv"

DEMO_USERS = (
    ("admin", "admin", "admin@example.com", "admin_password"),
    ("marketer", "marketer", "marketer@example.com", "marketer_password"),
)


def create_all() -> None:
    """Create every table on the current engine (idempotent)."""
    Base.metadata.create_all(bind=get_engine())


def seed_users() -> dict[str, int]:
    """Ensure the demo accounts exist; return ``{username: id}``."""
    settings = get_settings()
    passwords = {
        "admin": settings.admin_password,
        "marketer": settings.marketer_password,
    }
    ids: dict[str, int] = {}
    with session_scope() as db:
        for username, role, email, _key in DEMO_USERS:
            user = get_user_by_username(db, username)
            if user is None:
                user = create_user(
                    db,
                    username=username,
                    password_hash=hash_password(passwords[username]),
                    role=role,
                    email=email,
                )
            else:
                user.role = role
            ids[username] = user.id
    return ids


def seed_benchmark(csv_path: Path = BENCHMARK_CSV) -> int:
    """Import the benchmark table into runs/metrics once (idempotent).

    Also registers each dataset in the file-based ``DatasetStore`` the API
    lists, so the dashboard shows the 7 benchmark datasets after seeding.
    """
    if not csv_path.exists():
        return 0
    with session_scope() as db:
        existing = db.scalar(
            select(func.count()).select_from(Run).where(Run.run_ref.like("bench_%"))
        )
        if existing:
            return 0

        df = pd.read_csv(csv_path)
        admin = get_user_by_username(db, "admin")
        imported = 0
        for dataset_name, group in df.groupby("dataset", sort=False):
            run = Run(
                run_ref=f"bench_{dataset_name}",
                dataset_name=str(dataset_name),
                chosen_k=int(group["n_clusters"].max() or 0),
                result_path=str(csv_path),
            )
            db.add(run)
            db.flush()
            dataset = Dataset(
                name=str(dataset_name),
                source_type="benchmark",
                file_path=str(csv_path),
                row_count=int(group["n_samples"].max() or 0),
                created_by=admin.id if admin else None,
            )
            db.add(dataset)
            db.flush()
            run.dataset_id = dataset.id
            _register_benchmark_dataset(dataset_name, group, csv_path)
            for _, row in group.iterrows():
                db.add(
                    Metric(
                        run_id=run.id,
                        algorithm=str(row["algorithm"]),
                        status=str(row.get("status", "SUCCESS")),
                        n_samples=int(row.get("n_samples") or 0),
                        n_features=int(row.get("n_features") or 0),
                        n_clusters=int(row.get("n_clusters") or 0),
                        noise_ratio=_f(row.get("noise_ratio")),
                        silhouette=_f(row.get("silhouette")),
                        davies_bouldin=_f(row.get("davies_bouldin")),
                        calinski_harabasz=_f(row.get("calinski_harabasz")),
                        wcss=_f(row.get("wcss")),
                        ari_stability=_f(row.get("ari_stability")),
                        runtime_seconds=_f(row.get("runtime_seconds")),
                        peak_memory_mb=_f(row.get("peak_memory_mb")),
                    )
                )
            imported += 1
    return imported


def _f(value: object, default: float = 0.0) -> float:
    try:
        if value is None or (isinstance(value, float) and pd.isna(value)) or value == "--":
            return default
        return float(value)
    except (TypeError, ValueError):
        return default


def _register_benchmark_dataset(dataset_name: str, group: pd.DataFrame, csv_path: Path) -> None:
    """Write benchmark dataset metadata into the file DatasetStore (idempotent)."""
    from backend.app.settings import get_settings
    from backend.app.store import DatasetStore

    store = DatasetStore(get_settings().datasets_dir)
    dataset_id = f"bench_{dataset_name}"
    if store.exists(dataset_id):
        return
    store.save(
        dataset_id,
        {
            "dataset_id": dataset_id,
            "filename": str(dataset_name),
            "rows": int(group["n_samples"].max() or 0),
            "columns": 0,
            "sha256": None,
            "mapping_source": "benchmark",
            "resolved_mapping": {},
            "unmapped_canonical": [],
            "warnings": [],
            "canonical_parquet": None,
            "column_mapping": {},
            "source_path": str(csv_path),
            "created_utc": "2026-12-17T00:00:00+00:00",
        },
    )


def seed_all(*, with_benchmark: bool = True) -> dict[str, object]:
    """Create tables and seed everything. Safe to run repeatedly."""
    create_all()
    users = seed_users()
    benchmarks = seed_benchmark() if with_benchmark else 0
    return {"users": users, "benchmark_runs": benchmarks}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Seed the metadata database.")
    parser.add_argument("--no-benchmark", action="store_true", help="skip benchmark import")
    args = parser.parse_args(argv)
    summary = seed_all(with_benchmark=not args.no_benchmark)
    print(f"[seed] users={summary['users']} benchmark_runs={summary['benchmark_runs']}")
    return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
