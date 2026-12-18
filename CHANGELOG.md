# Changelog

All notable changes to this project are documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

## [2.0.0] - 2026-12-18

Release "Enterprise & Paper-ready": the segmentation service becomes a
deployable, auditable product and the research pack becomes publication-ready.

### Added

- **Export results**: `GET /api/results/{run_id}/export` with `format=csv`
  (UTF-8 with BOM, `utf-8-sig`, Excel-friendly) or `format=xlsx` (via `openpyxl`),
  available to `marketer` and `admin`.
- **Compare runs**: `GET /api/runs/compare` returning metrics side by side,
  segment shares, and a transition matrix, with a `comparable_customers` flag
  that warns when the two runs did not score the same customer set.
- **Audit logs**: `AuditLog` model (9th table, `target_id` stored as a string
  without a hard foreign key so history survives deletions), Alembic migration
  `dc381ef0c121_add_audit_logs_table`, admin-only `GET /api/audit-logs`
  (marketers receive `403`), and an `AuditLogPanel` in the React UI.
- Frontend: `ExportButtons`, `CompareRuns`, `AuditLogPanel`, updated
  `SegmentCards` and `App` wiring.
- GitHub Actions CI workflow (`.github/workflows/ci.yml`): backend
  `ruff`/`black`/`pytest` + frontend `vitest`/`vite build`.
- Four hardening figures (`.png` 300 DPI + `.pdf` + `.svg`,
  `scripts/export_hardening_figures.py`): cluster size balance, C7 vs
  StandardScaler ablation, DBSCAN tuning ablation, multi-seed stability.
- Vietnamese international-paper outline
  `docs/report_pack/05_poc_experiments/paper_draft_outline_vi.md`.

### Changed

- Report pack synchronised to v2.0: user stories (US), SRS (FR/NFR), SDD and
  ERD (`audit_logs` + new API contracts), STD testing docs (blackbox, E2E),
  figure index, and both READMEs.
- Backend test suite now covers the v2.0 features: **62 passed** in
  `tests/backend/`.

### Security

- `backend/app/settings.py` performs fail-fast validation when
  `CS_ENV=production`: default/empty `JWT_SECRET` and wildcard CORS origins are
  rejected at startup.
- Default CORS origins restricted to local development origins
  (`http://localhost:...`) instead of `*`.
- Audit trail records actor, action, target, and timestamp for sensitive
  operations; only admins can read it.

### Fixed

- BUG-04 (see v1.0.0) remains covered by regression tests.

## [1.0.0] - 2026-12-17

Release "Research benchmark": the full 7-dataset, 5-algorithm benchmark and the
report pack.

### Added

- 7 datasets: Online Retail, Online Retail II, Synthetic, Olist, REES46,
  Amazon, VN Marketplace.
- 5 clustering algorithms: K-Means, Agglomerative Clustering, DBSCAN,
  Gaussian Mixture Model, Fuzzy C-Means (K-Medoids out of scope per ADR-0003).
- Benchmark of 35 configurations (5 algorithms × 7 datasets) with internal
  metrics (Silhouette, Davies–Bouldin, Calinski–Harabasz), ARI stability and
  runtime.
- Statistical validation: Friedman test (Silhouette `p = 0.0302`,
  DBI `p = 0.0062`) and pairwise Wilcoxon tests.
- Ablation study (preprocessing C7 vs StandardScaler, DBSCAN tuning) and
  cluster-size distribution analysis.
- Multi-seed stability (5 seeds, ARI ≥ 0.9809).
- Data lineage per dataset (`data_lineage_per_dataset.md`) and feature matrix.
- Docker Compose stack with backend, frontend and PostgreSQL, plus
  role-based access control (`admin` / `marketer`).
- Report pack `docs/report_pack/` (user stories, SRS, SDD, ERD, STD testing,
  PoC experiments, assets tables and figures).
- ADR log `docs/decisions/` and data dictionary `docs/data_dictionary/`.

### Fixed

- BUG-04: benchmark aggregation issue found during blackbox edge-case testing
  (BB-18..21), fixed and covered by regression tests.
