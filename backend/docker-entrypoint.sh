#!/usr/bin/env bash
# Container start-up: wait for PostgreSQL, migrate, seed, then serve.
set -euo pipefail

: "${CS_DATABASE_URL:?CS_DATABASE_URL must be set (see .env.example)}"

echo "[entrypoint] waiting for database ..."
python - <<'PY'
import os, sys, time
import sqlalchemy as sa

url = os.environ["CS_DATABASE_URL"]
engine = sa.create_engine(url, pool_pre_ping=True)
for attempt in range(60):
    try:
        with engine.connect() as conn:
            conn.execute(sa.text("SELECT 1"))
        print("[entrypoint] database is ready")
        sys.exit(0)
    except Exception as exc:  # noqa: BLE001 - retry on any connection error
        print(f"[entrypoint] db not ready ({attempt + 1}/60): {exc}")
        time.sleep(2)
sys.exit("[entrypoint] database did not become ready")
PY

echo "[entrypoint] running Alembic migrations ..."
alembic upgrade head

echo "[entrypoint] seeding demo data (idempotent) ..."
python -m backend.app.seed

echo "[entrypoint] starting uvicorn ..."
exec uvicorn backend.app.main:app --host 0.0.0.0 --port 8000
