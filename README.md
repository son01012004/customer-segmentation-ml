# Customer Segmentation ML

[![Python](https://img.shields.io/badge/Python-3.11%2B-blue.svg)](https://www.python.org/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](./LICENSE)
[![Code style: ruff](https://img.shields.io/badge/code%20style-ruff-000000.svg)](https://docs.astral.sh/ruff/)
[![Formatter: black](https://img.shields.io/badge/formatter-black-000000.svg)](https://black.readthedocs.io/)
[![Stack](https://img.shields.io/badge/stack-FastAPI%20%C2%B7%20React%20%2B%20Vite%20%C2%B7%20PostgreSQL%20%C2%B7%20scikit--learn-informational.svg)](#1-giới-thiệu)
[![Version](https://img.shields.io/badge/version-2.0.0-success.svg)](./CHANGELOG.md)

> **Ngôn ngữ:** README này viết bằng **tiếng Việt**. Thuật ngữ kỹ thuật
> (RFM, DBSCAN, FE-01, EPIC, ADR, …) giữ nguyên tiếng Anh theo quy ước ngành. Code,
> identifier và file path giữ tiếng Anh.

Dự án nghiên cứu **phân khúc khách hàng bằng học máy không giám sát**, áp dụng trên 7 bộ dữ liệu
giao dịch bán lẻ (UCI Online Retail/II, Synthetic, Olist, REES46, Amazon, VN Marketplace), kèm một
**hệ thống thông tin** hoàn chỉnh (FastAPI + React dashboard) để nạp dữ liệu, chạy phân cụm và xem
kết quả.

> **Trước khi làm bất kỳ việc gì trong repo**, đọc **[`AGENTS.md`](./AGENTS.md)** từ đầu đến cuối.
> AGENTS.md là tài liệu **quy tắc bắt buộc** cho mọi contributor (kể cả AI agent); README này chỉ
> là tài liệu định hướng.

---

## Mục lục

1. [Giới thiệu](#1-giới-thiệu)
2. [Kiến trúc hệ thống](#2-kiến-trúc-hệ-thống)
3. [Cài đặt & chạy](#3-cài-đặt--chạy)
   - [Cách 1 — Demo nhanh bằng Docker Compose (khuyên dùng)](#cách-1--demo-nhanh-bằng-docker-compose-khuyên-dùng)
   - [Cách 2 — Chạy Local cho Dev/Researcher (Python + Node)](#cách-2--chạy-local-cho-devresearcher-python--node)
   - [Cách 3 — Tái tạo số liệu bài báo](#cách-3--tái-tạo-số-liệu-bài-báo)
4. [Xử lý sự cố thường gặp](#4-xử-lý-sự-cố-thường-gặp-troubleshooting)
5. [Điều hướng tài liệu báo cáo](#5-điều-hướng-tài-liệu-báo-cáo)
6. [Cấu trúc Repository](#6-cấu-trúc-repository)
7. [Phạm vi thuật toán](#7-phạm-vi-thuật-toán)
8. [Test, lint, format](#8-test-lint-format)
9. [Quy tắc bảo mật dữ liệu và Git](#9-quy-tắc-bảo-mật-dữ-liệu-và-git)
10. [Quy trình đóng góp](#10-quy-trình-đóng-góp)
11. [Giấy phép](#11-giấy-phép)

---

## 1. Giới thiệu

Đây là dự án nghiên cứu **có tính tái lập (reproducible)** và **khóa methodology**: mọi bước
pipeline đều được tài liệu hóa, mọi thí nghiệm được ghi log, mọi quyết định methodology được lưu
thành ADR trong [`docs/decisions/`](./docs/decisions/).

| Hạng mục | Giá trị |
| --- | --- |
| Unit of analysis | Khách hàng (`CustomerID`) |
| Feature space | R¹⁴ — RFM Extended (RFM + 11 behavioural features) |
| Thuật toán benchmark | 5: K-Means, Agglomerative, DBSCAN, GMM, Fuzzy C-Means ([ADR-0003](./docs/decisions/0003-algorithm-scope.md)) |
| Datasets | 7 bộ: Online Retail, Online Retail II, Synthetic, Olist, REES46, Amazon, VN Marketplace |
| Research questions | RQ1 (thuật toán), RQ2 (preprocessing), RQ3 (stability) |
| Kết quả đo | `reports/paper_tables/` → tổng hợp ở `docs/report_pack/06_assets/metrics_raw_for_plotting.md` |
| Phiên bản | **v2.0.0** (Enterprise & Paper-ready) — xem [`CHANGELOG.md`](./CHANGELOG.md): export CSV/XLSX, compare runs, audit logs, CI, hardening figures, paper outline |

**Dự án này KHÔNG phải:** cuộc thi tìm model thắng cuộc. Không thuật toán nào được gọi là
"best"/"winner"/"optimal" cho đến khi evaluation framework chạy xong và được duyệt
(AGENTS.md §2.5).

---

## 2. Kiến trúc hệ thống

Hệ thống gồm **hai lớp**: (a) lớp nghiên cứu ML thuần Python trong `src/`, (b) lớp thông tin
(API + dashboard) bọc quanh nó.

```mermaid
flowchart LR
    U([Người dùng: admin / marketer]) --> FE

    subgraph FE["Frontend · React + Vite (dev) / Nginx (Docker)"]
        FE1["Upload & Run tab"]
        FE2["Results tab · bảng metric, biểu đồ, phân khúc"]
        FE3["Ingestion tab · lịch thu thập dữ liệu"]
    end

    FE -->|"REST /api · JWT Bearer"| BE

    subgraph BE["Backend · FastAPI (RBAC: ADMIN / MARKETER)"]
        BE1["/api/auth · /api/datasets · /api/jobs · /api/results · /api/ingestion"]
        BE2["Job manager · thread pool"]
        BE3["SchemaMapper · upload → Parquet"]
    end

    BE -->|"SQLAlchemy + Alembic"| DB[("PostgreSQL<br/>users · datasets · jobs · runs<br/>metrics · segments · campaigns")]
    BE -->|"đọc/ghi artefact"| FS[("File store<br/>Parquet lake · uploaded data<br/>result JSON (SHA-256)")]

    BE -->|"gọi trực tiếp"| ML

    subgraph ML["ML Core · src/customer_segmentation/"]
        ML1["preprocessing · features · transformation"]
        ML2["clustering · 5 thuật toán"]
        ML3["evaluation · internal metrics, ARI/AMI"]
        ML4["benchmark · 5 × N dataset"]
        ML5["marketing engine · segment → campaign → budget → KPI"]
    end

    RAW[("data/raw/<br/>7 bộ dữ liệu gốc")] -.->|"offline benchmark"| ML
    ML --> REP[("reports/<br/>bảng CSV/MD/TeX · hình PDF/SVG/PNG")]
```

- **Frontend** (`frontend/`): React 18 + Vite; dev proxy `/api` → `127.0.0.1:8000`; Docker dùng Nginx.
- **Backend** (`backend/app/`): FastAPI, JWT auth, phân quyền `ADMIN` (ghi) / `MARKETER` (chỉ đọc).
- **Database**: PostgreSQL 16 (Docker) hoặc SQLite (`backend/var/app.db`, local mặc định).
- **ML Core** (`src/customer_segmentation/`): logic nghiên cứu tái sử dụng, không phụ thuộc web.

---

## 3. Cài đặt & chạy

Một repo, ba kịch bản sử dụng. Chọn theo nhu cầu:

| Bạn muốn… | Chọn cách |
| --- | --- |
| Xem nhanh toàn hệ thống (UI + API + DB) | **Cách 1** — Docker Compose |
| Sửa code backend/frontend hoặc nghiên cứu ML | **Cách 2** — Local |
| Tái tạo bảng/hình số liệu cho bài báo | **Cách 3** — Benchmark scripts |

### Yêu cầu chung

| Kịch bản | Yêu cầu |
| --- | --- |
| Cách 1 | Docker Engine 24+ và Docker Compose v2 (`docker compose version`) |
| Cách 2 | Python 3.11+ (`3.12` cũng hỗ trợ), Node.js 18+ / npm, (tuỳ chọn) PostgreSQL 16 |
| Cách 3 | Python 3.11+ và dữ liệu thô đặt đúng `data/raw/` (§3.3) |

---

### Cách 1 — Demo nhanh bằng Docker Compose (khuyên dùng)

Dựng **PostgreSQL + FastAPI backend + React (Nginx)** chỉ với vài lệnh.

**Bước 1. Chuẩn bị môi trường**

```bash
git clone <repo-url> customer-segmentation-ml
cd customer-segmentation-ml
cp .env.example .env      # Docker Compose đọc file này tự động
```

Sửa `.env` nếu cần (mặc định đủ dùng cho demo). Các biến chính:

| Biến | Mặc định | Ý nghĩa |
| --- | --- | --- |
| `CS_JWT_SECRET` | `change-me-in-production` | Khoá ký JWT — **đổi khi triển khai thật** |
| `CS_ADMIN_PASSWORD` / `CS_MARKETER_PASSWORD` | `admin123` / `marketer123` | Mật khẩu tài khoản demo seed |
| `CS_MAX_UPLOAD_MB` | `256` | Giới hạn dung lượng upload |
| `CS_DATABASE_URL` | `postgresql+psycopg://cs_user:cs_password@db:5432/customer_segmentation` | DB cho backend container |

**Bước 2. Build & chạy**

```bash
docker compose up --build
```

Lần đầu mất vài phút (build image Python + Node). Container backend tự động:
chờ `db` healthy → `alembic upgrade head` → `python -m backend.app.seed` (idempotent) → `uvicorn`.

**Bước 3. Kiểm tra healthcheck**

```bash
curl -fsS http://localhost:8000/api/health      # → {"status":"ok", ...}
docker compose ps                              # db / backend / frontend đều healthy / running
```

**Bước 4. Truy cập**

| Dịch vụ | URL |
| --- | --- |
| Dashboard (React qua Nginx) | http://localhost:8080 |
| API + Swagger UI | http://localhost:8000/docs |
| PostgreSQL | `localhost:5432` (user `cs_user`) |

**Bước 5. Đăng nhập tài khoản demo**

| Tài khoản | Mật khẩu (dev) | Vai trò | Quyền |
| --- | --- | --- | --- |
| `admin` | `admin123` | `ADMIN` | Upload/xoá dataset, chạy job, bật/tắt ingestion, xem kết quả |
| `marketer` | `marketer123` | `MARKETER` | Chỉ đọc: dataset, kết quả run, metrics, marketing brief (thao tác ghi → `403`) |

Đăng nhập qua UI tại http://localhost:8080, hoặc qua API:

```bash
curl -X POST http://localhost:8000/api/auth/login/json \
  -H "Content-Type: application/json" \
  -d '{"username": "admin", "password": "admin123"}'
# → {"access_token": "...", "user": {"username": "admin", "role": "admin"}}
```

Dừng hệ thống: `Ctrl+C`, sau đó `docker compose down` (thêm `-v` nếu muốn xoá luôn volume DB).

---

### Cách 2 — Chạy Local cho Dev/Researcher (Python + Node)

Phù hợp khi sửa code hoặc muốn debug trực tiếp. Không cần Docker (mặc định dùng SQLite).

**Bước 1. Tạo môi trường ảo và cài dependencies**

```bash
python3.11 -m venv .venv          # hoặc python3.12
source .venv/bin/activate
python -m pip install --upgrade pip
pip install -r requirements.txt
pip install -e .                 # cài package src/customer_segmentation (editable)
pip install -e ".[dev]"         # pytest, pytest-cov, ruff, black
pip install -e ".[api]"         # FastAPI, SQLAlchemy, Alembic, PyJWT, psycopg (cho backend)
```

**Bước 2. Migrate database + seed demo data**

```bash
# Mặc định SQLite tại backend/var/app.db (không cần cài PostgreSQL).
alembic upgrade head
python -m backend.app.seed
```

Muốn dùng PostgreSQL local thay SQLite:

```bash
export CS_DATABASE_URL="postgresql+psycopg://cs_user:cs_password@localhost:5432/customer_segmentation"
alembic upgrade head && python -m backend.app.seed
```

Seed tạo 2 user demo và (nếu có) import 35 dòng benchmark từ
`reports/paper_tables/benchmark_all_datasets.csv` để dashboard có kết quả thật ngay.

**Bước 3. Chạy backend (terminal 1)**

```bash
uvicorn backend.app.main:app --reload --host 127.0.0.1 --port 8000
# Swagger: http://127.0.0.1:8000/docs
```

**Bước 4. Chạy frontend (terminal 2)**

```bash
cd frontend
npm install
npm run dev        # http://localhost:5173, proxy /api → 127.0.0.1:8000
```

Đăng nhập bằng `admin` / `admin123` hoặc `marketer` / `marketer123`.

**Bước 5. Chạy test**

```bash
pytest -q              # Python (chạy được không cần raw data)
cd frontend && npm test  # component tests (vitest)
```

---

### Cách 3 — Tái tạo số liệu bài báo

Chạy lại benchmark 5 thuật toán × 7 dataset và xuất bảng/hình. **Cần dữ liệu thô đặt đúng chỗ.**

**Bước 1. Đặt dữ liệu vào `data/raw/`** (toàn bộ `data/` đã git-ignored, không commit):

| Dataset | Đường dẫn kỳ vọng |
| --- | --- |
| Online Retail (primary) | `data/raw/primary/Online Retail.xlsx` |
| Online Retail II (backup) | `data/raw/backup/online_retail_II.xlsx` |
| Olist | `data/raw/olist/*.csv` |
| REES46 | `data/raw/rees46/2019-Nov.csv` |
| Amazon | `data/raw/amazon/Amazon.csv` |
| VN Marketplace | `data/raw/synthetic_vn/vn_marketplace_orders.parquet` |
| Synthetic | `data/raw/external/synthetic_ecommerce.csv` |

**Bước 2. Chạy benchmark (mất ~15–20 phút cho 7 dataset trên máy thường)**

```bash
.venv/bin/python scripts/run_cross_dataset_benchmark.py --help
.venv/bin/python scripts/run_cross_dataset_benchmark.py            # tất cả
.venv/bin/python scripts/run_cross_dataset_benchmark.py --dataset synthetic=30000 --no-figures  # thử nhanh
```

Output: `reports/paper_tables/*.{csv,md,tex}` và `reports/paper_figures/*.{pdf,svg,png}`.

**Bước 3. Xuất lại các hình đơn lẻ** (nhẹ, không chạy lại thuật toán):

```bash
.venv/bin/python scripts/export_individual_figures.py
# → docs/report_pack/06_assets/figures/individual/*.{png,pdf,svg}
# 4 hình hardening v2.0 (cluster size, ablation C7, DBSCAN tuning, multi-seed)
.venv/bin/python scripts/export_hardening_figures.py
```

**Bước 4. Đồng bộ vào bộ hồ sơ báo cáo**

```bash
cp reports/paper_tables/* docs/report_pack/06_assets/tables/
cp reports/paper_figures/* docs/report_pack/06_assets/figures/
.venv/bin/python scripts/export_individual_figures.py
```

> Bảng số liệu thô tổng hợp sẵn ở
> [`docs/report_pack/06_assets/metrics_raw_for_plotting.md`](./docs/report_pack/06_assets/metrics_raw_for_plotting.md)
> (+ `.csv`) để tự vẽ lại mọi hình mà không cần chạy lại pipeline.

---

## Reproducibility (ICISN 2027)

Để tái tạo kết quả trong bài ICISN 2027 từ bản phát hành được gắn tag:

```bash
git checkout v2.0.0
python3.11 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
pip install -r requirements.txt
pip install -e ".[dev,api]"
```

Chạy lại benchmark chính, kiểm định thống kê và độ nhạy `k`:

```bash
python scripts/run_cross_dataset_benchmark.py
python scripts/run_statistical_validation.py
python scripts/run_k_sensitivity_validation.py
```

Các dataset **Synthetic** và **VN Marketplace** do tác giả sinh bằng script có seed;
không cần tải từ nguồn ngoài. Online Retail, Online Retail II, Olist, REES46 và Amazon
là dataset bên ngoài, phải tuân thủ điều khoản bản quyền của từng nguồn; không commit
dữ liệu thô vào Git. Xem chi tiết tại
[`docs/data_dictionary/dataset_provenance.md`](./docs/data_dictionary/dataset_provenance.md).

---

## 4. Xử lý sự cố thường gặp (Troubleshooting)

| Triệu chứng | Nguyên nhân thường gặp | Cách khắc phục |
| --- | --- | --- |
| `Error starting userland proxy: listen tcp :8000: bind: address already in use` | Port 8000 đã bị tiến trình khác dùng | `lsof -i :8000` (hoặc `ss -ltnp \| grep 8000`) → kill tiến trình, hoặc đổi `"127.0.0.1:8001:8000"` trong `docker-compose.yml` / `--port 8001`. |
| Port `8080` bị chiếm (Jenkins, Tomcat, proxy khác) | Dịch vụ khác đang nghe 8080 | Đổi mapping `"8090:80"` trong `docker-compose.yml` rồi mở http://localhost:8090 |
| Port `5432` bị chiếm (đã có PostgreSQL local) | PostgreSQL sẵn trên máy | `docker compose stop db` và dùng DB local qua `CS_DATABASE_URL`, hoặc đổi `"5433:5432"` |
| `Cannot connect to the Docker daemon` | Docker daemon chưa chạy | `sudo systemctl start docker` (Linux), hoặc mở Docker Desktop (macOS/Windows) |
| `FileNotFoundError: ... Online Retail.xlsx` / benchmark báo thiếu dataset | Chưa đặt dữ liệu thô | Xem bảng đường dẫn §3.3 Bước 1; kiểm tra tên file có khoảng trắng: `'Online Retail.xlsx'` |
| Upload lỗi `400` | Sai định dạng / thiếu `column_mapping` | Chấp nhận CSV/XLSX/Parquet/JSON; gửi kèm JSON `column_mapping` (xem `configs/schema_mapping_example.yaml`) |
| Upload lỗi `413` | File vượt `CS_MAX_UPLOAD_MB` | Tăng biến trong `.env` rồi restart backend |
| API trả `401 Unauthorized` | Thiếu / hết hạn JWT | Đăng nhập lại; header `Authorization: Bearer <token>`; token mặc định sống 720 phút (`CS_JWT_EXPIRE_MINUTES`) |
| API trả `403 Forbidden` | Đăng nhập bằng `marketer` nhưng làm thao tác ghi | Dùng `admin`, hoặc chỉ thực hiện thao tác đọc |
| Frontend gọi API lỗi CORS | Backend chưa cho phép origin | Thêm origin vào `CS_CORS_ORIGINS` (vd. `http://localhost:5173`) rồi restart |
| Job kẹt `QUEUED` | Hết worker / job lỗi | Kiểm tra `CS_JOB_WORKERS`, xem log backend và trạng thái `GET /api/jobs/{job_id}` |
| `pytest` lỗi import `customer_segmentation` | Chưa `pip install -e .` | Chạy lại trong `.venv`: `pip install -e ".[dev]"` |

---

## 5. Điều hướng tài liệu báo cáo

Bộ hồ sơ báo cáo đầy đủ nằm ở **[`docs/report_pack/`](./docs/report_pack/README.md)**.

| Bạn cần… | Mở |
| --- | --- |
| Bộ hồ sơ báo cáo (mục lục gốc) | [`docs/report_pack/README.md`](./docs/report_pack/README.md) |
| User stories (21 stories, 7 epic) | [`01_user_stories/user_stories.md`](./docs/report_pack/01_user_stories/user_stories.md) |
| SRS (IEEE 830, FR/NFR + traceability) | [`02_srs/srs.md`](./docs/report_pack/02_srs/srs.md) |
| SDD (kiến trúc 3 tầng, ERD, API) | [`03_sdd/sdd.md`](./docs/report_pack/03_sdd/sdd.md) · [ERD](./docs/report_pack/03_sdd/erd_database.md) |
| STD testing (white/black/E2E/perf) | [`04_std_testing/std_overview.md`](./docs/report_pack/04_std_testing/std_overview.md) |
| POC experiments (7 dataset, benchmark, marketing) | [`05_poc_experiments/poc_summary.md`](./docs/report_pack/05_poc_experiments/poc_summary.md) |
| **Số liệu thô để tự vẽ hình** | [`06_assets/metrics_raw_for_plotting.md`](./docs/report_pack/06_assets/metrics_raw_for_plotting.md) · [`.csv`](./docs/report_pack/06_assets/metrics_raw_for_plotting.csv) |
| **Hình đơn lẻ** (chỉ mục + 11 hình) | [`06_assets/figures/individual/`](./docs/report_pack/06_assets/figures/individual/README.md) |
| **Dàn ý bài báo quốc tế (VI)** | [`05_poc_experiments/paper_draft_outline_vi.md`](./docs/report_pack/05_poc_experiments/paper_draft_outline_vi.md) |
| **Lịch sử phiên bản** | [`CHANGELOG.md`](./CHANGELOG.md) |
| Bảng LaTeX cho bài báo | [`06_assets/tables/`](./docs/report_pack/06_assets/tables/) |
| Kiến trúc dữ liệu | [`docs/architecture/`](./docs/architecture/) |
| Output nghiên cứu sinh ra | [`reports/`](./reports/) (git-ignored) |

Tài liệu methodology & quyết định: [`docs/methodology/`](./docs/methodology/),
[`docs/decisions/`](./docs/decisions/), [`docs/evaluation/`](./docs/evaluation/),
[`docs/experiment_logs/`](./docs/experiment_logs/).

---

## 6. Cấu trúc Repository

```text
customer-segmentation-ml/
├── README.md                 ← file này
├── AGENTS.md                 ← quy tắc bắt buộc cho contributor (ĐỌC TRƯỚC)
├── LICENSE                   ← MIT
├── .env.example              ← biến môi trường cho Docker Compose
├── docker-compose.yml        ← db (PostgreSQL 16) + backend + frontend
├── alembic.ini
├── requirements.txt · pyproject.toml · conftest.py
│
├── configs/                  ← YAML config (datasets, features, clustering, experiments)
├── data/                     ← dữ liệu (git-ignored, chỉ .gitkeep tracked)
│   ├── raw/{primary,backup,olist,rees46,amazon,synthetic_vn}/ + external/
│   ├── interim/ · processed/ · external/ · prototype/
├── docs/                     ← tài liệu tracked
│   ├── methodology/ · data_dictionary/ · decisions/ (ADR) · experiment_logs/
│   ├── research/ · evaluation/ · architecture/ · system/ · testing/
│   └── report_pack/          ← bộ hồ sơ báo cáo (xem §5)
├── notebooks/                ← exploratory notebooks theo stage
├── src/customer_segmentation/ ← ML core (preprocessing, features, clustering, benchmark, marketing, ingestion…)
├── backend/                  ← FastAPI REST API + Alembic + seed
├── frontend/                 ← React + Vite dashboard
├── scripts/                  ← CLI entry points (run_*.py, export_individual_figures.py)
├── tests/                    ← pytest (+ backend/, integration/, e2e/)
├── archive/                  ← script/report legacy đã retire (không dùng nữa)
└── reports/                  ← output sinh ra (git-ignored)
```

---

## 7. Phạm vi thuật toán

5 thuật toán được benchmark (theo [ADR-0003](./docs/decisions/0003-algorithm-scope.md)):

| # | Thuật toán | Loại | Random seed |
| - | --- | --- | --- |
| 1 | **K-Means** | Hard centroid-based | Có (`init`) |
| 2 | **Agglomerative** | Hierarchical, Ward linkage | Không (deterministic) |
| 3 | **DBSCAN** | Density-based; noise = `-1` | Không (deterministic) |
| 4 | **GMM** | Probabilistic, soft membership | Có (EM init) |
| 5 | **Fuzzy C-Means** | Soft/fuzzy, Bezdek update | Có (Dirichlet init) |

**K-Medoids là OUT OF SCOPE** trong giai đoạn này (bổ sung cần ADR mới). Thứ tự tham khảo khi chọn:
**Silhouette → Davies-Bouldin → Calinski-Harabasz**; trạng thái lựa chọn là `WORKING_SELECTED`,
**không phải final approved**.

---

## 8. Test, lint, format

```bash
pytest -q                                          # toàn bộ test (không cần raw data)
pytest --cov=customer_segmentation --cov-report=term-missing
pytest tests/test_export_individual_figures.py -v   # test một file

ruff check .          # lint
black --check .       # format check (sửa: black .)
```

Frontend: `cd frontend && npm test` (vitest).

---

## 9. Quy tắc bảo mật dữ liệu và Git

> Quy tắc đầy đủ: **[`AGENTS.md`](./AGENTS.md)** §2.11, §2.12, §6.

1. **Không bao giờ** commit raw/interim/processed/external data — `data/**` đã git-ignored.
2. **Không bao giờ** commit generated reports/figures — `reports/**` đã git-ignored.
3. **Không bao giờ** commit dataset chính `data/raw/primary/Online Retail.xlsx`; đổi tên/di chuyển cần ADR.
4. **Không bao giờ** bịa data, kết quả, tham khảo hoặc methodology.
5. **Không bao giờ** gọi thuật toán/feature là "best"/"winner"/"optimal" trước khi evaluation được duyệt.
6. **Luôn** ghi quyết định methodology/engineering vào `docs/decisions/` (ADR).
7. **Luôn** ghi experiment run vào `docs/experiment_logs/`.
8. **Không** commit `.env` (đã git-ignored) — chỉ commit `.env.example`.

---

## 10. Quy trình đóng góp

> Quy trình đầy đủ: **[`AGENTS.md`](./AGENTS.md)** §4.

1. Xác nhận task ID (vd. `FE-04`, `EXP-02`, `EVA-02`).
2. Tạo branch: `git checkout -b <task-id>/<short-name>` (vd. `fe05/add-diversity-features`).
3. Chỉ implement đúng scope; không tự "cải thiện methodology" — báo cáo thay vì tự sửa.
4. Thêm/cập nhật test trong `tests/`.
5. Cập nhật `docs/` khi thay đổi methodology/config/data dictionary.
6. Chạy `ruff check .`, `black --check .`, `pytest` ở local.
7. Nếu có quyết định methodology, **viết ADR trước khi mở PR**.
8. Mở PR dùng [`.github/PULL_REQUEST_TEMPLATE.md`](./.github/PULL_REQUEST_TEMPLATE.md).
9. **Chờ human review. Không tự merge.**

---

## 11. Giấy phép

MIT License — xem [`LICENSE`](./LICENSE).
