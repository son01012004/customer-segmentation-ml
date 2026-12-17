# 0010 — Web tier isolation: `api` extra, metadata DB and RBAC

- **Status**: Proposed
- **Date**: 2026-12-17
- **Deciders**: project lead (pending review)
- **Task ID**: PHASE-2

## Context

The research core (`src/customer_segmentation/`) is deliberately free of web
frameworks: DEV-02/03/04 blocklist tests forbid `fastapi`/`uvicorn`/`sqlalchemy`
in `[project.dependencies]`. Phase 2 adds a multi-user API layer under
`backend/` which needs FastAPI, SQLAlchemy, Alembic and a PostgreSQL driver.

Keeping those libraries in the main dependency list would break the research
core boundary; keeping them nowhere would make the API uninstallable.

## Decision

- Web stack lives only in the `api` optional extra and in
  `backend/requirements.txt`; `[project.dependencies]` stays unchanged.
- The blocklist tests inspect only the main `[project].dependencies` block,
  not the whole `pyproject.toml`, so the `api` extra is allowed while the
  research core remains guarded.
- Metadata and business entities go to PostgreSQL via SQLAlchemy 2.0 +
  Alembic; large artefacts (raw uploads, Parquet, feature matrices, result
  JSON) stay on disk.
- Authentication is stateless JWT (HS256, `PyJWT`, bcrypt hashes) with two
  roles: `admin` (read/write) and `marketer` (read-only, 403 on mutations).

## Consequences

- The research core stays lightweight and offline-installable.
- The API needs `pip install -e ".[api]"` plus a database; Docker Compose
  (`db`, `backend`, `frontend`) packages this.
- SQLite remains supported for local dev and tests, PostgreSQL for deployment.

## Alternatives considered

1. Add FastAPI directly to `[project.dependencies]` — rejected: breaks the
   research-core isolation the blocklist tests protect.
2. Separate `backend/pyproject.toml` package — deferred: unnecessary for
   Phase 2; the `api` extra is enough.
3. File-based JSON metadata only (Phase 1 `store.py`) — insufficient for
   multi-user RBAC and relational queries; kept for large artefacts.
