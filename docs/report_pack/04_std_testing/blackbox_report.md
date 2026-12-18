# STD-02 · Báo cáo Kiểm thử Hộp đen (Black-box Testing)

> **Dự án:** Customer Segmentation ML · Phase C · STD
> **Ngày lập:** 2026-12-17 · **Cập nhật Phase E2:** 2026-12-18 · **Cập nhật v2.0:** 2026-12-18 · **Nguồn:** `tests/backend/test_blackbox_edge_cases.py` + `tests/backend/test_e2_edge_cases.py` + `tests/backend/test_v2_features.py` (**62 test trong `tests/backend`**), `docs/testing/test_report.md`

---

## 1. Kiểm thử hộp đen là gì và tại sao dùng ở đây

**Bản chất.** Kiểm thử hộp đen (*behavioral / specification-based testing*) coi hệ thống như một hộp kín: người kiểm thử **chỉ** dùng giao diện công khai (HTTP endpoints `/api/...`) và **không** đọc mã nguồn bên trong để thiết kế test. Test được suy ra từ **đặc tả** (SRS, hợp đồng API), từ **kinh nghiệm lỗi** (dữ liệu bẩn, tấn công), và từ **mô hình đầu vào** (phân lớp tương đương).

**Tại sao bắt buộc với hệ này?** API FastAPI là *hợp đồng* giữa web tier và cả thế giới bên ngoài (dashboard, script benchmark, scheduler). Hộp đen kiểm đúng điều mà người dùng và hệ thống khác quan tâm: **mã HTTP, dữ liệu trả về, ranh giới quyền, tính bền với đầu vào xấu** — độc lập với cách cài đặt bên trong. Nó cũng là lớp bù đắp cho phần "nhánh lỗi hiếm" mà hộp trắng để thiếu.

**Không cần biết bên trong, chỉ cần biết:** đầu vào hợp lệ/không hợp lệ trông thế nào, và hệ thống *phải* phản ứng ra sao theo đặc tả.

---

## 2. Kỹ thuật thiết kế test case

### 2.1 Phân lớp tương đương (Equivalence Partitioning)

Chia miền đầu vào thành các lớp mà *theo đặc tả* hệ thống xử lý giống nhau; chỉ cần 1 đại diện mỗi lớp.

| Biến đầu vào | Lớp hợp lệ | Lớp không hợp lệ |
| --- | --- | --- |
| File upload | CSV/XLSX/Parquet đọc được, có cột nhận diện | Rỗng · sai định dạng (`.txt`) · hỏng (parquet giả) · thiếu cột bắt buộc |
| `column_mapping` | JSON hợp lệ trỏ cột tồn tại | JSON sai cú pháp · trỏ cột không tồn tại |
| Token | Hợp lệ, chưa hết hạn, user tồn tại | Giả mạo (sai chữ ký) · hết hạn · user đã xoá · thiếu |
| Vai trò | `admin` (ghi+đọc) | `marketer` (chỉ đọc) · anonymous |
| Dữ liệu giao dịch | Sạch, có `CustomerID` | Có returns (qty<0), giá 0, `CustomerID` NA, thiếu hẳn cột |

### 2.2 Phân tích giá trị biên (Boundary Value Analysis)

Lỗi hay nằm ở **biên** giữa các lớp hơn là ở giữa lớp.

| Biên | Giá trị thử |
| --- | --- |
| Kích thước file | 0 byte (rỗng) → 400; nhỏ hợp lệ → 200 |
| Số cột nhận diện | 0 cột canonical → 400; đủ cột → 200 |
| Token thời gian | `exp` = quá khứ (−5 phút) → 401; hợp lệ → 200 |
| Số job đồng thời | 1 → 2 job song song không race |
| Batch ingestion | nạp 1 lần → 1 batch; nạp lại y hệt → vẫn 1 batch (biên dedup) |

### 2.3 Bảng quyết định RBAC (Decision Table)

Điều kiện: *đã đăng nhập* × *vai trò* × *loại thao tác* (đọc / ghi).

