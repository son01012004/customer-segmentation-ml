# Supplementary Material — ICISN 2027

This supplementary material documents the feature space, computational settings, dataset generators, and validation artifacts supporting the manuscript *Customer Segmentation as an End-to-End Intelligent System: A Seven-Dataset Benchmark with a Deployable Decision-Support Interface*. All values below are taken from the repository source code, repository documentation, or the committed validation outputs. No new experimental results are introduced here.

## 1. 19 Baseline Features and Dataset-Specific Extras

The benchmark harness uses an eight-column canonical transaction schema: `InvoiceNo`, `StockCode`, `Description`, `Quantity`, `InvoiceDate`, `UnitPrice`, `CustomerID`, and `Country`. Customer-level features are constructed by `build_customer_features` in `src/customer_segmentation/benchmark/cross_dataset.py`. The 19 baseline columns are shared by all seven datasets; dataset adapters add 0–5 domain-specific columns.

### 1.1 Baseline feature columns and groups

| Group | Columns |
|---|---|
| RFM, value, and lifecycle (6) | `Recency`, `Frequency`, `Monetary`, `TotalQuantity`, `TenureDays`, `ActiveDays` |
| Basket and product measures (2) | `DistinctProducts`, `AverageBasketSize` |
| Invoice and unit-price measures (3) | `DistinctInvoiceCount`, `AverageTransactionValue`, `AvgUnitPrice` |
| Purchase rhythm (1) | `PurchaseInterval` |
| Cancellation and return counts/ratio (3) | `CancellationCount`, `ReturnCount`, `CancellationRatio` |
| Log-compressed derived features (4) | `log1p_Frequency`, `log1p_Monetary`, `log1p_TotalQuantity`, `log1p_AverageTransactionValue` |

These 19 names are taken directly from `build_customer_features` in `src/customer_segmentation/benchmark/cross_dataset.py`. The same document records the benchmark-level construction semantics, including positive-purchase filtering and the C7 matrix pipeline. Benchmark C7 applies median imputation, Yeo–Johnson transformation, and RobustScaler to the numeric feature matrix; silhouette computation is capped at 20,000 sampled points with seed 42.

### 1.2 Domain-specific extras and resulting dimensionality

| Dataset | Extra columns | Total columns |
|---|---|---:|
| Online Retail | none | 19 |
| Online Retail II | none | 19 |
| Synthetic | none | 19 |
| Olist | `olist_orders`, `olist_cancelled_ratio`, `olist_avg_review`, `olist_avg_installments`, `olist_avg_payment` | 24 |
| REES46 | `rees46_views`, `rees46_carts`, `rees46_purchases`, `rees46_conversion_rate`, `rees46_cart_abandonment_rate` | 24 |
| Amazon | `amazon_cancelled_ratio`, `amazon_avg_discount`, `amazon_avg_shipping`, `amazon_avg_order_value` | 23 |
| VN Marketplace (simulated) | `vn_cod_ratio`, `vn_return_rate`, `vn_double_day_ratio`, `vn_voucher_ratio`, `vn_avg_line_value` | 24 |

The extras are produced by `src/customer_segmentation/data/adapters.py` through `load_olist`, `load_rees46`, `load_amazon`, and `load_vn_marketplace`, respectively. Full provenance and per-dataset lineage are in `docs/report_pack/05_poc_experiments/data_lineage_per_dataset.md`.

## 2. Hyperparameters and Random Seeds

The benchmark configuration uses `seed = 42` in `run_benchmark` and in the K-Means sweep. DBSCAN parameter tuning is deterministic under the same seed and uses at most 10,000 points.

| Method | Settings recorded in the benchmark |
|---|---|
| K-Means | K-Means++ initialization (`init = "k-means++"`), `n_init = 10`, `random_state = 42`; `k = 2` selected by the benchmark K-Means silhouette sweep over `k = 2–6` |
| Agglomerative Clustering | Ward linkage (`linkage = "ward"`), Euclidean distance; deterministic |
| DBSCAN | Three-dimensional whitened PCA input; `k = 5` k-distance seeding at the 90th percentile; `eps = eps_seed_q90 × {0.5, 0.75, 1.0, 1.25, 1.5, 2.0}`; `min_samples ∈ {5, 10}`; tuning capped at 10,000 points; among non-degenerate grid points with at least 2 clusters and noise ratio `<= 50%`, select the configuration with the highest silhouette (fallback: largest `eps` with at least 2 clusters) |
| GMM | `covariance_type = "full"`, `random_state = 42`; EM initialization from the adapter |
| Fuzzy C-Means | Fuzziness `m = 2.0`, `random_state = 42`; Dirichlet membership initialization |

The five-seed stability protocol reported in the paper uses `[42, 7, 123, 2024, 1729]`, as defined by `EXP05_SEEDS_BLOCK_S` in `src/customer_segmentation/clustering/stability.py` and `configs/eva03_stability_evaluation.yaml`. The statistical-validation script has its own default seed tuple `[42, 101, 202, 303, 404]`; this is a separate diagnostic protocol and is not substituted for the paper's five-seed stability list.

