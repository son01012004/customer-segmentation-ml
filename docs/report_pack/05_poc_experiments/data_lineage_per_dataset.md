# Data Lineage · 7 bộ dữ liệu

> **Loại tài liệu:** POC-05 · Data Lineage (Peer-Review Hardening · Phase 2)
> **Nguyên tắc:** mọi con số và quy tắc trong tài liệu này được đối chiếu trực
> tiếp từ code thật và từ lần chạy lại loader trên dữ liệu thật
> (2026-12-18). Ô nào repo không lưu số liệu chi tiết thì ghi rõ
> **"theo rule code, chưa cache counter từng bước"** thay vì suy đoán.
> **Tham chiếu:** [`dataset_analysis.md`](dataset_analysis.md),
> [`benchmark_interpretation.md`](benchmark_interpretation.md),
> [`statistical_validation.md`](statistical_validation.md).

---

## 1. Tổng quan pipeline

### 1.1 Sơ đồ luồng chuẩn

Đây là đường đi chung của **benchmark harness** (`scripts/run_cross_dataset_benchmark.py`
→ `src/customer_segmentation/benchmark/cross_dataset.py`). Đường production cho
primary dataset (`clean_transactions` → FE-04 → FE-05 → FE-06) có thêm tầng
FE-01/FE-02 và được mô tả ở §1.3.

```mermaid
flowchart TD
    A["Raw file<br/>xlsx / csv / parquet / jsonl"] --> B{"Có adapter riêng?<br/>olist · rees46 · amazon · vn"}
    B -- "Có" --> C["Adapter<br/>src/.../data/adapters.py<br/>join · chunk · sample · extras"]
    B -- "Không" --> D["Đọc trực tiếp<br/>Excel / CSV"]
    C --> E["Canonical transaction frame"]
    D --> E
    E --> F["SchemaMapper.map_dataframe<br/>alias → 8 cột canonical<br/>InvoiceNo · StockCode · Description · Quantity<br/>InvoiceDate · UnitPrice · CustomerID · Country"]
    F --> G["build_customer_features<br/>1. drop NA CustomerID / InvoiceDate<br/>2. tách purchase / cancellation / return<br/>3. groupby CustomerID"]
    G --> H["Customer-level feature table<br/>19 base features<br/>+ extras theo miền (0–5 cột)"]
    H --> I["prepare_matrix (C7)<br/>median imputation<br/>→ Yeo-Johnson<br/>→ RobustScaler"]
    I --> J["Clustering input matrix X<br/>n_samples × n_features<br/>(19–24 features)"]
    J --> K["5 thuật toán<br/>K-Means · Agglomerative · DBSCAN · GMM · FCM"]
```

### 1.2 Bảng tóm tắt 7 bộ dữ liệu

Số liệu đối chiếu từ `benchmark_all_datasets.csv`, inventory của adapter, và
lần chạy lại loader.

| Dataset | File nguồn | Cột khóa khách hàng | Số dòng thô | Số KH sau làm sạch | Số features | Adapter / Script chịu trách nhiệm |
| --- | --- | --- | ---: | ---: | ---: | --- |
| Online Retail | `data/raw/primary/Online Retail.xlsx` | `CustomerID` | 541 909 | **4 338** | 19 | `scripts/run_cross_dataset_benchmark.py::_load_primary` + `SchemaMapper` |
| Online Retail II | `data/raw/backup/online_retail_II.xlsx` (2 sheet) | `Customer ID` | 1 067 371 | **5 878** | 19 | `_load_backup` (concat 2 sheet) + `SchemaMapper` |
| Synthetic e-commerce | `data/raw/external/synthetic_ecommerce.csv` | `customer_id` | 631 885 | **14 993** | 19 | `_load_synthetic` + `SchemaMapper` |
| Olist | `data/raw/olist/*.csv` (9 bảng) | `customer_unique_id` | 112 650 items (112 101 sau join) | **94 983** | 24 | `data/adapters.py::load_olist` |
| REES46 | `data/raw/rees46/2019-Nov.csv` | `user_id` | 8 617 478 events | **80 698** | 24 | `data/adapters.py::load_rees46` |
| Amazon | `data/raw/amazon/Amazon.csv` | `CustomerID` | 100 000 | **43 233** | 23 | `data/adapters.py::load_amazon` |
| Synthetic VN Marketplace | `data/raw/synthetic_vn/vn_marketplace_orders.parquet` | `customer_id` | 1 361 486 | **27 872** | 24 | `data/adapters.py::load_vn_marketplace` |

