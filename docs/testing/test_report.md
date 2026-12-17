# Báo cáo kiểm thử hệ thống (Phase 3)

> Hệ thống: Customer Segmentation ML + web dashboard (FastAPI / PostgreSQL / React)
> Ngày chạy: 2026-12-17 · Môi trường: Linux 7.0.0-48-generic, Python 3.14.4, Node (Vite)
> Người thực hiện: Lead QA/Automation Engineer & Performance Specialist (AI agent)

## 1. Tóm tắt kết quả

| Tầng kiểm thử | Số test | Pass | Fail | Ghi chú |
| --- | --- | --- | --- | --- |
| Hộp trắng (coverage) | 71 câu lệnh đo trên 5 module lõi | 71 | 0 | 93% coverage backend, 89–100% module lõi |
| Hộp đen (edge cases) | 17 | 17 | 0 | `tests/backend/test_blackbox_edge_cases.py` |
| E2E Playwright (UI) | 3 luồng | 3 | 0 | Admin / Marketer / Login, 4 screenshots |
| Hiệu năng / load smoke | 2 phép đo | 2 | 0 | API latency + pipeline 39,774 dòng |
| **Toàn bộ regression suite** | **3717** | **3716** | **0** | 1 skip có chủ đích (AC 38b, opt-in) |

Không còn test fail. Hai lỗi thật được phát hiện trong Phase 3 và đã khắc phục (mục 5).

## 2. Môi trường chạy

- Backend: FastAPI + SQLAlchemy 2.0, DB SQLite tạm cho test (PostgreSQL cho Docker Compose).
- Frontend: React + Recharts, phục vụ bằng `vite preview` (port 4173).
- Browser: Chromium headless qua Playwright 1.66 (Python binding, cài trong `.venv`).
- Dữ liệu: 7 dataset benchmark đã seed (amazon, olist, online_retail, online_retail_ii, rees46, synthetic, vn_marketplace).

## 3. Kiểm thử hộp trắng (coverage)

Lệnh:

```
.venv/bin/python -m pytest tests/test_schema_mapper.py tests/test_dbscan_tuning.py \
  tests/test_marketing_engine.py tests/backend \
  --cov=src/customer_segmentation --cov=backend/app/auth --cov=backend/app/db \
  --cov-report=term-missing
```

| Module lõi | Statements | Miss | Coverage |
| --- | --- | --- | --- |
| `data/schema_mapper.py` | 112 | 3 | **97%** |
| `clustering/dbscan_tuning.py` | 123 | 13 | **89%** |
| `marketing/engine.py` | 160 | 5 | **97%** |
| `backend/app/auth/__init__.py` | 47 | 3 | **94%** |
| `backend/app/auth/router.py` | 43 | 0 | **100%** |
| `backend/app/db/models.py` | 113 | 7 | **94%** |
| `backend/app/db/repository.py` | 58 | 6 | **90%** |
| `backend/app/db/session.py` | 50 | 6 | **88%** |

Tổng riêng web tier (`auth` + `db`): **93%** (319 statements, 22 miss).

Dòng chưa phủ chủ yếu là nhánh phòng thủ: file/DB lỗi khi ghi, nhánh `except` của session, các callback ORM không gọi tới. `dbscan_tuning` thấp hơn vì các nhánh chọn `eps` khi dữ liệu toàn noise.

## 4. Kiểm thử hộp đen (edge cases)

File: `tests/backend/test_blackbox_edge_cases.py` (chạy bằng `pytest tests/backend`).

### 4.1 Ma trận test cases

