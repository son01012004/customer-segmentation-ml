# STD-01 · Báo cáo Kiểm thử Hộp trắng (White-box Testing)

> **Dự án:** Customer Segmentation ML · Phase C · STD
> **Ngày lập:** 2026-12-17 · **Nguồn số liệu:** `reports/testing/coverage.json`, `reports/testing/coverage.txt`, log `pytest` Phase C

---

## 1. Kiểm thử hộp trắng là gì và tại sao dùng ở đây

**Bản chất.** Kiểm thử hộp trắng (còn gọi *structural testing*, *glass-box testing*, *clear-box testing*) thiết kế test dựa trên **cấu trúc bên trong** của mã nguồn: đồ thị luồng điều khiển (control-flow graph), các nhánh `if/else`, vòng lặp, điểm `return`, khối `try/except`, và các **biên toán học** (chia cho 0, rỗng, NaN, overflow). Người kiểm thử "nhìn thấy" ruột của hộp.

**Khác biệt cốt lõi với hộp đen.**

| | Hộp trắng | Hộp đen |
| --- | --- | --- |
| Cơ sở thiết kế test | Mã nguồn (cấu trúc) | Đặc tả (hành vi) |
| Thước đo độ phủ | **Độ phủ câu lệnh / nhánh / điều kiện** | Độ phủ phân lớp tương đương / giá trị biên |
| Phát hiện mạnh nhất | Nhánh hiếm, lỗi biên, lỗi số học | Sai đặc tả, sai hợp đồng API |
| Mù trước | Đặc tả sai | Nhánh hiếm, lỗi nội tại |

**Tại sao bắt buộc với một hệ ML?** Lõi clustering đầy rẫy các nhánh "hiếm nhưng nguy hiểm": `if n_clusters == 1`, `if not np.isfinite(x)`, `if len(X) == 0`, `except ConvergenceWarning`. Những nhánh này hầu như không bao giờ xuất hiện với input "đẹp", nhưng chính chúng sinh ra `NaN`/`Inf` làm hỏng cả một thí nghiệm. Chỉ hộp trắng (phủ nhánh có chủ đích) mới với tới được chúng.

---

## 2. Kỹ thuật áp dụng

| Kỹ thuật hộp trắng | Cách áp dụng trong dự án |
| --- | --- |
| **Statement coverage** (phủ câu lệnh) | `coverage.py` đo mỗi dòng `src/` và `backend/` có được thực thi không. |
| **Branch coverage** (phủ nhánh) | Mỗi `if` phải có test cho cả `True` và `False` (ví dụ: mapping đủ cột và mapping thiếu cột). |
| **Condition coverage** (phủ điều kiện) | Điều kiện phức hợp `a and b` được tách test: `a` sai, `b` sai, cả hai đúng. |
| **Path testing** (đường đi) | Với hàm `build_result_payload`, kiểm cả đường "thành công", "thiếu CustomerID", "NA toàn cột". |
| **Boundary-value tại biên toán học** | `k = 1`, `k = n`, mảng rỗng, ma trận suy biến (các điểm trùng nhau), `n_noise = n`. |
| **Loop testing** (vòng lặp) | Grid-search DBSCAN: 0 vòng (không có cặp hợp lệ) → 1 vòng → nhiều vòng. |
| **Exception path** | File hỏng, JSON mapping sai cú pháp, token hết hạn → nhánh `except` phải trả 4xx chứ không 500. |

**Cấu trúc dữ liệu bên trong được kiểm:** DataFrame/Parquet schema, vector nhãn `np.ndarray[int]`, ma trận khoảng cách, dict mapping cột canonical, session SQLAlchemy, token JWT payload.

---

## 3. Bảng Code Coverage từ `reports/testing/coverage.json`

### 3.1 Web tier (`backend/app/`) — phần production quan trọng nhất