> "Số KH sau làm sạch" = `n_samples` trong `benchmark_all_datasets.csv`, tức số
> khách hàng có ít nhất một dòng mua hàng hợp lệ và được đưa vào ma trận phân
> cụm. Không bằng số khách hàng thô (xem §2.2).

### 1.3 Hai đường xử lý song song (quan trọng để hiểu `4,371` vs `4,338`)

| Đường | Entry point | Kết quả | Dùng cho |
| --- | --- | --- | --- |
| **Production (primary)** | `preprocessing.cleaning.clean_transactions` → FE-04 `aggregate_customer_base` → FE-05 → FE-06 `run_fe06_pipeline` | `data/processed/final_clustering_dataset.parquet` **4 371 × 14** | Sản phẩm / demo / evidence chính thức |
| **Benchmark (7 datasets)** | `benchmark.cross_dataset.build_customer_features` → `prepare_matrix` | Ma trận **19–24 features**, `n_samples` = 4 338 … 80 698 | So sánh thuật toán đa dataset |

### 1.4 C7 Preprocessing chi tiết

`prepare_matrix(feats, scaler="robust", apply_power=True)` trong
`benchmark/cross_dataset.py`:

1. **Median imputation** cho mọi cột numeric của feature table
   (`apply_imputation(..., method="median")`).
2. **Yeo-Johnson** cho mọi cột (`apply_yeo_johnson`) — xử lý cả giá trị âm,
   ổn định phương sai, giảm độ lệch nặng của Monetary/Quantity.
3. **RobustScaler** cho mọi cột (`apply_scaling(..., "robust")`) — chuẩn hóa
   bằng median/IQR nên không bị outlier kéo giãn.

Trong đường production FE-06 (`configs/transformation.yaml`), C7 là
`WORKING_ASSUMPTION`: median imputation chỉ cho `PurchaseIntervalMean` /
`PurchaseIntervalStd`, Yeo-Johnson + Robust cho toàn bộ 14 feature eligible.
Khác biệt duy nhất là phạm vi impute; phần transform/scale giống hệt.

**Cap tài nguyên** (giống harness, `cross_dataset.py`):

| Cap | Giá trị | Áp dụng cho |
| --- | ---: | --- |
| Agglomerative subsample | 5 000 | Dataset lớn (O(n²) memory) |
| DBSCAN tuning subsample | 10 000 | Chọn `eps`/`min_samples` |
| Metric (silhouette) cap | 20 000 | Chấm O(n²) metric |
| PCA cho DBSCAN | 3 components (whiten) | Giảm curse of dimensionality |

---

## 2. Online Retail (UCI, bán lẻ quà tặng UK)

### 2.1 Nguồn & cột thô được chọn

File: `data/raw/primary/Online Retail.xlsx` (READ-ONLY theo AGENTS.md §2.12).

| Cột canonical | Cột nguồn | Ghi chú |
| --- | --- | --- |
| `InvoiceNo` | `InvoiceNo` | Hóa đơn; prefix `C` = hủy |
| `StockCode` | `StockCode` | Mã sản phẩm |
| `Description` | `Description` | Tên sản phẩm |
| `Quantity` | `Quantity` | Âm = trả hàng/hủy |
| `InvoiceDate` | `InvoiceDate` | Timestamp giao dịch |
| `UnitPrice` | `UnitPrice` | Đơn giá GBP |
| `CustomerID` | `CustomerID` | Khóa khách (Int64, có NA) |
| `Country` | `Country` | Metadata quốc gia |

`SchemaMapper` resolve 8/8 cột trực tiếp (`derived={}`).

### 2.2 Giải thích `4,371` vs `4,338` (đo trực tiếp trên dữ liệu thật)

Chuỗi số đo được:

1. **541 909** dòng thô.
2. `SchemaMapper` giữ nguyên **541 909** dòng; có **4 372** `CustomerID` khác nhau (không tính NA).
3. `clean_transactions` (FE-02) còn **401 564** dòng và **4 371** khách.
4. Trong 4 371 khách đó, chỉ **4 338** khách có ít nhất **một dòng mua hàng dương** (`Quantity > 0`, `UnitPrice > 0`, không phải hủy). **33 khách** chỉ có dòng hủy/hoàn/giá ≤ 0.
5. `build_customer_features` của benchmark chỉ dựng RFM trên các dòng mua hàng dương (`purch`) → **4 338**.

**Kết luận:** cả hai con số đều đúng. `4 371` là tập khách hàng sau FE-02 mà FE-04 tổng hợp (gồm cả khách chỉ phát sinh hủy/hoàn). `4 338` là tập con có giao dịch mua dương mà benchmark cần để tính Recency/Frequency/Monetary. Chênh lệch **đúng 33 khách** không phải do `SchemaMapper` loại thêm dòng, mà do bộ lọc dòng mua hàng dương ở bước feature engineering. Cách diễn đạt "SchemaMapper chặt hơn" trong `dataset_analysis.md` cần được hiểu theo nghĩa *chuỗi xử lý benchmark có bộ lọc giao dịch mua*, không phải mapping cột.

### 2.3 Quy trình làm sạch từng bước (số liệu thật từ `CleaningResult.report`)

Chạy lại `clean_transactions` trên file thật cho `Online Retail`:

| Bước | Rule | Hành động | Số dòng vào | Số dòng ra | Bị loại | Flag |
| --- | --- | --- | ---: | ---: | ---: | --- |
| 0 | `coerce_dtypes` | Ép kiểu | 541 909 | 541 909 | 0 | — |
| 1 | `CL-08` InvoiceNo `starts_with('C')` | **Flag** | — | — | 0 | 9 288 hủy |
| 1 | `CL-06` Quantity `< 0` | **Flag** | — | — | 0 | 10 624 hoàn |
| 1 | `CL-04` InvoiceDate unparseable | Drop | — | — | 0 | — |
| 1 | `CL-10` InvoiceNo missing/empty | Drop | — | — | 0 | — |
| 1 | `CL-01` CustomerID missing/empty | Drop | — | — | **135 080** | — |
| 1 | `CL-03` Description missing/empty | Drop | — | — | **1 454** | — |
| 1 | `CL-05` Quantity == 0 | Drop | — | — | 0 | — |
| 1 | `CL-07` UnitPrice <= 0 | Drop | — | — | **2 517** | — |
| 1 | (gộp) invalid_records | Drop + flag | 541 909 | **406 789** | **135 120** | — |
| 2 | `CL-09` exact-row duplicates (keep first) | Drop | 406 789 | **401 564** | **5 225** | — |
| 3 | missing_values | `keep` (không áp dụng) | 401 564 | 401 564 | 0 | — |
| 4 | outliers | `none` (tắt mặc định) | 401 564 | 401 564 | 0 | — |

Tổng bị loại **140 345** dòng, còn **401 564**. Nguồn: `preprocessing/cleaning.py::default_pipeline_config` + `preprocessing/invalid_records.py::apply_invalid_rules`, chạy lại 2026-12-18.

### 2.4 Features đầu ra (19)

Từ `benchmark/cross_dataset.py::build_customer_features`, `purch` = dòng mua dương, `work` = toàn bộ lịch sử:

