# Data Architecture

How raw datasets are laid out, adapted and benchmarked in this repository.

## Raw data layout (`data/raw/`)

Every dataset lives in its own folder. Raw data is git-ignored; only the
folder placeholders (`.gitkeep`) are tracked.

| Folder | Dataset | Source files |
| ------ | ------- | ------------ |
| `primary/` | UCI Online Retail | `Online Retail.xlsx` |
| `backup/` | UCI Online Retail II | `online_retail_II.xlsx` |
| `external/` | Synthetic e-commerce (generated) | `synthetic_ecommerce.csv` |
| `olist/` | Olist Brazilian E-Commerce | 9 `olist_*.csv` + `product_category_name_translation.csv` |
| `rees46/` | REES46 e-commerce clickstream | `2019-Nov.csv` |
| `amazon/` | Amazon order lines | `Amazon.csv` |
| `synthetic_vn/` | Synthetic Vietnamese marketplace (generated) | `vn_marketplace_orders.parquet` + 5k sample CSV |

`primary/`, `backup/` and `external/` are referenced by many pipeline
configs and safety manifests and were kept in place. The newer datasets were
moved from the `data/raw/` root into the folders above.

## Adapters (`src/customer_segmentation/data/adapters.py`)

Each adapter returns an `AdapterResult` with:

- `transactions` -- a canonical frame with the 8 `RAW_TRANSACTION_COLUMNS`
  (`InvoiceNo, StockCode, Description, Quantity, InvoiceDate, UnitPrice,
  CustomerID, Country`) so the shared feature pipeline can consume it;
- `extras` -- an optional customer-level frame indexed by `CustomerID` with
  dataset-specific behavioural features;
- `inventory` -- a JSON-serialisable report of what was read and how it mapped.

| Adapter | Key decisions |
| ------- | ------------- |
| `load_olist` | Joins orders, items, customers, payments, reviews, products and the category translation. Groups by **`customer_unique_id`** (not `customer_id`, which is per-order). Excludes canceled/unavailable orders from transactions; adds cancelled ratio, avg review, avg installments as extras. |
| `load_rees46` | Streams the 8.6M-event file in chunks, keeps all `purchase`/`cart` events and a 2% deterministic sample of `view` events. Derives per-user `conversion_rate` and `cart_abandonment_rate`. |
| `load_amazon` | Direct header mapping; missing metadata handled explicitly (`Country` defaults to `UNKNOWN`). Adds cancelled ratio, avg discount/shipping/order value. |
| `load_vn_marketplace` | Direct parquet mapping; adds `cod_ratio`, `return_rate`, `double_day_ratio`, voucher ratio and average line value. |

## Benchmark (`scripts/run_cross_dataset_benchmark.py`)

Runs the five benchmark algorithms (K-Means, Agglomerative, DBSCAN, GMM,
Fuzzy C-Means) over every dataset and exports:

- `reports/paper_tables/benchmark_all_datasets.{csv,md,tex}` (+ one table per dataset)
- `reports/paper_tables/k_selection.{csv,md,tex}`
- `reports/paper_figures/*.{pdf,svg,png}` (PNG at 300 DPI)

Memory guards: Agglomerative (O(n^2)) is capped at 5,000 customers with a
fixed seed and the used sample size recorded as `n_samples_used`; silhouette
and stability metrics are capped at 20,000 points; datasets are processed one
at a time so only one raw frame is resident.