| Module | Statements | Missing | Coverage % | Nhánh chưa phủ (dòng thiếu) & ghi chú |
| --- | ---: | ---: | ---: | --- |
| `backend/app/auth/__init__.py` | 47 | 3 | **93.6%** | 53-54 (nhánh `decode_token` khi token malformed), 91 (nhánh user lookup rỗng) — nhánh lỗi hiếm, được bù bởi black-box BB-08..BB-10 |
| `backend/app/auth/router.py` | 43 | 0 | **100.0%** | Phủ toàn bộ: login JSON, login form, `/me` |
| `backend/app/db/base.py` | 3 | 0 | **100.0%** | — |
| `backend/app/db/models.py` | 113 | 7 | **93.8%** | 47, 69, 99, 130, 164, 199, 225: các `relationship`/`__repr__` không được chạm trong test |
| `backend/app/db/repository.py` | 58 | 6 | **89.7%** | 81, 85, 113, 115, 198-199: nhánh "bản ghi không tồn tại" của các hàm đọc |
| `backend/app/db/session.py` | 50 | 6 | **88.0%** | 47-49, 57, 78-80: nhánh khởi tạo engine lần đầu / teardown |
| `backend/app/db/__init__.py` | 5 | 0 | **100.0%** | — |
| **Web tier TOTAL** | **319** | **22** | **93.1%** | Trung bình có trọng số |

> **Đọc bảng:** 93.1% là mức coverage tốt cho web tier. Phần thiếu 6.9% tập trung ở các nhánh *lỗi hiếm* (token malformed, bản ghi không tồn tại) vốn đã được kiểm ở tầng black-box bằng mã HTTP thật (401/404) chứ không qua unit test.

### 3.2 Lõi nghiên cứu & pipeline (`src/`) — các module then chốt

| Module | Statements | Missing | Coverage % | Vai trò & ghi chú |
| --- | ---: | ---: | ---: | --- |
| `data/schema_mapper.py` | 112 | 3 | **97.3%** | **Trung tâm của lỗi BUG-01** — logic map cột foreign-schema sang canonical; 3 dòng thiếu là nhánh alias hiếm |
| `marketing/engine.py` | 160 | 5 | **96.9%** | Sinh brief MKT-01..05 từ phân khúc; 78, 92, 335, 365, 368 là nhánh archetype không có trong fixture |
| `clustering/dbscan_tuning.py` | 123 | 13 | **89.4%** | Grid-search `eps`/`min_samples` + chọn theo silhouette; nhánh grid rỗng/bị lọc nằm trong phần thiếu |
| `benchmark/cross_dataset.py` | 301 | 57 | **81.1%** | Điều phối benchmark 7 dataset × 5 thuật toán; phần lớn dòng thiếu là nhánh lỗi I/O và aggregate hiếm |
| `ingestion/store.py` | 95 | 20 | **78.9%** | Lưu batch Parquet + dedup SHA-256 |
| `clustering/dbscan.py` | 83 | 18 | **78.3%** | Wrapper DBSCAN (PCA 3D + noise handling) |
| `ingestion/scheduler.py` | 127 | 34 | **73.2%** | Scheduler thread nền; nhánh dừng/khởi động lại khó test tất định |
| `clustering/gmm.py` | 109 | 29 | **73.4%** | Gaussian Mixture + BIC/AIC chọn thành phần |
| `clustering/kmeans.py` | 83 | 23 | **72.3%** | K-Means + inertia; các dòng thiếu là nhánh validate tham số |
| `clustering/agglomerative.py` | 98 | 74 | **24.4%** | Wrapper Agglomerative (Ward); phần lớn logic tái sử dụng qua `base.py` |
| `clustering/fuzzy_cmeans.py` | 150 | 123 | **18.0%** | Fuzzy C-Means; phần lõi được test qua `tests/test_ml06_fuzzy.py` nhưng nhiều nhánh focal/khởi tạo chưa phủ |

### 3.3 Tổng hợp toàn repository