| Nhóm | Feature | Công thức / ý nghĩa |
| --- | --- | --- |
| RFM | `Recency` | `(max(InvoiceDate)+1 ngày − lần mua cuối).days` |
| RFM | `Frequency` | `nunique(InvoiceNo)` trên `purch` |
| RFM | `Monetary` | `sum(Quantity × UnitPrice)` trên `purch` |
| Khối lượng | `TotalQuantity` | `sum(Quantity)` |
| Danh mục | `DistinctProducts` | `nunique(StockCode)` |
| Giá trị | `AverageTransactionValue` | `Monetary / Frequency` |
| Vòng đời | `TenureDays` | `lần mua cuối − lần mua đầu` (ngày) |
| Vòng đời | `ActiveDays` | số ngày (normalize) có phát sinh mua |
| Nhịp mua | `PurchaseInterval` | `TenureDays / max(Frequency,1)` |
| Giỏ hàng | `AverageBasketSize` | `TotalQuantity / max(Frequency,1)` |
| Giá | `AvgUnitPrice` | `Monetary / max(TotalQuantity,1)` |
| Rủi ro | `CancellationCount` | số dòng `IsCancellation` (toàn lịch sử) |
| Rủi ro | `ReturnCount` | số dòng `Quantity < 0` |
| Rủi ro | `CancellationRatio` | `CancellationCount / (CancellationCount + Frequency)` |
| Hóa đơn | `DistinctInvoiceCount` | `nunique(InvoiceNo)` toàn lịch sử |
| Log | `log1p_Frequency` | `log1p(Frequency)` |
| Log | `log1p_Monetary` | `log1p(Monetary)` |
| Log | `log1p_TotalQuantity` | `log1p(TotalQuantity)` |
| Log | `log1p_AverageTransactionValue` | `log1p(AverageTransactionValue)` |

---

## 3. Online Retail II (UCI, 2 sheet)

### 3.1 Nguồn & cột thô

File: `data/raw/backup/online_retail_II.xlsx`, **2 sheet** (2009–2010, 2010–2011) được `pd.concat` thành 1 frame.

| Canonical | Cột nguồn |
| --- | --- |
| `InvoiceNo` | `Invoice` |
| `StockCode` | `StockCode` |
| `Description` | `Description` |
| `Quantity` | `Quantity` |
| `InvoiceDate` | `InvoiceDate` |
| `UnitPrice` | `Price` |
| `CustomerID` | `Customer ID` |
| `Country` | `Country` |

### 3.2 Join / Concat

Không join; chỉ **hợp nhất dọc** hai sheet (`pd.concat(..., ignore_index=True)`). Không có subsample ở tầng load (Agglomerative vẫn bị cap 5 000 sau đó).

### 3.3 Cleaning

Cùng rule `CL-01` … `CL-10` ở §2.3 (FE-02 dùng chung một pipeline cho mọi bộ canonical). 1 067 371 dòng thô → **5 942** khách ở tầng canonical → **5 878** khách có dòng mua dương. Counter từng bước của bộ này **chưa được cache trong repo** (chỉ chạy lại được bằng `clean_transactions`).

### 3.4 Features

**19** feature, y hệt Online Retail (§2.4). Không có extras riêng.

---

## 4. Synthetic e-commerce

### 4.1 Nguồn & cột thô

`data/raw/external/synthetic_ecommerce.csv`, sinh bởi `generate_synthetic_ecommerce.py`.

| Canonical | Cột nguồn |
| --- | --- |
| `InvoiceNo` | `order_id` |
| `StockCode` | `product_id` |
| `Description` | `category` |
| `Quantity` | `qty` |
| `InvoiceDate` | `order_date` |
| `UnitPrice` | `price` |
| `CustomerID` | `customer_id` |
| `Country` | `ship_country` |

### 4.2 Join / Cleaning

Không adapter riêng, không join, không subsample. Cùng rule FE-02. 631 885 dòng → **14 995** khách canonical → **14 993** khách có dòng mua dương. Counter từng bước chưa cache (chỉ có Online Retail & VN được chạy lại trong đợt này).

Đây là dữ liệu **tổng hợp** (ground-truth ngầm để kiểm tra pipeline), không phải dữ liệu thật; mọi kết luận phải nêu rõ điều này.

### 4.3 Features

**19** feature (§2.4). Không có extras.

---

## 5. Olist (Brazilian marketplace)

### 5.1 Nguồn & Join

`data/raw/olist/*.csv`; adapter `data/adapters.py::load_olist`.

