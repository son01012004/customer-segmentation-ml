# STD-00 · Tổng quan Chiến lược & Hồ sơ Kiểm thử

> **Dự án:** Customer Segmentation ML (EPU–CNS–SG–SV–2026 · Phase 2 · Project 13)
> **Tài liệu:** Software Testing Documentation (STD) – Overview
> **Phiên bản:** 1.2 · Ngày lập: 2026-12-17 · Cập nhật Phase E2: 2026-12-18 · Cập nhật v2.0: 2026-12-18
> **Phạm vi:** Toàn bộ hệ thống 3 tầng — lõi nghiên cứu ML (`src/`), Web API (`backend/app/`), Dashboard (`frontend/src/`)

---

## 1. Mục tiêu đảm bảo chất lượng (Quality Goals)

Hệ thống là một **ứng dụng nghiên cứu** (research-grade) kết hợp hai bản chất: một **pipeline học máy không giám sát** (clustering khách hàng) và một **web application** nhiều vai trò (RBAC). Vì vậy mục tiêu chất lượng được đặt trên 6 trục:

| Mã | Mục tiêu chất lượng | Ý nghĩa khoa học | Thước đo |
| --- | --- | --- | --- |
| QG-1 | **Correctness (đúng đắn số học)** | Các metric nội bộ (silhouette, Davies–Bouldin, Calinski–Harabasz, WCSS, ARI) phải khớp định nghĩa toán học, không lệch do lỗi số học/biên. | Unit test biên + so khớp công thức |
| QG-2 | **Determinism (tái lập)** | Cùng seed + cùng dữ liệu ⇒ cùng nhãn cụm, cùng metric. Đây là điều kiện bắt buộc của một thí nghiệm NCKH. | Seed-stability tests, SHA-256 |
| QG-3 | **Robustness (bền với dữ liệu thật)** | Dữ liệu bẩn (NA, trùng, hủy đơn, giá âm, thiếu khoá) không được làm sập pipeline hay sinh ra metric `NaN/Inf`. | Black-box edge cases |
| QG-4 | **Authorization (cách ly quyền)** | `admin` được ghi, `marketer` chỉ đọc. Ranh giới quyền phải được phản ánh cả ở API (403) lẫn ở UI (disabled). | RBAC tests + E2E |
| QG-5 | **Performance (hiệu năng)** | API đọc phải trả lời ở mức mili-giây; pipeline 40k dòng × 5 thuật toán phải chạy xong trong thời gian chấp nhận được trên một máy đơn. | Load smoke (`load_smoke.json`) |
| QG-6 | **Security (bảo mật)** | Không có SQLi, không có path traversal qua upload, JWT/bcrypt được dùng đúng. | `npm audit`, phân tích tĩnh, rà soát mã |

---

## 2. Mô hình Kim tự tháp Kiểm thử (Testing Pyramid)

Chiến lược áp dụng mô hình kim tự tháp cổ điển: **nhiều test rẻ và nhanh ở đáy**, **ít test đắt ở đỉnh**. Với dự án này, đáy là unit test cho cả lõi ML và web tier; giữa là integration/black-box qua `TestClient` của FastAPI; đỉnh là E2E browser thật (Playwright) và đo hiệu năng.

```mermaid
flowchart TB
    subgraph TOP["Đỉnh · chậm & đắt · ít"]
        PERF["Hiệu năng<br/>Load smoke (n=200 request, 40k dòng)"]
        SEC["Bảo mật<br/>npm audit · ruff-S · rà soát tĩnh"]
        E2E["E2E UI<br/>Playwright · Chromium thật · 11 ảnh"]
    end
    subgraph MID["Giữa · integration / black-box"]
        BB["Black-box API<br/>TestClient · RBAC · upload · dữ liệu bẩn<br/>concurrency · error handling"]
    end
    subgraph BASE["Đáy · nhanh & rẻ · nhiều"]
        UNIT_WEB["Unit · Web tier<br/>auth · db/models · repository · session"]
        UNIT_ML["Unit · Lõi nghiên cứu<br/>schema_mapper · dbscan_tuning · marketing engine<br/>kmeans · gmm · dbscan · fuzzy · agglomerative · metrics"]
        UNIT_PIPE["Unit · Pipeline & config<br/>preprocessing · features · transformation<br/>evaluation · profiling · benchmark"]
    end
    BASE --> MID --> TOP
```