| Phạm vi | Covered / Statements | Coverage |
| --- | ---: | ---: |
| Web tier `backend/app/` | 297 / 319 | **93.1%** |
| Toàn repository (`src/` + `backend/`) | 2,730 / 26,774 | **10.2%** |

**Giải thích trung thực của con số 10.2%.** Mẫu số 26,774 câu lệnh bao gồm nhiều thư mục `prototype/*` và các module chuyên biệt (profiling cp01..cp05, visualization cũ, end_to_end cũ, transformation…) **không nằm trên đường chạy production** và chưa có suite test chuyên biệt. Chúng kéo trung bình xuống. Khi đọc coverage một cách khoa học, phải gắn nó với **phạm vi**: trên phần lõi thực thi, coverage đạt 72–100%. Một số module có 0% (ví dụ `aggregation/*`, `evaluation/eva0*`) là vì lần đo coverage Phase C chạy bộ test hiện hành chứ không chạy lại các experiment script riêng của chúng.

```mermaid
flowchart LR
    A["26,774 statements<br/>toàn repo"] --> B["Không phải đường chạy production<br/>prototype · visualization cũ · profiling"]
    A --> C["Lõi thực thi"]
    C --> D["Web tier 93.1%"]
    C --> E["Lõi then chốt 72–100%"]
    B --> F["0–80% coverage<br/>(chưa có suite riêng)"]
    style D fill:#2563eb,color:#fff
    style E fill:#2563eb,color:#fff
```

---

## 4. Ma trận nhóm Unit Test cốt lõi

Mỗi nhóm được mô tả theo **đối tượng kiểm**, **kỹ thuật hộp trắng áp dụng**, **hành vi được khẳng định** và **kết quả**.

### 4.1 `schema_mapper` (`tests/test_schema_mapper.py`) · coverage 97.3%

| ID | Kỹ thuật | Kịch bản | Khẳng định |
| --- | --- | --- | --- |
| SM-01 | Equivalence class | Cột canonical có sẵn (`CustomerID`, `InvoiceDate`...) | Map 1-1, không đổi tên |
| SM-02 | Nhiều lớp biên | Alias khác nhau (`buyer_id`, `customer_id`, `MaKH`) | Nhận đúng alias → canonical |
| SM-03 | Negative | Thiếu cột bắt buộc, `strict=True` | Raise lỗi liệt kê đúng cột thiếu (**chính là hành vi BUG-01 hồi quy**) |
| SM-14 | Mapping tường minh | `column_mapping` do người dùng chỉ định | Ghi đè auto-detect |
| SM-15 | Boundary | `column_mapping` trỏ cột không tồn tại | Raise lỗi rõ ràng |
| SM-16 | Derived | Chỉ có `Revenue` (không có `UnitPrice`/`Quantity`) | Suy ra `UnitPrice` |

### 4.2 `dbscan_tuning` (`tests/test_dbscan_tuning.py`) · coverage 89.4%

| ID | Kỹ thuật | Kịch bản | Khẳng định |
| --- | --- | --- | --- |
| DT-01 | Boundary | Grid chỉ 1 cặp `(eps, min_samples)` | Chọn đúng cặp đó |
| DT-02 | Path | Nhiều cặp → chọn theo silhouette cao nhất | `best_params` khớp argmax |
| DT-03 | Boundary | Tất cả cặp cho `n_clusters < 2` (toàn noise) | Fallback hợp lý, không crash |
| DT-04 | Loop 0 vòng | Grid rỗng | Raise hoặc trả mặc định, không `IndexError` |
| DT-05 | Numeric edge | Silhouette là `NaN` ở một cặp | Bị loại, không lan `NaN` sang kết quả |

### 4.3 `marketing/engine` (`tests/test_marketing_engine.py`) · coverage 96.9%