```mermaid
flowchart LR
    O[olist_orders<br/>order_id · customer_id · order_status · order_purchase_timestamp] --> J1
    I[olist_order_items<br/>order_id · order_item_id · product_id · price · freight_value] --> J1["items ⨝ orders<br/>inner on order_id"]
    J1 --> J2["⨝ customers<br/>left on customer_id<br/>→ customer_unique_id"]
    J2 --> J3["⨝ products<br/>left on product_id"]
    J3 --> J4["⨝ category translation<br/>left on product_category_name"]
    P[olist_order_payments] --> PA["groupby order_id<br/>sum payment_value · max installments · nunique payment_type"]
    R[olist_order_reviews] --> RA["groupby order_id<br/>mean review_score"]
    J4 --> J5["⨝ payments_agg (left)"]
    J5 --> J6["⨝ reviews_agg (left)"]
    J6 --> F["Loại order_status ∈ {canceled, unavailable}"]
    F --> T["Transactions<br/>InvoiceNo=order_id · StockCode=product_id<br/>Quantity=1 · UnitPrice=price<br/>CustomerID=customer_unique_id"]
```

**Điểm cốt lõi:** dùng `customer_unique_id` (không phải `customer_id`, vốn là per-order) để mỗi khách chỉ tính 1 lần. Inventory: 99 441 `customer_id` nhưng chỉ **96 096** `customer_unique_id`. Sau join, 112 101 dòng giao dịch tương ứng **94 983** khách được giữ.

Mỗi dòng Olist = 1 item line nên `Quantity` được **gán = 1** (không dùng `order_item_id` làm số lượng). `Country = "Brazil"`.

### 5.2 Cleaning

- Loại đơn `order_status ∈ {canceled, unavailable}` (461 canceled, 6 unavailable trong inventory) khỏi transactions.
- Extras vẫn tính trên **toàn bộ** đơn (kể cả hủy) để phản ánh tỉ lệ hủy thật.
- Dòng thiếu `CustomerID`/`InvoiceDate` bị loại trong `build_customer_features`; dòng mua dương được lọc như §2.3.
- Counter từng bước chi tiết: **theo rule code, chưa cache counter**.

### 5.3 Features (24 = 19 base + 5 extras)

| Extra | Ý nghĩa |
| --- | --- |
| `olist_orders` | Số đơn khác nhau của khách |
| `olist_cancelled_ratio` | Tỉ lệ đơn bị hủy |
| `olist_avg_review` | Điểm review trung bình |
| `olist_avg_installments` | Số kỳ trả góp trung bình |
| `olist_avg_payment` | Giá trị thanh toán trung bình/đơn |

---

## 6. REES46 (clickstream)

### 6.1 Nguồn & Subsample

`data/raw/rees46/2019-Nov.csv`; adapter `load_rees46`. Đọc **theo chunk 1 000 000 dòng** (`usecols`: `event_time`, `event_type`, `product_id`, `category_code`, `price`, `user_id`) để giữ RAM phẳng (~2 GB nếu đọc cả 8,6M dòng).

- **Giữ 100 %** `purchase` và `cart`.
- **Giữ 2 %** `view` (`_VIEW_SAMPLE_FRACTION = 0.02`, `rng = default_rng(42)`).
- Inventory thật: 8 617 478 events = **8 382 927 view · 127 840 purchase · 106 711 cart**; sau lấy mẫu còn **402 093 events**. Tỉ lệ chuyển đổi / bỏ giỏ vẫn không lệch vì view được nhân lại `1/0.02` khi tính extras.

### 6.2 Canonical hóa

- `invoice = user_id + "-" + event_time(int64)` → mỗi lần mua là 1 hóa đơn riêng để `Frequency` đếm đúng.
- `drop_duplicates(subset=["invoice", "product_id"])`, `Quantity = 1`.
- `UnitPrice = price`, `Description = category_code` (NaN → `"unknown"`), `Country = "Russia"`.
- 127 835 purchase rows → **80 698** khách.

### 6.3 Features (24 = 19 base + 5 extras)

| Extra | Công thức |
| --- | --- |
| `rees46_views` | `view_sample / 0.02` (scale về toàn stream) |
| `rees46_carts` | số event `cart` |
| `rees46_purchases` | số event `purchase` |
| `rees46_conversion_rate` | `clip(purchase / max(views_full,1), 0, 1)` |
| `rees46_cart_abandonment_rate` | `clip(1 − purchase / max(cart,1), 0, 1)` |

