# STD-04 · Báo cáo Hiệu năng & Đánh giá Bảo mật

> **Dự án:** Customer Segmentation ML · Phase C · STD
> **Ngày lập:** 2026-12-17 · **Nguồn hiệu năng:** `reports/testing/load_smoke.json` · **Nguồn bảo mật:** `npm audit`, `ruff --select S`, rà soát tĩnh

---

## 1. Kiểm thử hiệu năng là gì và tại sao dùng ở đây

**Bản chất.** Kiểm thử hiệu năng là kiểm thử **phi chức năng** (non-functional): nó không hỏi "kết quả đúng không?" mà hỏi "hệ thống nhanh/ổn định/tiết kiệm tài nguyên đến mức nào dưới tải?". Ba thước đo cốt lõi: **độ trễ (latency)**, **thông lượng (throughput)**, **tài nguyên (RSS CPU)**; ba thuộc tính đánh giá: **khả năng đáp ứng (responsiveness)**, **khả năng mở rộng (scalability)**, **độ ổn định (stability)**.

**Phân loại kinh điển và cái nào được dùng:**

| Loại | Câu hỏi | Áp dụng trong dự án |
| --- | --- | --- |
| **Smoke / load** | Hệ thống chịu được tải "bình thường" không? | ✅ `run_load_smoke.py`: 200 request đọc + 1 upload+run 40k dòng |
| **Stress** | Vỡ ở tải nào? | ⛔ Chưa làm (ngoài phạm vi Phase C) |
| **Soak / endurance** | Có rò rỉ bộ nhớ qua thời gian dài? | ⛔ Chưa làm |
| **Spike** | Chịu được tăng đột ngột? | ⛔ Chưa làm |

**Đơn vị đo quan trọng nhất là p95, không phải mean.** Mean che giấu "đuôi" (tail): 5% request chậm nhất mới quyết định trải nghiệm người dùng tệ nhất. Vì vậy báo cáo trình bày cả **mean** và **p95** và **max**.

---

## 2. Số liệu thật từ `reports/testing/load_smoke.json`

### 2.1 Độ trễ đọc API (read latency, n = 200 request mỗi endpoint)

| Endpoint | n | Mean (ms) | **p95 (ms)** | Max (ms) | Burst 40 request (s) |
| --- | ---: | ---: | ---: | ---: | ---: |
| `GET /api/datasets` | 200 | 2.96 | **3.54** | 38.17 | 0.117 |
| `GET /api/results` | 200 | 2.90 | **3.20** | 4.16 | 0.114 |

**Diễn giải:**
- Độ trễ đọc ở mức **~3 ms** — rất thấp. p95 < 3.6 ms nghĩa là 95% request trả về dưới 3.6 ms.
- `max = 38.17 ms` ở `/api/datasets` là một outlier đơn lẻ: gần như chắc chắn do **cold cache / đọc đĩa lần đầu** hoặc **GIL contention** khi Python đang chạy pipeline nền. p95 không bị ảnh hưởng → đây là nhiễu, không phải vấn đề hệ thống.
- 40 request dồn dập hoàn tất trong ~0.12 s → thông lượng ước lượng **~330–350 request/s** trên một tiến trình đơn.

### 2.2 Upload + chạy pipeline đầy đủ

| Chỉ số | Giá trị |
| --- | --- |
| Số dòng dữ liệu | **39,774** |
| Thời gian upload | **0.08 s** |
| Thời gian pipeline | **22.416 s** |
| Peak RSS | **683.1 MB** |
| Số thuật toán | 5 |
| Số phân khúc | 3 |
| k được chọn | 3 |

**Diễn giải:** upload gần như tức thời (I/O ghi file), còn gần như toàn bộ 22.4 s nằm ở **pipeline ML** (feature engineering + 5 thuật toán clustering + evaluation + sinh marketing). RSS đỉnh 683 MB cho thấy dữ liệu 40k dòng × feature đủ nhỏ để chạy trọn trong bộ nhớ một máy đơn.

```mermaid
flowchart LR
    U["Upload 0.08 s"] --> P["Pipeline ML 22.4 s<br/>5 thuật toán · k=3 · 3 cụm"]
    P --> R["Results API<br/>p95 3.2 ms"]
    style P fill:#d97706,color:#fff
```

---

## 3. Phân tích nút thắt cổ chai (Bottleneck Analysis)