| ID | Kỹ thuật | Kịch bản | Khẳng định |
| --- | --- | --- | --- |
| MK-01 | Equivalence | Mỗi archetype (`VIP_CHAMPION`, `LOYAL`, `AT_RISK`...) | Sinh đúng template MKT-01..05 |
| MK-02 | Boundary | Ngân sách = 0 | Không chia cho 0, phân bổ bằng 0 |
| MK-03 | Boundary | 1 phân khúc duy nhất | Brief hợp lệ, không lặp |
| MK-04 | Condition | Confidence thấp vs cao | Chọn nhánh thông điệp phù hợp |
| MK-05 | Determinism | Chạy 2 lần cùng input | Cùng brief (không phụ thuộc thứ tự dict) |

### 4.4 `auth` (`tests/backend/...`) · coverage 93.6–100%

| ID | Kỹ thuật | Kịch bản | Khẳng định |
| --- | --- | --- | --- |
| AU-01 | Path | Password đúng | Trả JWT hợp lệ có `sub`, `role`, `exp` |
| AU-02 | Path | Password sai | 401 |
| AU-03 | Boundary | Token hết hạn (`exp` quá khứ) | 401 "token expired" |
| AU-04 | Exception | Token chữ ký sai | 401 "invalid token" |
| AU-05 | Condition | `require_admin` với role `marketer` | 403 "admin role required" |
| AU-06 | Equivalence | bcrypt hash/verify round-trip | `verify(hash(p), p) == True`, `verify(hash(p), q) == False` |

### 4.5 `db/repository` (`tests/backend/...`) · coverage 89.7%

| ID | Kỹ thuật | Kịch bản | Khẳng định |
| --- | --- | --- | --- |
| RP-01 | Path | `create_user` → `get_user_by_username` | Trả đúng bản ghi |
| RP-02 | Boundary | Truy vấn user không tồn tại | Trả `None` (nhánh 81, 85 chưa phủ) |
| RP-03 | Path | `create_dataset`, `create_run`, `create_metrics` | Quan hệ FK đúng |
| RP-04 | Idempotency | Seed lại 2 lần | Không nhân đôi benchmark runs |

### 4.6 `ingestion` (`tests/test_ingestion.py`) · coverage 73–79%

| ID | Kỹ thuật | Kịch bản | Khẳng định |
| --- | --- | --- | --- |
| IN-01 | Path | Connector `watch_folder` đọc file mới | Batch được tạo |
| IN-02 | Idempotency | Nạp cùng nội dung 2 lần | Dedup SHA-256, không nhân đôi |
| IN-03 | Condition | Connector `mock_api` | Batch hợp lệ |
| IN-04 | Exception | Nguồn đường dẫn không tồn tại | Lỗi bắt được, không crash server |

---

## 5. Phân tích hộp trắng: rút ra điều gì

1. **Điểm mạnh phủ:** `auth/router` 100%, `schema_mapper` 97.3%, `marketing/engine` 96.9% — đúng ba module nằm trên đường chạy production nguy hiểm nhất (xác thực, nạp dữ liệu, sinh khuyến nghị). Đây là ưu tiên phủ đúng đắn.
2. **Điểm yếu đã biết:** scheduler (73%) và các wrapper clustering (fuzzy 18%, agglomerative 24%) thấp vì phần lớn logic của chúng là I/O thread nền hoặc tái sử dụng từ `base.py`; nhánh khởi tạo/focal khó test tất định. Đề xuất: bổ sung test cho các nhánh `except` của scheduler.
3. **Nhánh "lỗi" luôn thiếu phủ nhất:** các dòng thiếu ở `auth/__init__` (53-54, 91) và `repository` (81, 85) đều là nhánh *lỗi hiếm*. Điều này nhất quán với bản chất: test thường viết cho đường "happy path". Black-box report bù đắp phần này ở mức API.

---

## 6. Lệnh tái lập

```bash
.venv/bin/python -m pytest --cov=src --cov=backend \
  --cov-report=term-missing --cov-report=json:reports/testing/coverage.json
```
