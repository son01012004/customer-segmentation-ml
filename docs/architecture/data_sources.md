# Nguồn dữ liệu & Adapter

Phase 1 mở rộng benchmark chéo sang 7 bộ dữ liệu. Tất cả dữ liệu thô nằm trong
`data/raw/` và **không** được commit lên Git (xem `.gitignore`).

| Dataset | Vị trí | Adapter | Ghi chú |
| --- | --- | --- | --- |
| UCI Online Retail | `data/raw/primary/Online Retail.xlsx` | `SchemaMapper` (Excel) | 541,909 dòng |
| UCI Online Retail II | `data/raw/backup/online_retail_II.xlsx` | `SchemaMapper` (Excel, 2 sheet) | 1,067,371 dòng |
| Synthetic e-commerce | `data/raw/external/synthetic_ecommerce.csv` | `SchemaMapper` (CSV) | sinh bởi `scripts/generate_synthetic_ecommerce.py` |
| Olist Brazilian E-Commerce | `data/raw/olist/olist_*.csv` | `load_olist` | join 6 bảng về cấp dòng hàng, gom khách theo `customer_unique_id` |
| REES46 clickstream | `data/raw/rees46/2019-Nov.csv` | `load_rees46` | đọc theo chunk, giữ toàn bộ `purchase`/`cart` + 2% `view` |
| Amazon orders | `data/raw/amazon/Amazon.csv` | `load_amazon` | map trực tiếp 8 cột chuẩn |
| Synthetic VN Marketplace | `data/raw/synthetic_vn/vn_marketplace_orders.parquet` | `load_vn_marketplace` | sinh bởi `scripts/generate_synthetic_vn_marketplace.py` |

## Canonical schema

Mọi adapter trả về frame đúng 8 cột `RAW_TRANSACTION_COLUMNS`
(`InvoiceNo, StockCode, Description, Quantity, InvoiceDate, UnitPrice,
CustomerID, Country`) từ `customer_segmentation.data.schema`, kèm một frame
`extras` cấp khách hàng (index `CustomerID`) chứa feature đặc thù bộ dữ liệu:

- **Olist**: `olist_orders`, `olist_cancelled_ratio`, `olist_avg_review`,
  `olist_avg_installments`, `olist_avg_payment`.
- **REES46**: `rees46_views`, `rees46_carts`, `rees46_purchases`,
  `rees46_conversion_rate`, `rees46_cart_abandonment_rate`.
- **Amazon**: `amazon_cancelled_ratio`, `amazon_avg_discount`,
  `amazon_avg_shipping`, `amazon_avg_order_value`.
- **VN Marketplace**: `vn_cod_ratio`, `vn_return_rate`, `vn_double_day_ratio`,
  `vn_voucher_ratio`, `vn_avg_line_value`.

## Benchmark

`scripts/run_cross_dataset_benchmark.py` chạy 5 thuật toán cố định
(K-Means, Agglomerative, DBSCAN, GMM, Fuzzy C-Means) trên từng bộ dữ liệu.
Vì giữ 7 bộ thô trong RAM cùng lúc vượt 14 GB, script xử lý **tuần tự từng
dataset**. Agglomerative là O(n²) nên được lấy mẫu cố định tối đa 5,000 khách
(`n_samples_used` được ghi rõ trong bảng kết quả). Silhouette/stability được
tính trên tối đa 20,000 điểm (`--metric-cap`).

Kết quả: `reports/paper_tables/benchmark_all_datasets.{csv,md,tex}` và
`reports/paper_figures/*.{pdf,svg,png}` (DPI 300).