**Định lượng kim tự tháp (số test thật):**

| Tầng | Nhóm | Số test | Tỉ lệ | Thời gian |
| --- | --- | ---: | ---: | --- |
| Đáy | Unit (lõi ML + pipeline + web tier) | phần lớn trong 3,720 | ~97% | vài giây mỗi file |
| Giữa | Black-box / integration API | 49 (thư mục `tests/backend`, gồm 5 case Phase E2) | ~1.3% | ~50 s |
| Đỉnh | E2E UI (Playwright), Performance, Security | 3 E2E + 2 phép đo + audit | <1% | ~60 s + audit |
| **Tổng** | **Toàn bộ suite (không tính E2E)** | **3,720 passed · 4 skipped** (lần chạy đầy đủ gần nhất) + **5 test Phase E2** | | **708 s** (full suite) · ~50 s (backend) |

> Ghi chú Phase 3: `tests/backend` sau khi sửa BUG-04 là **49 passed · 0 xfailed** (BB-21 chuyển từ xfail sang PASS). Full suite chưa chạy lại sau khi sửa (theo phạm vi Phase 3: không chạy lại 3,720 test).

> Ghi chú: 3 test E2E được `deselect` trong lần chạy suite tiêu chuẩn vì cần Chromium + stack đang chạy; chúng được chạy riêng trong Bước 1 của Phase C (xem [e2e_ui_report.md](e2e_ui_report.md)).

---

## 3. Năm loại kiểm thử: so sánh bản chất

Bảng dưới là phần lý thuyết cốt lõi để đưa thẳng vào báo cáo NCKH: mỗi loại kiểm thử được mô tả theo **bản chất (épistemology của nó — nó "biết" gì về hệ thống)**, **tác dụng**, **công cụ**, **ai thực hiện**, **tiêu chí đạt/không đạt**.

### 3.1 Bảng so sánh tổng hợp

| Tiêu chí | **Hộp trắng** (White-box) | **Hộp đen** (Black-box) | **E2E UI** | **Hiệu năng** | **Bảo mật** |
| --- | --- | --- | --- | --- | --- |
| **Định nghĩa** | Kiểm thử dựa trên việc *nhìn thấy mã nguồn*: cấu trúc điều khiển, nhánh, vòng lặp, biên số học, trạng thái nội bộ. | Kiểm thử *không cần* nhìn mã nguồn: chỉ dùng đặc tả đầu vào/đầu ra qua giao diện công khai (HTTP API). | Kiểm thử *qua giao diện người dùng thật* trong trình duyệt thật, từ thao tác click/gõ đến kết quả render. | Kiểm thử *định lượng phi chức năng*: độ trễ, thông lượng, bộ nhớ, khả năng mở rộng. | Kiểm thử *khả năng chống lạm dụng*: xác thực, phân quyền, injection, path traversal, phụ thuộc lỗi thời. |
| **Câu hỏi nó trả lời** | "Mỗi nhánh/biên có chạy đúng không?" | "Hành vi quan sát được có khớp đặc tả không?" | "Người dùng thật có hoàn thành được luồng nghiệp vụ không?" | "Hệ thống chịu tải được không, nút thắt ở đâu?" | "Kẻ tấn công có lợi dụng được điểm nào?" |
| **Tác dụng chính** | Phủ nhánh, phát hiện lỗi logic sâu, lỗi biên, lỗi số học (NaN/Inf, chia 0). | Xác nhận hợp đồng (contract) API, mã HTTP, RBAC, dữ liệu bẩn, idempotency, concurrency. | Xác nhận trải nghiệm đầu-cuối: đăng nhập → upload → chạy → biểu đồ → phân khúc → marketing; kiểm chứng RBAC hiển thị trên UI. | Định vị nút thắt, đặt baseline cho hồi quy, đề xuất scale. | Phát hiện CVE trong dependency, anti-pattern trong mã. |
| **Công cụ** | `pytest`, `coverage.py`, fixture in-memory | `pytest` + FastAPI `TestClient` (httpx) | `pytest` + **Playwright** (Chromium headless) | script `scripts/run_load_smoke.py` (in-process `TestClient` + `psutil` RSS) | `npm audit`, `ruff --select S` (bộ luật tương đương bandit), rà soát tĩnh |
| **Ai thực hiện** | Lập trình viên / QA khi viết mã | QA / kiểm thử viên độc lập với mã | QA / kiểm thử viên trải nghiệm | Kỹ sư hiệu năng | Kỹ sư bảo mật |
| **Horizon** | Mức hàm/lớp | Mức API/hệ thống | Mức người dùng | Mức hệ thống/tải | Mức hệ thống/phụ thuộc |
| **Tiêu chí ĐẠT** | Không test fail; coverage các module cốt lõi cao (xem STD-01). | Mọi mã HTTP khớp kỳ vọng; không 500 ngoài dự kiến; RBAC chặt. | Mọi bước kịch bản PASS; **không có console error ngoài dự kiến**; ảnh chụp đúng trạng thái. | p95 đọc API < 10 ms; pipeline 40k dòng xong trong phút đầu; RSS < 1 GB. | 0 CVE ở `dependencies` production; 0 phát hiện mức High/Critical trong mã. |
| **Tiêu chí KHÔNG ĐẠT** | Có test đỏ, hoặc nhánh quan trọng không được phủ. | Sai mã HTTP, lộ dữ liệu, marketer ghi được, 500 do dữ liệu bẩn. | Luồng gãy, UI khóa sai quyền, console error lạ. | p95 vượt ngưỡng, RSS tăng không giới hạn, nghẽn I/O. | CVE Critical ở production deps, hardcoded secret thật, SQL nối chuỗi. |
| **Hồ sơ** | [STD-01](whitebox_report.md) | [STD-02](blackbox_report.md) | [STD-03](e2e_ui_report.md) | [STD-04](performance_report.md) | [STD-04 §Bảo mật](performance_report.md) |