| Đăng nhập | Vai trò | Thao tác | Endpoint đại diện | Kỳ vọng |
| --- | --- | --- | --- | --- |
| Không | — | Đọc | `GET /api/datasets` | **401** |
| Có (token giả) | — | Đọc | `GET /api/datasets` | **401** |
| Có (hết hạn) | — | Đọc | `GET /api/datasets` | **401** |
| Có | `marketer` | Đọc | `GET /api/datasets`, `/results`, `/jobs`, `/ingestion/status` | **200** |
| Có | `marketer` | Ghi | `POST /upload` | **403** |
| Có | `marketer` | Ghi | `DELETE /datasets/{id}` | **403** |
| Có | `marketer` | Ghi | `POST /jobs/run` | **403** |
| Có | `marketer` | Ghi | `POST /ingestion/schedule` | **403** |
| Có | `admin` | Ghi | tất cả các trên | **200/202** |

Quy tắc rút ra: **401 = chưa xác thực được danh tính; 403 = đã biết danh tính nhưng không đủ quyền.** Sự phân biệt này là chuẩn HTTP và được khẳng định bằng test.

---

## 3. Ma trận Test Cases đầy đủ

Nhóm: **A**=Auth/RBAC · **U**=Upload/Schema · **D**=Dữ liệu bẩn/Idempotency · **C**=Concurrency · **E**=Error Handling.
Cột *Thực tế* lấy từ assertion trong mã test (đã PASS trong 3,716 test).

| ID | Nhóm | Đầu vào | Hành vi kỳ vọng | Kết quả thực tế | HTTP | Trạng thái |
| --- | --- | --- | --- | --- | --- | --- |
| BB-01 | U | File CSV rỗng (0 byte) | Báo "empty", không lưu | `detail` chứa "empty" | **400** | PASS |
| BB-02 | U | File `.txt` | Báo định dạng không hỗ trợ | "unsupported file type" | **422** | PASS |
| BB-03 | U | Parquet hỏng | Báo parse lỗi, server vẫn khoẻ | "failed to parse"; `/health`=200 | **422** | PASS |
| BB-04 | U | `column_mapping = "{not-json"` | Từ chối mapping sai cú pháp | Validation error | **422** | PASS |
| BB-05 | U | Mapping trỏ `CustomerID → does_not_exist` | Báo map thất bại | "schema mapping failed" | **400** | PASS |
| BB-06 | U | Dataset `{foo, bar}` không có cột giao dịch | Không persist; danh sách rỗng | `GET /datasets` == `[]` | **400** | PASS |
| BB-07 | U | Chỉ có `amount` (không price) | Suy ra `UnitPrice`, map qua alias | `mapping_source`=="alias" | **200** | PASS |
| BB-08 | A | Token chữ ký sai | Từ chối | 401 | **401** | PASS |
| BB-09 | A | Token hết hạn (−5 phút) | Từ chối | 401 | **401** | PASS |
| BB-10 | A | Token của user đã xoá (`ghost`) | Từ chối | 401 | **401** | PASS |
| BB-11 | A | `marketer` gọi 4 endpoint ghi | Tất cả bị chặn | `[403,403,403,403]` | **403** | PASS |
| BB-12 | A | `marketer` gọi 4 endpoint đọc | Đều được đọc | tất cả 200 | **200** | PASS |
| BB-13 | D | Dữ liệu bẩn: qty<0, giá 0, CustomerID NA | Job SUCCEEDED, metric hữu hạn | mọi float `isfinite`, có segments | **202→SUCCEEDED** | PASS |
| BB-14 | D | Chạy 2 lần cùng dataset | 2 run độc lập, mỗi run 1 metric/thuật toán | `len(set(run_ids))==2`, `n==1`, 2 job | **202** | PASS |
| BB-15 | D | Nạp ingestion 2 lần cùng file | Dedup SHA-256 | `batches == 1` cả hai lần | **200** | PASS |
| BB-16 | E | Dataset thiếu hẳn `CustomerID` | Job FAILED với thông điệp rõ | error chứa "CustomerID" | **FAILED** | PASS |
| BB-17 | C | 2 job đồng thời trên 2 dataset | Không race, mỗi job kết quả riêng | cả hai hoàn tất, không tráo kết quả | **202** | PASS |
| BB-18 | U | CSV 5k dòng, header tiếng Việt, text tiếng Việt, **UTF-8 BOM** (`utf-8-sig`) + mapping tường minh | Upload OK, `SchemaMapper` không lỗi encoding, job phân cụm SUCCEEDED với metric hữu hạn | `rows=5000`, `mapping_source=explicit`, `unmapped_canonical=[]`, K-Means + FCM `SUCCESS`, silhouette hữu hạn | **200 → 202 → SUCCEEDED** | PASS |
| BB-19 | A | JWT hợp lệ nhưng **sửa 1 ký tự chữ ký** (tampered) | Từ chối ở mọi endpoint cần auth | `GET /api/datasets`, `/api/auth/me` đều 401; token gốc vẫn 200 | **401** | PASS |
| BB-20 | D | Xoá dataset đã có job/run/metrics/segments/campaigns | Không ném lỗi khoá ngoại, xoá lần 2 trả 404 sạch | `DELETE` → 204, lần 2 → 404 | **204 / 404** | PASS (phát hiện BUG-04) |
| BB-21 | D | Sau khi xoá dataset, dữ liệu phụ thuộc phải được dọn (cascade) | `jobs/runs/metrics/segments/campaigns/datasets` = 0, `GET /results/{run_id}` = 404, không còn JSON trên đĩa | `jobs/runs/metrics/segments/campaigns/datasets` = 0; `/results` rỗng; `/results/{run_id}` = 404; thư mục result đã xoá | **204 + DB/đĩa sạch** | PASS |
| BB-22 | D | Ingestion nạp 2 lần cùng nội dung (2 tên file khác nhau) | Index SHA-256 chỉ 1 batch; audit ghi lần 1 `stored`, lần 2 `duplicate` | `len(_index.json)==1`, 1 `data.parquet`, audit `[False, True]` | **200** | PASS |

