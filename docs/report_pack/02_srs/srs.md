# 02 · Software Requirements Specification (SRS)

> **Dự án:** Customer Segmentation ML · **Phiên bản:** 2.0 (v2.0) · **Ngày:** 2026-12-18
> **Chuẩn tham chiếu:** IEEE 830 (mô phỏng cấu trúc) · **Người soạn:** Principal Systems Analyst
> **Nguồn sự thật kỹ thuật:** codebase hiện tại (`backend/app/`, `src/customer_segmentation/`, `frontend/src/`)

---

## Mục lục

1. [Giới thiệu](#1-giới-thiệu)
2. [Tổng quan hệ thống](#2-tổng-quan-hệ-thống)
3. [Yêu cầu chức năng (FR)](#3-yêu-cầu-chức-năng-fr)
4. [Yêu cầu phi chức năng (NFR)](#4-yêu-cầu-phi-chức-năng-nfr)
5. [Ma trận truy vết](#5-ma-trận-truy-vết)
6. [Phụ lục: giá trị mặc định & biến môi trường](#6-phụ-lục-giá-trị-mặc-định--biến-môi-trường)

---

## 1. Giới thiệu

### 1.1 Mục đích

Tài liệu này đặc tả đầy đủ **yêu cầu chức năng và phi chức năng** của hệ thống thông tin phân khúc
khách hàng (Customer Segmentation Information System), làm cơ sở:
(i) thiết kế phần mềm ở [`../03_sdd/sdd.md`](../03_sdd/sdd.md),
(ii) truy vết từ User Story ([`../01_user_stories/user_stories.md`](../01_user_stories/user_stories.md))
sang mã nguồn và endpoint,
(iii) nghiệm thu kỹ thuật trong báo cáo NCKH/đồ án.

### 1.2 Phạm vi đề tài NCKH

Hệ thống phục vụ nghiên cứu phân khúc khách hàng trên dữ liệu giao dịch thương mại điện tử. Phạm vi
kỹ thuật:

- **Tầng dữ liệu (Research Core):** chuẩn hoá 7 bộ dữ liệu về schema giao dịch chuẩn, tổng hợp cấp
  khách hàng, trích xuất RFM + đặc trưng hành vi (19–24 features tuỳ dataset), tiền xử lý C7.
- **Tầng ML:** 5 thuật toán phân cụm (K-Means, Agglomerative, DBSCAN, GMM, Fuzzy C-Means), đánh giá đa
  chỉ số, benchmark chéo 7 dataset.
- **Tầng ứng dụng (Web Tier):** REST API FastAPI có JWT/RBAC, dashboard React, ingestion scheduler,
  marketing engine sinh đề xuất.
- **Tầng lưu trữ:** Hybrid Storage (PostgreSQL 16 + Parquet/JSON trên đĩa).

**Ngoài phạm vi:** xử lý thanh toán, quản lý sản phẩm/kho, gửi chiến dịch marketing thật, đa thuê
bao (multi-tenancy) cấp doanh nghiệp.

### 1.3 Định nghĩa & từ viết tắt

| Thuật ngữ | Định nghĩa |
| --- | --- |
| **RFM** | *Recency, Frequency, Monetary* — ba đặc trưng kinh điển: độ mới của giao dịch gần nhất (ngày), số lần mua, tổng chi tiêu. |
| **C7** | Cấu hình tiền xử lý đặc trưng gồm 3 bước tuần tự: **Median Imputation → Yeo-Johnson Power Transform → RobustScaler** (xem `src/customer_segmentation/transformation/pipeline.py`). |
| **Silhouette** | Hệ số đo độ tách cụm $s(i)=\frac{b(i)-a(i)}{\max(a(i),b(i))}$, phạm vi $[-1,1]$; cao hơn = tách tốt hơn (với hạn chế khi dùng cho cụm mật độ). |
| **DBI** | *Davies-Bouldin Index* — trung bình tỉ số (độ phân tán trong cụm + độ phân tán cụm khác) / khoảng cách tâm; **thấp hơn** tốt hơn. |
| **CH** | *Calinski-Harabasz* (Variance Ratio Criterion) — tỉ số phương sai giữa cụm trên phương sai trong cụm, chuẩn hoá theo bậc tự do; **cao hơn** tốt hơn. |
| **ARI** | *Adjusted Rand Index* — độ đồng thuận giữa hai phân hoạch (labels gốc vs. labels trên subsample), đã hiệu chỉnh ngẫu nhiên; dùng đo **stability**. |
| **AMI** | *Adjusted Mutual Information* — biến thể dựa trên thông tin tương hỗ đã hiệu chỉnh; đi kèm ARI. |
| **WCSS** | *Within-Cluster Sum of Squares* (inertia) — $J=\sum_i\sum_k \mathbb{1}(c_i=k)\lVert x_i-\mu_k\rVert^2$; giảm khi tăng $k$ nên chỉ dùng tham khảo, không so trực tiếp giữa `k` khác nhau. |
| **RBAC** | *Role-Based Access Control* — hai vai trò `admin` (ghi + đọc) và `marketer` (chỉ đọc). |
| **JWT** | *JSON Web Token* — bearer token ký HS256, chứa `sub` (username), `role`, `exp`, `iat`. |
| **Hybrid Storage** | Kiến trúc lưu trữ kết hợp: PostgreSQL 16 giữ metadata/nghiệp vụ; Parquet/JSON trên đĩa giữ ma trận giao dịch lớn và kết quả run. |
| **Idempotency** | Tính chất "chạy lại không đổi kết quả": ingestion băm SHA-256 để bỏ qua batch trùng; chạy lại cùng dataset sinh run mới nhưng không nhân đôi metric. |
| **PROPOSAL** | Trạng thái của output marketing: đề xuất không ràng buộc (`binding=False`), không phải quyết định nghiên cứu. |
| **ADR** | *Architecture Decision Record* — văn bản quyết định kỹ thuật (xem `docs/decisions/`, tiêu biểu ADR-0010). |

---

## 2. Tổng quan hệ thống

### 2.1 Bối cảnh nghiệp vụ

Người dùng nạp dữ liệu giao dịch bán lẻ đa nguồn; hệ thống chuẩn hoá, trích xuất đặc trưng cấp khách
hàng, phân cụm bằng nhiều thuật toán, đánh giá công bằng, rồi chuyển hoá phân khúc thành đề xuất
chiến dịch marketing cho người đọc.

```mermaid
flowchart LR
    U1["👤 admin / researcher"] --> FE["React Dashboard<br/>(Vite build · Nginx)"]
    U2["👤 marketer"] --> FE
    FE --> API["FastAPI Web Tier<br/>(JWT · RBAC · ThreadPool · APScheduler)"]
    API --> PG[("PostgreSQL 16<br/>metadata & business entities")]
    API --> FS[("Parquet / JSON<br/>file store on disk")]
    SRC["Nguồn dữ liệu thô<br/>7 datasets + inbox"] --> API
    API --> RC["Research Core<br/>src/customer_segmentation"]
```

### 2.2 Ràng buộc kiến trúc

| ID | Ràng buộc | Nguồn |
| --- | --- | --- |
| **AC-ARCH-1** | **Hybrid Storage:** PostgreSQL 16 lưu metadata/nghiệp vụ (users, datasets, jobs, runs, metrics, segments, marketing_campaigns, alembic_version); Parquet/JSON trên đĩa lưu ma trận giao dịch, ma trận đặc trưng và payload kết quả lớn. | `backend/app/db/models.py`, `backend/app/store.py` |
| **AC-ARCH-2** | **Tách biệt Web Tier và Research Core** theo ADR-0010: tầng web (`backend/app/`) phụ thuộc vào Research Core (`src/customer_segmentation/`), không ngược lại; Research Core không import FastAPI/SQLAlchemy web models. | `docs/decisions/0010-web-tier-isolation-and-rbac.md`, `tests/test_dev0*_import_blocklist.py` |
| **AC-ARCH-3** | **Stateless auth:** JWT HS256, không lưu session phía server; RBAC kiểm soát tập trung qua dependency `require_admin`. | `backend/app/auth/__init__.py` |
| **AC-ARCH-4** | **Schema chuẩn giao dịch** cố định: `InvoiceNo, StockCode, Description, Quantity, InvoiceDate, UnitPrice, CustomerID, Country`; mọi dataset ngoại lai map qua `SchemaMapper`. | `src/customer_segmentation/data/schema.py` |
| **AC-ARCH-5** | **Không thay đổi benchmark algorithms cố định** bởi methodology (K-Means, Agglomerative, DBSCAN, GMM, FCM). | AGENTS.md §2.1 |
| **AC-ARCH-6** | **Cấu hình qua môi trường:** mọi tham số vận hành đọc từ `CS_*` env (`Settings`). | `backend/app/settings.py` |

### 2.3 Giả định

- **ASM-1** Người dùng nội bộ đáng tin cậy; hệ thống không chống DoS cấp hạ tầng trong phạm vi nghiên cứu.
- **ASM-2** Dữ liệu upload tuân các định dạng hỗ trợ (`.csv`, `.xlsx`, `.xls`, `.parquet`, `.json`).
- **ASM-3** Một process backend đơn lẻ đủ cho tải nghiên cứu; scheduler là **single-process** (không phân tán).
- **ASM-4** Máy chạy có đủ RAM cho thuật toán $O(n^2)$ nhờ subsample/cap đã cấu hình.
- **ASM-5** Đồng hồ máy chủ chính xác để timestamp UTC của job/audit có ý nghĩa.

### 2.4 Phụ thuộc

| Loại | Thành phần | Vai trò |
| --- | --- | --- |
| Runtime | Python ≥ 3.11, FastAPI, Uvicorn | Web tier |
| Runtime | SQLAlchemy 2.0, Alembic, PostgreSQL 16 (hoặc SQLite cho test) | Persistence |
| Runtime | pandas, numpy, scikit-learn, pyarrow | Research Core |
| Runtime | APScheduler (tuỳ chọn — fallback thread timer) | Ingestion |
| Runtime | bcrypt, PyJWT | Auth |
| Frontend | React, Vite, Recharts | Dashboard |
| Dev | pytest, ruff, black, Playwright (E2E) | Kiểm thử/chất lượng |

---

## 3. Yêu cầu chức năng (FR)

> **Quy ước cột:** *Actors* dùng `admin`, `marketer`, `system`. *Errors* liệt kê mã HTTP thực tế
> của codebase. Mọi endpoint trừ `/api/health` và `/api/auth/*` đều yêu cầu Bearer token.

### 3.1 Nhóm FR-A · Xác thực & RBAC

| Mã | Tên | Mô tả chi tiết | Đầu vào | Đầu ra | Ràng buộc / Validation | Vai trò |
| --- | --- | --- | --- | --- | --- | --- |
| **FR-A1** | Đăng nhập OAuth2 form | `POST /api/auth/login` (và alias ẩn `/login/form`) nhận `application/x-www-form-urlencoded` (`username`, `password`), xác thực bcrypt, sinh JWT. | form fields | `LoginResponse{access_token, token_type="bearer", user}` | 401 nếu sai; header `WWW-Authenticate: Bearer` | công khai |
| **FR-A2** | Đăng nhập JSON | `POST /api/auth/login/json` với `{username, password}` — endpoint dashboard dùng. | JSON body | `LoginResponse` | 401 nếu sai; 422 nếu thiếu trường | công khai |
| **FR-A3** | Hồ sơ hiện tại | `GET /api/auth/me` giải token → user. | Bearer token | `UserOut{id, username, role, email}` | 401 token thiếu/sai/hết hạn/user không tồn tại | admin, marketer |
| **FR-A4** | Sinh & kiểm tra JWT | `create_access_token` ký HS256 với `sub`, `role`, `exp`, `iat`; `decode_token` bắt `ExpiredSignatureError`/`InvalidTokenError`. | subject, role, secret | token / payload | hết hạn mặc định 720 phút | system |
| **FR-A5** | Phân quyền ghi | `require_admin` trả 403 `admin role required` nếu `role != "admin"`. | user | user hoặc lỗi | 403 | admin |
| **FR-A6** | Hash mật khẩu | `hash_password`/`verify_password` dùng bcrypt (`gensalt`). | plaintext | hash / bool | `ValueError` → `False` | system |

### 3.2 Nhóm FR-B · Dataset & SchemaMapper

| Mã | Tên | Mô tả chi tiết | Đầu vào | Đầu ra | Ràng buộc / Validation | Vai trò |
| --- | --- | --- | --- | --- | --- | --- |
| **FR-B1** | Upload dataset | `POST /api/datasets/upload` (multipart): `file` + `column_mapping` (JSON string, tuỳ chọn). Đọc bytes, kiểm kích thước, parse, map schema `strict=True`, lưu Parquet + metadata. | file, mapping | `DatasetUploadResponse{dataset_id, filename, rows, columns, sha256, mapping_source, resolved_mapping, unmapped_canonical, warnings}` | 400 empty/mapping fail; 413 quá `CS_MAX_UPLOAD_MB`; 422 file không parse / mapping không phải JSON object | admin |
| **FR-B2** | Chuẩn hoá đa schema | `SchemaMapper` áp `column_mapping` tường minh nếu có, ngược lại dùng `DEFAULT_ALIASES`; `strict=True` bắt buộc có đủ cột canonical bắt buộc (Quantity, InvoiceDate…). | DataFrame thô | DataFrame canonical + `MappingReport{resolved, derived}` | reject nếu thiếu cột bắt buộc | system |
| **FR-B3** | Suy diễn cột phái sinh | Khi không có `UnitPrice` nhưng có `amount`, suy ra `UnitPrice = amount/Quantity`; ghi vào `derived_fields`. | canonical frame | frame + derived report | `mapping_source="alias"` | system |
| **FR-B4** | Danh sách dataset | `GET /api/datasets` đọc `DatasetStore.list()` (JSON metadata). | — | mảng metadata | — | admin, marketer |
| **FR-B5** | Xoá dataset | `DELETE /api/datasets/{dataset_id}` xoá thư mục dataset. | dataset_id | 204 | 404 nếu không tồn tại | admin |
| **FR-B6** | Lưu bền vững | `persist_dataset` ghi `raw.<ext>`, `canonical.parquet`, `column_mapping.json`; tính `sha256` (bytes gốc) và `canonical_sha256` (Parquet). | dir, content, df | metadata dict | ghi nguyên tử thư mục | system |

### 3.3 Nhóm FR-C · Ingestion & Scheduler

| Mã | Tên | Mô tả chi tiết | Đầu vào | Đầu ra | Ràng buộc / Validation | Vai trò |
| --- | --- | --- | --- | --- | --- | --- |
| **FR-C1** | Bật/tắt lịch ingestion | `POST /api/ingestion/schedule` với `{action, connector, source_path, interval_seconds}`. Tạo job `ingest_<connector>` nếu chưa có, enable (chạy ngay + định kỳ) hoặc disable. | JSON body | `IngestionScheduleResponse{job_id, action, backend, enabled, interval_seconds, last_run_utc, batches}` | 404 disable job không tồn tại; 422 enable thiếu `source_path`; 403 marketer | admin |
| **FR-C2** | Trạng thái scheduler | `GET /api/ingestion/status` trả `{backend, jobs:[summary…]}`. | — | JSON | — | admin, marketer |
| **FR-C3** | Connector watch folder | `WatchFolderConnector` quét thư mục, đọc `.csv/.xlsx/.xls/.parquet/.json`, bỏ file đã đọc trong run (`_seen`). | folder | iterator (`name`, DataFrame) | `ConnectorError` khi đọc lỗi | system |
| **FR-C4** | Connector mock API | `MockApiConnector` đọc `page_*.json` (hoặc callable provider), chia `page_size`. | api_dir/provider | iterator batch | `ConnectorError` nếu thiếu nguồn/không phải list | system |
| **FR-C5** | Ingestion idempotent | `IngestionStore.ingest`: map schema → hash SHA-256 Parquet → bỏ qua nếu trùng → ghi `batches/<sha>/data.parquet`, cập nhật `_index.json`, ghi `audit.jsonl`. | DataFrame, source | `IngestionResult{stored, duplicate, sha256, …}` | không ghi đè/xoá batch cũ; lỗi schema ghi audit thay vì crash | system |
| **FR-C6** | Scheduler backend | `IngestionScheduler` dùng APScheduler `BackgroundScheduler` nếu có, fallback `threading.Timer`; `backend` phản ánh thực tế (`apscheduler`/`thread`). | use_apscheduler | registry + timer | single-process, `max_instances=1`, `coalesce=True` | system |

### 3.4 Nhóm FR-D · Tiền xử lý & Feature Engineering

| Mã | Tên | Mô tả chi tiết | Đầu vào | Đầu ra | Ràng buộc / Validation | Vai trò |
| --- | --- | --- | --- | --- | --- | --- |
| **FR-D1** | Tổng hợp cấp khách hàng | `build_customer_features` gom giao dịch theo `CustomerID` → RFM và đặc trưng hành vi; merge `extras` nếu có. | canonical frame | feature frame (index CustomerID) | median-impute cột extras | system |
| **FR-D2** | Chuẩn bị ma trận | `prepare_matrix` chọn cột số, loại identifier, trả `(X, feature_names)`. | feature frame | `X` float64 | không chứa ID | system |
| **FR-D3** | C7 · Median imputation | Điền NaN bằng median từng đặc trưng (S1). | X có NaN | X đầy đủ | ghi lại median đã dùng | system |
| **FR-D4** | C7 · Yeo-Johnson | Biến đổi công suất xử lý skew, hỗ trợ cả giá trị âm/zero (S2). | X | X′ | tham số λ từng feature được ghi log | system |
| **FR-D5** | C7 · RobustScaler | Chuẩn hoá theo median=0, IQR=1, bền outlier (S3). | X′ | X″ | ghi lại centre/scale | system |
| **FR-D6** | Kiểm tra rò rỉ | `_build_leakage_check` xác nhận không dùng nhãn/tương lai trong đặc trưng. | pipeline artifacts | báo cáo leakage | — | system |

### 3.5 Nhóm FR-E · Clustering (5 thuật toán)

| Mã | Tên | Mô tả chi tiết | Đầu vào | Đầu ra | Ràng buộc / Validation | Vai trò |
| --- | --- | --- | --- | --- | --- | --- |
| **FR-E1** | K-Means | `KMeansAdapter` wrap sklearn; `init="k-means++"`, `n_init=10`, `max_iter=300`, `tol=1e-4`; `n_clusters ≥ 1` và `< n_samples`. | X, k | `ClusterResult` (labels cứng, extras wcss/n_iter) | không mutate X; không tính metric đánh giá | system |
| **FR-E2** | Agglomerative | `AgglomerativeAdapter`; mặc định `linkage="ward"`, `metric="euclidean"`; `n_clusters ≥ 2`; ward chỉ hợp euclidean. | X, k | `ClusterResult` (extras merge distances) | reject tổ hợp linkage/metric không hợp lệ | system |
| **FR-E3** | DBSCAN | `DBSCANAdapter(eps>0, min_samples≥1, metric)`; giữ nguyên nhãn nhiễu `-1`; extras noise/core/cluster sizes. | X, eps, min_samples | `ClusterResult` | không relabel noise; deterministic | system |
| **FR-E4** | GMM | `GMMAdapter`; `covariance_type="full"`, `init_params="kmeans"`, `tol=1e-3`, `reg_covar=1e-6`, `max_iter=100`, `n_init=1`; lưu `soft_probabilities`. | X, n_components | `ClusterResult` (soft + hard) | random_state được dùng | system |
| **FR-E5** | Fuzzy C-Means | `FuzzyCMeansAdapter` tự cài bằng numpy; `m=2.0`, `max_iter=300`, `error=1e-4`; lưu `soft_membership`; `m>1` bắt buộc. | X, c, m | `ClusterResult` (membership + argmax) | không dùng scikit-fuzzy (tránh thêm dependency) | system |
| **FR-E6** | Điều chỉnh DBSCAN | `dbscan_tuning.py`: `k_distance_graph`, `grid_search`, `tune_dbscan`, `reduce_for_dbscan`; benchmark dùng PCA 3D (whiten) + seed eps từ quantile 0.90 + grid; cờ `degenerate` cho all-noise/single-cluster/noise cao. | X | bảng chẩn đoán (không xếp hạng) | không tuyên bố "best" | system |

### 3.6 Nhóm FR-F · Evaluation & Benchmark

| Mã | Tên | Mô tả chi tiết | Đầu vào | Đầu ra | Ràng buộc / Validation | Vai trò |
| --- | --- | --- | --- | --- | --- | --- |
| **FR-F1** | Chạy benchmark chéo dataset | `run_benchmark(datasets, k_values, seed, dbscan_pca_components=3, do_stability, algorithms, subsample, metric_cap=20000)`. | dict dataset→frame | `list[BenchmarkRecord]` | lỗi từng thuật toán được ghi lại, không abort toàn bộ | system |
| **FR-F2** | Chọn k | `_k_selection` (silhouette theo k, K-Means) + `_choose_k` (max silhouette, tie→k nhỏ, fallback 4). | X, k_values | `chosen_k` | cùng k cho mọi thuật toán | system |
| **FR-F3** | Đo nội bộ | `_internal_metrics`: silhouette (loại noise, cap), DBI, CH, WCSS. | X, labels | dict metric | metric có thể `None` khi degenerate | system |
| **FR-F4** | Đo stability | `_stability`: ARI/AMI giữa nhãn toàn bộ và nhãn trên subsample ngẫu nhiên. | fit_fn, X | (ari, ami) | chỉ khi `n_clusters ≥ 2` | system |
| **FR-F5** | Đo tài nguyên | `tracemalloc` + `time.perf_counter` ghi `runtime_seconds`, `peak_memory_mb`, `etl_peak_memory_mb`. | vùng chạy | metrics | đo thật, không ước lượng | system |
| **FR-F6** | Chạy job bất đồng bộ | `POST /api/jobs/run` (202) tạo `Job(PENDING)`, submit `ThreadPool`, worker chạy `build_result_payload`, lưu `result.json`, cập nhật DB `SUCCEEDED/FAILED`, persist run/metrics/segments/campaigns. | `JobRunRequest` | `JobStatus` | 404 unknown dataset; 410 payload thiếu; 403 marketer | admin |
| **FR-F7** | Truy vấn kết quả | `GET /api/results` (list tóm tắt), `GET /api/results/{run_id}` (`RunResult` đầy đủ). | run_id | `RunResult` | 404 unknown run | admin, marketer |
| **FR-F8** | Truy vấn job | `GET /api/jobs/{job_id}`, `GET /api/jobs`. | job_id | `JobStatus` / list | 404 unknown job | admin, marketer |

### 3.7 Nhóm FR-G · Marketing Engine

| Mã | Tên | Mô tả chi tiết | Đầu vào | Đầu ra | Ràng buộc / Validation | Vai trò |
| --- | --- | --- | --- | --- | --- | --- |
| **FR-G1** | MKT-01 Phân loại segment | `SegmentClassifier`: điểm `value=clamp(mon_rel/3)`, `loyalty=clamp(freq_rel/3)`, `freshness=1-clamp((rec_rel-1)/4)`, `size=clamp(size_pct/0.2)`; luật thứ tự VIP_CHAMPION→LOYAL→PROMISING_NEW→AT_RISK→HIBERNATING→OTHER; confidence theo margin. | `SegmentFacts` | `SegmentArchetype` | ngưỡng cố định, minh bạch | system |
| **FR-G2** | MKT-02 Lập kế hoạch | `CampaignPlanner` ánh xạ archetype → `CampaignProposal` qua `_PLAYBOOK` (objective, channels, offer, message_angle, urgency). | archetype | proposal | archetype lạ → OTHER | system |
| **FR-G3** | MKT-03 Phân bổ ngân sách | `BudgetAllocator(total_budget, weight_by_priority=True)`: trọng số `max(size,1)×priority(archetype)`, chuẩn hoá, làm tròn 2 chữ số. | facts, archetypes | `{segment_id: budget}` | `total_budget ≥ 0` (âm → ValueError) | system |
| **FR-G4** | MKT-04 KPI mục tiêu | `KpiTargeter(baselines)`: gắn KPI nghiệp vụ + uplift giả định (`target_value = base×(1+uplift)` hoặc uplift nếu base=0). | archetype | list KPI | ghi rõ "planning assumption, not measured" | system |
| **FR-G5** | MKT-05 Tổng hợp brief | `build_marketing_brief` trích `SegmentFacts` từ segmentation manifest, chạy MKT-01..04, trả brief có `status="PROPOSAL"`, `binding=False`, `assumptions`, `limitations`. | manifest, total_budget | dict JSON | không đưa vào research manifest DEV-07 | system |

### 3.8 Nhóm FR-H · Dashboard & Visualization

| Mã | Tên | Mô tả chi tiết | Đầu vào | Đầu ra | Ràng buộc / Validation | Vai trò |
| --- | --- | --- | --- | --- | --- | --- |
| **FR-H1** | Đăng nhập UI | `Login.jsx` gửi `api.login`, lưu token qua `setToken`. | credentials | user state | hiển thị lỗi từ API | admin, marketer |
| **FR-H2** | Ba tab chính | `TABS = ["Upload & Run", "Results", "Ingestion"]`. | — | giao diện tab | — | admin, marketer |
| **FR-H3** | Upload & run UI | `ColumnMapping.jsx` + file input + chọn dataset + budget + nút Run; ẩn/disable theo `isAdmin`. | user actions | job/result | marketer thấy "Read-only role". | admin, marketer |
| **FR-H4** | Hiển thị kết quả | Recharts: bar chart silhouette theo thuật toán, pie chart kích thước segment (màu theo `ARCHETYPE_COLORS`); `AlgorithmTable`, `SegmentCards`, `MarketingPanel`. | `RunResult` | UI | — | admin, marketer |
| **FR-H5** | Ingestion UI | `IngestionPanel`: form connector/source/interval, nút Enable/Disable (disabled nếu `readOnly`), hiển thị status JSON. | user actions | status | marketer read-only | admin, marketer |
| **FR-H6** | Polling job | `pollJob(intervalMs=1500, timeoutMs=600000)` cập nhật `JobStatus` tới khi `SUCCEEDED/FAILED`. | job_id | status | timeout → lỗi rõ ràng | admin |

### 3.9 Nhóm FR-I · Audit / Export / Ops

| Mã | Tên | Mô tả chi tiết | Đầu vào | Đầu ra | Ràng buộc / Validation | Vai trò |
| --- | --- | --- | --- | --- | --- | --- |
| **FR-I1** | Audit ingestion | Mỗi ingest ghi một dòng JSON vào `audit.jsonl` (kèm `ts` UTC). | result | dòng audit | append-only | system |
| **FR-I2** | Index lake | `_index.json` ánh xạ `sha256 → {path, source, rows, columns, ingested_utc}`, ghi nguyên tử (`.tmp` + replace). | metadata | index | index hỏng → raise (không mất dữ liệu âm thầm) | system |
| **FR-I3** | Lưu kết quả run | `ResultStore.save` ghi `result.json` nguyên tử; `ResultStore.list` trả tóm tắt. | run_id, payload | file JSON | ID phải khớp `^[A-Za-z0-9_-]{1,80}$` | system |
| **FR-I4** | Health check | `GET /api/health` công khai, trả `{status:"ok", version}`. | — | `HealthResponse` | dùng cho Docker healthcheck | công khai |
| **FR-I5** | Migrations | Alembic `alembic_version` quản lý schema PostgreSQL; `create_all` là no-op khi đã migrate. | alembic config | bảng | `alembic upgrade head` khi khởi động Docker | system |
| **FR-I6** | Bootstrap DB | `_bootstrap_database` bind engine từ settings, `Base.metadata.create_all` cho dev/test. | settings | engine | idempotent | system |
| **FR-I7** | Paper artifacts | `scripts/render_benchmark_figures.py` xuất bảng `.csv/.md/.tex` và hình sang `reports/paper_tables`, `reports/figures`. | benchmark records | tables/figures | không commit generated report | admin |
| **FR-I8** | Xuất kết quả run | `GET /api/results/{run_id}/export?format=csv|xlsx`. CSV dùng `utf-8-sig` (UTF-8 + BOM) để Excel đọc đúng tiếng Việt; XLSX sinh bằng `openpyxl`. | run_id, format | file tải về (`text/csv` hoặc `application/vnd.openxmlformats-officedocument.spreadsheetml.sheet`) | 404 unknown run; 422 format lạ | admin, marketer |
| **FR-I9** | So sánh 2 run | `GET /api/runs/compare?run_ids=<a>&run_ids=<b>` trả metric từng run, tỷ trọng phân khúc và ma trận chuyển dịch; cờ `comparable_customers` báo khi 2 run không cùng tập khách hàng. | run_ids | `CompareRunsResponse` | 4xx khi run_id trùng/không tồn tại | admin |
| **FR-I10** | Audit log API | `GET /api/audit-logs` (admin-only) đọc bảng `audit_logs`; mỗi bản ghi: actor, action, target_type, `target_id` (chuỗi, không FK cứng), timestamp UTC. | — | danh sách audit | marketer → **403** | admin |
| **FR-I11** | Ghi audit log | `backend/app/audit.py` ghi một bản ghi cho mỗi thao tác nhạy cảm (upload/xoá dataset, chạy job, lập lịch ingestion…). Bản ghi tồn tại độc lập với đối tượng bị xoá. | actor, action, target | dòng `audit_logs` | append-only | system |

---

## 4. Yêu cầu phi chức năng (NFR)

### 4.1 Hiệu năng (đo từ load smoke thật)

Nguồn: `scripts/run_load_smoke.py` → `reports/testing/load_smoke.json`, tóm tắt trong `docs/testing/test_report.md`.

| Mã | Yêu cầu | Bằng chứng đo |
| --- | --- | --- |
| **NFR-P1** | Endpoint đọc nhanh: p95 `GET /api/datasets` ≈ **3.54 ms**, `GET /api/results` ≈ **3.20 ms**. | load smoke |
| **NFR-P2** | Burst 40 request / 8 luồng hoàn tất trong ≈ **0.11–0.12 s** cho endpoint đọc. | load smoke |
| **NFR-P3** | Pipeline chạy được trên **39,774 dòng** trong ≈ **22.4 s**, đỉnh RSS ≈ **683 MB**. | load smoke |
| **NFR-P4** | Thuật toán $O(n^2)$ (Agglomerative) phải subsample về **≤ 5,000** khách hàng khi vượt cap. | `_AGGLOMERATIVE_CAP = 5_000` |
| **NFR-P5** | Silhouette $O(n^2)$ phải cap ở **`metric_cap=20,000`** điểm (subsample tất định theo seed). | `run_benchmark(metric_cap=20_000)` |

### 4.2 Khả năng mở rộng

| Mã | Yêu cầu |
| --- | --- |
| **NFR-S1** | Thêm dataset chỉ cần adapter + cấu hình, không sửa pipeline lõi (schema canonical cố định). |
| **NFR-S2** | Thêm thuật toán chỉ cần kế thừa `BaseClusterAlgorithm` + đăng ký qua `AlgorithmRegistry`. |
| **NFR-S3** | Số worker job cấu hình qua `CS_JOB_WORKERS` (mặc định 2); scheduler cho phép nhiều job song song độc lập. |
| **NFR-S4** | Ingestion lake tăng trưởng append-only, không cần migrate khi thêm batch. |

### 4.3 Độ tin cậy & Idempotency

| Mã | Yêu cầu | Cơ chế |
| --- | --- | --- |
| **NFR-R1** | Ingestion idempotent | SHA-256 của Parquet canonical; batch trùng bị bỏ qua |
| **NFR-R2** | Ghi nguyên tử | `_atomic_write_json` (tmp + `os.replace`) cho metadata/index/result |
| **NFR-R3** | Manifest không mất dữ liệu | index hỏng → raise, không silent reset |
| **NFR-R4** | Chạy lại không nhân đôi metric | Mỗi job sinh run mới; mỗi run có đúng một bộ metric/segment |
| **NFR-R5** | Cô lập lỗi | Lỗi một thuật toán ghi `status="FAILED"` cho thuật toán đó, không abort toàn run |
| **NFR-R6** | Healthcheck | `GET /api/health` cho Docker/giám sát |

### 4.4 Bảo mật

| Mã | Yêu cầu | Cơ chế |
| --- | --- | --- |
| **NFR-SEC1** | Mật khẩu không lưu plaintext | bcrypt hash (`gensalt`) |
| **NFR-SEC2** | Token có thời hạn | JWT `exp` (mặc định 720 phút), ký HS256 |
| **NFR-SEC3** | Phân quyền tập trung | `require_admin` cho mọi thao tác ghi; marketer read-only |
| **NFR-SEC4** | Không tin client | Kiểm token ở server cho mọi endpoint bảo vệ; 401/403 rõ ràng |
| **NFR-SEC5** | Giới hạn tải lên | `CS_MAX_UPLOAD_MB=256` → 413 |
| **NFR-SEC6** | ID an toàn đường dẫn | `_check_id` regex `^[A-Za-z0-9_-]{1,80}$` chống path traversal |
| **NFR-SEC7** | Secret cấu hình qua môi trường | `CS_JWT_SECRET` (mặc định dev-only, cảnh báo đổi khi production) |
| **NFR-SEC8** | Fail-fast production | Khi `CS_ENV=production`, `Settings` từ chối khởi động nếu `JWT_SECRET` rỗng hoặc bằng giá trị dev mặc định, hoặc CORS chứa `*` | `backend/app/settings.py` |
| **NFR-SEC9** | CORS mặc định hẹp | Mặc định chỉ cho `http://localhost:5173` và `http://localhost:8080` (không `*`) |
| **NFR-SEC10** | Audit trail bất biến | `audit_logs.target_id` là chuỗi không FK cứng → xoá đối tượng không xoá lịch sử; chỉ admin đọc được |

### 4.5 Khả năng bảo trì & Tái lập khoa học

| Mã | Yêu cầu | Bằng chứng |
| --- | --- | --- |
| **NFR-M1** | Tách biệt web tier / research core | ADR-0010, import blocklist tests |
| **NFR-M2** | Chất lượng mã | `ruff check .` = 0 lỗi; `black --check .` |
| **NFR-M2b** | CI/CD | GitHub Actions (`.github/workflows/ci.yml`) chạy backend `ruff` + `black --check` + `pytest` và frontend `vitest` + `vite build` trên mỗi push/PR |
| **NFR-M3** | Kiểm thử | 3716 pass / 0 fail / 1 skip có chủ đích; coverage web tier 93%, module lõi 89–100% |
| **NFR-M4** | Tái lập kết quả | seed cố định, `random_seed_used` ghi trung thực, `supports_random_state` phản ánh thật |
| **NFR-M5** | Provenance | SHA-256 file gốc + canonical; manifest/index/audit đầy đủ |
| **NFR-M6** | Ngôn ngữ nghiên cứu trung tính | Không dùng "best/optimal/winner" khi chưa được phê duyệt |
| **NFR-M7** | Cấu hình tập trung | `Settings` đọc mọi `CS_*` env; đường dẫn phái sinh có property |

---

## 5. Ma trận truy vết

> Ánh xạ `US ↔ FR ↔ Endpoint ↔ Module`. Endpoint `(internal)` nghĩa là thành phần nội bộ không có HTTP route.

| US | FR | Endpoint API | Module Code |
| --- | --- | --- | --- |
| US-01 | FR-A1, FR-A2, FR-A4 | `POST /api/auth/login`, `POST /api/auth/login/json` | `backend/app/auth/router.py`, `backend/app/auth/__init__.py` |
| US-02 | FR-A5, FR-A3 | `GET /api/auth/me` + mọi endpoint ghi | `backend/app/auth/__init__.py` (`require_admin`) |
| US-03 | FR-A3 | *(client-side)* | `frontend/src/App.jsx`, `frontend/src/api.js` |
| US-04 | FR-B1, FR-B2, FR-B3, FR-B6 | `POST /api/datasets/upload` | `backend/app/datasets.py`, `src/customer_segmentation/data/schema_mapper.py` |
| US-05 | FR-B4 | `GET /api/datasets` | `backend/app/store.py` (`DatasetStore.list`) |
| US-06 | FR-B5 | `DELETE /api/datasets/{dataset_id}` | `backend/app/main.py`, `frontend/src/api.js` |
| US-07 | FR-C1, FR-C6 | `POST /api/ingestion/schedule` | `src/customer_segmentation/ingestion/scheduler.py` |
| US-08 | FR-C5, FR-C3, FR-C4, FR-I1, FR-I2 | *(internal / scheduler)* | `src/customer_segmentation/ingestion/store.py`, `connectors.py` |
| US-09 | FR-F6, FR-E1..E5 | `POST /api/jobs/run` | `backend/app/jobs.py`, `backend/app/pipeline.py` |
| US-10 | FR-F8 | `GET /api/jobs/{job_id}`, `GET /api/jobs` | `backend/app/jobs.py`, `frontend/src/api.js` (`pollJob`) |
| US-11 | FR-F7, FR-F3, FR-F4, FR-F5 | `GET /api/results/{run_id}` | `src/customer_segmentation/benchmark/cross_dataset.py` |
| US-12 | FR-F2 | *(internal, gắn vào run)* | `cross_dataset.py` (`_k_selection`, `_choose_k`) |
| US-13 | FR-G1, FR-G2 | `GET /api/results/{run_id}` → `segments[]` | `src/customer_segmentation/marketing/engine.py` |
| US-14 | FR-G3, FR-G4, FR-G5 | `GET /api/results/{run_id}` → `marketing` | `engine.py` (`BudgetAllocator`, `KpiTargeter`, `build_marketing_brief`) |
| US-15 | FR-H4, FR-A5 | `GET /api/results/{run_id}` | `frontend/src/App.jsx`, `AlgorithmTable.jsx`, `SegmentCards.jsx`, `MarketingPanel.jsx` |
| US-16 | FR-E1..E5, NFR-M4 | `POST /api/jobs/run` (`seed`) | các adapter `clustering/*.py` |
| US-17 | FR-B6, FR-C5, FR-I2, NFR-M5 | `POST /api/datasets/upload`; ingestion | `backend/app/datasets.py`, `ingestion/store.py`, `backend/app/db/models.py` |
| US-18 | FR-I4, FR-I5, FR-I6 | `GET /api/health` | `backend/app/main.py`, `docker-compose.yml` |
| US-19 | FR-I8 | `GET /api/results/{run_id}/export` | `backend/app/export.py`, `frontend/src/components/ExportButtons.jsx` |
| US-20 | FR-I9 | `GET /api/runs/compare` | `backend/app/compare.py`, `frontend/src/components/CompareRuns.jsx` |
| US-21 | FR-I10, FR-I11 | `GET /api/audit-logs` | `backend/app/audit.py`, `backend/app/db/models.py` (`AuditLog`), `frontend/src/components/AuditLogPanel.jsx` |
| *(hạ tầng)* | FR-D1..D6 | *(internal ETL)* | `benchmark/cross_dataset.py`, `transformation/pipeline.py` |
| *(hạ tầng)* | FR-E6 | *(internal DBSCAN tuning)* | `clustering/dbscan_tuning.py` |
| *(hạ tầng)* | FR-I7 | *(CLI script)* | `scripts/render_benchmark_figures.py` |

---

## 6. Phụ lục: giá trị mặc định & biến môi trường

### 6.1 `JobRunRequest` mặc định

| Trường | Mặc định | Ý nghĩa |
| --- | --- | --- |
| `algorithms` | `["kmeans","agglomerative","dbscan","gmm","fuzzy_cmeans"]` | 5 thuật toán chuẩn |
| `k_values` | `[2,3,4,5,6]` | Dải k để chọn `chosen_k` |
| `total_budget` | `10000.0` | Ngân sách marketing cho `BudgetAllocator` |
| `seed` | `42` | Seed tái lập |

### 6.2 Biến môi trường backend (`backend/app/settings.py`)

| Biến | Mặc định | Mục đích |
| --- | --- | --- |
| `CS_BACKEND_HOME` | `backend/var` | Gốc dữ liệu runtime |
| `CS_ENV` | `development` | `development` \| `production`; production bật fail-fast bảo mật |
| `CS_CORS_ORIGINS` | `http://localhost:5173,http://localhost:8080` | Origin FE được phép (không dùng `*` ở production) |
| `CS_MAX_UPLOAD_MB` | `256` | Giới hạn upload (413) |
| `CS_JOB_WORKERS` | `2` | Số worker chạy job |
| `CS_DATABASE_URL` | `sqlite:///backend/var/app.db` (nếu trống) | URL DB (Docker dùng `postgresql+psycopg://…`) |
| `CS_JWT_SECRET` | `dev-only-change-me` | Khoá ký JWT |
| `CS_JWT_EXPIRE_MINUTES` | `720` | Thời hạn token |
| `CS_ADMIN_PASSWORD` | `admin123` | Mật khẩu demo admin |
| `CS_MARKETER_PASSWORD` | `marketer123` | Mật khẩu demo marketer |

> **Lưu ý bảo mật:** các mật khẩu/secret mặc định chỉ dành cho phát triển; production phải đổi qua môi trường.

---

### Liên kết tài liệu

- User Stories: [`../01_user_stories/user_stories.md`](../01_user_stories/user_stories.md)
- SDD: [`../03_sdd/sdd.md`](../03_sdd/sdd.md)
- ERD & Data Dictionary: [`../03_sdd/erd_database.md`](../03_sdd/erd_database.md)