| ID | Loại | Kịch bản | Input | Kỳ vọng | Thực tế | Trạng thái |
| --- | --- | --- | --- | --- | --- | --- |
| BB-01 | Hộp đen | Upload file rỗng | `empty.csv` (0 byte) | 400 + "empty upload" | 400 `empty upload` | PASS |
| BB-02 | Hộp đen | Upload sai định dạng | `notes.txt` | 422 nêu định dạng hỗ trợ | 422 `unsupported file type '.txt'` | PASS |
| BB-03 | Hộp đen | File hỏng, không parse được | `broken.parquet` (bytes rác) | 422, server không crash | 422 `failed to parse`, `/api/health` vẫn 200 | PASS |
| BB-04 | Hộp đen | `column_mapping` không phải JSON | `"{not-json"` | 422 | 422 | PASS |
| BB-05 | Hộp đen | Mapping trỏ cột không tồn tại | `{"CustomerID": "does_not_exist"}` | 400 rõ ràng | 400 `schema mapping failed` | PASS |
| BB-06 | Hộp đen | Thiếu cột bắt buộc | `foo,bar` | 400, không lưu dataset | 400, danh sách dataset rỗng | PASS |
| BB-07 | Hộp đen | Chỉ có `amount`, không có price | order/sku/units/date/amount/buyer | 200, UnitPrice được suy ra | 200, `mapping_source=alias` | PASS |
| BB-08 | Hộp đen | Dữ liệu bẩn: SL âm, giá 0, thiếu customer_id | 300 dòng (100 return, 100 free, 50 thiếu ID) | Job SUCCEEDED, metrics hữu hạn (không NaN/inf) | SUCCEEDED, 0 NaN/inf, có segments | PASS |
| BB-09 | Hộp đen | Chạy lại cùng dataset (idempotency) | 2 job liên tiếp | 2 run khác nhau, không nhân đôi metric | 2 `run_id` khác nhau, đúng 1 metric/run | PASS |
| BB-10 | Hộp đen | Ingestion 2 lần cùng batch | cùng file trong inbox | Lần 2 không tạo batch mới | `batches == 1` cả hai lần (SHA-256 dedupe) | PASS |
| BB-11 | Hộp đen | Token giả (sai secret) | JWT ký bằng secret khác | 401 | 401 | PASS |
| BB-12 | Hộp đen | Token hết hạn | `exp` trong quá khứ | 401 | 401 | PASS |
| BB-13 | Hộp đen | Token của user không còn tồn tại | `sub=ghost` | 401 | 401 | PASS |
| BB-14 | Hộp đen | Marketer thực hiện thao tác quản trị | upload / delete / run / ingestion | Cả 4 đều 403 | `[403, 403, 403, 403]` | PASS |
| BB-15 | Hộp đen | Marketer đọc dữ liệu | 4 endpoint GET | 200 | 200 cả 4 | PASS |
| BB-16 | Hộp đen | Không có CustomerID nào | bỏ hẳn cột CustomerID | Job FAILED với thông báo nêu `CustomerID` | FAILED: "…unmapped CustomerID…" | PASS |
| BB-17 | Hộp đen | 2 job đồng thời trên 2 dataset | ThreadPool 2 worker | Cả hai SUCCEEDED, 2 `run_id` khác nhau, không ghi đè | 2 run riêng, kết quả đúng từng dataset | PASS |

Frontend unit tests (`npm test`): 6/6 pass (2 file).

## 5. Lỗi phát hiện trong quá trình chạy thật và cách khắc phục

| # | Lỗi | Mức độ | Nguyên nhân | Khắc phục | Trạng thái |
| --- | --- | --- | --- | --- | --- |
| BUG-01 | File không map được schema vẫn được lưu (HTTP 200) | Cao | `persist_dataset` gọi `SchemaMapper.map_dataframe(..., strict=False)` | Chuyển sang `strict=True`; API trả `400 schema mapping failed` | Đã sửa |
| BUG-02 | Job crash với thông báo khó hiểu khi không có CustomerID | Trung bình | `run_benchmark` chạy trước khi kiểm tra customer attribution → lỗi NaN sâu trong bước transformation | Kiểm tra `CustomerID` thiếu/toàn NA ở đầu `build_result_payload`, báo lỗi rõ ràng | Đã sửa |
| BUG-03 | E2E chờ badge `.job` bị unmount khi UI đã chuyển sang Results | Thấp (test flake) | Race giữa polling status và điều hướng tab | Chờ heading kết quả thay vì badge job | Đã sửa (test) |

Lưu ý: BUG-03 là flake của test, không phải lỗi ứng dụng. Hai lỗi đầu là hành vi thật của hệ thống, đã được chứng minh bằng test hồi quy.

## 6. E2E UI (Playwright)

Lệnh:

```
CS_E2E=1 CS_E2E_BASE_URL=http://127.0.0.1:4173 pytest tests/e2e -m e2e
```

| ID | Luồng | Kịch bản | Kỳ vọng | Trạng thái |
| --- | --- | --- | --- | --- |
| E2E-01 | Login | Mở trang, kiểm tra form và gợi ý demo | Form hiển thị, có `admin / admin123` | PASS |
| E2E-02 | Admin | Đăng nhập → badge ADMIN → ≥7 dataset → tab Results/Ingestion → upload file ngoại schema → Run → kết quả | Recharts + bảng metric + segment render, không console error | PASS |
| E2E-03 | Marketer | Đăng nhập → badge MARKETER → nút quản trị bị khóa → Ingestion toggle disabled → Results vẫn xem được → Logout | Nút Run/Upload/Enable/Disable disabled, Results đọc đầy đủ | PASS |

Screenshots lưu tại `docs/testing/screenshots/`:

- `01_login.png` — trang đăng nhập
- `02_results_admin.png` — dashboard kết quả (admin, Recharts + bảng + phân khúc)
- `03_ingestion_admin.png` — tab Ingestion (admin, nút điều khiển enabled)
- `04_marketer_readonly.png` — chế độ read-only của marketer

## 7. Hiệu năng / load smoke

Kịch bản: `scripts/run_load_smoke.py` (in-process TestClient, tái lập được). Kết quả JSON: `reports/testing/load_smoke.json`.

### 7.1 Độ trễ endpoint đọc (200 lần gọi tuần tự + burst 40 request, 8 luồng)

| Endpoint | mean | p95 | max | burst 40 req |
| --- | --- | --- | --- | --- |
| `GET /api/datasets` | 2.96 ms | 3.54 ms | 38.17 ms | 0.117 s |
| `GET /api/results` | 2.90 ms | 3.20 ms | 4.16 ms | 0.114 s |

`max` 38 ms của `/api/datasets` là lần gọi đầu (khởi tạo kết nối); p95 dưới 4 ms.

### 7.2 Upload + phân cụm file ngoại schema lớn

| Chỉ số | Giá trị |
| --- | --- |
| Số dòng | **39,774** (≥ 30,000) |
| Thời gian upload | 0.08 s |
| Thời gian pipeline (5 thuật toán, k=2..5, có stability) | **22.42 s** |
| Peak RSS của tiến trình | **683.1 MB** |
| Số thuật toán / phân khúc | 5 / 3 (k chọn = 3) |

Peak memory đo bằng `ru_maxrss` (high-water mark của kernel) vì tracemalloc không phản ánh đúng các cấp phát native của numpy/pandas/scikit-learn.

## 8. Cách tái lập

```bash
# Hộp trắng / hộp đen
.venv/bin/python -m pytest tests/backend -q

# E2E (cần BE :8000 seeded + FE preview :4173)
CS_E2E=1 CS_E2E_BASE_URL=http://127.0.0.1:4173 .venv/bin/python -m pytest tests/e2e -m e2e -q

# Hiệu năng
PYTHONPATH=. .venv/bin/python scripts/run_load_smoke.py --out reports/testing/load_smoke.json
```

## 9. Hạn chế và điểm chưa làm

- E2E chạy trên SQLite in-process + `vite preview` thay vì `docker compose` để Playwright truy cập được trong sandbox; stack Docker Compose đã được xác minh ở Phase 2.
- Ingestion được test qua scheduler file-based (`watch_folder`), chưa test connector mạng thật.
- Load test là smoke (200 request, burst 40), không phải soak test nhiều giờ.
- Coverage cho `dbscan_tuning` (89%) còn thấp ở các nhánh chọn `eps` khi toàn noise.
- Repo-wide `ruff check .` còn 217 lỗi **có từ trước** ở các file ngoài phạm vi Phase 3 (ví dụ `tests/test_ingestion.py` B017). Toàn bộ file Phase 3 tạo/sửa (`backend/app/{datasets,main,pipeline,seed}.py`, `tests/backend/test_blackbox_edge_cases.py`, `tests/e2e/test_user_flows.py`, `scripts/run_load_smoke.py`) đều sạch ruff và black.