Lưu ý trung thực: extras có thể chứa giá trị 0 hoặc 1 ở biên (khách chỉ xem, chưa mua) → các cột này gần như hằng số với đa số khách, đây là lý do REES46 chỉ tách thành 2 cụm rất rõ (xem `statistical_validation.md` §1.2).

---

## 7. Amazon

### 7.1 Nguồn & Map trực tiếp

`data/raw/amazon/Amazon.csv`; `load_amazon`. File phẳng 20 cột, 100 000 dòng, 43 233 khách, khoảng 2020-01-01 → 2024-12-29.

| Canonical | Cột nguồn |
| --- | --- |
| `InvoiceNo` | `OrderID` |
| `StockCode` | `ProductID` |
| `Description` | `Category` |
| `Quantity` | `Quantity` |
| `InvoiceDate` | `OrderDate` |
| `UnitPrice` | `UnitPrice` |
| `CustomerID` | `CustomerID` |
| `Country` | `Country` |

### 7.2 Cleaning

- Không loại dòng theo `OrderStatus` ở adapter (khác Olist): mọi dòng vào canonical, `OrderStatus` chỉ dùng cho extras.
- `build_customer_features` loại dòng thiếu khóa/ngày và lọc dòng mua dương. Inventory trạng thái đơn: Delivered 74 628 · Shipped 15 192 · Pending 4 103 · Returned 3 049 · Cancelled 3 028.
- Counter từng bước: **theo rule code, chưa cache counter**.

### 7.3 Features (23 = 19 base + 4 extras)

| Extra | Ý nghĩa |
| --- | --- |
| `amazon_cancelled_ratio` | Tỉ lệ đơn `Cancelled` |
| `amazon_avg_discount` | Giảm giá trung bình |
| `amazon_avg_shipping` | Phí ship trung bình |
| `amazon_avg_order_value` | Giá trị đơn trung bình (`TotalAmount`) |

---

## 8. Synthetic VN Marketplace

### 8.1 Nguồn & cột thô

`data/raw/synthetic_vn/vn_marketplace_orders.parquet`; `load_vn_marketplace`. Cột thô: `order_id`, `customer_id`, `order_date`, `product_category`, `quantity`, `unit_price_vnd`, `payment_method`, `order_status`, `voucher_used`, `region`.

| Canonical | Cột nguồn |
| --- | --- |
| `InvoiceNo` | `order_id` |
| `StockCode` | `product_category` |
| `Description` | `product_category` |
| `Quantity` | `quantity` |
| `InvoiceDate` | `order_date` |
| `UnitPrice` | `unit_price_vnd` |
| `CustomerID` | `customer_id` |
| `Country` | `region` (NaN → `"Others"`) |

Inventory: 1 361 486 dòng · **500 000 đơn** · **27 872 khách** · COD 60,35 % · return 6,78 % · cancel 3,61 % · 2024-01-01 → 2025-04-01.

### 8.2 Cleaning (số liệu thật)

Chạy lại `clean_transactions` trên file thật:

| Bước | Kết quả |
| --- | --- |
| coerce_dtypes | 1 361 486 → 1 361 486 (0 loại) |
| invalid_records | 0 loại (không có CustomerID thiếu, Quantity ≤ 0, UnitPrice ≤ 0, ngày lỗi) |
| duplicates | 1 361 486 → **1 361 466** (loại **20** dòng trùng) |
| missing_values | không áp dụng (`keep`) |
| outliers | tắt (`none`) |

Sau làm sạch vẫn **27 872** khách. Ở tầng feature, các dòng mua dương không loại thêm khách nào → `n_samples = 27 872`.

### 8.3 Features (24 = 19 base + 5 extras)

| Extra | Công thức |
| --- | --- |
| `vn_cod_ratio` | Tỉ lệ dòng thanh toán COD |
| `vn_return_rate` | Tỉ lệ dòng `order_status ∈ {returned, cancelled}` |
| `vn_double_day_ratio` | Tỉ lệ dòng rơi vào ngày sale kép (01-01, 09-09, 10-10, 11-11, 12-12) |
| `vn_voucher_ratio` | Tỉ lệ dòng có dùng voucher |
| `vn_avg_line_value` | `mean(quantity × unit_price_vnd)` |