> Ghi chú ánh xạ: các test trong mã không đánh số `BB-xx` từng dòng; ID ở đây được gán theo thứ tự nhóm trong file để tham chiếu trong báo cáo. Nhóm "Advanced RBAC" trong mã ứng BB-08..BB-12, dữ liệu bẩn BB-13..BB-15, error BB-16, concurrency BB-17; BB-18..BB-22 thuộc Phase E2 trong `tests/backend/test_e2_edge_cases.py`; BB-23..BB-34 thuộc v2.0 trong `tests/backend/test_v2_features.py`.

### 3.1b Nhóm BB v2.0 · Export, Compare Runs, Audit Log, bảo mật production

| ID | Nhóm | Đầu vào | Hành vi kỳ vọng | Kết quả thực tế | HTTP | Trạng thái |
| --- | --- | --- | --- | --- | --- | --- |
| BB-23 | V2 | `GET /results/{run_id}/export?format=csv` (marketer) | CSV UTF-8 **có BOM**, tải được | bytes bắt đầu bằng `EF BB BF`; `text/csv` | **200** | PASS |
| BB-24 | V2 | `GET /results/{run_id}/export?format=xlsx` | Workbook XLSX hợp lệ | `openpyxl` đọc được, đúng nội dung | **200** | PASS |
| BB-25 | V2 | Export run không tồn tại | Báo lỗi rõ, không 500 | 404 | **404** | PASS |
| BB-26 | V2 | `GET /runs/compare` hai run cùng dataset | So sánh được | `comparable_customers = true` | **200** | PASS |
| BB-27 | V2 | `GET /runs/compare` hai run khác dataset | Cảnh báo không cùng tập khách | `comparable_customers = false` | **200** | PASS |
| BB-28 | V2 | `GET /runs/compare` thiếu/không tồn tại run | Validate và 404 | 4xx rõ ràng | **4xx** | PASS |
| BB-29 | V2 | Audit: upload → xoá dataset | Lịch sử audit còn nguyên sau khi xoá | bản ghi giữ `target_id` dạng chuỗi | **200** | PASS |
| BB-30 | V2 | Audit: đăng nhập thất bại | Ghi nhật ký | bản ghi login-failed có mặt | **401 + audit** | PASS |
| BB-31 | V2 | Production: `CS_ENV=production` + `CS_JWT_SECRET` mặc định/rỗng | Từ chối khởi động (fail-fast) | lỗi cấu hình rõ ràng | **startup error** | PASS |
| BB-32 | V2 | Production: CORS `*` | Từ chối khởi động | lỗi cấu hình rõ ràng | **startup error** | PASS |
| BB-33 | V2 | Mặc định CORS / dev secret | Localhost-only, dev được phép secret mặc định | đúng như thiết kế | — | PASS |
| BB-34 | C | 2 job song song | Không race, kết quả riêng | hai run tách biệt | **202** | PASS |

### 3.1 Biểu đồ phân bố test case theo nhóm

```mermaid
pie title Phân bố 22 black-box cases theo nhóm
    "Auth / RBAC" : 6
    "Upload / Schema" : 8
    "Dữ liệu bẩn / Idempotency" : 6
    "Concurrency" : 1
    "Error Handling" : 1
```