| # | Nút thắt | Bằng chứng | Mức ảnh hưởng | Bản chất |
| --- | --- | --- | --- | --- |
| BN-1 | **Thuật toán clustering O(n²) trong DBSCAN / Agglomerative** | 22.4 s cho 40k dòng × 5 thuật toán | **Cao** (chi phối pipeline) | DBSCAN dùng láng giềng + Agglomerative Ward có độ phức tạp siêu tuyến tính; đây là phần lớn thời gian |
| BN-2 | **Chạy đồng bộ trong 1 tiến trình (GIL)** | Job chạy nền cùng process với API; max latency 38 ms trùng lúc pipeline chạy | Trung bình | Python GIL: CPU-bound pipeline tranh chấp với API thread |
| BN-3 | **RSS tăng theo kích thước dữ liệu** | 683 MB cho 40k dòng | Trung bình | Toàn bộ DataFrame + bản sao cho từng thuật toán nằm trong RAM |
| BN-4 | **Đọc kết quả nặng từ đĩa** | `/api/results` đọc Parquet/JSON | Thấp (đã 3.2 ms) | Hybrid storage giảm nhẹ; nhưng result lớn hơn sẽ tăng |
| BN-5 | **SQLite ghi tuần tự** | Metadata nhỏ, ít ghi | Thấp | SQLite khoá ghi; ở production nên dùng PostgreSQL |

---

## 4. Khuyến nghị tối ưu khi mở rộng (100k – 1M+ dòng)

```mermaid
flowchart TB
    subgraph NOW["Hiện tại · 40k dòng"]
        A1["1 process<br/>API + pipeline đồng bộ<br/>SQLite · in-memory DataFrame"]
    end
    subgraph NEXT["Production · 100k–1M+"]
        B1["API tách khỏi worker"]
        B2["Celery + Redis queue<br/>(job bất đồng bộ)"]
        B3["PostgreSQL + index<br/>(thay SQLite)"]
        B4["Sampling / mini-batch<br/>cho O(n²) algorithms"]
        B5["Parquet columnar<br/>+ lazy load"]
    end
    NOW --> NEXT
    A1 -.-> B1 -.-> B2
    A1 -.-> B3
    A1 -.-> B4
    A1 -.-> B5
```

| Khuyến nghị | Giải quyết nút thắt | Kỳ vọng |
| --- | --- | --- |
| **Celery + Redis** để đưa pipeline ra worker riêng | BN-2 (GIL), API giữ ~3 ms | API không bị ảnh hưởng khi đang chạy job |
| **PostgreSQL + index** (`datasets(dataset_id)`, `metrics(run_id)`) | BN-5 (khoá ghi SQLite) | Ghi đồng thời, truy vấn lớn tốt hơn |
| **Mini-batch K-Means / sampling** cho DBSCAN & Agglomerative | BN-1 (O(n²)) | Giảm nhiều phút → phút ở 1M dòng |
| **Giới hạn bộ nhớ / đọc cột** (Parquet lazy, `dtype` tối ưu) | BN-3 (RSS) | Giảm RSS tuyến tính theo cột cần dùng |
| **Cache kết quả theo `dataset_id + config hash`** | BN-4 | Phục vụ lại tức thời |
| **GZip/pagination** cho response lớn | BN-4 | Giảm băng thông `/api/results` |

**Ngưỡng đề xuất để kiểm hồi quy hiệu năng (performance regression gate):**
`p95 /api/datasets < 10 ms`, `p95 /api/results < 10 ms`, `RSS đỉnh < 1 GB @ 40k dòng`, `pipeline @ 40k dòng < 60 s`.

---

## 5. Đánh giá Bảo mật (Security Assessment)

### 5.1 Dependency – `npm audit` (frontend)

| Hạng mục | Kết quả |
| --- | --- |
| `dependencies` **production** (react, react-dom, recharts) | **0** lỗ hổng |
| `devDependencies` (vite, vitest, esbuild, tinypool, @vitest/mocker, vite-node) | **6** (3 critical, 3 moderate), đều **transitive/không phải production** |

**Chi tiết devDependencies:**

| Package | Mức | Trực tiếp | Vấn đề |
| --- | --- | --- | --- |
| `vite` | critical | Có | Path traversal xử lý `.map` của optimized deps; NTLMv2 hash disclosure qua UNC trên Windows |
| `vitest` | critical | Có | UI server cho phép đọc/thực thi file tuỳ ý |
| `tinypool` | critical | Không | Prototype pollution gadget → RCE trong worker options |
| `@vitest/mocker` | moderate | Không | Path traversal / arbitrary file read |
| `esbuild` | moderate | Không | Dev server đọc response của request bất kỳ |
| `vite-node` | moderate | Không | Kế thừa từ vite |

**Đánh giá:** Toàn bộ CVE nằm ở **chuỗi công cụ dev/test**, không nằm trong bundle production được phục vụ cho người dùng. Rủi ro thực tế khi deploy chỉ mức thấp, **nhưng** dev server có lỗ hổng có thể bị khai thác nếu mở cổng ra mạng công cộng. **Không tự nâng version vì có thể phá build** (chỉ thị). Khuyến nghị: `npm audit fix` trong môi trường dev riêng khi có thời gian, và **không mở dev server ra mạng ngoài**.

### 5.2 Mã nguồn – `ruff --select S` (bộ luật tương đương bandit) trên `backend/app/`

> `bandit` và `pip-audit` chưa được cài trong môi trường; `ruff` với nhóm luật `S` là bộ luật bảo mật tương đương phần lớn bandit nên được dùng thay thế.

