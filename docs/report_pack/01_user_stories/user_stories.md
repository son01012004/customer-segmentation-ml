# 01 · Đặc tả User Stories (US)

> **Dự án:** Customer Segmentation ML (NCKH/Đồ án) · **Phiên bản tài liệu:** 2.0 (v2.0 Enterprise & Paper-ready)
> **Nguồn đối chiếu:** `backend/app/main.py`, `backend/app/auth/`, `backend/app/db/models.py`,
> `frontend/src/App.jsx`, `src/customer_segmentation/ingestion/`, `src/customer_segmentation/marketing/engine.py`
> **Quy ước trạng thái (AGENTS.md §2.5):** `CANDIDATE` · `RETAIN_CANDIDATE` · `PENDING_REVIEW` · `EXCLUDE`.
> Tài liệu này **không** tuyên bố thuật toán nào là "best/optimal".

---

## Mục lục

1. [Tổng quan & Phạm vi](#1-tổng-quan--phạm-vi)
2. [Personas](#2-personas)
3. [Bản đồ Epic](#3-bản-đồ-epic)
4. [Biểu đồ Use Case tổng thể](#4-biểu-đồ-use-case-tổng-thể)
5. [Danh sách User Stories](#5-danh-sách-user-stories)
   - [Epic E1 · Xác thực & RBAC](#epic-e1--xác-thực--rbac)
   - [Epic E2 · Quản lý Dataset & Đa schema](#epic-e2--quản-lý-dataset--đa-schema)
   - [Epic E3 · Thu thập dữ liệu tự động](#epic-e3--thu-thập-dữ-liệu-tự-động)
   - [Epic E4 · Phân cụm ML & Đánh giá](#epic-e4--phân-cụm-ml--đánh-giá)
   - [Epic E5 · Tối ưu hóa chiến dịch Marketing](#epic-e5--tối-ưu-hóa-chiến-dịch-marketing)
   - [Epic E6 · Quản trị & Tái lập thực nghiệm](#epic-e6--quản-trị--tái-lập-thực-nghiệm)
   - [Epic E7 · Xuất kết quả, So sánh Run & Audit Log (v2.0)](#epic-e7--xuất-kết-quả-so-sánh-run--audit-log-v20)
6. [Ma trận ưu tiên MoSCoW](#6-ma-trận-ưu-tiên-moscow)
7. [Luồng tương tác giữa hai vai trò admin & marketer](#7-luồng-tương-tác-giữa-hai-vai-trò-admin--marketer)

---

## 1. Tổng quan & Phạm vi

Hệ thống là một **nền tảng thông tin phân khúc khách hàng** gồm ba tầng: giao diện React/Vite,
REST API FastAPI, và kho lưu trữ **hybrid** (PostgreSQL 16 cho metadata nghiệp vụ + Parquet/JSON
cho artefact lớn trên đĩa). Bộ User Stories dưới đây mô tả *hành vi người dùng mong muốn* ở mức
nghiệp vụ; chi tiết ràng buộc kỹ thuật (mã 400/401/403/404/410/413/422) được đặc tả ở
[`../02_srs/srs.md`](../02_srs/srs.md) và thiết kế ở [`../03_sdd/sdd.md`](../03_sdd/sdd.md).

**Phạm vi nghiên cứu của đề tài:** từ 7 bộ dữ liệu thương mại điện tử thô (online_retail,
online_retail_ii, synthetic, olist, rees46, amazon, vn_marketplace), chuẩn hoá schema, tổng hợp
cấp khách hàng, trích xuất đặc trưng RFM + hành vi, tiền xử lý, phân cụm bằng 5 thuật toán và đánh
giá đa chỉ số — phục vụ câu hỏi nghiên cứu "phân khúc khách hàng nào tồn tại và thuật toán nào ổn
định nhất trên từng cấu trúc dữ liệu".

**Ngoài phạm vi:** thanh toán, quản lý sản phẩm/kho, CRM đầy đủ, gửi chiến dịch thật (hệ thống chỉ
tạo *bản đề xuất* `PROPOSAL`, không gửi email/SMS thật).

---

## 2. Personas

| Persona | Vai trò hệ thống (`role`) | Mô tả | Nhu cầu chính | Quyền ghi |
| --- | --- | --- | --- | --- |
| **P1 · Nhà nghiên cứu / Quản trị viên** | `admin` | Nghiên cứu viên ML, kiến trúc sư dữ liệu vận hành nền tảng: nạp dữ liệu, chạy thực nghiệm, cấu hình ingestion. | Tái lập thực nghiệm, so sánh thuật toán, kiểm soát dữ liệu đầu vào. | Đầy đủ (upload, chạy job, xoá dataset, lập lịch) |
| **P2 · Marketer / Chuyên viên phân tích kinh doanh** | `marketer` | Người tiêu thụ kết quả: đọc dashboard, xem phân khúc, ngân sách, KPI mục tiêu để lập kế hoạch chiến dịch. | Xem kết quả rõ ràng, không rủi ro thay đổi dữ liệu. | Chỉ đọc (read-only) |
| **P3 · Hệ thống tự động** | *(không phải người dùng)* | Thành phần hạ tầng: APScheduler, connector (watch_folder / mock_api), `IngestionStore`. | Thu dữ liệu mới định kỳ, chống trùng lặp, ghi audit. | Ghi vào Parquet lake (không qua API người dùng) |

**Ghi chú RBAC thực tế:** `backend/app/auth/__init__.py` định nghĩa `ROLES = ("admin", "marketer")`.
`require_admin` trả **403 `admin role required`** với mọi vai trò khác `admin`; `get_current_user`
trả **401** khi token thiếu/sai/hết hạn hoặc user không còn tồn tại.

---

## 3. Bản đồ Epic

| Epic | ID | Tên | Persona chính | Số US |
| --- | --- | --- | --- | --- |
| E1 | `EP-AUTH` | Xác thực & RBAC | P1, P2 | US-01 … US-03 |
| E2 | `EP-DATA` | Quản lý Dataset & Đa schema | P1 | US-04 … US-06 |
| E3 | `EP-INGEST` | Thu thập dữ liệu tự động | P1, P3 | US-07 … US-08 |
| E4 | `EP-ML` | Phân cụm ML & Đánh giá | P1, P2 | US-09 … US-12 |
| E5 | `EP-MKT` | Tối ưu hóa chiến dịch Marketing | P2, P1 | US-13 … US-15 |
| E6 | `EP-OPS` | Quản trị & Tái lập thực nghiệm | P1 | US-16 … US-18 |
| E7 | `EP-V2` | Xuất kết quả, So sánh Run & Audit Log (v2.0) | P1, P2 | US-19 … US-21 |

---

## 4. Biểu đồ Use Case tổng thể

```mermaid
flowchart LR
    subgraph Actors
        A(("👤 admin<br/>Nhà nghiên cứu"))
        M(("👤 marketer<br/>Marketer"))
        S(("⚙️ Scheduler<br/>Ingestion"))
    end

    subgraph System["Customer Segmentation Information System"]
        direction TB
        subgraph UCAuth["Xác thực & RBAC"]
            UC1["Đăng nhập (JWT)"]
            UC2["Xem hồ sơ cá nhân"]
            UC3["Đăng xuất"]
        end
        subgraph UCData["Quản lý Dataset"]
            UC4["Upload dataset đa schema"]
            UC5["Xem danh sách dataset"]
            UC6["Xoá dataset"]
        end
        subgraph UCMl["Phân cụm & Đánh giá"]
            UC7["Chạy job phân cụm bất đồng bộ"]
            UC8["Theo dõi trạng thái job"]
            UC9["Xem kết quả run (metrics/segments)"]
        end
        subgraph UCIng["Ingestion tự động"]
            UC10["Bật/tắt lịch ingestion"]
            UC11["Xem trạng thái scheduler"]
            UC12["Thu dữ liệu mới (định kỳ)"]
        end
        subgraph UCMkt["Marketing Engine"]
            UC13["Xem đề xuất chiến dịch theo segment"]
            UC14["Xem phân bổ ngân sách & KPI mục tiêu"]
        end
    end

    A --> UC1 & UC2 & UC3
    A --> UC4 & UC5 & UC6
    A --> UC7 & UC8 & UC9
    A --> UC10 & UC11
    A --> UC13 & UC14
    M --> UC1 & UC2 & UC3
    M --> UC5 & UC8 & UC9
    M --> UC11 & UC13 & UC14
    S --> UC12
    UC7 -.->|"sinh ra"| UC9
    UC12 -.->|"cung cấp batch mới"| UC4
```

---

## 5. Danh sách User Stories

> **Mẫu trình bày mỗi US:** khối thuộc tính + tiêu chí chấp nhận dạng `Given/When/Then`.
> **MoSCoW:** `Must` = bắt buộc cho bản này, `Should` = quan trọng nhưng không chặn,
> `Could` = mong muốn, `Won't` = ngoài phạm vi lần này.

---

### Epic E1 · Xác thực & RBAC

#### US-01 · Đăng nhập bằng JWT

| Trường | Nội dung |
| --- | --- |
| **ID** | `US-01` |
| **Epic** | E1 · Xác thực & RBAC |
| **Vai trò** | Admin / Marketer |
| **Câu chuyện** | *Là một* người dùng nội bộ, *tôi muốn* đăng nhập bằng tài khoản và nhận JWT bearer token, *để* truy cập an toàn các chức năng theo vai trò của mình. |
| **MoSCoW** | **Must** |
| **Module / API liên quan** | `backend/app/auth/router.py` (`POST /api/auth/login`, `POST /api/auth/login/json`), `backend/app/auth/__init__.py` (`create_access_token`, `verify_password`, bcrypt), `frontend/src/components/Login.jsx`, `frontend/src/api.js` (`login`, `setToken`) |

**Tiêu chí chấp nhận**

- **AC-1** *Given* người dùng nhập đúng `username`/`password`, *When* gọi `POST /api/auth/login/json`,
  *Then* nhận `200` với `access_token`, `token_type="bearer"` và `user = {id, username, role, email}`.
- **AC-2** *Given* mật khẩu sai hoặc user không tồn tại, *When* đăng nhập, *Then* nhận **401**
  `incorrect username or password` (kèm header `WWW-Authenticate: Bearer`).
- **AC-3** *Given* token đã lưu trong `sessionStorage`, *When* tải lại trang, *Then* FE tự khôi phục
  phiên bằng `GET /api/auth/me` và hiển thị lại dashboard mà không cần đăng nhập lại.
- **AC-4** *Given* token hết hạn (`exp` quá khứ), *When* gọi API bảo vệ, *Then* nhận **401** `token expired`.

---

#### US-02 · Phân quyền ghi theo vai trò (RBAC)

| Trường | Nội dung |
| --- | --- |
| **ID** | `US-02` |
| **Epic** | E1 · Xác thực & RBAC |
| **Vai trò** | Admin (chủ thể cho phép) / Marketer (chủ thể bị chặn) |
| **Câu chuyện** | *Là một* quản trị viên, *tôi muốn* hệ thống chặn mọi thao tác ghi từ vai trò `marketer`, *để* dữ liệu và cấu hình thực nghiệm không bị thay đổi ngoài ý muốn. |
| **MoSCoW** | **Must** |
| **Module / API liên quan** | `backend/app/auth/__init__.py` (`require_admin`, `get_current_user`), dependency `Depends(require_admin)` trên các endpoint ghi trong `backend/app/main.py`, `frontend/src/App.jsx` (`isAdmin`, `fieldset disabled`) |

**Tiêu chí chấp nhận**

- **AC-1** *Given* người dùng `marketer` đã đăng nhập, *When* gọi một endpoint ghi
  (`POST /api/datasets/upload`, `DELETE /api/datasets/{id}`, `POST /api/jobs/run`, `POST /api/ingestion/schedule`),
  *Then* cả bốn trả **403** `admin role required`.
- **AC-2** *Given* cùng người dùng `marketer`, *When* gọi các endpoint đọc
  (`GET /api/datasets`, `/api/jobs`, `/api/results`, `/api/ingestion/status`), *Then* nhận **200**.
- **AC-3** *Given* giao diện, *When* đăng nhập bằng `marketer`, *Then* các nút Upload/Run/Enable/Disable
  bị `disabled` và hiển thị nhãn "Read-only role".
- **AC-4** *Given* không có token, *When* gọi bất kỳ endpoint nào ngoài `/api/health` và `/api/auth/*`,
  *Then* nhận **401**.

---

#### US-03 · Đăng xuất an toàn

| Trường | Nội dung |
| --- | --- |
| **ID** | `US-03` |
| **Epic** | E1 · Xác thực & RBAC |
| **Vai trò** | Admin / Marketer |
| **Câu chuyện** | *Là một* người dùng, *tôi muốn* đăng xuất và xoá token khỏi bộ nhớ trình duyệt, *để* không ai dùng lại phiên trên máy chung. |
| **MoSCoW** | **Should** |
| **Module / API liên quan** | `frontend/src/App.jsx` (`handleLogout`), `frontend/src/api.js` (`setToken(null)`, `sessionStorage`) |

**Tiêu chí chấp nhận**

- **AC-1** *Given* đang đăng nhập, *When* bấm Logout, *Then* token bị xoá khỏi `sessionStorage`, state
  `user/datasets/result/job` được reset và màn hình quay về form đăng nhập.
- **AC-2** *Given* đã đăng xuất, *When* tải lại trang, *Then* không có phiên nào được khôi phục.

---

### Epic E2 · Quản lý Dataset & Đa schema

#### US-04 · Upload dataset với mapping schema

| Trường | Nội dung |
| --- | --- |
| **ID** | `US-04` |
| **Epic** | E2 · Quản lý Dataset & Đa schema |
| **Vai trò** | Admin |
| **Câu chuyện** | *Là một* nhà nghiên cứu, *tôi muốn* upload file giao dịch (CSV/XLSX/Parquet/JSON) và tuỳ chọn ánh xạ cột thủ công, *để* hệ thống chuẩn hoá dữ liệu về schema giao dịch chuẩn phục vụ phân cụm. |
| **MoSCoW** | **Must** |
| **Module / API liên quan** | `POST /api/datasets/upload` (`backend/app/main.py`), `backend/app/datasets.py` (`load_upload`, `persist_dataset`), `src/customer_segmentation/data/schema_mapper.py` (`SchemaMapper`, `DEFAULT_ALIASES`, `map_dataframe(strict=True)`), `frontend/src/components/ColumnMapping.jsx` |

**Tiêu chí chấp nhận**

- **AC-1** *Given* file hợp lệ có đủ cột bắt buộc (trực tiếp hoặc qua alias), *When* upload,
  *Then* nhận `200` với `dataset_id`, `rows`, `columns`, `sha256`, `mapping_source` (`explicit`/`alias`),
  `resolved_mapping`, `unmapped_canonical` và dataset xuất hiện trong `GET /api/datasets`.
- **AC-2** *Given* file có `amount` nhưng không có `UnitPrice`, *When* upload, *Then* `UnitPrice` được
  suy ra (derived) và `mapping_source = "alias"`.
- **AC-3** *Given* `column_mapping` trỏ tới cột không tồn tại, *When* upload, *Then* nhận **400**
  `schema mapping failed`.
- **AC-4** *Given* file rỗng hoặc định dạng `.txt`, *When* upload, *Then* nhận **400** `empty upload`
  hoặc **422** `unsupported file type`.
- **AC-5** *Given* file vượt `CS_MAX_UPLOAD_MB` (mặc định 256 MB), *When* upload, *Then* nhận **413**.

---

#### US-05 · Xem danh sách dataset đã nạp

| Trường | Nội dung |
| --- | --- |
| **ID** | `US-05` |
| **Epic** | E2 · Quản lý Dataset & Đa schema |
| **Vai trò** | Admin / Marketer |
| **Câu chuyện** | *Là một* người dùng, *tôi muốn* xem danh sách dataset kèm số dòng và định danh, *để* chọn đúng dữ liệu đưa vào pipeline. |
| **MoSCoW** | **Must** |
| **Module / API liên quan** | `GET /api/datasets`, `backend/app/store.py` (`DatasetStore.list`), `frontend/src/App.jsx` (dropdown chọn dataset) |

**Tiêu chí chấp nhận**

- **AC-1** *Given* đã có dataset, *When* gọi `GET /api/datasets`, *Then* trả mảng metadata
  (mỗi phần tử có `dataset_id`, `filename`, `rows`, `sha256`…).
- **AC-2** *Given* người dùng `marketer`, *When* xem danh sách, *Then* vẫn nhận `200` (chỉ đọc).

---

#### US-06 · Xoá dataset

| Trường | Nội dung |
| --- | --- |
| **ID** | `US-06` |
| **Epic** | E2 · Quản lý Dataset & Đa schema |
| **Vai trò** | Admin |
| **Câu chuyện** | *Là một* quản trị viên, *tôi muốn* xoá một dataset không còn dùng, *để* giải phóng dung lượng lưu trữ. |
| **MoSCoW** | **Could** |
| **Module / API liên quan** | `DELETE /api/datasets/{dataset_id}`, `backend/app/store.py`, `frontend/src/api.js` (`deleteDataset`) |

**Tiêu chí chấp nhận**

- **AC-1** *Given* dataset tồn tại, *When* admin gọi DELETE, *Then* nhận **204** và thư mục dataset bị xoá.
- **AC-2** *Given* `dataset_id` không tồn tại, *When* gọi DELETE, *Then* nhận **404** `unknown dataset`.
- **AC-3** *Given* người dùng `marketer`, *When* gọi DELETE, *Then* nhận **403**.

---

### Epic E3 · Thu thập dữ liệu tự động

#### US-07 · Lập lịch ingestion tự động

| Trường | Nội dung |
| --- | --- |
| **ID** | `US-07` |
| **Epic** | E3 · Thu thập dữ liệu tự động |
| **Vai trò** | Admin |
| **Câu chuyện** | *Là một* quản trị viên, *tôi muốn* bật/tắt một job ingestion định kỳ (watch folder hoặc mock API) với chu kỳ cấu hình được, *để* dữ liệu giao dịch mới được nạp tự động vào Parquet lake. |
| **MoSCoW** | **Must** |
| **Module / API liên quan** | `POST /api/ingestion/schedule`, `src/customer_segmentation/ingestion/scheduler.py` (`IngestionScheduler`, `ScheduledJob`), `backend/app/main.py` (`_make_ingestion_job`), `frontend/src/components/IngestionPanel.jsx` |

**Tiêu chí chấp nhận**

- **AC-1** *Given* chưa có job `ingest_watch_folder`, *When* admin gửi `{action:"enable", connector:"watch_folder", source_path:"/inbox", interval_seconds:3600}`,
  *Then* job được tạo, chạy ngay một lần (`run_now`) và trả `IngestionScheduleResponse` với `enabled=true`, `backend` (`apscheduler` hoặc `thread`), `batches`.
- **AC-2** *Given* job đang bật, *When* admin gửi `{action:"disable"}`, *Then* timer/APScheduler job bị huỷ và `enabled=false`.
- **AC-3** *Given* `action="enable"` nhưng thiếu `source_path` khi job chưa tồn tại, *When* gọi,
  *Then* nhận **422** `source_path is required to create an ingestion job`.
- **AC-4** *Given* `action="disable"` cho job không tồn tại, *When* gọi, *Then* nhận **404**.
- **AC-5** *Given* người dùng `marketer`, *When* gọi endpoint này, *Then* nhận **403**.

---

#### US-08 · Chống trùng lặp khi thu thập (Idempotency)

| Trường | Nội dung |
| --- | --- |
| **ID** | `US-08` |
| **Epic** | E3 · Thu thập dữ liệu tự động |
| **Vai trò** | Hệ thống (Scheduler) |
| **Câu chuyện** | *Là hệ thống*, *tôi muốn* băm SHA-256 mỗi batch đã chuẩn hoá và bỏ qua batch trùng, *để* ingestion là idempotent và không nhân đôi dữ liệu khi job chạy lặp. |
| **MoSCoW** | **Must** |
| **Module / API liên quan** | `src/customer_segmentation/ingestion/store.py` (`IngestionStore.ingest`, `_hash_frame`, `_index.json`, `audit.jsonl`), `src/customer_segmentation/ingestion/connectors.py` (`WatchFolderConnector`, `MockApiConnector`) |

**Tiêu chí chấp nhận**

- **AC-1** *Given* batch mới, *When* ingest, *Then* ghi `batches/<sha256>/data.parquet`, cập nhật `_index.json`, trả `IngestionResult(stored=True, duplicate=False)`.
- **AC-2** *Given* cùng nội dung batch đã tồn tại, *When* ingest lần hai, *Then* trả `stored=False, duplicate=True` và **không** tạo batch mới (`count_batches()` không đổi).
- **AC-3** *Given* DataFrame không map được schema, *When* ingest, *Then* trả `IngestionResult` có `error` (không crash) và ghi một dòng vào `audit.jsonl`.
- **AC-4** *Given* mọi lần ingest, *When* hoàn tất, *Then* luôn có một dòng audit tương ứng với timestamp UTC.

---

### Epic E4 · Phân cụm ML & Đánh giá

#### US-09 · Chạy pipeline phân cụm bất đồng bộ

| Trường | Nội dung |
| --- | --- |
| **ID** | `US-09` |
| **Epic** | E4 · Phân cụm ML & Đánh giá |
| **Vai trò** | Admin |
| **Câu chuyện** | *Là một* nhà nghiên cứu, *tôi muốn* khởi chạy một job phân cụm trên dataset đã nạp với danh sách thuật toán, danh sách `k`, seed và ngân sách marketing, *để* thực nghiệm chạy nền mà không chặn giao diện. |
| **MoSCoW** | **Must** |
| **Module / API liên quan** | `POST /api/jobs/run` (202), `backend/app/jobs.py` (`JobManager.submit`), `backend/app/pipeline.py` (`build_result_payload`), `JobRunRequest` trong `backend/app/schemas.py` |

**Tiêu chí chấp nhận**

- **AC-1** *Given* `dataset_id` tồn tại và có payload Parquet, *When* admin gửi `JobRunRequest`,
  *Then* nhận **202** `JobStatus` với `status` ∈ {`QUEUED`,`RUNNING`} và `job_id`.
- **AC-2** *Given* `dataset_id` không tồn tại, *When* gửi, *Then* nhận **404** `unknown dataset`.
- **AC-3** *Given* metadata có nhưng file Parquet mất, *When* gửi, *Then* nhận **410** `dataset payload missing on disk`.
- **AC-4** *Given* không truyền `algorithms`, *When* gửi, *Then* mặc định chạy cả 5:
  `kmeans, agglomerative, dbscan, gmm, fuzzy_cmeans`; `k_values` mặc định `[2,3,4,5,6]`, `seed=42`, `total_budget=10000`.

---

#### US-10 · Theo dõi trạng thái job

| Trường | Nội dung |
| --- | --- |
| **ID** | `US-10` |
| **Epic** | E4 · Phân cụm ML & Đánh giá |
| **Vai trò** | Admin / Marketer |
| **Câu chuyện** | *Là một* người dùng, *tôi muốn* theo dõi trạng thái job (`QUEUED → RUNNING → SUCCEEDED/FAILED`) và tiến độ, *để* biết khi nào có kết quả hoặc cần xử lý lỗi. |
| **MoSCoW** | **Must** |
| **Module / API liên quan** | `GET /api/jobs/{job_id}`, `GET /api/jobs`, `JobStatus` schema, `frontend/src/api.js` (`pollJob`, chu kỳ 1500 ms, timeout 600000 ms) |

**Tiêu chí chấp nhận**

- **AC-1** *Given* job vừa tạo, *When* poll `GET /api/jobs/{job_id}`, *Then* nhận `JobStatus` với `status`, `submitted_utc`, `started_utc`, `finished_utc`, `run_id`, `error`, `progress`.
- **AC-2** *Given* job hoàn tất thành công, *When* poll, *Then* `status="SUCCEEDED"` và có `run_id`.
- **AC-3** *Given* job thất bại (ví dụ dataset thiếu `CustomerID`), *When* poll, *Then* `status="FAILED"` kèm `error` mô tả nguyên nhân.
- **AC-4** *Given* `job_id` không tồn tại, *When* gọi, *Then* nhận **404**.

---

#### US-11 · Xem kết quả so sánh đa thuật toán

| Trường | Nội dung |
| --- | --- |
| **ID** | `US-11` |
| **Epic** | E4 · Phân cụm ML & Đánh giá |
| **Vai trò** | Admin / Marketer |
| **Câu chuyện** | *Là một* người dùng, *tôi muốn* xem bảng metrics từng thuật toán (Silhouette, DBI, CH, WCSS, ARI, noise %, runtime, peak memory), *để* so sánh khách quan thay vì tin một thuật toán duy nhất. |
| **MoSCoW** | **Must** |
| **Module / API liên quan** | `GET /api/results/{run_id}`, `RunResult`/`AlgorithmMetrics` schema, `src/customer_segmentation/benchmark/cross_dataset.py` (`run_benchmark`, `_internal_metrics`), `frontend/src/components/AlgorithmTable.jsx` |

**Tiêu chí chấp nhận**

- **AC-1** *Given* run đã lưu, *When* gọi `GET /api/results/{run_id}`, *Then* nhận `RunResult` gồm `chosen_k`, `feature_columns`, `algorithms[]` (mỗi phần tử có các trường metric), `segments[]`, `marketing`.
- **AC-2** *Given* thuật toán DBSCAN, *When* xem metrics, *Then* có thêm `eps`, `min_samples`, `pca_components`, `noise_ratio`.
- **AC-3** *Given* kết quả dữ liệu bẩn (số lượng âm, giá 0), *When* chạy, *Then* mọi metric là hữu hạn (không NaN/inf).
- **AC-4** *Given* `run_id` không tồn tại, *When* gọi, *Then* nhận **404**.

---

#### US-12 · Chọn k bằng silhouette có kiểm soát

| Trường | Nội dung |
| --- | --- |
| **ID** | `US-12` |
| **Epic** | E4 · Phân cụm ML & Đánh giá |
| **Vai trò** | Admin / Marketer |
| **Câu chuyện** | *Là một* người dùng, *tôi muốn* hệ thống chọn số cụm `k` theo một quy tắc tất định, minh bạch, *để* kết quả có thể tái lập và không phụ thuộc cảm tính. |
| **MoSCoW** | **Must** |
| **Module / API liên quan** | `_k_selection`, `_choose_k` trong `cross_dataset.py`; `chosen_k` trong `RunResult` |

**Tiêu chí chấp nhận**

- **AC-1** *Given* danh sách `k_values`, *When* chạy K-Means cho mỗi `k`, *Then* bảng `{k: {silhouette, wcss}}` được tạo (silhouette tính trên subsample nếu vượt `metric_cap`).
- **AC-2** *Given* bảng `k`, *When* chọn, *Then* lấy `k` có silhouette lớn nhất; hoà → chọn `k` nhỏ hơn; không có điểm nào → mặc định `k=4`.
- **AC-3** *Given* mọi thuật toán trong run, *When* chạy, *Then* tất cả dùng **cùng** `chosen_k` để so sánh công bằng.

---

### Epic E5 · Tối ưu hóa chiến dịch Marketing

#### US-13 · Xem đề xuất chiến dịch theo phân khúc

| Trường | Nội dung |
| --- | --- |
| **ID** | `US-13` |
| **Epic** | E5 · Tối ưu hóa chiến dịch Marketing |
| **Vai trò** | Marketer |
| **Câu chuyện** | *Là một* marketer, *tôi muốn* nhận đề xuất chiến dịch (mục tiêu, kênh, ưu đãi, thông điệp, mức khẩn cấp) cho từng phân khúc, *để* lập kế hoạch hành động nhanh dựa trên bằng chứng RFM. |
| **MoSCoW** | **Should** |
| **Module / API liên quan** | `src/customer_segmentation/marketing/engine.py` (`SegmentClassifier`/MKT-01, `CampaignPlanner`/MKT-02, `_PLAYBOOK`), `GET /api/results/{run_id}` → `segments[].channels/offer/message_angle`, `frontend/src/components/MarketingPanel.jsx` |

**Tiêu chí chấp nhận**

- **AC-1** *Given* một segment có `monetary_rel` cao và `frequency_rel` cao, *When* phân loại, *Then* archetype là `VIP_CHAMPION` và playbook tương ứng được gắn.
- **AC-2** *Given* một segment có freshness thấp (recency cao) nhưng value trung bình, *When* phân loại, *Then* archetype là `AT_RISK` hoặc `HIBERNATING` theo ngưỡng tài liệu.
- **AC-3** *Given* mọi output marketing, *When* xem, *Then* trường `status="PROPOSAL"` và `binding=False` (không phải quyết định nghiên cứu).

---

#### US-14 · Xem phân bổ ngân sách & KPI mục tiêu

| Trường | Nội dung |
| --- | --- |
| **ID** | `US-14` |
| **Epic** | E5 · Tối ưu hóa chiến dịch Marketing |
| **Vai trò** | Marketer |
| **Câu chuyện** | *Là một* marketer, *tôi muốn* thấy ngân sách được chia theo segment và KPI mục tiêu kèm giả định uplift, *để* hiểu ngân sách nào dành cho nhóm nào và kỳ vọng gì. |
| **MoSCoW** | **Should** |
| **Module / API liên quan** | `BudgetAllocator` (MKT-03), `KpiTargeter` (MKT-04), `build_marketing_brief` (MKT-05); `JobRunRequest.total_budget` (mặc định 10000); `ResultSegment.budget`, `kpi_targets` |

**Tiêu chí chấp nhận**

- **AC-1** *Given* `total_budget=B`, *When* phân bổ, *Then* tổng ngân sách các segment ≈ `B` (sai số làm tròn 0.01) và tỉ lệ theo `size × archetype_priority`.
- **AC-2** *Given* một archetype, *When* sinh KPI, *Then* mỗi KPI có `kpi`, `baseline`, `target_uplift`, `target_value`, `assumption` ghi rõ "planning assumption, not measured".
- **AC-3** *Given* `total_budget < 0`, *When* khởi tạo `BudgetAllocator`, *Then* ném `ValueError`.

---

#### US-15 · Đọc kết quả khi chỉ có quyền marketer

| Trường | Nội dung |
| --- | --- |
| **ID** | `US-15` |
| **Epic** | E5 · Tối ưu hóa chiến dịch Marketing |
| **Vai trò** | Marketer |
| **Câu chuyện** | *Là một* marketer, *tôi muốn* xem toàn bộ Results (biểu đồ, bảng, segment card, marketing panel) mà không thể thay đổi dữ liệu, *để* khai thác insight an toàn. |
| **MoSCoW** | **Must** |
| **Module / API liên quan** | `RunResult` read-only, `frontend/src/App.jsx` tab Results, `SegmentCards.jsx`, `MarketingPanel.jsx`, `AlgorithmTable.jsx` |

**Tiêu chí chấp nhận**

- **AC-1** *Given* marketer đăng nhập và một run đã tồn tại, *When* vào tab Results, *Then* thấy biểu đồ silhouette, pie segment, bảng metric và marketing panel.
- **AC-2** *Given* marketer, *When* cố thao tác ghi (upload/run/ingestion), *Then* UI chặn (disabled) và API trả **403** nếu gọi trực tiếp.

---

### Epic E6 · Quản trị & Tái lập thực nghiệm

#### US-16 · Tái lập kết quả với seed cố định

| Trường | Nội dung |
| --- | --- |
| **ID** | `US-16` |
| **Epic** | E6 · Quản trị & Tái lập thực nghiệm |
| **Vai trò** | Admin / Nhà nghiên cứu |
| **Câu chuyện** | *Là một* nhà nghiên cứu, *tôi muốn* chỉ định `seed` cho job và mọi thuật toán nhận seed khi chúng hỗ trợ, *để* tái lập đúng kết quả và trích dẫn số liệu trong báo cáo NCKH. |
| **MoSCoW** | **Must** |
| **Module / API liên quan** | `JobRunRequest.seed` (mặc định 42), `supports_random_state()` ở từng adapter (`kmeans=True`, `gmm=True`, `fuzzy_cmeans=True`, `agglomerative=False`, `dbscan=False`) |

**Tiêu chí chấp nhận**

- **AC-1** *Given* cùng dataset và `seed`, *When* chạy lại, *Then* K-Means/GMM/FCM cho kết quả tất định (theo seed đã ghi trong `random_seed_used`).
- **AC-2** *Given* Agglomerative/DBSCAN, *When* chạy, *Then* log ghi `supports_random_state=False`, `random_seed_used=None` (trung thực, không giả seed).
- **AC-3** *Given* GMM (có thể hoán vị nhãn), *When* kiểm tra tái lập, *Then* so sánh bằng đại lượng bất biến hoán vị (responsibility matrix, means, lower_bound) chứ không so nhãn thô.

---

#### US-17 · Truy vết nguồn gốc dữ liệu (provenance)

| Trường | Nội dung |
| --- | --- |
| **ID** | `US-17` |
| **Epic** | E6 · Quản trị & Tái lập thực nghiệm |
| **Vai trò** | Admin / Nhà nghiên cứu |
| **Câu chuyện** | *Là một* nhà nghiên cứu, *tôi muốn* mỗi dataset và batch lưu SHA-256 cùng mapping đã dùng, *để* chứng minh tính toàn vẹn dữ liệu và phát hiện thay đổi ngoài ý muốn. |
| **MoSCoW** | **Must** |
| **Module / API liên quan** | `Dataset.sha256`, `Dataset.column_mapping` (PostgreSQL), `persist_dataset` (`sha256`, `canonical_sha256`), `IngestionStore._index.json` |

**Tiêu chí chấp nhận**

- **AC-1** *Given* một file upload, *When* lưu, *Then* `sha256` của bytes gốc và của Parquet chuẩn hoá đều được ghi lại.
- **AC-2** *Given* một batch ingestion, *When* lưu, *Then* khoá `_index.json` chính là SHA-256 nội dung Parquet.
- **AC-3** *Given* dữ liệu gốc thay đổi, *When* nạp lại, *Then* hash khác → batch mới, không ghi đè batch cũ.

---

#### US-18 · Kiểm tra sức khoẻ dịch vụ

| Trường | Nội dung |
| --- | --- |
| **ID** | `US-18` |
| **Epic** | E6 · Quản trị & Tái lập thực nghiệm |
| **Vai trò** | Admin / Hệ thống vận hành |
| **Câu chuyện** | *Là một* người vận hành, *tôi muốn* một endpoint health công khai trả về phiên bản, *để* kiểm tra dịch vụ còn sống (dùng cho Docker healthcheck và giám sát). |
| **MoSCoW** | **Must** |
| **Module / API liên quan** | `GET /api/health` → `HealthResponse{status:"ok", version}`, `docker-compose.yml` healthcheck |

**Tiêu chí chấp nhận**

- **AC-1** *Given* dịch vụ chạy, *When* gọi `GET /api/health` không cần token, *Then* nhận `200 {"status":"ok","version":...}`.
- **AC-2** *Given* dịch vụ chết, *When* Docker healthcheck gọi, *Then* lệnh thất bại và container được đánh dấu unhealthy.

---

### Epic E7 · Xuất kết quả, So sánh Run & Audit Log (v2.0)

> Bổ sung từ Phase v2.0-A. Module: `backend/app/export.py`, `backend/app/compare.py`,
> `backend/app/audit.py`, `backend/app/db/models.py` (`AuditLog`), `frontend/src/components/{ExportButtons,CompareRuns,AuditLogPanel}.jsx`.

#### US-19 · Xuất kết quả phân khúc ra CSV/XLSX

| Trường | Nội dung |
| --- | --- |
| **ID** | `US-19` |
| **Epic** | E7 · Xuất kết quả, So sánh Run & Audit Log (v2.0) |
| **Vai trò** | Marketer (P2) / Admin (P1) |
| **Câu chuyện** | *Là một* marketer, *tôi muốn* tải kết quả một run ra file CSV hoặc XLSX, *để* mở ngay trong Excel và chia sẻ với đội chiến dịch mà không phải gõ lại số liệu. |
| **MoSCoW** | **Must** |
| **Module / API liên quan** | `GET /api/results/{run_id}/export?format=csv|xlsx` (`backend/app/export.py`), `ExportButtons.jsx` |

**Tiêu chí chấp nhận**

- **AC-1** *Given* một run đã tồn tại, *When* gọi `format=csv`, *Then* trả CSV mã hoá UTF-8 **có BOM** (`utf-8-sig`) để Excel hiển thị đúng tiếng Việt.
- **AC-2** *Given* `format=xlsx`, *Then* trả workbook `.xlsx` hợp lệ (sinh bằng `openpyxl`), không có công thức lạ.
- **AC-3** *Given* marketer đăng nhập, *Then* vẫn được xuất (đọc dữ liệu), nhưng *Given* run không tồn tại, *Then* `404`.

---

#### US-20 · So sánh hai Run & ma trận chuyển dịch

| Trường | Nội dung |
| --- | --- |
| **ID** | `US-20` |
| **Epic** | E7 · Xuất kết quả, So sánh Run & Audit Log (v2.0) |
| **Vai trò** | Admin / Nhà nghiên cứu (P1) |
| **Câu chuyện** | *Là một* nhà nghiên cứu, *tôi muốn* so sánh 2 run cạnh nhau (metric, tỷ trọng phân khúc, ma trận chuyển dịch khách hàng), *để* thấy khách hàng dịch chuyển giữa các phân khúc thế nào khi đổi thuật toán hoặc dữ liệu. |
| **MoSCoW** | **Must** |
| **Module / API liên quan** | `GET /api/runs/compare?run_ids=...` (`backend/app/compare.py`), `CompareRuns.jsx` |

**Tiêu chí chấp nhận**

- **AC-1** *Given* 2 run hợp lệ, *When* so sánh, *Then* trả metric từng run, tỷ trọng từng phân khúc và ma trận chuyển dịch.
- **AC-2** *Given* 2 run không cùng tập khách hàng, *Then* cờ `comparable_customers = false` và UI cảnh báo rằng ma trận chỉ so trên phần giao.
- **AC-3** *Given* run_id trùng hoặc không tồn tại, *Then* `4xx` rõ ràng (không 500).

---

#### US-21 · Xem Audit Log (admin-only)

| Trường | Nội dung |
| --- | --- |
| **ID** | `US-21` |
| **Epic** | E7 · Xuất kết quả, So sánh Run & Audit Log (v2.0) |
| **Vai trò** | Admin (P1) |
| **Câu chuyện** | *Là một* admin, *tôi muốn* xem nhật ký thao tác (ai làm gì, lên đối tượng nào, khi nào), *để* truy vết thay đổi và chứng minh tính kiểm toán của thực nghiệm. |
| **MoSCoW** | **Must** |
| **Module / API liên quan** | `AuditLog` model (`target_id` String, không FK cứng), migration `dc381ef0c121`, `GET /api/audit-logs`, `AuditLogPanel.jsx` |

**Tiêu chí chấp nhận**

- **AC-1** *Given* admin, *When* gọi `GET /api/audit-logs`, *Then* `200` kèm danh sách bản ghi (actor, action, target_type, target_id, timestamp).
- **AC-2** *Given* marketer, *When* gọi cùng endpoint, *Then* **`403`** và UI hiện khoá read-only.
- **AC-3** *Given* đối tượng bị xoá (ví dụ dataset), *Then* bản ghi audit vẫn còn vì `target_id` là chuỗi không FK cứng.

---

## 6. Ma trận ưu tiên MoSCoW

| US | Tiêu đề ngắn | MoSCoW | Persona | Epic |
| --- | --- | --- | --- | --- |
| US-01 | Đăng nhập JWT | Must | P1, P2 | E1 |
| US-02 | RBAC ghi theo vai trò | Must | P1 | E1 |
| US-03 | Đăng xuất an toàn | Should | P1, P2 | E1 |
| US-04 | Upload đa schema | Must | P1 | E2 |
| US-05 | Danh sách dataset | Must | P1, P2 | E2 |
| US-06 | Xoá dataset | Could | P1 | E2 |
| US-07 | Lập lịch ingestion | Must | P1 | E3 |
| US-08 | Chống trùng SHA-256 | Must | P3 | E3 |
| US-09 | Chạy job bất đồng bộ | Must | P1 | E4 |
| US-10 | Theo dõi job | Must | P1, P2 | E4 |
| US-11 | So sánh đa thuật toán | Must | P1, P2 | E4 |
| US-12 | Chọn k có kiểm soát | Must | P1 | E4 |
| US-13 | Đề xuất chiến dịch | Should | P2 | E5 |
| US-14 | Ngân sách & KPI | Should | P2 | E5 |
| US-15 | Read-only Results | Must | P2 | E5 |
| US-16 | Tái lập bằng seed | Must | P1 | E6 |
| US-17 | Provenance SHA-256 | Must | P1 | E6 |
| US-18 | Health check | Must | P1 | E6 |
| US-19 | Xuất CSV/XLSX | Must | P1, P2 | E7 |
| US-20 | So sánh 2 Run + transition | Must | P1 | E7 |
| US-21 | Audit Log (admin) | Must | P1 | E7 |

**Tổng hợp:** 17 `Must`, 4 `Should`, 1 `Could` (US-06 nằm trong nhóm Could nhưng vẫn được cài đặt).

---

## 7. Luồng tương tác giữa hai vai trò admin & marketer

```mermaid
sequenceDiagram
    autonumber
    actor A as admin
    actor M as marketer
    participant FE as React Dashboard
    participant API as FastAPI
    participant DB as PostgreSQL
    participant FS as Parquet/JSON Store
    participant SCH as APScheduler

    Note over A,M: Phiên làm việc chung trên cùng nền tảng
    A->>FE: Đăng nhập admin / admin123
    FE->>API: POST /api/auth/login/json
    API->>DB: SELECT user WHERE username
    DB-->>API: user (role=admin, bcrypt hash)
    API-->>FE: 200 {JWT, role=admin}

    M->>FE: Đăng nhập marketer / marketer123
    FE->>API: POST /api/auth/login/json
    API-->>FE: 200 {JWT, role=marketer}

    rect rgb(235,245,255)
    Note over A,FS: Admin nạp dữ liệu & chạy thực nghiệm
    A->>FE: Upload CSV ngoại schema
    FE->>API: POST /api/datasets/upload (Bearer admin)
    API->>API: SchemaMapper.map_dataframe(strict=True)
    API->>FS: canonical.parquet + meta.json
    API->>DB: INSERT datasets
    API-->>FE: 200 {dataset_id, rows, sha256}
    A->>FE: Bấm "Run pipeline"
    FE->>API: POST /api/jobs/run (Bearer admin)
    API->>DB: INSERT jobs (PENDING)
    API-->>FE: 202 {job_id, status=QUEUED}
    API->>API: ThreadPool worker chạy build_result_payload
    API->>FS: result.json + metrics
    API->>DB: UPDATE jobs=SUCCEEDED, INSERT runs/metrics/segments/campaigns
    end

    rect rgb(255,245,235)
    Note over M,API: Marketer chỉ đọc
    M->>FE: Mở tab Results
    FE->>API: GET /api/results/{run_id} (Bearer marketer)
    API-->>FE: 200 RunResult
    M->>FE: Thử bấm Upload/Run (disabled)
    Note right of FE: UI chặn do isAdmin=false
    M->>API: (nếu gọi trực tiếp) POST /api/jobs/run
    API-->>M: 403 admin role required
    end

    rect rgb(240,255,240)
    Note over A,SCH: Cấu hình ingestion định kỳ
    A->>API: POST /api/ingestion/schedule {enable, watch_folder}
    API->>SCH: add_job + run_now
    SCH->>FS: ingest batches (SHA-256 dedupe)
    API-->>A: 200 {enabled, backend, batches}
    end
```

---

### Liên kết tài liệu

| Tài liệu | Đường dẫn |
| --- | --- |
| SRS (đặc tả yêu cầu đầy đủ) | [`../02_srs/srs.md`](../02_srs/srs.md) |
| SDD (thiết kế phần mềm) | [`../03_sdd/sdd.md`](../03_sdd/sdd.md) |
| ERD & Data Dictionary | [`../03_sdd/erd_database.md`](../03_sdd/erd_database.md) |
| Pipeline end-to-end | [`../03_sdd/algorithm_diagrams/pipeline_end_to_end.md`](../03_sdd/algorithm_diagrams/pipeline_end_to_end.md) |
| 5 thuật toán phân cụm | [`../03_sdd/algorithm_diagrams/clustering_algorithms.md`](../03_sdd/algorithm_diagrams/clustering_algorithms.md) |