## 3. Dataset Generators

### 3.1 Synthetic e-commerce

- Script: `scripts/generate_synthetic_ecommerce.py`
- Default seed: `42`
- Default invocation recorded in the script: `--customers 15000 --transactions 300000 --seed 42`
- Generative assumptions: six latent behavioural segments with fixed weights (`champions`, `loyal`, `promising`, `at_risk`, `hibernating`, `new`); Poisson purchase timing and basket item counts; log-normal prices; monthly seasonality peaking in November–December; and injected noise including negative quantities, missing customer IDs, duplicated lines, and zero prices.
- Clean benchmark sample: 14,993 customers (from `k_sweep_metrics.csv`).

### 3.2 VN Marketplace (simulated)

- Script: `scripts/generate_synthetic_vn_marketplace.py`
- Default seed: `2024`
- Defaults: `n_orders = 500,000`, `n_customers = 28,000`, start date `2024-01-01`, horizon 15 months.
- Generative assumptions: six latent behavioural segments with fixed shares; daily seasonality with weekend, pay-day, Tet/holiday, and mega-sale double-day multipliers (`01.01`, `09.09`, `10.10`, `11.11`, `12.12`); category-specific log-normal VND prices; COD preference segment; COD-associated return/cancellation probabilities; voucher and region assignment.
- Clean benchmark sample: 27,872 customers (from `k_sweep_metrics.csv`).

## 4. K-Sweep and Latent-ARI Validation Summary

The sweep uses the exact benchmark feature matrices (19/19/19/24/24/23/24 columns), C7 preprocessing, seed 42, and a 20,000-point metric cap. The `k = 2` rows match Table 2 in the manuscript for silhouette, Davies–Bouldin, and Calinski–Harabasz. For `k = 2`, silhouette selects `k = 2` on 7/7 datasets.

| Dataset | n | Features | Silhouette (k=2) | DBI (k=2) | CH (k=2) |
|---|---:|---:|---:|---:|---:|
| Online Retail | 4,338 | 19 | 0.299233 | 1.266939 | 2334.759362 |
| Online Retail II | 5,878 | 19 | 0.310475 | 1.215581 | 3361.846692 |
| Synthetic | 14,993 | 19 | 0.395707 | 0.962615 | 14461.771758 |
| Olist | 94,983 | 24 | 0.364247 | 1.009042 | 17007.089148 |
| REES46 | 80,698 | 24 | 0.762632 | 0.363972 | 97072.657419 |
| Amazon | 43,233 | 23 | 0.300923 | 1.322907 | 10317.205866 |
| VN Marketplace (simulated) | 27,872 | 24 | 0.335221 | 1.420574 | 8455.513298 |

Against the six latent generator segments, K-Means ARI for `k = 2–6` is:

| Dataset | k=2 | k=3 | k=4 | k=5 | k=6 |
|---|---:|---:|---:|---:|---:|
| Synthetic | 0.322209 | 0.466778 | 0.347070 | 0.385617 | 0.338147 |
| VN Marketplace (simulated) | 0.213715 | 0.268823 | 0.317982 | 0.305747 | 0.349949 |

Interpretation is limited to simulated ground truth and does not establish real-market structure. Source artifacts committed under `icisn/validation/`:

- `k_sweep_metrics.csv` — 35 rows: seven datasets × `k = 2–6`, with sample size, feature count, silhouette, DBI, CH, and cluster sizes.
- `k_sensitivity_345.csv` — nine rows: `k = 3–5` for Online Retail, Synthetic, and REES46, with the same metric fields.
- `ari_vs_latent.csv` — ten rows: latent-label ARI for Synthetic and VN Marketplace at `k = 2–6`.
- `k_sweep_metrics.md` — human-readable form of the full sweep.
- `summary.json` — sweep configuration: `k_values = [2, 3, 4, 5, 6]`, `sensitivity_k = [3, 4, 5]`, `sensitivity_datasets = ["online_retail", "rees46", "synthetic"]`, `seed = 42`, `metric_cap = 20000`.

Reproduction commands:

```bash
python scripts/run_cross_dataset_benchmark.py
python scripts/run_statistical_validation.py
python scripts/run_k_sensitivity_validation.py
```

## 5. Hardware and Software Environment

The values below were reported in the manuscript and checked against the local runtime used to regenerate the validation artifacts.

| Item | Value |
|---|---|
| CPU | 12 logical cores; AMD Ryzen 5 5500U with Radeon Graphics |
| Memory | 14 GiB RAM |
| Python | 3.14.4 |
| scikit-learn | 1.9.1 |
| pandas | 3.0.6 |
| NumPy | 2.3.5 |
| SciPy | 1.18.1 |
| Matplotlib | 3.10.7 |

The repository declares `requires-python = ">=3.11"` and supports Python 3.11 and 3.12 in package classifiers. The executed environment above is the reported experimental environment, not a restriction on installation.
