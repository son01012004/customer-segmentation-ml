# Pipeline End-to-End · Từ dữ liệu thô đến đề xuất marketing

> **Dự án:** Customer Segmentation ML · **Phiên bản:** 1.0 · **Ngày:** 2026-12-17
> **Mục đích:** Mô tả toàn bộ chuỗi xử lý từ 7 bộ dữ liệu thô tới output cuối, đối chiếu từng bước với
> file mã nguồn thực tế.

---

## Mục lục

1. [Sơ đồ tổng thể](#1-sơ-đồ-tổng-thể)
2. [Bảng các bước chi tiết](#2-bảng-các-bước-chi-tiết)
3. [Bảy bộ dữ liệu đầu vào](#3-bảy-bộ-dữ-liệu-đầu-vào)
4. [Chi tiết từng giai đoạn](#4-chi-tiết-từng-giai-đoạn)
5. [Định nghĩa chỉ số đánh giá](#5-định-nghĩa-chỉ-số-đánh-giá)

---

## 1. Sơ đồ tổng thể

```mermaid
flowchart TD
    subgraph RAW["Dữ liệu thô · 7 dataset"]
        R1["online_retail"]
        R2["online_retail_ii"]
        R3["synthetic"]
        R4["olist"]
        R5["rees46"]
        R6["amazon"]
        R7["vn_marketplace"]
    end

    RAW --> ADAPT["Adapter · chuẩn hoá cột nguồn<br/>data/adapters.py<br/>(load_olist, load_amazon, load_rees46, load_vn_marketplace)"]
    ADAPT --> SCHMAP["SchemaMapper → schema canonical<br/>InvoiceNo · StockCode · Description · Quantity<br/>InvoiceDate · UnitPrice · CustomerID · Country<br/>data/schema_mapper.py (strict=True)"]

    SCHMAP --> CLEAN["Làm sạch & tổng hợp cấp khách hàng<br/>benchmark/cross_dataset.py :: build_customer_features<br/>(loại thiếu CustomerID, tách cancellation/return)"]

    CLEAN --> FEAT["Trích xuất đặc trưng RFM + hành vi<br/>RFM: Recency · Frequency · Monetary<br/>Behavioral: TotalQuantity · DistinctProducts<br/>AverageTransactionValue · TenureDays · ActiveDays<br/>PurchaseInterval · AverageBasketSize · AvgUnitPrice<br/>CancellationCount · ReturnCount · CancellationRatio<br/>DistinctInvoiceCount + log1p_*<br/>→ 19 features gốc; +extras → 23–24"]

    FEAT --> PREP["Tiền xử lý C7 · prepare_matrix<br/>S1 Median Imputation<br/>S2 Yeo-Johnson Power Transform<br/>S3 RobustScaler"]

    PREP --> K{"Chọn k<br/>_k_selection → _choose_k<br/>max silhouette, tie→k nhỏ"}

    K --> C1["K-Means<br/>kmeans.py"]
    K --> C2["Agglomerative (Ward)<br/>agglomerative.py"]
    K --> C3["DBSCAN<br/>dbscan.py + dbscan_tuning.py<br/>(PCA 3D · k-distance · grid)"]
    K --> C4["GMM<br/>gmm.py"]
    K --> C5["Fuzzy C-Means<br/>fuzzy_cmeans.py"]

    C1 --> EVAL
    C2 --> EVAL
    C3 --> EVAL
    C4 --> EVAL
    C5 --> EVAL

    EVAL["Đánh giá đa chỉ số<br/>Silhouette · Davies-Bouldin · Calinski-Harabasz<br/>WCSS · ARI stability · Noise %<br/>Runtime · Peak Memory<br/>cross_dataset.py :: _internal_metrics · _stability"]

    EVAL --> SEGM["Tổng hợp segment<br/>kích thước · profile RFM theo cụm"]

    SEGM --> MKT["Marketing Engine · MKT-01..05<br/>marketing/engine.py<br/>SegmentClassifier → CampaignPlanner<br/>→ BudgetAllocator → KpiTargeter<br/>→ build_marketing_brief"]

    MKT --> OUT["Output · PROPOSAL (binding=False)<br/>archetype · campaign · budget · KPI per segment"]

    OUT --> PERSIST["Lưu trữ Hybrid<br/>PostgreSQL: runs · metrics · segments · marketing_campaigns<br/>File: results/&lt;run_id&gt;/result.json"]
```

---

## 2. Bảng các bước chi tiết

| Bước | Mục đích | Đầu vào | Đầu ra | File mã nguồn thực tế |
| --- | --- | --- | --- | --- |
| **1. Adapter** | Chuẩn hoá cột riêng của từng nguồn về dạng giao dịch chung | File gốc của dataset | DataFrame cột giao dịch | `src/customer_segmentation/data/adapters.py` (`load_olist`, `load_amazon`, `load_rees46`, `load_vn_marketplace`, `AdapterResult`) |
| **2. Schema mapping** | Ánh xạ về schema canonical, validate cột bắt buộc | DataFrame nguồn + mapping | DataFrame canonical + `MappingReport` | `src/customer_segmentation/data/schema_mapper.py` (`SchemaMapper.map_dataframe(strict=True)`) |
| **3. Upload persistence** (web path) | Lưu raw + canonical + metadata | Bytes + canonical | `raw.<ext>`, `canonical.parquet`, `meta.json`, dòng `datasets` | `backend/app/datasets.py`, `backend/app/store.py` |
| **4. Customer aggregation** | Gom giao dịch theo khách, tách mua/cancel/return | Canonical frame | Feature frame cấp khách | `benchmark/cross_dataset.py::build_customer_features` |
| **5. Merge extras** | Ghép đặc trưng hành vi riêng dataset (nếu có) | Feature frame + `extras` | Feature frame mở rộng | `run_benchmark` (merge `left_on="_key"`), `fillna(median)` |
| **6. Matrix preparation (C7)** | Impute → Power → Scale, chọn cột số | Feature frame | `X` float64 + `feature_names` | `cross_dataset.py::prepare_matrix` → `transformation/pipeline.py` (`apply_imputation`, `apply_yeo_johnson`, `apply_scaling`) |
| **7. k selection** | Chọn số cụm chung dùng K-Means + silhouette | `X`, `k_values` | `chosen_k` | `cross_dataset.py::_k_selection`, `_choose_k` |
| **8. Clustering** | Chạy 5 thuật toán với cùng `k` (DBSCAN dùng PCA + tuning) | `X`, `k` | `ClusterResult` mỗi thuật toán | `clustering/kmeans.py`, `agglomerative.py`, `dbscan.py`, `gmm.py`, `fuzzy_cmeans.py`; DBSCAN dùng `dbscan_tuning.py` |
| **9. Evaluation** | Đo chất lượng cụm + độ ổn định + tài nguyên | `X`, labels | `BenchmarkRecord` (metrics) | `cross_dataset.py::_internal_metrics`, `_stability`; `_wcss` |
| **10. Segment summary** | Hồ sơ từng cụm (kích thước, trung bình RFM) | labels + features | Segment profile | `backend/app/pipeline.py::segmentation_manifest_from_labels` |
| **11. Marketing** | Sinh archetype → chiến dịch → ngân sách → KPI | Segmentation manifest + budget | Brief `PROPOSAL` | `src/customer_segmentation/marketing/engine.py` (`build_marketing_brief`) |
| **12. Persistence** | Lưu payload và metadata | `RunResult` | `result.json` + bảng `runs`/`metrics`/`segments`/`marketing_campaigns` | `backend/app/store.py`, `backend/app/db/repository.py::persist_run_result` |

---

## 3. Bảy bộ dữ liệu đầu vào

Số liệu kích thước khách hàng / đặc trưng lấy từ bảng benchmark đã render
(`reports/paper_tables/benchmark_all_datasets.csv`) — **đo thật, không ước lượng**:

| Dataset | Nguồn gốc | n_samples (khách) | n_features | Ghi chú đặc trưng |
| --- | --- | ---: | ---: | --- |
| `online_retail` | UCI Online Retail | 4,338 | 19 | Bộ kinh điển UK retail |
| `online_retail_ii` | UCI Online Retail II | 5,878 | 19 | Mở rộng 2 năm |
| `synthetic` | Sinh tổng hợp | 14,993 | 19 | Kiểm soát cấu trúc |
| `vn_marketplace` | Sinh tổng hợp thị trường VN | 27,872 | 24 | Có extras hành vi |
| `amazon` | Amazon product reviews/sales | 43,233 | 23 | Có extras |
| `rees46` | REES46 e-commerce | 80,698 | 24 | Có extras |
| `olist` | Olist Brazilian e-commerce | 94,983 | 24 | Nhiều bảng nối |

> 19 features là bộ gốc từ `build_customer_features` (RFM + hành vi + `log1p_*`);
> 23–24 features khi ghép thêm cột `extras` riêng của dataset.

---

## 4. Chi tiết từng giai đoạn

### 4.1 Chuẩn hoá schema

`SchemaMapper` nhận `column_mapping` tường minh (ưu tiên) hoặc áp `DEFAULT_ALIASES`. Với
`strict=True`, nó từ chối frame không cung cấp được các cột canonical bắt buộc (ví dụ `Quantity`,
`InvoiceDate`) — đây chính là bản sửa `BUG-01` (trước đây file không map được vẫn lưu với HTTP 200).
Cột `UnitPrice` có thể được **suy diễn** từ `amount` khi thiếu, và `derived_fields` ghi lại điều này.

### 4.2 Tổng hợp cấp khách hàng

`build_customer_features` (xem `cross_dataset.py`):

- Bỏ dòng thiếu `CustomerID`/`InvoiceDate` (không thể quy cho khách).
- `IsCancellation = InvoiceNo` bắt đầu bằng "C"; `IsReturn = Quantity < 0`.
- RFM tính trên **dòng mua thật** (`~Cancellation & Quantity>0 & UnitPrice>0`), `reference = max(InvoiceDate)+1 ngày`.
- Các chỉ số hành vi tính trên **toàn lịch sử có dấu** (để bắt cancellation/return).
- Loại khách không có `Frequency > 0`.

### 4.3 Tiền xử lý C7

| Sub-step | Ký hiệu | Công thức | Lý do |
| --- | --- | --- | --- |
| Median imputation | S1 | $\hat{x}_{ij} = \begin{cases} x_{ij} & \text{nếu hữu hạn} \\ \operatorname{median}_i(x_{\cdot j}) & \text{ngược lại}\end{cases}$ | Bền với outlier và NaN do "không đủ quan sát" |
| Yeo-Johnson | S2 | $x' = \begin{cases} ((x+1)^\lambda - 1)/\lambda & x \ge 0, \lambda \ne 0 \\ \ln(x+1) & x \ge 0, \lambda = 0 \\ -(({-x}+1)^{2-\lambda} - 1)/(2-\lambda) & x < 0, \lambda \ne 2 \\ -\ln(-x+1) & x < 0, \lambda = 2 \end{cases}$ | Giảm skew, hỗ trợ cả ≤ 0 (khác Box-Cox) |
| RobustScaler | S3 | $x'' = \dfrac{x' - \operatorname{median}(x')}{\operatorname{IQR}(x')}$ | Đưa về median=0, IQR=1, không bị đuôi dày kéo lệch |

### 4.4 Chọn k & phân cụm

- `_k_selection` chạy K-Means cho từng $k \in k\_values$, tính silhouette (trên subsample nếu vượt
  `metric_cap`) và WCSS.
- `_choose_k`: chọn $k$ có silhouette lớn nhất; hoà → $k$ nhỏ hơn; không có → 4.
- Mọi thuật toán dùng cùng `chosen_k` (trừ DBSCAN tự khám phá số cụm).
- DBSCAN: PCA 3 chiều (whiten) → k-distance → eps seed = quantile 0.90 → grid search, loại cấu hình
  degenerate; tham số chọn trên subsample ≤ 10,000 điểm, sau đó fit full.

### 4.5 Đánh giá

Mỗi `(dataset, algorithm)` sinh một `BenchmarkRecord` gồm metric nội bộ, độ ổn định ARI/AMI, runtime
và bộ nhớ đỉnh. Lỗi một thuật toán → `status="FAILED"` cho riêng nó. Trạng thái `DEGENERATE`
(`all_noise`/`single_cluster`) phân biệt với `SUCCESS`.

### 4.6 Marketing Engine

Từ segmentation manifest (kích thước + profile RFM từng cụm), `_extract_segment_facts` tính RFM
trung bình và tỉ lệ tương đối so với trung bình toàn bộ khách. Sau đó MKT-01..05 lần lượt phân loại
archetype, lập kế hoạch chiến dịch, phân bổ ngân sách, gắn KPI và tổng hợp brief với
`status="PROPOSAL"`, `binding=False`.

---

## 5. Định nghĩa chỉ số đánh giá

| Chỉ số | Công thức | Chiều tốt | Lưu ý áp dụng |
| --- | --- | --- | --- |
| **Silhouette** | $s(i)=\frac{b(i)-a(i)}{\max(a(i),b(i))}$, $\bar{s}=\frac1n\sum_i s(i)$; $a(i)$ = khoảng cách TB tới cụm mình, $b(i)$ = TB tới cụm gần nhất khác | Cao (∈[-1,1]) | Không loại noise thì bị thiên lệch; repo loại noise và cap điểm $O(n^2)$ |
| **Davies-Bouldin** | $\mathrm{DBI}=\frac1K\sum_k \max_{j\ne k}\frac{S_k+S_j}{M_{kj}}$; $S_k$ = phân tán trong cụm, $M_{kj}$ = khoảng cách tâm | Thấp | Nhạy với hình dạng cầu |
| **Calinski-Harabasz** | $\mathrm{CH}=\frac{\operatorname{tr}(B_K)/(K-1)}{\operatorname{tr}(W_K)/(n-K)}$; $B_K$ = scatter giữa cụm, $W_K$ = trong cụm | Cao | Tăng vô hạn khi $K \to n$ |
| **WCSS** | $J=\sum_{i}\sum_{k}\mathbb{1}(c_i=k)\lVert x_i-\mu_k\rVert^2$ | Thấp (trong cùng $k$) | Giảm đơn điệu theo $k$ → chỉ tham khảo |
| **ARI** | $\mathrm{ARI}=\frac{\mathrm{RI}-\mathbb{E}[\mathrm{RI}]}{\max(\mathrm{RI})-\mathbb{E}[\mathrm{RI}]}$ giữa hai phân hoạch | Cao (≤ 1) | Dùng đo stability qua subsample |
| **AMI** | Biến thể dựa trên MI đã hiệu chỉnh | Cao | Đi kèm ARI |
| **Noise Ratio** | $\frac{|\{i: \ell_i=-1\}|}{n}$ | Thấp (nhưng > 0 hợp lý cho DBSCAN) | Chỉ DBSCAN có nhãn nhiễu |

> **Nguyên tắc nghiên cứu:** Không chỉ số nào một mình là "tiêu chí thắng". ARI/noise/runtime/bộ nhớ
> được đọc cùng nhau để đánh giá tính ổn định và chi phí của từng thuật toán trên từng dataset.

---

### Liên kết tài liệu

- 5 thuật toán phân cụm chi tiết: [`clustering_algorithms.md`](clustering_algorithms.md)
- SDD: [`../sdd.md`](../sdd.md)
- SRS: [`../../02_srs/srs.md`](../../02_srs/srs.md)
