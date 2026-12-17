# Archive

Legacy artifacts kept for provenance. **Nothing here is deleted**; files were
moved out of the active tree during Phase A repository cleanup because no
`backend/`, `tests/`, `src/`, `README.md` or config referenced them.

## `scripts_legacy/`

| File | Why archived |
| --- | --- |
| `audit_dataset.py` | Superseded by `run_fe01_audit.py`; zero references in the repo. |
| `build_customer_dataset.py` | Early prototype builder; superseded by `run_pipeline.py` / `run_fe04_aggregation.py`. |
| `build_rfm_features.py` | Early prototype RFM builder; superseded by `run_fe05_feature_engineering.py`. |

To restore one: `git mv archive/scripts_legacy/<file> scripts/`.

## `reports_legacy/`

Generated outputs (git-ignored under `reports/`) from per-algorithm scripts
that were archived. They are not read by the backend, tests or paper tables.

- `ml02/` .. `ml06/` -- per-algorithm runs (KMeans, Agglomerative, DBSCAN, GMM, Fuzzy C-Means)
- `algorithm_comparison/` -- early comparison figures

Current results live in `reports/paper_tables/`, `reports/paper_figures/`,
`reports/testing/` (and the per-stage `reports/fe*/`, `reports/exp*/`,
`reports/evaluation/`, `reports/profiling/` directories).