---

## 9. Đối chiếu Feature Matrix 7 bộ dữ liệu

`✓` = có trong ma trận đưa vào clustering; `—` = không có. 19 feature nền là chung cho cả 7 bộ; extras khác nhau theo miền TMĐT.

| Feature | Retail | Retail II | Synthetic | Olist | REES46 | Amazon | VN Market |
| --- | :-: | :-: | :-: | :-: | :-: | :-: | :-: |
| `Recency` | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| `Frequency` | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| `Monetary` | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| `TotalQuantity` | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| `DistinctProducts` | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| `AverageTransactionValue` | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| `TenureDays` | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| `ActiveDays` | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| `PurchaseInterval` | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| `AverageBasketSize` | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| `AvgUnitPrice` | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| `CancellationCount` | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| `ReturnCount` | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| `CancellationRatio` | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| `DistinctInvoiceCount` | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| `log1p_Frequency` | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| `log1p_Monetary` | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| `log1p_TotalQuantity` | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| `log1p_AverageTransactionValue` | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| `olist_orders` | — | — | — | ✓ | — | — | — |
| `olist_cancelled_ratio` | — | — | — | ✓ | — | — | — |
| `olist_avg_review` | — | — | — | ✓ | — | — | — |
| `olist_avg_installments` | — | — | — | ✓ | — | — | — |
| `olist_avg_payment` | — | — | — | ✓ | — | — | — |
| `rees46_views` | — | — | — | — | ✓ | — | — |
| `rees46_carts` | — | — | — | — | ✓ | — | — |
| `rees46_purchases` | — | — | — | — | ✓ | — | — |
| `rees46_conversion_rate` | — | — | — | — | ✓ | — | — |
| `rees46_cart_abandonment_rate` | — | — | — | — | ✓ | — | — |
| `amazon_cancelled_ratio` | — | — | — | — | — | ✓ | — |
| `amazon_avg_discount` | — | — | — | — | — | ✓ | — |
| `amazon_avg_shipping` | — | — | — | — | — | ✓ | — |
| `amazon_avg_order_value` | — | — | — | — | — | ✓ | — |
| `vn_cod_ratio` | — | — | — | — | — | — | ✓ |
| `vn_return_rate` | — | — | — | — | — | — | ✓ |
| `vn_double_day_ratio` | — | — | — | — | — | — | ✓ |
| `vn_voucher_ratio` | — | — | — | — | — | — | ✓ |
| `vn_avg_line_value` | — | — | — | — | — | — | ✓ |
| **Tổng** | **19** | **19** | **19** | **24** | **24** | **23** | **24** |

**Đọc bảng:** 19 feature nền (RFM + hành vi mua + rủi ro + log) là *bất biến* qua 7 miền dữ liệu, nhờ đó so sánh thuật toán giữa các dataset là apples-to-apples. 0–5 feature đặc thù (review/installment của Olist, funnel của REES46, discount/shipping của Amazon, COD/voucher/ngày sale kép của VN) bổ sung ngữ cảnh miền nhưng cũng là lý do không nên xếp hạng thuật toán tuyệt đối giữa các dataset có số chiều khác nhau.

---

## 10. Tóm tắt & giới hạn trung thực

1. **19 feature nền chung**, cộng 0–5 extras theo miền → 19–24 features.
2. **4 371 vs 4 338** đã giải thích bằng số đo: 33 khách chỉ có hủy/hoàn nên bị bộ lọc dòng mua dương loại khỏi benchmark RFM.
3. **Số dòng thô** lấy trực tiếp từ file; **số khách** lấy từ `benchmark_all_datasets.csv`; **counter từng bước làm sạch** chỉ có thật cho Online Retail (§2.3) và VN Marketplace (§8.2); 5 bộ còn lại ghi "theo rule code, chưa cache counter từng bước".
4. Olist và REES46 là hai bộ duy nhất phải join/chunk và có quy tắc subsample riêng; phần còn lại đọc trực tiếp.
5. Mọi bộ đều đi qua cùng `SchemaMapper` + `prepare_matrix` (C7), nên khác biệt duy nhất về tiền xử lý là extras và cap tài nguyên.