---

## 4. Nhật ký lỗi (Bug Log)

Bốn lỗi được phát hiện trong quá trình kiểm thử Phase 3 và đã được sửa. BUG-01, BUG-02 và BUG-04 là lỗi **thật của hệ thống**, BUG-03 là lỗi **của test** (flake).

### BUG-01 · File không map được schema vẫn được lưu (HTTP 200)

| Trường | Nội dung |
| --- | --- |
| **Mô tả** | Khi upload một dataset có schema lạ (không nhận diện được cột canonical), API vẫn trả 200 và lưu dataset "rác" vào store. |
| **Mức độ nghiêm trọng** | **Cao** — dữ liệu không dùng được lọt vào hệ thống, làm hỏng các job chạy sau và gây nhầm lẫn thống kê. |
| **Cách tái hiện** | Upload CSV cột `{foo, bar}` qua `POST /api/datasets/upload` → quan sát 200 thay vì 400. |
| **Nguyên nhân gốc** | `persist_dataset` gọi `SchemaMapper.map_dataframe(..., strict=False)`; ở chế độ lỏng, mapper bỏ qua cột thiếu thay vì báo lỗi. |
| **Cách sửa** | Đổi sang `strict=True`; khi thiếu cột bắt buộc, API trả `400 schema mapping failed` kèm danh sách cột thiếu. |
| **Test hồi quy** | BB-05, BB-06 (`test_mapping_to_unknown_column_returns_422`, `test_dataset_without_required_columns_is_rejected`) + unit SM-03. |
| **Xác minh sau sửa** | Upload `{foo,bar}` → 400, `GET /datasets` rỗng. |

### BUG-02 · Job crash với thông báo khó hiểu khi không có CustomerID

| Trường | Nội dung |
| --- | --- |
| **Mô tả** | Dataset thiếu cột `CustomerID` làm job sập với lỗi `NaN` sâu trong bước transformation, thông báo không chỉ ra nguyên nhân. |
| **Mức độ nghiêm trọng** | **Trung bình** — không mất dữ liệu nhưng trải nghiệm lỗi mơ hồ, khó debug cho người dùng. |
| **Cách tái hiện** | Upload dataset đã drop `CustomerID` → `POST /jobs/run` → job FAILED với stack `NaN`. |
| **Nguyên nhân gốc** | `run_benchmark` chạy trước khi kiểm tra khả năng quy gán khách hàng; quá trình group-by `CustomerID` sinh NA lan rộng. |
| **Cách sửa** | Kiểm tra `CustomerID` thiếu/toàn NA **ở đầu** `build_result_payload`; báo lỗi rõ ràng, dừng sớm (fail-fast). |
| **Test hồi quy** | BB-16 (`test_dataset_without_customer_id_fails_job_with_clear_error`) — assert error chứa "CustomerID". |

### BUG-03 · E2E chờ badge `.job` bị unmount khi UI đã chuyển sang Results

| Trường | Nội dung |
| --- | --- |
| **Mô tả** | Kịch bản Playwright chờ badge trạng thái job, nhưng khi job thành công UI tự nhảy sang tab Results và gỡ badge → test treo/timeout. |
| **Mức độ nghiêm trọng** | **Thấp** — đây là *flake của test*, không phải lỗi ứng dụng. |
| **Cách tái hiện** | Chạy E2E upload→run→chờ `.job` SUCCEEDED. |
| **Nguyên nhân gốc** | Race giữa polling trạng thái và điều hướng tab: badge mất trước khi assertion kịp bắt. |
| **Cách sửa** | Chờ **heading kết quả** đã render thay vì badge job (assert trên trạng thái bền của UI). |
| **Test hồi quy** | `test_admin_flow` trong `tests/e2e/test_user_flows.py` (và script `capture_std_screenshots.py` Phase C chờ heading "Algorithm comparison"). |

### BUG-04 · Xoá dataset không dọn dữ liệu phụ thuộc trong DB (đã sửa)

