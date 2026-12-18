# STD-03 · Báo cáo Kiểm thử Đầu-cuối qua Giao diện (E2E UI Testing)

> **Dự án:** Customer Segmentation ML · Phase C · STD · cập nhật v2.0
> **Ngày lập:** 2026-12-17 · **Cập nhật v2.0:** 2026-12-18 · **Công cụ:** Playwright 1.66 · Chromium headless · viewport 1440×900 (ảnh gốc) / 1440×1000 (v2.0)
> **Script:** `scripts/capture_std_screenshots.py`, `scripts/capture_v2_screenshots.py` · **Ảnh:** `docs/report_pack/04_std_testing/screenshots/`
> **Môi trường chạy:** backend `uvicorn` @ `127.0.0.1:8000` (CS_BACKEND_HOME tạm, seed 7 dataset benchmark + 2 user) · frontend `vite` @ `127.0.0.1:5173`

---

## 1. Kiểm thử E2E UI là gì và tại sao dùng ở đây

**Bản chất.** Kiểm thử E2E (*End-to-End*) qua UI là mức kiểm thử cao nhất về mặt hành vi người dùng: driver tự động (Playwright) điều khiển **trình duyệt thật** (Chromium), thực hiện chuỗi thao tác thật (gõ, click, chọn file, cuộn), rồi **khẳng định** trên DOM đã render, biểu đồ đã vẽ, và ảnh chụp trạng thái. Không có mock: React, `fetch`, FastAPI, SQLite, pipeline ML, Recharts đều chạy thật.

**Tại sao khác hộp trắng/hộp đen?** Hộp đen kiểm HTTP API bằng `TestClient` (không có trình duyệt). E2E kiểm thêm một tầng mà cả hai đều mù: **tầng hiển thị & tích hợp phía client** — React có render đúng không, quyền có phản ánh lên nút bấm không, Recharts có vẽ SVG không, thông báo lỗi có hiện ra không. Một API trả 200 hoàn hảo vẫn có thể hiện ra màn hình trắng nếu React vỡ.

**Đặc điểm khoa học của Playwright:** auto-waiting (chờ element *actionable* thay vì `sleep`), web-first assertions (`to_be_visible`, `to_have_text`), và trace/screenshot khi fail → giảm flake và làm bằng chứng có thể tái lập.

---

## 2. Hai kịch bản người dùng thật

### 2.1 Persona Admin (được ghi)

```mermaid
sequenceDiagram
    actor A as Admin
    participant UI as Dashboard (React)
    participant API as FastAPI
    participant ML as Clustering pipeline
    A->>UI: Mở trang → form login (gợi ý demo)
    A->>UI: Nhập sai mật khẩu
    UI->>API: POST /auth/login/json
    API-->>UI: 401 Unauthorized
    UI-->>A: Hiện thông báo lỗi rõ ràng
    A->>UI: Đăng nhập admin/admin123
    UI->>API: POST /auth/login/json
    API-->>UI: 200 + JWT
    UI-->>A: Header + badge ADMIN + tab Upload & Run
    A->>UI: Upload file sai schema
    UI->>API: POST /datasets/upload
    API-->>UI: 400 schema mapping failed (thông điệp thân thiện)
    A->>UI: Upload file foreign-schema hợp lệ
    UI->>API: POST /datasets/upload
    API-->>UI: 200 dataset_id
    A->>UI: Chọn dataset + Run pipeline
    UI->>API: POST /jobs/run
    API->>ML: KMeans / DBSCAN / GMM / Agglomerative / Fuzzy C-Means trên RFM
    ML-->>API: run_id + metrics + segments + marketing
    API-->>UI: 202 → poll → SUCCEEDED
    UI-->>A: Tab Results: bảng 5 thuật toán, bar chart, pie chart, segment cards, marketing PROPOSAL
    A->>UI: Tab Ingestion
    UI-->>A: Scheduler controls ENABLED (admin)
```

### 2.2 Persona Marketer (chỉ đọc)

