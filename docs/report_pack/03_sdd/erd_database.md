# ERD & Data Dictionary · Metadata Database

> **Dự án:** Customer Segmentation ML · **Phiên bản:** 2.0 (v2.0) · **Ngày:** 2026-12-18
> **Đối chiếu trực tiếp:** `backend/app/db/models.py`, `backend/app/db/session.py`,
> `backend/app/db/repository.py`, `backend/alembic/versions/1c113559c65b_initial_metadata_schema.py`
> **DBMS:** PostgreSQL 16 (production/Docker) · SQLite (dev/test) qua SQLAlchemy 2.0.

---

## Mục lục

1. [Tổng quan lưu trữ](#1-tổng-quan-lưu-trữ)
2. [Sơ đồ ERD](#2-sơ-đồ-erd)
3. [Từ điển dữ liệu (Data Dictionary)](#3-từ-điển-dữ-liệu-data-dictionary)
4. [Thiết kế Hybrid Storage](#4-thiết-kế-hybrid-storage)
5. [Ràng buộc toàn vẹn & Quy ước](#5-ràng-buộc-toàn-vẹn--quy-ước)

---

## 1. Tổng quan lưu trữ

Cơ sở dữ liệu quan hệ chứa **9 bảng** do tầng web sở hữu:

| # | Bảng | Loại thực thể | Vai trò nghiệp vụ |
| --- | --- | --- | --- |
| 1 | `users` | Hồ sơ người dùng | Tài khoản + vai trò RBAC (`admin` / `marketer`) |
| 2 | `datasets` | Nguồn dữ liệu | Dataset đã upload/ingest/benchmark, kèm hash & mapping |
| 3 | `jobs` | Tác vụ bất đồng bộ | Yêu cầu chạy phân cụm và vòng đời trạng thái |
| 4 | `runs` | Kết quả | Một kết quả hoàn tất tương ứng một job |
| 5 | `metrics` | Chỉ số theo thuật toán | Đo lường đa chỉ số của một run |
| 6 | `segments` | Phân khúc | Hồ sơ cụm (kích thước, archetype, confidence) |
| 7 | `marketing_campaigns` | Đề xuất chiến dịch | Ngân sách/kênh/offer/KPI cho một segment |
| 8 | `audit_logs` | Nhật ký thao tác (v2.0) | Audit trail append-only: actor, action, target (không FK cứng) |
| 9 | `alembic_version` | Metadata migration | Phiên bản schema hiện tại |

**Quan hệ chính:** `users 1─n datasets`, `users 1─n jobs`, `datasets 1─n jobs`,
`jobs 1─1 runs`, `runs 1─n metrics`, `runs 1─n segments`, `segments 1─n marketing_campaigns`,
`runs 1─n marketing_campaigns`, `users 1─n audit_logs` (chỉ `user_id`, `target_id` **không** FK).

---

## 2. Sơ đồ ERD

```mermaid
erDiagram
    users {
        int id PK
        string username UK
        string email UK "nullable"
        string password_hash
        string role "admin|marketer"
        datetime created_at
    }
    datasets {
        int id PK
        string name
        string source_type "upload|ingestion|benchmark"
        string file_path "nullable"
        string sha256 "nullable"
        json column_mapping
        int row_count
        int created_by FK
        datetime created_at
    }
    jobs {
        int id PK
        string job_ref UK
        int dataset_id FK "nullable"
        string status "PENDING|RUNNING|SUCCEEDED|FAILED"
        text error_message "nullable"
        datetime started_at "nullable"
        datetime finished_at "nullable"
        int created_by FK
    }
    runs {
        int id PK
        string run_ref UK
        int job_id FK "nullable"
        int dataset_id FK "nullable"
        string dataset_name
        int chosen_k
        string result_path "nullable"
        datetime created_at
    }
    metrics {
        int id PK
        int run_id FK
        string algorithm
        string status
        int n_samples
        int n_features
        int n_clusters
        float noise_ratio
        float silhouette "nullable"
        float davies_bouldin "nullable"
        float calinski_harabasz "nullable"
        float wcss "nullable"
        float ari_stability "nullable"
        float runtime_seconds
        float peak_memory_mb
    }
    segments {
        int id PK
        int run_id FK
        int segment_id
        int size
        float size_pct
        string archetype
        string confidence
        json profile
    }
    marketing_campaigns {
        int id PK
        int segment_id_fk FK
        int run_id FK "nullable"
        float budget
        string objective
        json channels
        text offer
        text message_angle
        json kpi_targets
    }
    alembic_version {
        string version_num PK
    }
    audit_logs {
        int id PK
        int user_id FK "nullable"
        string username
        string action "indexed"
        string target_type
        string target_id "string snapshot, NO hard FK"
        json details_json
        datetime created_at
    }

    users ||--o{ datasets : "created_by"
    users ||--o{ jobs : "created_by"
    users ||--o{ audit_logs : "user_id (nullable)"
    datasets ||--o{ jobs : "dataset_id"
    jobs ||--o| runs : "job_id (1-1)"
    datasets ||--o{ runs : "dataset_id"
    runs ||--o{ metrics : "run_id"
    runs ||--o{ segments : "run_id"
    segments ||--o{ marketing_campaigns : "segment_id_fk"
    runs ||--o{ marketing_campaigns : "run_id"
```

> **Ghi chú mô hình:** `runs.job_id` là `1─1` (mỗi job tối đa một run; `Job.run` dùng
> `uselist=False`). `marketing_campaigns` có hai FK: `segment_id_fk` (bắt buộc) và `run_id`
> (tuỳ chọn, để truy vấn theo run). `datasets.created_by`/`jobs.created_by` nullable để hỗ trợ dữ liệu
> hệ thống/ingestion không có user.

---

## 3. Từ điển dữ liệu (Data Dictionary)

### 3.1 Bảng `users`

| Tên cột | Kiểu dữ liệu | Ràng buộc | Ý nghĩa nghiệp vụ |
| --- | --- | --- | --- |
| `id` | `Integer` | PK, autoincrement | Định danh nội bộ người dùng |
| `username` | `String(80)` | unique, index, NOT NULL | Tên đăng nhập (claim `sub` của JWT) |
| `email` | `String(255)` | unique, nullable | Email liên hệ (tuỳ chọn) |
| `password_hash` | `String(255)` | NOT NULL | Hash bcrypt của mật khẩu (không bao giờ lưu plaintext) |
| `role` | `String(20)` | default `"marketer"` | Vai trò RBAC: `admin` hoặc `marketer` |
| `created_at` | `DateTime(timezone=True)` | default UTC now | Thời điểm tạo tài khoản |

### 3.2 Bảng `datasets`

| Tên cột | Kiểu dữ liệu | Ràng buộc | Ý nghĩa nghiệp vụ |
| --- | --- | --- | --- |
| `id` | `Integer` | PK | Định danh dataset trong DB |
| `name` | `String(200)` | index, NOT NULL | Tên file gốc / nhãn dataset |
| `source_type` | `String(20)` | default `"upload"` | Nguồn: `upload` · `ingestion` · `benchmark` |
| `file_path` | `String(1024)` | nullable | Đường dẫn tới `canonical.parquet` trên đĩa |
| `sha256` | `String(64)` | nullable | SHA-256 bytes gốc (provenance) |
| `column_mapping` | `JSON` | default `{}` | Mapping cột người dùng cung cấp (canonical ← nguồn) |
| `row_count` | `Integer` | default 0 | Số dòng canonical sau chuẩn hoá |
| `created_by` | `Integer` | FK → `users.id`, nullable | Người upload |
| `created_at` | `DateTime(timezone=True)` | default UTC now | Thời điểm tạo |

### 3.3 Bảng `jobs`

| Tên cột | Kiểu dữ liệu | Ràng buộc | Ý nghĩa nghiệp vụ |
| --- | --- | --- | --- |
| `id` | `Integer` | PK | Định danh job |
| `job_ref` | `String(80)` | unique, index | Mã job công khai (`job_<ts>_<rand>`) |
| `dataset_id` | `Integer` | FK → `datasets.id`, nullable | Dataset được phân cụm (có thể NULL khi job hệ thống) |
| `status` | `String(20)` | default `"PENDING"` | Vòng đời: `PENDING`→`RUNNING`→`SUCCEEDED`/`FAILED` |
| `error_message` | `Text` | nullable | Thông báo lỗi khi thất bại |
| `started_at` | `DateTime(timezone=True)` | nullable | Thời điểm worker bắt đầu |
| `finished_at` | `DateTime(timezone=True)` | nullable | Thời điểm kết thúc (thành công/thất bại) |
| `created_by` | `Integer` | FK → `users.id`, nullable | Người khởi chạy |

### 3.4 Bảng `runs`

| Tên cột | Kiểu dữ liệu | Ràng buộc | Ý nghĩa nghiệp vụ |
| --- | --- | --- | --- |
| `id` | `Integer` | PK | Định danh run |
| `run_ref` | `String(80)` | unique, index | Mã run công khai (`run_<ts>_<rand>`) |
| `job_id` | `Integer` | FK → `jobs.id`, nullable | Job sinh ra run (1-1) |
| `dataset_id` | `Integer` | FK → `datasets.id`, nullable | Dataset liên quan |
| `dataset_name` | `String(200)` | default `""` | Tên dataset tại thời điểm chạy (denormalized) |
| `chosen_k` | `Integer` | default 0 | Số cụm k được chọn cho run |
| `result_path` | `String(1024)` | nullable | Đường dẫn payload kết quả (nếu lưu) |
| `created_at` | `DateTime(timezone=True)` | default UTC now | Thời điểm tạo run |

### 3.5 Bảng `metrics`

| Tên cột | Kiểu dữ liệu | Ràng buộc | Ý nghĩa nghiệp vụ |
| --- | --- | --- | --- |
| `id` | `Integer` | PK | Định danh dòng metric |
| `run_id` | `Integer` | FK → `runs.id`, index | Run chứa metric |
| `algorithm` | `String(40)` | NOT NULL | Tên thuật toán (`kmeans`, `dbscan`, …) |
| `status` | `String(20)` | default `"SUCCESS"` | `SUCCESS`/`FAILED`/`DEGENERATE` |
| `n_samples` | `Integer` | default 0 | Số mẫu dùng để fit |
| `n_features` | `Integer` | default 0 | Số đặc trưng |
| `n_clusters` | `Integer` | default 0 | Số cụm tìm được (không tính noise) |
| `noise_ratio` | `Float` | default 0.0 | Tỉ lệ điểm nhiễu (DBSCAN `-1`) |
| `silhouette` | `Float` | nullable | Hệ số Silhouette |
| `davies_bouldin` | `Float` | nullable | Davies-Bouldin index (thấp tốt) |
| `calinski_harabasz` | `Float` | nullable | Calinski-Harabasz index (cao tốt) |
| `wcss` | `Float` | nullable | Within-cluster sum of squares (inertia) |
| `ari_stability` | `Float` | nullable | Adjusted Rand Index stability |
| `runtime_seconds` | `Float` | default 0.0 | Thời gian chạy (giây) |
| `peak_memory_mb` | `Float` | default 0.0 | Đỉnh bộ nhớ (MB, tracemalloc) |

### 3.6 Bảng `segments`

| Tên cột | Kiểu dữ liệu | Ràng buộc | Ý nghĩa nghiệp vụ |
| --- | --- | --- | --- |
| `id` | `Integer` | PK | Định danh dòng segment |
| `run_id` | `Integer` | FK → `runs.id`, index | Run chứa segment |
| `segment_id` | `Integer` | default 0 | Nhãn cụm trong run |
| `size` | `Integer` | default 0 | Số khách hàng trong segment |
| `size_pct` | `Float` | default 0.0 | Tỉ lệ phần trăm trên tổng |
| `archetype` | `String(60)` | default `"OTHER"` | Nhãn khảo sát (VIP_CHAMPION, LOYAL, AT_RISK…) |
| `confidence` | `String(20)` | default `"LOW"` | Độ tin cậy phân loại: HIGH/MEDIUM/LOW |
| `profile` | `JSON` | default `{}` | Hồ sơ bổ sung (channels, offer đã chọn) |

### 3.7 Bảng `marketing_campaigns`

| Tên cột | Kiểu dữ liệu | Ràng buộc | Ý nghĩa nghiệp vụ |
| --- | --- | --- | --- |
| `id` | `Integer` | PK | Định danh chiến dịch |
| `segment_id_fk` | `Integer` | FK → `segments.id`, index | Segment đích |
| `run_id` | `Integer` | FK → `runs.id`, nullable | Run sinh chiến dịch (truy vấn theo run) |
| `budget` | `Float` | default 0.0 | Ngân sách phân bổ (MKT-03) |
| `objective` | `String(200)` | default `""` | Mục tiêu chiến dịch (MKT-02) |
| `channels` | `JSON` | default `[]` | Danh sách kênh |
| `offer` | `Text` | default `""` | Ưu đãi đề xuất |
| `message_angle` | `Text` | default `""` | Góc thông điệp |
| `kpi_targets` | `JSON` | default `[]` | Danh sách KPI mục tiêu (MKT-04) |

### 3.8 Bảng `audit_logs` (v2.0)

| Tên cột | Kiểu dữ liệu | Ràng buộc | Ý nghĩa nghiệp vụ |
| --- | --- | --- | --- |
| `id` | `Integer` | PK | Khoá chính |
| `user_id` | `Integer` | FK `users.id`, nullable | Người thực hiện (null = hệ thống) |
| `username` | `String(80)` | not null, default `""` | Ảnh chụp tên người dùng tại thời điểm ghi |
| `action` | `String(40)` | not null, indexed | Hành động (`upload_dataset`, `delete_dataset`, `run_job`, …) |
| `target_type` | `String(20)` | default `""` | Loại đối tượng (`dataset`, `run`, `job`, …) |
| `target_id` | `String(120)` | nullable, **không FK cứng** | Ảnh chụp ID đối tượng dạng chuỗi |
| `details_json` | `JSON` | default `{}` | Chi tiết bổ sung |
| `created_at` | `DateTime(timezone=True)` | default UTC now | Thời điểm |

> **Quyết định thiết kế:** `target_id` cố ý là chuỗi không FK. Nếu là FK tới `datasets.id`, việc xoá
> dataset sẽ xoá hoặc chặn lịch sử audit. Bảng được tạo bằng migration
> `dc381ef0c121_add_audit_logs_table` (Alembic).

### 3.9 Bảng `alembic_version`

| Tên cột | Kiểu dữ liệu | Ràng buộc | Ý nghĩa nghiệp vụ |
| --- | --- | --- | --- |
| `version_num` | `String(32)` | PK | Revision Alembic hiện tại |

---

## 4. Thiết kế Hybrid Storage

### 4.1 Nguyên tắc phân chia

```mermaid
flowchart LR
    subgraph PG["PostgreSQL 16 · dữ liệu quan hệ"]
        direction TB
        P1["users · roles"]
        P2["datasets metadata<br/>(path, sha256, mapping)"]
        P3["jobs · runs status"]
        P4["metrics · segments · campaigns"]
        P5["alembic_version"]
    end
    subgraph FILES["File store · backend/var"]
        direction TB
        F1["datasets/&lt;id&gt;/<br/>raw.ext · canonical.parquet · meta.json"]
        F2["results/&lt;run&gt;/result.json"]
        F3["jobs/&lt;id&gt;/"]
        F4["ingestion/&lt;job&gt;/<br/>_index.json · audit.jsonl · batches/&lt;sha&gt;/data.parquet"]
    end
    P2 -.->|"file_path trỏ tới"| F1
    P3 -.->|"job_ref"| F3
    P4 -.->|"run_ref"| F2
```

### 4.2 Cái gì ở đâu

| Loại dữ liệu | Nơi lưu | Lý do |
| --- | --- | --- |
| Người dùng, mật khẩu hash, vai trò | PostgreSQL `users` | Nhỏ, cần unique, join với job/dataset, bảo mật |
| Metadata dataset (hash, mapping, row_count) | PostgreSQL `datasets` | Truy vấn/lọc theo người tạo, provenance |
| Dữ liệu giao dịch canonical | Parquet `canonical.parquet` | Lớn (hàng chục nghìn dòng), cột đa dạng, nén tốt, đọc nhanh |
| Dữ liệu gốc upload | `raw.<ext>` | Bảo toàn bytes để tính SHA-256 và tái lập |
| Trạng thái job | PostgreSQL `jobs` + JSON `JobManager` | Cần truy vấn lịch sử; trạng thái realtime ở memory |
| Kết quả run đầy đủ | `results/<run_id>/result.json` | Payload lớn, lồng nhau (metrics/segments/marketing) |
| Tóm tắt metric theo thuật toán | PostgreSQL `metrics` | Cho phép JOIN/lọc/so sánh qua SQL |
| Segment profile | PostgreSQL `segments` | Truy vấn theo archetype, kích thước |
| Chiến dịch marketing | PostgreSQL `marketing_campaigns` | Liên kết segment↔run, truy vấn ngân sách |
| Ingestion lake | `batches/<sha>/data.parquet` + `_index.json` | Append-only, content-addressed, chống trùng |
| Audit log | `audit.jsonl` | Append-only, dòng JSON, dễ parse |

### 4.3 Lý do hiệu năng & tái lập khoa học

1. **Hiệu năng:** PostgreSQL xử lý truy vấn quan hệ nhỏ (theo user/run/segment) với index và transaction;
   ma trận lớn đọc/ghi bằng pyarrow nhanh hơn nhiều so với round-trip ORM cho từng ô.
2. **Không phình DB:** payload `RunResult` chứa mảng metric + segment + marketing lồng nhau; lưu JSON
   giữ nguyên cấu trúc, tránh chuẩn hoá quá mức.
3. **Tái lập khoa học:** file gốc giữ nguyên bytes + SHA-256; Parquet canonical có hash riêng; ingestion
   lake content-addressed. Mọi artefact đều bất biến (không ghi đè), nên cùng input → cùng hash.
4. **Tách biệt mối quan tâm (ADR-0010):** Research Core không phụ thuộc DB; web tier là nơi duy nhất
   chạm PostgreSQL.
5. **Portability:** dùng `sa.JSON` (không phải `JSONB`) để cùng model chạy trên PostgreSQL và SQLite
   khi test.

---

## 5. Ràng buộc toàn vẹn & Quy ước

| Quy ước | Chi tiết |
| --- | --- |
| **PK** | `Integer` autoincrement ở mọi bảng nghiệp vụ; `alembic_version` dùng `String(32)` |
| **UK** | `users.username`, `users.email`, `jobs.job_ref`, `runs.run_ref` |
| **FK xoá theo cascade** | `runs.metrics`, `runs.segments` (`cascade="all, delete-orphan"`); `segments.campaigns` tương tự |
| **FK nullable** | `datasets.created_by`, `jobs.dataset_id`, `jobs.created_by`, `runs.job_id`, `runs.dataset_id`, `marketing_campaigns.run_id` |
| **Timezone** | Mọi `DateTime` dùng `timezone=True`, mặc định `datetime.now(UTC)` |
| **JSON** | `sa.JSON` portable (PostgreSQL + SQLite) |
| **Không lưu artefact lớn** | Không có cột BLOB; chỉ lưu `file_path`/`result_path`/`sha256` làm con trỏ |

**Ghi chú thực tế từ `main.py`:** khi chạy job qua API, `repo.create_job(...)` và
`repo.persist_run_result(...)` hiện truyền `dataset_id=None` (liên kết dataset ở tầng job được giữ trong
`DatasetStore`/`job_ref`). Vì các FK này là nullable nên ràng buộc vẫn hợp lệ. Đây là chi tiết cài đặt
được phản ánh trung thực, không phải khuyết thiếu schema.

---

### Liên kết tài liệu

- SRS: [`../02_srs/srs.md`](../02_srs/srs.md)
- SDD: [`sdd.md`](sdd.md)
- Pipeline end-to-end: [`algorithm_diagrams/pipeline_end_to_end.md`](algorithm_diagrams/pipeline_end_to_end.md)