| Trường | Nội dung |
| --- | --- |
| **Mô tả** | `DELETE /api/datasets/{id}` chỉ xoá thư mục trên đĩa. Bản ghi `datasets` và toàn bộ `jobs`, `runs`, `metrics`, `segments`, `marketing_campaigns` liên quan vẫn còn trong DB; `GET /api/results/{run_id}` vẫn trả 200 cho kết quả của dataset "đã xoá". |
| **Mức độ nghiêm trọng** | **Trung bình** — không mất dữ liệu, nhưng gây dữ liệu mồ côi, sai lệch thống kê và rò rỉ kết quả đã xoá. |
| **Cách tái hiện** | Upload CSV → `POST /api/jobs/run` → chờ SUCCEEDED → `DELETE /api/datasets/{id}` → kiểm tra bảng DB và `/api/results`. |
| **Nguyên nhân gốc** | (1) Endpoint xoá chỉ `shutil.rmtree` thư mục dataset, không xoá bản ghi DB. (2) `POST /api/jobs/run` lưu `dataset_id=None` trên `jobs`/`runs`, nên không có FK nào nối run với dataset để có thể cascade. |
| **Cách sửa** | (1) `POST /api/datasets/upload` lưu `dataset_pk` (khóa chính DB) vào `meta.json`; `POST /api/jobs/run` đọc `dataset_pk` và truyền vào `create_job` / `persist_run_result` (không còn `dataset_id=None`), `result_path` cũng được lưu. (2) `DELETE /api/datasets/{id}` gọi `repository.delete_dataset_cascade` xoá tường minh theo thứ tự `marketing_campaigns → segments → metrics → runs → jobs → datasets`, sau đó xoá các result JSON trong `backend/var/results/<run_id>/`, JSON job trong `backend/var/jobs/<job_id>/` và thư mục dataset trên đĩa. Dùng xoá tường minh thay vì `ON DELETE CASCADE` để không phải migrate schema và để SQLite (không bật FK enforcement mặc định) cũng đúng. |
| **Test hồi quy** | BB-20 (`test_delete_dataset_with_dependents_does_not_raise`) + BB-21 (`test_delete_dataset_cascades_dependents`, đã bỏ `xfail`). |
| **Xác minh sau sửa** | `pytest tests/backend -q` → **49 passed, 0 xfail**; BB-21 kiểm tra `datasets/jobs/runs/metrics/segments/campaigns == 0`, `GET /api/results` rỗng, `GET /api/results/{run_id}` = 404 và thư mục result JSON không còn trên đĩa. |
| **Trạng thái** | `FIXED` (Peer-Review Hardening · Phase 3). |

> **Bài học khoa học:** BUG-03 nhắc rằng "test đỏ" không luôn nghĩa "hệ thống sai". Phân biệt *lỗi sản phẩm* với *lỗi test* là một bước bắt buộc trước khi kết luận. BUG-04 là ví dụ ngược lại: test "xoá thành công" (204) vẫn có thể che dữ liệu mồ côi nếu chỉ kiểm mã HTTP mà không kiểm trạng thái DB.

---

## 5. Tổng kết hộp đen

| Chỉ số | Giá trị |
| --- | --- |
| Test case black-box đã chạy | 34 nhóm hành vi (**62 test** trong `tests/backend`, gồm 13 test v2.0) |
| Kết quả | **34 PASS · 0 XFAIL** (BB-21 = BUG-04 đã sửa) |
| Mã HTTP được khẳng định | 200, 202, 204, 400, 401, 403, 404, 422 + trạng thái job SUCCEEDED/FAILED |
| Lỗi thật phát hiện | **3** (BUG-01 Cao, BUG-02 Trung bình, BUG-04 Trung bình) — cả ba đã sửa |
| Flake test | **1** (BUG-03) — đã sửa |
| Lỗ hổng dữ liệu bẩn | Không còn: metric hữu hạn trên dữ liệu returns/giá 0/NA; CSV tiếng Việt BOM (BB-18) map đúng |
| Race condition | Không phát hiện ở 2 job song song |

**Kết luận:** API bền vững trước đầu vào xấu, phân quyền chặt (marketer không ghi được bất cứ đâu), xử lý lỗi nhất quán (400 vs 422 vs 401 vs 403 vs 404 phân biệt đúng ngữ nghĩa), và idempotent khi chạy lại. Điểm hở trước đây (xoá dataset chưa dọn dữ liệu phụ thuộc trong DB) đã được đóng ở Phase 3: xoá dataset giờ cascade cả DB lẫn artifact JSON trên đĩa (BUG-04).

---

## 6. Lệnh tái lập

```bash
.venv/bin/python -m pytest tests/backend -q
# chỉ các case Phase E2:
.venv/bin/python -m pytest tests/backend/test_e2_edge_cases.py -q
# chỉ các case v2.0 (export, compare, audit, security):
.venv/bin/python -m pytest tests/backend/test_v2_features.py -q
```
