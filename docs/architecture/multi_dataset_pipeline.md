# Multi-dataset architecture

This document describes how the repository ingests and benchmarks several
e-commerce datasets on a single canonical schema.

## 1. Directory layout (`data/raw/`)

All raw data is git-ignored; only the directories and `.gitkeep` placeholders
are tracked.

| Path | Content | Shape |
| --- | --- | --- |
| `primary/Online Retail.xlsx` | UCI Online Retail (UK retail) | 541,909 lines x 8 cols |
| `backup/online_retail_II.xlsx` | UCI Online Retail II (2 sheets) | 1,067,371 lines x 8 cols |
| `external/synthetic_ecommerce.csv` | Synthetic flat e-commerce export | 631,885 lines |
| `olist/*.csv` | Olist Brazilian marketplace (9 CSVs + category translation) | 99,441 orders / 112,650 items |
| `rees46/2019-Nov.csv` | REES46 clickstream (Nov 2019) | 8,617,478 events |
| `amazon/Amazon.csv` | Amazon-style order lines | 100,000 rows x 20 cols |
| `synthetic_vn/vn_marketplace_orders.parquet` | Synthetic Vietnamese marketplace | 500,000 orders / 1,361,486 lines |

## 2. Ingestion adapters

`src/customer_segmentation/data/adapters.py` exports one `load_*` function per
non-UCI dataset. Each returns an `AdapterResult` with:

- `transactions` -- a frame in the canonical schema
  (`InvoiceNo, StockCode, Description, Quantity, InvoiceDate, UnitPrice,
  CustomerID, Country`);
- `extras` -- an optional customer-level frame indexed by `CustomerID` with
  dataset-specific behavioural features;
- `inventory` -- a JSON-serialisable report of what was read and how it was
  mapped.

The UCI Excel/CSV files are mapped directly through `SchemaMapper`.

### Olist

The five relevant tables are joined on `order_id`, then on `customer_id` and
`product_id`. Customers are grouped by **`customer_unique_id`**, not
`customer_id`: in Olist `customer_id` is per order (99,441 values for 96,096
real customers), so grouping on it would create one "customer" per order.
Canceled/unavailable orders are excluded from the transaction frame but are
counted in the extras (`olist_cancelled_ratio`).

### REES46

The file is 1.1 GB / 8.6M events, so it is streamed in 1M-row chunks. Every
`purchase` and `cart` event is kept, plus a deterministic 2% sample of `view`
events (seeded RNG), keeping memory flat while leaving the conversion and
cart-abandonment estimates unbiased. Per-user `conversion_rate` and
`cart_abandonment_rate` are added as extras.

### Amazon

Columns are mapped directly (`OrderID->InvoiceNo`, `ProductID->StockCode`,
`Category->Description`, `OrderDate->InvoiceDate`, `UnitPrice`, `CustomerID`).
`Country` is taken from the source; cancellation ratio, discount, shipping and
order value are aggregated per customer.

### Synthetic VN marketplace

`scripts/generate_synthetic_vn_marketplace.py` simulates a Vietnamese
marketplace: weekly/seasonal cycles, double-day mega sales (01.01, 09.09,
10.10, 11.11, 12.12), pay-day spikes, a Dirichlet-style mixture of customer
segments, COD (~60%) vs MoMo/ZaloPay/VNPay/bank transfer, and higher
return/cancel rates on COD (9.9% vs 2.4% measured on a 20k sample). The
adapter adds `cod_ratio`, `return_rate`, `double_day_ratio`, `voucher_ratio`
and `avg_line_value` per customer.

## 3. Benchmark harness

`scripts/run_cross_dataset_benchmark.py` processes one dataset at a time
(holding all raw frames at once exceeds the 14 GB RAM of the dev machine),
runs K-Means, Agglomerative, DBSCAN, GMM and Fuzzy C-Means, and exports:

- `reports/paper_tables/benchmark_all_datasets.{csv,md,tex}` (+ one table per
  dataset and `k_selection.{csv,md,tex}`);
- `reports/paper_figures/{comparison_bars,elbow_silhouette,pca_clusters,rfm_radar}.{pdf,svg,png}`;
- `reports/paper_tables/benchmark_run.json` with the reproducibility metadata.

Metrics: silhouette, Davies-Bouldin, Calinski-Harabasz, WCSS, ARI/AMI
stability, noise ratio, runtime and peak memory.

Guards:

- **Agglomerative** is O(n²) in memory, so it runs on a fixed random subsample
  capped at 5,000 customers (`random_state=42`); `n_samples_used` and
  `subsampled` are recorded in the table.
- **Silhouette** is O(n²) too; it is computed on at most 20,000 points
  (`--metric-cap`, default 20,000).