### 3.2 Vì sao cần đủ cả năm?

Mỗi loại "mù" trước một lớp lỗi khác nhau, nên chúng **bù trừ** lẫn nhau:

- **Hộp trắng mù trước đặc tả sai:** một hàm có thể đúng 100% theo mã nhưng sai so với yêu cầu nghiệp vụ. → cần hộp đen.
- **Hộp đen mù trước nhánh hiếm:** API trả 200 đúng cho input thường, nhưng nhánh xử lý biên (0 khách, 1 cụm, NA toàn cột) có thể vỡ. → cần hộp trắng phủ nhánh.
- **Cả hai mù trước lỗi tích hợp UI:** API đúng nhưng React không render, quyền không phản ánh lên nút. → cần E2E.
- **E2E mù trước tải và bảo mật:** một luồng chạy 1 người dùng không cho biết 40k dòng mất bao lâu hay JWT có bị giả được không. → cần hiệu năng + bảo mật.

---

## 4. Phương pháp luận khoa học áp dụng

| Nguyên tắc | Áp dụng trong dự án |
| --- | --- |
| **Evidence-before-assertion** | Mọi con số trong bộ STD này lấy từ chạy thật: `reports/testing/coverage.json`, `reports/testing/load_smoke.json`, log `pytest`, ảnh Playwright — không có số liệu bịa. |
| **Reproducibility** | Seed cố định; mỗi ảnh E2E kèm kịch bản thao tác; lệnh chạy lại được ghi ở từng tài liệu. |
| **Test isolation** | Mỗi test dùng backend home tạm (`CS_BACKEND_HOME`), SQLite in-memory / file tạm, không đụng dữ liệu thật. |
| **Idempotency** | Kiểm tra chạy lại cùng dataset cho cùng kết quả (bench_* được seed idempotent). |
| **Negative testing** | Ưu tiên đầu vào sai: file rỗng, sai schema, token giả/hết hạn, marketer cố ghi. |
| **Honest scope** | Các module chưa có test chuyên biệt (ví dụ một số prototype cũ) được ghi nhận trung thực trong coverage thay vì che giấu. |

---

## 5. Tổng hợp kết quả toàn hệ thống