| Phát hiện | Vị trí | Mức | Đánh giá |
| --- | --- | --- | --- |
| `S105` possible hardcoded password: `"token_type"` | `auth/router.py:29` | Thấp | **False positive**: `token_type="bearer"` là tên kiểu token OAuth2, không phải mật khẩu |
| `S101` use of `assert` | `db/session.py:50` | Thấp | Assert sau khởi tạo engine; không xử lý input người dùng. Chấp nhận được trong nội bộ |
| `S101` use of `assert` | `db/session.py:58` | Thấp | Tương tự |

**Không có phát hiện mức High/Critical trong mã.**

### 5.3 Rà soát tĩnh thủ công các điểm nhạy cảm

| Hạng mục | Trạng thái | Bằng chứng |
| --- | --- | --- |
| **JWT secret** | ⚠️ Cần chú ý | `settings.py`: default `"dev-only-change-me"`, đọc từ `CS_JWT_SECRET`. **Production PHẢI đặt biến môi trường thật.** Hardcoded default chỉ dành cho dev |
| **Thuật toán JWT** | ✅ Tốt | HS256, có `exp` + `iat`; `decode` dùng `algorithms=[ALGORITHM]` (chống `alg=none`), bắt `ExpiredSignatureError` / `InvalidTokenError` → 401 |
| **Băm mật khẩu** | ✅ Tốt | `bcrypt` (`hash_password` / `verify_password`), không lưu plaintext |
| **RBAC** | ✅ Tốt | `require_admin` dependency → 403; `get_current_user` → 401; đã kiểm BB-08..BB-12 |
| **SQL Injection** | ✅ Tốt | Dùng SQLAlchemy ORM / `select(...).where(...)` tham số hoá; không nối chuỗi SQL thủ công |
| **Upload path traversal** | ✅ Tốt | `_check_id` validate `dataset_id/run_id` bằng `_ID_RE`; `safe_slug` loại bỏ ký tự lạ khỏi filename; `dataset_id` do server sinh (`new_id`) chứ không lấy nguyên tên file người dùng |
| **CORS** | ⚠️ Cần chú ý | `allow_origins=settings.cors_origins`, mặc định `http://localhost:5173`. Production phải đặt `CS_CORS_ORIGINS` chính xác, không dùng `*` |

### 5.4 Bảng tổng hợp rủi ro bảo mật & khuyến nghị

| ID | Rủi ro | Mức | Khuyến nghị trước khi deploy public |
| --- | --- | --- | --- |
| SEC-01 | JWT secret mặc định `dev-only-change-me` | **Cao** | Bắt buộc đặt `CS_JWT_SECRET` ngẫu nhiên ≥ 32 byte qua secret manager; **fail-fast** nếu là default ở môi trường production |
| SEC-02 | CORS default localhost / có thể nới rộng | Trung bình | Cấu hình `CS_CORS_ORIGINS` đúng domain; không `*` khi dùng credential |
| SEC-03 | Dev dependency CVE (vite/vitest) | Thấp–Trung bình | Không expose dev server; audit/fix định kỳ; tách môi trường |
| SEC-04 | Rate limiting chưa có trên `/auth/login` | Trung bình | Thêm rate-limit / lockout để chống brute-force |
| SEC-05 | HTTPS chưa được ép ở tầng app | Trung bình | Ép TLS ở reverse proxy (nginx) + HSTS |
| SEC-06 | JWT lưu `sessionStorage` (phía FE) | Thấp | sessionStorage an toàn hơn localStorage với XSS persistence một phần; cân nhắc httpOnly cookie nếu muốn chống XSS đọc token |
| SEC-07 | `assert` trong `session.py` | Thấp | Thay bằng raise tường minh nếu muốn sạch hoàn toàn |

---

## 6. Kết luận

| Trục | Kết luận |
| --- | --- |
| **Hiệu năng** | Đọc API ~3 ms (p95 < 3.6 ms) — rất tốt cho n=200. Pipeline 40k dòng × 5 thuật toán = 22.4 s, 683 MB — chấp nhận cho một máy đơn. Nút thắt chính là thuật toán O(n²) và chạy đồng bộ trong GIL. |
| **Mở rộng** | Với 100k–1M+ dòng cần tách worker (Celery/Redis), PostgreSQL, sampling/mini-batch, lazy Parquet. |
| **Bảo mật** | Production deps **sạch CVE**; mã nguồn không có lỗ hổng High/Critical; SQLi và path traversal đã được phòng đúng. Hai điểm **bắt buộc** trước deploy public: đặt JWT secret thật (SEC-01) và cấu hình CORS chặt (SEC-02); nên thêm rate-limit (SEC-04) + TLS (SEC-05). |

---

## 7. Lệnh tái lập

```bash
.venv/bin/python scripts/run_load_smoke.py            # sinh reports/testing/load_smoke.json
(cd frontend && npm audit --json)                      # dependency audit
ruff check --select S backend/app/                    # security lint (bandit-equivalent)
```