```mermaid
sequenceDiagram
    actor M as Marketer
    participant UI as Dashboard (React)
    participant API as FastAPI
    M->>UI: Đăng nhập marketer/marketer123
    UI->>API: POST /auth/login/json
    API-->>UI: 200 + JWT (role=marketer)
    UI-->>M: Badge MARKETER
    Note over UI,M: Upload/Run bị DISABLED, có dòng "Read-only role"
    M->>UI: Tab Results
    UI-->>M: Đọc được (khi có run) toàn bộ biểu đồ & phân khúc
    M->>UI: Tab Ingestion
    UI-->>M: Nút Enable/Disable DISABLED
    M->>UI: Logout
    UI-->>M: Quay lại form login
```

**Khác biệt cốt lõi giữa hai persona** được khẳng định ở cả API (403) lẫn UI (disabled) — đây là điểm mạnh của E2E: nó chứng minh **quyền được phản ánh nhất quán trên cả hai tầng**.

---

## 3. Bảng từng bước thực hiện

| Bước | Vai trò | Thao tác | Kết quả mong đợi | Trạng thái | Ảnh minh họa |
| ---: | --- | --- | --- | --- | --- |
| 1 | Khách | Mở trang, xoá username/password | Form login + gợi ý demo hiển thị | **PASS** | [01](#img-01) |
| 2 | Khách | Nhập sai mật khẩu, submit | Thông báo lỗi rõ ràng hiển thị | **PASS** | [02](#img-02) |
| 3 | Admin | Đăng nhập đúng | Header + badge `ADMIN` + tab Upload & Run | **PASS** | [03](#img-03) |
| 4 | Admin | Upload file `{foo,bar}` | Lỗi 400 thân thiện | **PASS** | [04](#img-04) |
| 5 | Admin | Upload foreign-schema hợp lệ, chạy pipeline | Tab Results: tổng quan + bảng metric 5 thuật toán | **PASS** | [05](#img-05) |
| 6 | Admin | Cuộn xuống vùng biểu đồ | Bar chart silhouette + Pie chart phân bổ cụm (Recharts SVG) | **PASS** | [06](#img-06) |
| 7 | Admin | Cuộn tới segment cards & marketing | Card phân khúc + đề xuất chiến dịch PROPOSAL | **PASS** | [07](#img-07) |
| 8 | Admin | Mở tab Ingestion | Scheduler controls **enabled** | **PASS** | [08](#img-08) |
| 9 | Marketer | Đăng nhập marketer | Badge `MARKETER`, upload/run **disabled** | **PASS** | [09](#img-09) |
| 10 | Marketer | Mở tab Results | Read-only, đọc được | **PASS** | [10](#img-10) |
| 11 | Marketer | Mở tab Ingestion | Enable/Disable **disabled** | **PASS** | [11](#img-11) |
| 12 | Marketer | Logout | Quay lại form login | **PASS** | — |

> Tổng: **15/15 ảnh** chụp thành công (11 ảnh gốc + 4 ảnh v2.0). Console error ghi nhận: **401** (bước 2, kỳ vọng) và **400** (bước 4, kỳ vọng) — không có console error *ngoài dự kiến*. Không có `favicon` error. Lần chụp v2.0: **0 console error**.

---

## 4. Ảnh màn hình (chèn trực tiếp từ `screenshots/`)

<a id="img-01"></a>
### 4.1 `01_login_empty.png` · Form đăng nhập ban đầu
![01_login_empty](screenshots/01_login_empty.png)
**Mô tả:** Form đăng nhập ở trạng thái "sạch" với hai ô nhập trống và khối **Demo accounts** gợi ý `admin / admin123 (ADMIN)` và `marketer / marketer123 (MARKETER)`. Đây là điểm vào của toàn bộ ứng dụng; gợi ý demo giúp người chấm/người dùng thử nhanh mà không cần tài liệu ngoài.
**Khẳng định trong script:** `.login-card` visible, không còn giá trị mặc định trong ô nhập.

<a id="img-02"></a>
### 4.2 `02_login_error.png` · Đăng nhập thất bại
![02_login_error](screenshots/02_login_error.png)
**Mô tả:** Sau khi nhập `admin` / sai mật khẩu và submit, khối `.error` hiển thị thông điệp lỗi rõ ràng (thay vì im lặng hay màn hình trắng). Đây là minh chứng cho *error handling phía client*: lỗi 401 từ API được bắt trong `try/catch` và render thành thông báo người đọc hiểu được.
**Khẳng định:** `.error` visible; console có 401 (kỳ vọng).

<a id="img-03"></a>
### 4.3 `03_admin_upload_tab.png` · Tab Upload & Run (admin)
![03_admin_upload_tab](screenshots/03_admin_upload_tab.png)
**Mô tả:** Giao diện admin sau đăng nhập: header có badge `ADMIN`, tab **Upload & Run** với (1) form upload file + vùng Column Mapping, (2) khối chạy pipeline (chọn dataset, ngân sách marketing, nút Run). Với admin, toàn bộ fieldset được **mở khoá**.
**Khẳng định:** `.role-badge` == `ADMIN`.

<a id="img-04"></a>
### 4.4 `04_admin_upload_invalid_400.png` · Upload file sai schema → lỗi 400
![04_admin_upload_invalid_400](screenshots/04_admin_upload_invalid_400.png)
**Mô tả:** Upload file CSV chỉ có cột `{foo, bar}` bị từ chối. Thông điệp hiển thị (thật): *"schema mapping failed: cannot map required canonical columns ['InvoiceDate', 'Quantity']; dataset columns were ['foo', 'bar']. Provide an explicit mapping or a dataset with recognised aliases."* Đây chính là hành vi sau khi sửa **BUG-01** — thay vì lưu rác với 200, hệ thống báo lỗi 400 chỉ đúng cột thiếu.
**Khẳng định:** `.error` visible; console có 400 (kỳ vọng).

<a id="img-05"></a>
### 4.5 `05_admin_results_overview.png` · Tab Results – tổng quan
![05_admin_results_overview](screenshots/05_admin_results_overview.png)
**Mô tả:** Sau khi upload dataset foreign-schema hợp lệ và chạy pipeline, UI tự chuyển sang **Results**. Trang hiển thị tiêu đề `dataset · k = <k>`, vùng biểu đồ, **bảng so sánh 5 thuật toán** (silhouette / Davies–Bouldin / Calinski–Harabasz / WCSS / runtime…), các card phân khúc và panel marketing. Đây là "màn hình chứng minh" rằng pipeline ML, lưu trữ và render đều nối đúng đầu-cuối.
**Khẳng định:** heading "Algorithm comparison (silhouette)" visible; `table` visible; `svg.recharts-surface` visible.

<a id="img-06"></a>
### 4.6 `06_admin_results_charts.png` · Biểu đồ Recharts
![06_admin_results_charts](screenshots/06_admin_results_charts.png)
**Mô tả:** Cận cảnh vùng `.charts`: **bar chart** so sánh silhouette của 5 thuật toán (trục Y khoảng [−1, 1] theo định nghĩa silhouette) và **pie chart** phân bổ kích thước cụm, mỗi lát cắt tô màu theo archetype. Ảnh này là bằng chứng cho *dynamic visualization*: dữ liệu thật từ run được Recharts vẽ thành SVG.
**Khẳng định:** `svg.recharts-surface` visible trước khi chụp; chờ 800 ms cho animation vẽ xong.

<a id="img-07"></a>
### 4.7 `07_admin_marketing_cards.png` · Phân khúc & đề xuất Marketing
![07_admin_marketing_cards](screenshots/07_admin_marketing_cards.png)
**Mô tả:** Phần dưới trang: các **segment card** (archetype, confidence, KPIs, message angle) và **panel marketing** với đề xuất chiến dịch (`PROPOSAL`) sinh bởi `marketing/engine.py` (MKT-01..05). Đây là đầu ra nghiên cứu có thể dùng cho báo cáo: phân khúc → hành động tiếp thị.
**Khẳng định:** `.segments` visible sau khi cuộn tới.

<a id="img-08"></a>
### 4.8 `08_admin_ingestion_tab.png` · Tab Ingestion (admin)
![08_admin_ingestion_tab](screenshots/08_admin_ingestion_tab.png)
**Mô tả:** Tab **Ingestion** với panel "Automated ingestion": chọn connector (watch folder / mock API), đường dẫn nguồn, chu kỳ, và hai nút **Enable/Disable**. Với admin hai nút ở trạng thái **enabled**; bên dưới là khối trạng thái JSON của scheduler.
**Khẳng định:** heading "Automated ingestion" visible; nút Enable `to_be_enabled`.

<a id="img-09"></a>
### 4.9 `09_marketer_upload_locked.png` · Marketer – Upload bị khoá
![09_marketer_upload_locked](screenshots/09_marketer_upload_locked.png)
**Mô tả:** Đăng nhập `marketer` → badge `MARKETER`. Toàn bộ form upload và nút **Run pipeline** bị **disabled**, kèm dòng *"Read-only role: upload is disabled."* Ảnh này là đối chứng trực tiếp với ảnh 03 (admin mở khoá) — chứng minh RBAC được phản ánh lên UI chứ không chỉ ở API.
**Khẳng định:** badge == `MARKETER`; nút Run pipeline `to_be_disabled`; `input[type=file]` `to_be_disabled`.

<a id="img-10"></a>
### 4.10 `10_marketer_results_readonly.png` · Marketer – Results chỉ đọc
![10_marketer_results_readonly](screenshots/10_marketer_results_readonly.png)
**Mô tả:** Marketer mở tab **Results**: nếu chưa có run trong phiên, hiện thông điệp *"Run the pipeline first to see results here."* Điều quan trọng: marketer **vẫn đọc được** kết quả (không bị chặn đọc), chỉ không thể kích hoạt run mới. Trạng thái này phản ánh bảng quyết định RBAC: đọc = 200, ghi = 403.
**Khẳng định:** thông điệp hướng dẫn visible; tab truy cập được.

<a id="img-11"></a>
### 4.11 `11_marketer_ingestion_locked.png` · Marketer – Ingestion bị khoá
![11_marketer_ingestion_locked](screenshots/11_marketer_ingestion_locked.png)
**Mô tả:** Marketer mở tab **Ingestion**: nút **Enable** và **Disable** đều **disabled**, kèm *"Read-only role: ingestion controls are disabled."* Đối chứng với ảnh 08. Scheduler là thao tác ghi (thay đổi trạng thái nền) nên đúng theo RBAC phải bị chặn với marketer.
**Khẳng định:** cả hai nút `to_be_disabled`.

---

<a id="img-12"></a>
### 4.12 `12_v2_export_buttons.png` · v2.0 – Nút xuất CSV/XLSX
![12_v2_export_buttons](screenshots/12_v2_export_buttons.png)
**Mô tả:** Sau khi chạy pipeline, mỗi card phân khúc và vùng kết quả có cụm nút **Export CSV** / **Export Excel** (`ExportButtons.jsx`). File CSV được mã hoá UTF-8 kèm BOM để Excel mở đúng tiếng Việt; XLSX sinh bằng `openpyxl`. Đây là minh chứng cho US-19 / FR-I8.
**Khẳng định:** `.export-buttons` visible; marketer cũng xuất được (chỉ đọc dữ liệu).

<a id="img-13"></a>
### 4.13 `13_v2_compare_runs.png` · v2.0 – So sánh 2 Run
![13_v2_compare_runs](screenshots/13_v2_compare_runs.png)
**Mô tả:** Panel `CompareRuns.jsx`: chọn 2 run từ dropdown, bấm **Compare**, hiện bảng metric cạnh nhau, tỷ trọng phân khúc và biểu đồ cột đôi. Khi hai run không cùng tập khách hàng, cờ `comparable_customers = false` cảnh báo rằng ma trận chuyển dịch chỉ tính trên phần giao. Minh chứng US-20 / FR-I9.
**Khẳng định:** `.compare-runs table` và `.compare-runs .chart` visible.

<a id="img-14"></a>
### 4.14 `14_v2_admin_audit_logs.png` · v2.0 – Audit Log (admin)
![14_v2_admin_audit_logs](screenshots/14_v2_admin_audit_logs.png)
**Mô tả:** Tab **Audit Log** khi đăng nhập admin: bảng nhật ký thao tác (thời điểm, actor, action như `UPLOAD_DATASET`, target). Bản ghi `target_id` là chuỗi không FK cứng nên vẫn còn sau khi dataset bị xoá. Minh chứng US-21 / FR-I10, FR-I11.
**Khẳng định:** `td .audit-action` có `UPLOAD_DATASET` visible.

<a id="img-15"></a>
### 4.15 `15_v2_marketer_audit_locked.png` · v2.0 – Audit Log bị khoá với marketer
![15_v2_marketer_audit_locked](screenshots/15_v2_marketer_audit_locked.png)
**Mô tả:** Marketer mở tab Audit Log → trạng thái **khoá rõ ràng** (`data-testid="audit-locked"`), tương ứng API trả **403**. Đối chứng trực tiếp với ảnh 14 và thể hiện RBAC nhất quán ở cả API lẫn UI.
**Khẳng định:** `audit-locked` visible.

---

## 5. Ma trận truy vết E2E ↔ Yêu cầu

| Ảnh | Yêu cầu liên quan (SRS) | Loại |
| --- | --- | --- |
| 01, 02 | FR-A* xác thực, login/error | Happy + Negative |
| 03, 04 | FR-U* upload, validation schema | Happy + Negative |
| 05, 06, 07 | FR-R* kết quả, biểu đồ, phân khúc, marketing | Happy |
| 08 | FR-I* ingestion scheduler (admin) | Happy |
| 09, 10, 11 | FR-Rbac* cách ly quyền admin/marketer | Negative/Authorization |
| 12 | FR-I8 export CSV/XLSX | Happy |
| 13 | FR-I9 compare runs | Happy |
| 14, 15 | FR-I10, FR-I11 audit log + 403 marketer | Happy + Authorization |

---

## 6. Quan sát & rút ra

1. **RBAC nhất quán hai tầng:** cùng một quyết định (admin ghi / marketer đọc) được thể hiện ở API (403) và ở UI (disabled). E2E là loại kiểm thử duy nhất chứng minh được sự nhất quán này.
2. **Thông báo lỗi thân thiện:** cả 401 (đăng nhập) lẫn 400 (upload) đều render thành thông điệp đọc được, không phải mã lỗi thô.
3. **Biểu đồ thật:** Recharts vẽ từ dữ liệu run thật → xác nhận toàn chuỗi dữ liệu từ ML đến SVG.
4. **Không có console error ngoài dự kiến:** hai lỗi 401/400 là *chủ đích của kịch bản*, không phải lỗi ẩn.

**Hạn chế:** chỉ Chromium headless, 1 viewport 1440×900; chưa đa trình duyệt / responsive mobile.

---

## 7. Lệnh tái lập

```bash
# Terminal 1: backend (seed 7 dataset + users)
CS_BACKEND_HOME=/tmp/cs_phase_c_home .venv/bin/python -m backend.app.seed
CS_BACKEND_HOME=/tmp/cs_phase_c_home .venv/bin/uvicorn backend.app.main:app --port 8000

# Terminal 2: frontend
cd frontend && npx vite --port 5173 --strictPort

# Terminal 3: chụp ảnh
.venv/bin/python scripts/capture_std_screenshots.py
# 4 ảnh v2.0 (12–15)
.venv/bin/python scripts/capture_v2_screenshots.py
```