### 5.1 Bảng điểm tổng hợp

| Hạng mục | Kết quả thật | Nguồn |
| --- | --- | --- |
| Tổng số test (không E2E) | **3,720 passed · 4 skipped** trong **708 s** (full suite, Phase E1) | log pytest |
| Test backend/integration bổ sung Phase E2 | `tests/backend`: **49 passed · 0 xfailed** (~50 s, sau Phase 3); `tests/integration`: **3 passed** (134 s) | chạy Phase 2/3 (2026-12-18) |
| Test backend v2.0 (Export · Compare · Audit · Security) | `tests/backend`: **62 passed** (gồm `test_v2_features.py`); frontend `vitest`: **6 passed**; `npm run build` OK | chạy Phase v2.0-A (2026-12-18) |
| CI | GitHub Actions `.github/workflows/ci.yml`: backend `ruff` + `black --check` + `pytest`, frontend `vitest` + `vite build` | workflow |
| Lint | `ruff check .` → **0 lỗi** (đã xoá `import io` thừa ở `scripts/capture_std_screenshots.py`) | ruff 0.16.8 |
| Docker stack (PostgreSQL + FastAPI + Nginx) | `db`/`backend` healthy, `frontend` running; UI :8080 = 200, Swagger :8000/docs = 200 | `docker compose ps` |
| Luồng admin trên Docker | Upload CSV 5k dòng (header tiếng Việt, UTF-8 BOM) → job `SUCCEEDED` (`K-Means`, `GMM`) | `scripts/e2_docker_e2e_check.py` |
| Số dòng PostgreSQL sau kiểm chứng | `datasets=8` · `jobs=1` · `runs=8` · `metrics=37` · `segments=2` · `marketing_campaigns=2` | `psql` trong container `db` |
| Luồng marketer trên Docker | Đọc 4 endpoint = 200; upload/delete/run/ingestion = **403** cả 4 | `scripts/e2_docker_e2e_check.py` |
| Coverage web tier (`backend/`) | **93.1%** (297/319 câu lệnh) | `coverage.json` |
| Coverage lõi then chốt | `schema_mapper` **97.3%** · `marketing/engine` **96.9%** · `dbscan_tuning` **89.4%** · `auth/router` **100%** | `coverage.json` |
| Coverage toàn repository | **10.2%** (2,730/26,774) — phản ánh nhiều module prototype cũ chưa có test chuyên biệt | `coverage.json` |
| Lỗi phát hiện & đã sửa | **4** (BUG-01, BUG-02, BUG-03, BUG-04 đã sửa) · **0 mở** | `docs/report_pack/04_std_testing/blackbox_report.md` §4 |
| Độ trễ đọc API (mean / p95) | `/api/datasets` **2.96 / 3.54 ms** · `/api/results` **2.90 / 3.20 ms** (n=200) | `load_smoke.json` |
| Pipeline 39,774 dòng × 5 thuật toán | **22.4 s**, peak RSS **683 MB**, 3 cụm (k=3) | `load_smoke.json` |
| E2E UI | **11/11 ảnh** chụp thành công; console error 401/400 là *kỳ vọng* |
| E2E UI v2.0 | **4 ảnh mới** (`12`–`15`): export buttons, compare runs, audit logs admin, audit logs marketer khoá; **0 console error** | chạy Playwright Phase v2.0-A |
| Concurrency & bảo mật production | 2 job song song không race; `CS_ENV=production` từ chối JWT secret mặc định và CORS `*`; marketer `403` ở audit | `test_v2_features.py` | chạy Playwright Phase C |
| Bảo mật dependency | `npm audit`: **0** lỗ hổng ở `dependencies` production; 6 ở devDependencies (vite/vitest) | `npm audit` |
| Bảo mật mã nguồn | `ruff --select S`: 3 phát hiện, đều **false-positive / mức thấp** | `ruff` |

### 5.2 Đọc bảng điểm như thế nào (diễn giải khoa học)

