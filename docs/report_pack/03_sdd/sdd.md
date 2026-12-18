# 03 · Software Design Description (SDD)

> **Dự án:** Customer Segmentation ML · **Phiên bản:** 2.0 (v2.0) · **Ngày:** 2026-12-18
> **Vai trò soạn:** Principal Software Architect
> **Đối chiếu:** `backend/app/`, `frontend/src/`, `src/customer_segmentation/`, `docker-compose.yml`
> Tài liệu liên quan: [US](../01_user_stories/user_stories.md) · [SRS](../02_srs/srs.md) · [ERD](erd_database.md)

---

## Mục lục

1. [Kiến trúc tổng thể](#1-kiến-trúc-tổng-thể)
2. [Thiết kế Backend & Bảo mật](#2-thiết-kế-backend--bảo-mật)
3. [Đặc tả API Contract](#3-đặc-tả-api-contract)
4. [Biểu đồ trình tự (Sequence Diagrams)](#4-biểu-đồ-trình-tự-sequence-diagrams)
5. [Biểu đồ hoạt động (Activity Diagrams)](#5-biểu-đồ-hoạt-động-activity-diagrams)
6. [Thiết kế Frontend](#6-thiết-kế-frontend)
7. [Chiến lược triển khai (Deployment)](#7-chiến-lược-triển-khai-deployment)

---

## 1. Kiến trúc tổng thể

### 1.1 Mô hình 3 tầng + Hybrid Storage

Hệ thống theo kiến trúc **3 tầng** (presentation → application → data) kết hợp **Hybrid Storage**:
cơ sở dữ liệu quan hệ cho metadata/nghiệp vụ, và hệ thống file cho artefact lớn.

| Tầng | Thành phần | Công nghệ | Trách nhiệm |
| --- | --- | --- | --- |
| **Presentation** | Dashboard SPA | React + Vite, Recharts, Nginx | Đăng nhập, upload, chạy job, xem kết quả, cấu hình ingestion |
| **Application** | REST API | FastAPI + Uvicorn, `ThreadPoolExecutor` (job), APScheduler | Xác thực JWT/RBAC, điều phối pipeline, scheduler, marketing engine |
| **Application (Research Core)** | Thư viện ML | `src/customer_segmentation` | SchemaMapper, ETL, feature engineering, C7, 5 thuật toán, benchmark |
| **Data — Relational** | Metadata & nghiệp vụ | PostgreSQL 16 (SQLAlchemy 2.0, Alembic) | `users, datasets, jobs, runs, metrics, segments, marketing_campaigns, alembic_version` |
| **Data — File Store** | Artefact lớn | Parquet (pyarrow), JSON | Ma trận canonical, feature matrix, kết quả run, ingestion lake, audit |

**Lý do Hybrid Storage** (chi tiết ở [ERD §4](erd_database.md#4-thiết-kế-hybrid-storage)):
- Dữ liệu quan hệ nhỏ, cần truy vấn/join/lọc theo user/run → PostgreSQL có index, transaction, FK.
- Ma trận giao dịch/đặc trưng lớn (hàng chục nghìn dòng × 19–24 cột) và payload JSON → lưu file
  tránh phình DB, đọc/ghi nhanh bằng pyarrow, dễ chia sẻ/tái lập, phù hợp research workflow.

### 1.2 Sơ đồ kiến trúc

```mermaid
flowchart TB
    subgraph Client["Presentation tier"]
        BROWSER["Browser<br/>React SPA (Vite build)"]
        NGINX["Nginx :80<br/>(serve static + proxy)"]
        BROWSER --> NGINX
    end

    subgraph App["Application tier · FastAPI :8000"]
        direction TB
        CORS["CORSMiddleware"]
        ROUTES["REST Routers<br/>/api/auth · /datasets · /jobs · /results · /ingestion · /health"]
        AUTH["Auth & RBAC<br/>get_current_user · require_admin<br/>JWT HS256 · bcrypt"]
        JOBS["JobManager<br/>ThreadPoolExecutor (CS_JOB_WORKERS)"]
        SCHED["IngestionScheduler<br/>APScheduler / thread timer"]
        PIPE["Pipeline orchestrator<br/>build_result_payload"]
        CORS --> ROUTES
        ROUTES --> AUTH
        ROUTES --> JOBS
        ROUTES --> SCHED
        JOBS --> PIPE
    end

    subgraph Core["Research Core · src/customer_segmentation"]
        direction TB
        SM["SchemaMapper<br/>data/schema_mapper.py"]
        ETL["ETL & Feature Engineering<br/>benchmark/cross_dataset.py"]
        CLUS["Clustering adapters<br/>kmeans · agglomerative · dbscan<br/>gmm · fuzzy_cmeans"]
        DBT["DBSCAN tuning<br/>dbscan_tuning.py"]
        MKT["Marketing Engine<br/>MKT-01..MKT-05"]
        ING["Ingestion<br/>connectors · scheduler · store"]
        ETL --> CLUS
        DBT --> CLUS
    end

    subgraph Data["Data tier · Hybrid Storage"]
        PG[("PostgreSQL 16<br/>ORM metadata & business entities")]
        FILES[("Parquet / JSON file store<br/>(backend/var)")]
    end

    NGINX -->|"HTTP/JSON"| ROUTES
    ROUTES --> SM
    PIPE --> ETL
    PIPE --> MKT
    SCHED --> ING
    AUTH --> PG
    ROUTES --> PG
    JOBS --> PG
    PIPE --> FILES
    SCHED --> FILES
    SM --> FILES
```

### 1.3 Nguyên tắc thiết kế

| ID | Nguyên tắc | Hệ quả thiết kế |
| --- | --- | --- |
| **D1** | **Tách biệt Web Tier ↔ Research Core** (ADR-0010) | `src/` không import FastAPI/SQLAlchemy models; web tier gọi vào core qua API công khai. |
| **D2** | **Metadata ↔ Artefact tách rời** | DB giữ "con trỏ" (`file_path`, `result_path`, `sha256`); file giữ payload. |
| **D3** | **Stateless auth** | JWT mang `sub`/`role`; server kiểm lại user trong DB mỗi request (401 nếu user đã xoá). |
| **D4** | **Idempotent & append-only** | Ingestion băm SHA-256; lake không xoá/ghi đè batch. |
| **D5** | **Fail-soft theo thuật toán** | Lỗi một thuật toán ghi `FAILED` cho nó, run vẫn tiếp tục. |
| **D6** | **Cấu hình qua môi trường** | Mọi tham số runtime từ `CS_*` trong `Settings`. |
| **D7** | **Trung lập nghiên cứu** | Không xếp hạng "best"; output marketing là `PROPOSAL`. |

---

## 2. Thiết kế Backend & Bảo mật

### 2.1 Cấu trúc package `backend/app/`

```mermaid
flowchart TB
    MAIN["main.py<br/>create_app() · routes · lifespan"]
    SET["settings.py<br/>Settings (CS_* env)"]
    SCH["schemas.py<br/>Pydantic request/response"]
    DSD["datasets.py<br/>load_upload · persist_dataset"]
    STO["store.py<br/>DatasetStore · ResultStore · new_id · safe_slug"]
    PIPE["pipeline.py<br/>build_result_payload"]
    JOBM["jobs.py<br/>JobManager"]
    AUTH["auth/<br/>__init__.py · router.py"]
    DB["db/<br/>base.py · models.py · session.py · repository.py"]
    subgraph MIG["alembic/versions/"]
        ALEM["1c113559c65b_initial_metadata_schema.py"]
    end
    MAIN --> SET & SCH & DSD & STO & PIPE & JOBM & AUTH & DB
    DB --> ALEM
```

| Module | Trách nhiệm | Điểm vào công khai |
| --- | --- | --- |
| `main.py` | Tạo app, khai báo route, lifespan (init stores/jobs/scheduler, bootstrap DB). | `create_app()`, `app` |
| `settings.py` | Đọc cấu hình bất biến từ env, property đường dẫn. | `Settings`, `get_settings`, `reset_settings` |
| `schemas.py` | Mô hình Pydantic cho request/response. | `JobRunRequest`, `RunResult`, … |
| `datasets.py` | Parse upload, map schema strict, ghi Parquet + metadata. | `load_upload`, `persist_dataset`, `UploadError` |
| `store.py` | Store JSON nguyên tử cho dataset/run. | `DatasetStore`, `ResultStore` |
| `pipeline.py` | Điều phối benchmark + marketing thành payload kết quả. | `build_result_payload` |
| `jobs.py` | Quản lý job nền (ThreadPool), trạng thái. | `JobManager` |
| `auth/` | JWT, bcrypt, dependency phân quyền, route login. | `get_current_user`, `require_admin`, `router` |
| `db/` | ORM models, engine/session, repository thao tác dữ liệu. | `Base`, `init_engine`, `session_scope`, `repo.*` |

### 2.2 Cơ chế JWT

```mermaid
sequenceDiagram
    participant C as Client
    participant R as auth/router
    participant AU as auth/__init__
    participant DB as PostgreSQL users
    C->>R: POST /api/auth/login/json {username, password}
    R->>DB: SELECT * FROM users WHERE username = :u
    DB-->>R: User(password_hash, role)
    R->>AU: verify_password(password, hash)
    AU-->>R: True (bcrypt.checkpw)
    R->>AU: create_access_token(sub, role)
    AU-->>R: JWT {sub, role, exp, iat} ký HS256
    R-->>C: 200 {access_token, token_type=bearer, user}
    Note over C,R: Các request sau gửi Authorization: Bearer <JWT>
    C->>AU: GET /api/... + Bearer token
    AU->>AU: decode_token (kiểm exp, chữ ký)
    AU->>DB: SELECT user WHERE username = sub
    DB-->>AU: User hoặc None → 401
```

| Thành phần | Chi tiết thực tế |
| --- | --- |
| Thuật toán | `ALGORITHM = "HS256"` (PyJWT) |
| Claims | `sub` (username), `role`, `exp`, `iat` |
| Secret | `CS_JWT_SECRET` (mặc định `dev-only-change-me`) |
| Hết hạn | `CS_JWT_EXPIRE_MINUTES` (720 phút) |
| Mật khẩu | bcrypt `hashpw`/`checkpw` |
| Lỗi | 401 `token expired` / `invalid token` / `unknown user` |

### 2.3 Phân quyền RBAC

| Vai trò | Quyền đọc | Quyền ghi | Chặn ở đâu |
| --- | --- | --- | --- |
| `admin` | ✅ | ✅ upload, delete dataset, run job, schedule ingestion | — |
| `marketer` | ✅ datasets/jobs/results/ingestion status | ❌ | API: `require_admin` → 403; UI: disabled controls |
| *không token* | chỉ `/api/health`, `/api/auth/*` | ❌ | `get_current_user` → 401 |

### 2.4 Xử lý lỗi chuẩn

API dùng `HTTPException` của FastAPI → body `{"detail": "<message>"}`. Frontend `api.js` đọc `detail`
để hiển thị. Bảng mã lỗi thống nhất:

| Mã | Khi nào | Ví dụ detail thật |
| --- | --- | --- |
| **400** | Vi phạm ngữ nghĩa đầu vào | `empty upload`, `schema mapping failed: …`, `column_mapping must be a JSON object` |
| **401** | Thiếu/sai/hết hạn token, sai mật khẩu | `token expired`, `invalid token`, `unknown user`, `incorrect username or password` |
| **403** | Đã xác thực nhưng thiếu quyền | `admin role required` |
| **404** | Tài nguyên không tồn tại | `unknown dataset '…'`, `unknown run '…'`, `no scheduled job '…'` |
| **410** | Metadata có nhưng payload mất | `dataset payload missing on disk` |
| **413** | File quá lớn | `upload exceeds 256 MB` |
| **422** | Lỗi định dạng/không parse được | `unsupported file type '.txt'`, `column_mapping is not valid JSON`, `source_path is required …`, lỗi Pydantic |

---

## 3. Đặc tả API Contract

> Base URL: `http://localhost:8000` (dev) · `/docs` có Swagger tự sinh.
> Tất cả path dưới đây có tiền tố `/api`. Cột *Role* theo nghĩa "vai trò tối thiểu".

### 3.1 Bảng endpoint đầy đủ

| # | Method | Path | Role | Request Body / Params | Response 200/201/202/204 | Error Codes |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | `GET` | `/api/health` | public | — | `200 HealthResponse{status:"ok", version}` | — |
| 2 | `POST` | `/api/auth/login` | public | form `username`, `password` (OAuth2) | `200 LoginResponse` | 401, 422 |
| 3 | `POST` | `/api/auth/login/form` | public | form (ẩn khỏi schema) | `200 LoginResponse` | 401, 422 |
| 4 | `POST` | `/api/auth/login/json` | public | JSON `{username, password}` | `200 LoginResponse` | 401, 422 |
| 5 | `GET` | `/api/auth/me` | admin, marketer | Bearer | `200 UserOut` | 401 |
| 6 | `POST` | `/api/datasets/upload` | admin | multipart `file`, `column_mapping?` (JSON string) | `200 DatasetUploadResponse` | 400, 401, 403, 413, 422 |
| 7 | `GET` | `/api/datasets` | admin, marketer | — | `200 [metadata]` | 401 |
| 8 | `DELETE` | `/api/datasets/{dataset_id}` | admin | path `dataset_id` | `204 No Content` | 401, 403, 404 |
| 9 | `POST` | `/api/jobs/run` | admin | JSON `JobRunRequest` | `202 JobStatus` | 401, 403, 404, 410 |
| 10 | `GET` | `/api/jobs/{job_id}` | admin, marketer | path `job_id` | `200 JobStatus` | 401, 404 |
| 11 | `GET` | `/api/jobs` | admin, marketer | — | `200 [JobStatus]` | 401 |
| 12 | `GET` | `/api/results` | admin, marketer | — | `200 [summary]` | 401 |
| 13 | `GET` | `/api/results/{run_id}` | admin, marketer | path `run_id` | `200 RunResult` | 401, 404 |
| 14 | `POST` | `/api/ingestion/schedule` | admin | JSON `IngestionScheduleRequest` | `200 IngestionScheduleResponse` | 401, 403, 404, 422 |
| 15 | `GET` | `/api/ingestion/status` | admin, marketer | — | `200 {backend, jobs[]}` | 401 |
| 16 | `GET` | `/api/results/{run_id}/export` | admin, marketer | query `format=csv\|xlsx` | `200` file (`text/csv` UTF-8 BOM hoặc `application/vnd.openxmlformats-officedocument.spreadsheetml.sheet`) | 401, 404, 422 |
| 17 | `GET` | `/api/runs/compare` | admin | query `run_ids` (2 giá trị) | `200 CompareRunsResponse` | 400, 401, 403, 404 |
| 18 | `GET` | `/api/audit-logs` | admin | — (tuỳ chọn phân trang) | `200 [AuditLogOut]` | 401, **403** marketer |

### 3.2 Lược đồ request/response chính

**`AuditLogOut`** (một dòng `audit_logs`, v2.0)

```json
{
  "id": 1,
  "user_id": 1,
  "username": "admin",
  "action": "upload_dataset",
  "target_type": "dataset",
  "target_id": "ds_20261217153000_ab12cd",
  "details": {},
  "created_at": "2026-12-18T03:08:00+00:00"
}
```

**`JobRunRequest`**

```json
{
  "dataset_id": "ds_20261217153000_ab12cd",
  "algorithms": ["kmeans", "agglomerative", "dbscan", "gmm", "fuzzy_cmeans"],
  "k_values": [2, 3, 4, 5, 6],
  "total_budget": 10000.0,
  "seed": 42
}
```

**`JobStatus`**

```json
{
  "job_id": "job_20261217153000_ab12cd",
  "dataset_id": "ds_20261217153000_ab12cd",
  "status": "SUCCEEDED",
  "submitted_utc": "2026-12-17T15:30:00+00:00",
  "started_utc": "2026-12-17T15:30:01+00:00",
  "finished_utc": "2026-12-17T15:30:22+00:00",
  "run_id": "run_20261217153000_ab12cd",
  "error": null,
  "progress": "result persisted"
}
```

**`RunResult` (rút gọn)**

```json
{
  "run_id": "run_...",
  "dataset_id": "ds_...",
  "dataset_name": "transactions.csv",
  "created_utc": "2026-12-17T15:30:22+00:00",
  "chosen_k": 4,
  "feature_columns": ["Recency", "Frequency", "Monetary", "..."],
  "algorithms": [
    {"dataset": "upload", "algorithm": "kmeans", "status": "SUCCESS",
     "n_samples": 4338, "n_features": 19, "n_clusters": 4, "n_noise": 0,
     "noise_ratio": 0.0, "silhouette": 0.31, "davies_bouldin": 1.12,
     "calinski_harabasz": 620.4, "wcss": 8123.2, "ari_stability": 0.92,
     "ami_stability": 0.88, "runtime_seconds": 1.4, "peak_memory_mb": 84.2,
     "etl_peak_memory_mb": 120.1, "eps": null, "min_samples": null,
     "pca_components": null, "note": ""}
  ],
  "segments": [
    {"segment_id": 0, "size": 1200, "size_pct": 0.27, "archetype": "VIP_CHAMPION",
     "confidence": "HIGH", "budget": 3120.5, "campaign_objective": "retention_and_advocacy",
     "channels": ["email", "loyalty_app"], "offer": "…", "message_angle": "…",
     "kpi_targets": [{"kpi": "retention_rate", "baseline": 0.0, "target_uplift": 0.05,
                      "target_value": 0.05, "assumption": "planning assumption, not measured"}]}
  ],
  "marketing": {"status": "PROPOSAL", "binding": false, "n_segments": 4,
                "total_budget": 10000.0, "allocated_budget": 10000.0,
                "archetype_counts": {"VIP_CHAMPION": 1}, "segments": [], "assumptions": [], "limitations": []},
  "artifacts": {}
}
```

**`IngestionScheduleRequest` / Response**

```json
// Request
{"action": "enable", "connector": "watch_folder", "source_path": "/data/inbox", "interval_seconds": 3600}
// Response
{"job_id": "ingest_watch_folder", "action": "enable", "backend": "apscheduler",
 "enabled": true, "interval_seconds": 3600.0, "last_run_utc": "2026-12-17T15:31:00+00:00", "batches": 3}
```

---

## 4. Biểu đồ trình tự (Sequence Diagrams)

### 4.1 Luồng 1 · Đăng nhập JWT & kiểm tra RBAC

Kịch bản: admin đăng nhập và gọi API ghi thành công; marketer đăng nhập và bị chặn 403 khi gọi API ghi.

```mermaid
sequenceDiagram
    autonumber
    actor A as admin
    actor M as marketer
    participant FE as React Dashboard
    participant API as FastAPI route
    participant DEP as require_admin
    participant AU as auth/__init__
    participant DB as PostgreSQL

    A->>FE: username=admin, password=admin123
    FE->>API: POST /api/auth/login/json
    API->>DB: SELECT user WHERE username='admin'
    DB-->>API: User(role='admin', hash)
    API->>AU: verify_password + create_access_token(role='admin')
    AU-->>API: JWT
    API-->>FE: 200 {token, user.role='admin'}
    FE->>API: POST /api/jobs/run (Bearer admin)
    API->>DEP: Depends(require_admin)
    DEP->>AU: get_current_user → decode_token → DB lookup
    AU->>DB: SELECT user WHERE username=sub
    DB-->>AU: User(role='admin')
    DEP-->>API: user (admin)
    API-->>FE: 202 JobStatus

    M->>FE: username=marketer, password=marketer123
    FE->>API: POST /api/auth/login/json
    API-->>FE: 200 {token, user.role='marketer'}
    FE->>API: POST /api/jobs/run (Bearer marketer)
    API->>DEP: Depends(require_admin)
    DEP->>AU: get_current_user → User(role='marketer')
    DEP-->>API: raise HTTPException(403)
    API-->>M: 403 {"detail":"admin role required"}
    Note over FE: UI cũng disable nút vì isAdmin=false
```

### 4.2 Luồng 2 · Upload dataset ngoại schema & validate

```mermaid
sequenceDiagram
    autonumber
    actor A as admin
    participant FE as Upload UI
    participant API as POST /api/datasets/upload
    participant DS as datasets.py
    participant SM as SchemaMapper
    participant FS as Parquet/JSON store
    participant DB as PostgreSQL datasets

    A->>FE: chọn file orders.csv + column_mapping (tuỳ chọn)
    FE->>API: multipart file [+ column_mapping JSON]
    API->>API: require_admin → đọc bytes
    alt bytes rỗng
        API-->>FE: 400 "empty upload"
    else vượt CS_MAX_UPLOAD_MB
        API-->>FE: 413 "upload exceeds 256 MB"
    end
    API->>DS: load_upload(filename, content)
    alt định dạng không hỗ trợ / parse lỗi
        DS-->>API: UploadError
        API-->>FE: 422 "unsupported file type" / "failed to parse"
    end
    DS-->>API: DataFrame thô
    API->>DS: persist_dataset(df, mapping)
    DS->>SM: map_dataframe(df, strict=True)
    alt thiếu cột canonical bắt buộc
        SM-->>DS: raise
        DS-->>API: exception
        API-->>FE: 400 "schema mapping failed: …"
    end
    SM-->>DS: canonical DataFrame + MappingReport
    DS->>FS: raw.<ext>, canonical.parquet, column_mapping.json
    DS->>DS: sha256(bytes), canonical_sha256(parquet)
    DS-->>API: metadata {rows, columns, sha256, resolved_mapping…}
    API->>FS: DatasetStore.save(meta.json)
    API->>DB: INSERT datasets(name, file_path, sha256, column_mapping, row_count, created_by)
    DB-->>API: dataset row
    API-->>FE: 200 DatasetUploadResponse
```

### 4.3 Luồng 3 · Vòng đời job phân cụm bất đồng bộ

```mermaid
sequenceDiagram
    autonumber
    actor A as admin
    participant API as POST /api/jobs/run
    participant JM as JobManager (ThreadPool)
    participant PIPE as pipeline.build_result_payload
    participant CORE as Research Core (benchmark + marketing)
    participant FS as ResultStore
    participant DB as PostgreSQL

    A->>API: JobRunRequest
    API->>API: kiểm dataset tồn tại + parquet trên đĩa
    alt dataset không tồn tại
        API-->>A: 404 unknown dataset
    else payload mất
        API-->>A: 410 dataset payload missing on disk
    end
    API->>DB: INSERT jobs(status='PENDING', created_by)
    DB-->>API: job.id
    API->>JM: submit(job_id, work)
    JM-->>API: status {QUEUED/RUNNING}
    API-->>A: 202 JobStatus
    Note over JM,CORE: worker chạy nền
    JM->>JM: status = RUNNING
    JM->>PIPE: work() → build_result_payload(seed, algorithms, k_values, budget)
    PIPE->>CORE: run_benchmark(datasets, …)
    CORE-->>PIPE: BenchmarkRecord[] (metrics, runtime, memory, stability)
    PIPE->>CORE: build_marketing_brief(manifest, total_budget)
    CORE-->>PIPE: proposal (PROPOSAL, binding=False)
    PIPE-->>JM: payload RunResult
    JM->>FS: ResultStore.save(run_id, payload) → result.json
    JM->>DB: UPDATE jobs SET status='SUCCEEDED', finished_at
    JM->>DB: persist_run_result → INSERT runs, metrics[], segments[], marketing_campaigns[]
    alt lỗi trong work()
        JM->>DB: UPDATE jobs SET status='FAILED', error_message
    end
    loop polling mỗi 1500ms (tối đa 600s)
        A->>API: GET /api/jobs/{job_id}
        API-->>A: JobStatus hiện tại
    end
    A->>API: GET /api/results/{run_id}
    API->>FS: ResultStore.load(run_id)
    API-->>A: 200 RunResult
```

### 4.4 Luồng 4 · Lập lịch thu thập dữ liệu tự động

```mermaid
sequenceDiagram
    autonumber
    actor A as admin
    participant API as POST /api/ingestion/schedule
    participant SCH as IngestionScheduler
    participant JOB as ScheduledJob
    participant CON as Connector (watch_folder/mock_api)
    participant ST as IngestionStore (Parquet lake)
    participant FS as backend/var/ingestion

    A->>API: {action:"enable", connector:"watch_folder", source_path:"/inbox", interval_s:3600}
    API->>SCH: get_job("ingest_watch_folder")
    alt job chưa tồn tại
        API->>SCH: add_job(_make_ingestion_job(...))
    end
    API->>SCH: enable(job_id)
    SCH->>JOB: run_once()
    loop mỗi batch từ connector
        JOB->>CON: batches() → (source, DataFrame)
        JOB->>ST: ingest(df, source)
        ST->>ST: SchemaMapper.map_dataframe
        ST->>ST: hash SHA-256(parquet bytes)
        alt sha đã có trong _index.json
            ST-->>JOB: IngestionResult(duplicate=True, stored=False)
        else batch mới
            ST->>FS: batches/<sha>/data.parquet + _index.json + audit.jsonl
            ST-->>JOB: IngestionResult(stored=True)
        end
    end
    JOB-->>SCH: last_results, last_run_utc
    SCH->>SCH: _schedule(job) → APScheduler interval hoặc thread timer
    SCH-->>API: summary {enabled, interval_seconds, batches}
    API-->>A: 200 IngestionScheduleResponse
    Note over SCH: Chu kỳ tiếp theo tự chạy lại run_once()
```

---

## 5. Biểu đồ hoạt động (Activity Diagrams)

### 5.1 Vòng đời Job

Trạng thái thực tế lưu trong `jobs.status` (chuỗi) và `JobStatus` (Pydantic literal
`QUEUED|RUNNING|SUCCEEDED|FAILED`); `Job` khởi tạo `PENDING` ở DB và được `JobManager` chuyển tiếp.

```mermaid
flowchart TD
    START(["Admin gửi JobRunRequest"]) --> VAL{"Dataset tồn tại & parquet có?"}
    VAL -- Không --> E404["404 unknown dataset"]
    VAL -- Có nhưng parquet mất --> E410["410 payload missing"]
    VAL -- Có --> INS["INSERT jobs (PENDING)"]
    INS --> SUB["JobManager.submit → ThreadPool"]
    SUB --> Q["Status QUEUED"]
    Q --> R["Status RUNNING (started_at)"]
    R --> W["build_result_payload<br/>benchmark + marketing"]
    W -- "thành công" --> SAVE["ResultStore.save(result.json)"]
    SAVE --> DBOK["UPDATE jobs=SUCCEEDED (finished_at)<br/>INSERT runs/metrics/segments/campaigns"]
    DBOK --> S(["SUCCEEDED (có run_id)"])
    W -- "exception" --> DBFAIL["UPDATE jobs=FAILED<br/>error_message"]
    DBFAIL --> F(["FAILED (có error)"])
    SUB -- "submit lỗi" --> DBFAIL
```

### 5.2 Luồng tiền xử lý C7

C7 = **S1 Median Imputation → S2 Yeo-Johnson → S3 RobustScaler**
(`src/customer_segmentation/transformation/pipeline.py`, ghi chú `PR-FE06-06`).

```mermaid
flowchart TD
    A(["Ma trận đặc trưng X<br/>(n_samples × p)"]) --> B["S1 · Median Imputation<br/>x̂ = x nếu hữu hạn,<br/>ngược lại median cột"]
    B --> C["S2 · Yeo-Johnson Power Transform<br/>giảm skew, hỗ trợ cả ≤0<br/>λ học được từng feature"]
    C --> D["S3 · RobustScaler<br/>x' = (x − median)/(IQR)<br/>median=0, IQR=1"]
    D --> E{"Kiểm tra<br/>NaN còn lại?"}
    E -- Còn --> F["Cảnh báo / report<br/>(data quality)"]
    E -- Hết --> G(["Ma trận đã chuẩn hoá X″"])
    G --> H["Đưa vào 5 thuật toán phân cụm"]
    F --> H
```

**Vì sao C7?** Median imputation bền với outlier; Yeo-Johnson xử lý skew và giá trị âm/zero (khác
Box-Cox chỉ nhận dương); RobustScaler dùng median/IQR nên không bị kéo lệch bởi đuôi dày của dữ liệu
chi tiêu (monetary). Chuỗi này được ghi log với median, λ, và centre/scale từng feature để tái lập.

---

## 6. Thiết kế Frontend

### 6.1 Cây component

```mermaid
flowchart TB
    MAIN["main.jsx"] --> APP["App.jsx<br/>state: user, tab, datasets, job, result"]
    APP --> LOGIN["Login.jsx"]
    APP --> HDR["Header/ Nav<br/>role-badge · username · Logout"]
    APP --> T1["Tab · Upload & Run"]
    APP --> T2["Tab · Results"]
    APP --> T3["Tab · Ingestion"]
    T1 --> FILE["File input + ColumnMapping.jsx"]
    T1 --> SEL["Dataset select + Budget input"]
    T1 --> RUNBTN["Run pipeline button<br/>(disabled nếu !isAdmin)"]
    T1 --> JOBBADGE["Job badge (status/progress)"]
    T2 --> BAR["Recharts BarChart<br/>(silhouette theo thuật toán)"]
    T2 --> PIE["Recharts PieChart<br/>(kích thước segment)"]
    T2 --> ALGT["AlgorithmTable.jsx"]
    T2 --> SEG["SegmentCards.jsx"]
    T2 --> MKT["MarketingPanel.jsx"]
    T3 --> INGP["IngestionPanel.jsx<br/>(readOnly khi marketer)"]
    APP -.->|"api.*"| APICLIENT["api.js<br/>fetch + Bearer + pollJob"]
```

### 6.2 Quản lý state đăng nhập

| State | Kiểu | Nguồn khởi tạo | Ý nghĩa |
| --- | --- | --- | --- |
| `user` | object \| null | `api.me()` khi có token trong `sessionStorage` | Hồ sơ người dùng; `null` = chưa đăng nhập |
| `isAdmin` | boolean (dẫn xuất) | `user?.role === "admin"` | Bật/tắt mọi control ghi |
| token | string \| null | `api.js` module state + `sessionStorage` | Bearer gửi kèm mỗi request |

```mermaid
stateDiagram-v2
    [*] --> LoggedOut
    LoggedOut --> Authenticating: submit login
    Authenticating --> LoggedIn: 200 + token
    Authenticating --> LoggedOut: 401 error
    LoggedIn --> LoggedIn: reload page (token restored → api.me())
    LoggedIn --> LoggedOut: Logout (setToken(null))
```

### 6.3 Ba tab chính

| Tab | Component chính | Admin | Marketer |
| --- | --- | --- | --- |
| **Upload & Run** | file input, `ColumnMapping`, dataset select, budget, Run | đầy đủ | fieldset disabled, "Read-only role" |
| **Results** | Recharts (bar/pie), `AlgorithmTable`, `SegmentCards`, `MarketingPanel`, `ExportButtons`, `CompareRuns`, `AuditLogPanel` | xem đầy đủ + xuất CSV/XLSX + so sánh run | xem đầy đủ + xuất file; `AuditLogPanel` khoá |
| **Ingestion** | `IngestionPanel` (connector, source, interval, Enable/Disable, status) | điều khiển được | disabled, hiển thị "Read-only role" |

### 6.4 Hiển thị RBAC trên UI

- Badge vai trò: `<span className="role-badge admin|marketer">{role.toUpperCase()}</span>`.
- `fieldset disabled={!isAdmin}` cho form upload; nút Run `disabled={… || !isAdmin}`.
- `IngestionPanel readOnly={!isAdmin}` → disable nút và hiện thông điệp read-only.
- Bảng màu archetype tập trung ở `ARCHETYPE_COLORS` (một nguồn duy nhất cho legend/pie/card).

---

## 7. Chiến lược triển khai (Deployment)

```mermaid
flowchart LR
    subgraph Docker["docker compose up"]
        DB["db · postgres:16-alpine<br/>:5432 (volume pgdata)"]
        BE["backend · FastAPI :8000<br/>CS_DATABASE_URL→db<br/>(volume backend_var)"]
        FE["frontend · Nginx :8080<br/>(React build)"]
    end
    DEV["Developer"] -->|"docker compose"| Docker
    DB --- BE
    BE --- FE
    DATA["./data (mount read)"] --> BE
    REPS["./reports (mount)"] --> BE
```

| Thành phần | Image/Build | Cổng | Ghi chú |
| --- | --- | --- | --- |
| `db` | `postgres:16-alpine` | 5432 | Healthcheck `pg_isready`, volume `pgdata` |
| `backend` | `backend/Dockerfile` | 8000 | `CS_DATABASE_URL` trỏ `db:5432`, mount `data`, `reports`, `backend_var`; `depends_on: db healthy` |
| `frontend` | `frontend/Dockerfile` (Nginx) | 8080→80 | Serve SPA đã build, gọi API qua Nginx proxy |

**Luồng khởi động:** `db` healthy → backend mount pipeline, chạy `alembic upgrade head` (schema đã sẵn; `create_all` no-op) → frontend phục vụ dashboard. API docs tại `http://localhost:8000/docs`, UI tại `http://localhost:8080`.

**Cấu hình production:** đặt `CS_ENV=production`, `CS_JWT_SECRET` là secret thật (không rỗng/không bằng giá trị dev) và `CS_CORS_ORIGINS` là danh sách origin tường minh (không `*`); nếu vi phạm, backend **từ chối khởi động** (fail-fast, `backend/app/settings.py`).

---

### Liên kết tài liệu

- ERD & Data Dictionary: [`erd_database.md`](erd_database.md)
- Pipeline end-to-end: [`algorithm_diagrams/pipeline_end_to_end.md`](algorithm_diagrams/pipeline_end_to_end.md)
- 5 thuật toán phân cụm: [`algorithm_diagrams/clustering_algorithms.md`](algorithm_diagrams/clustering_algorithms.md)