- **Coverage 10.2% toàn repo KHÔNG có nghĩa chất lượng thấp.** Mẫu số 26,774 câu lệnh gồm rất nhiều module prototype/legacy (visualization, profiling cũ, end_to_end cũ...) không nằm trong đường chạy production. Trên **phần lõi thực thi** (web tier + các module pipeline/marketing/schema), coverage đạt **73–100%**. Đây là cách đọc coverage đúng khoa học: coverage chỉ có nghĩa khi gắn với phạm vi.
- **3,720 test PASS** chứng minh hành vi hiện tại đúng theo đặc tả đã viết trong test; nó **không** chứng minh "không còn lỗi" (định lý Dijkstra: testing chỉ chứng minh sự có mặt của lỗi, không chứng minh sự vắng mặt).
- **Latency mili-giây** chỉ hợp lý vì kiến trúc "Hybrid Storage": metadata nhỏ trong SQL query, kết quả nặng trong Parquet/JSON trên đĩa.

---

## 6. Bản đồ tài liệu STD

```mermaid
flowchart LR
    O["STD-00<br/>Overview (tài liệu này)"]
    W["STD-01<br/>White-box"]
    B["STD-02<br/>Black-box"]
    E["STD-03<br/>E2E UI + 15 ảnh"]
    P["STD-04<br/>Performance + Security"]
    O --> W --> B --> E --> P
    W -. coverage.json .-> P
    E -. Playwright .-> B
```

| Mã | Tài liệu | Nội dung chính |
| --- | --- | --- |
| STD-00 | `std_overview.md` | Chiến lược, kim tự tháp, so sánh 5 loại kiểm thử, tổng hợp kết quả |
| STD-01 | `whitebox_report.md` | Bản chất hộp trắng, bảng coverage đầy đủ, ma trận unit test cốt lõi |
| STD-02 | `blackbox_report.md` | Kỹ thuật thiết kế test (EP/BVA/Decision table), ma trận test case, Bug Log |
| STD-03 | `e2e_ui_report.md` | 2 kịch bản Admin/Marketer, bảng từng bước, 11 ảnh nhúng kèm chú thích |
| STD-04 | `performance_report.md` | Số liệu load smoke, phân tích nút thắt, khuyến nghị scale, đánh giá bảo mật |

---

## 7. Giới hạn & hạn chế đã biết (Honest Limitations)

1. **Không có mutation testing** (ví dụ `mutmut`) để đo chất lượng *thực sự* của test suite (test có bắt được mutant không). Đề xuất cho giai đoạn sau.
2. **Load smoke chạy in-process** (`TestClient`), không qua mạng thật và không có nhiều client đồng thời; con số độ trễ là **cận dưới lạc quan** so với production sau nginx/PostgreSQL mạng thật. Phase E2 đã kiểm chứng thêm luồng thật qua Docker (PostgreSQL + Nginx) nhưng chỉ ở mức 1 client, không đo tải.
3. **`bandit` / `pip-audit` chưa cài trong môi trường**; thay thế bằng `ruff --select S` (bộ luật bảo mật tương đương phần lớn bandit) + rà soát tĩnh thủ công.
4. **E2E chạy trên Chromium headless duy nhất**; chưa đa trình duyệt (Firefox/WebKit).
5. **Concurrency test** ở mức 2 job song song trong test, chưa ở mức stress hàng trăm job.
6. **BUG-04 mở**: `DELETE /api/datasets/{id}` chưa dọn dữ liệu phụ thuộc trong DB (chi tiết ở [STD-02 §4](blackbox_report.md)).

---

## 8. Phụ lục: Lệnh tái lập

```bash
# 1) Toàn bộ suite (không E2E)
.venv/bin/python -m pytest -q -m "not e2e"

# 2) Coverage dạng bảng
.venv/bin/python -m pytest --cov=src --cov=backend --cov-report=term-missing

# 3) E2E + chụp ảnh (cần backend:8000 + frontend:5173 đang chạy)
.venv/bin/python scripts/capture_std_screenshots.py

# 4) Load smoke
.venv/bin/python scripts/run_load_smoke.py

# 5) Bảo mật
(cd frontend && npm audit --json)
ruff check --select S backend/app/

# 6) Phase E2: Docker end-to-end (cần `docker compose up -d` đang chạy)
docker compose up -d --build
.venv/bin/python scripts/e2_docker_e2e_check.py
docker compose down
```
