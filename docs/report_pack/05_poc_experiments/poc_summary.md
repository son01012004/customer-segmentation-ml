# POC-00 · Tổng quan Proof of Concept

> **Dự án:** Customer Segmentation ML (EPU–CNS–SG–SV–2026 · Phase 2 · Project 13)
> **Tài liệu:** POC Summary · **Ngày lập:** 2026-12-17
> **Nguồn số liệu:** `reports/paper_tables/benchmark_all_datasets.{csv,md}`, `reports/testing/load_smoke.json`, `reports/testing/coverage.json`, log `pytest` Phase C, `docs/architecture/data_sources(_and_benchmark).md`

---

## 1. Mục tiêu Proof of Concept

PoC nhằm chứng minh **tính khả thi kỹ thuật đầu-cuối** của một hệ thống phân khúc khách hàng dựa trên học máy không giám sát, vận hành như một sản phẩm web thật, với các mắt xích:

```mermaid
flowchart LR
    A["Thu thập / nạp<br/>đa schema<br/>7 dataset"] --> B["Lưu trữ lai<br/>PostgreSQL (metadata)<br/>+ Parquet/JSON (kết quả)"]
    B --> C["Tiền xử lý &<br/>đặc trưng RFM<br/>+ feature mở rộng"]
    C --> D["Phân cụm<br/>5 thuật toán<br/>K-Means · Agglo · DBSCAN · GMM · FCM"]
    D --> E["Đánh giá<br/>Silhouette · DBI · CH · WCSS · ARI"]
    E --> F["Gợi ý Marketing<br/>archetype → chiến dịch<br/>(PROPOSAL)"]
    F --> G["Giao diện web<br/>RBAC: admin / marketer"]
```

**Câu hỏi nghiên cứu PoC:** *Có thể xây dựng một pipeline phân khúc khách hàng tái lập được, đa bộ dữ liệu, có kiểm chứng định lượng và vận hành được qua giao diện web nhiều vai trò, trong khuôn khổ một đồ án NCKH sinh viên không?*

---

## 2. Bảng tiêu chí thành công (POC Success Criteria)

Mỗi tiêu chí đối chiếu với **bằng chứng thực tế** trong repo (không suy đoán).

| Mã | Tiêu chí thành công | Ngưỡng đặt ra | Bằng chứng thực tế | Đạt? |
| --- | --- | --- | --- | :---: |
| SC-1 | **Đa bộ dữ liệu** | ≥ 5 dataset khác loại hình | **7 dataset**: Online Retail, Online Retail II, Synthetic, Olist, REES46, Amazon, VN Marketplace | ✅ |
| SC-2 | **Đa thuật toán** | Đúng 5 thuật toán cố định bởi methodology | K-Means, Agglomerative (Ward), DBSCAN, GMM, Fuzzy C-Means | ✅ |
| SC-3 | **Lưu trữ lai** | Metadata quan hệ + kết quả nặng tách riêng | PostgreSQL (8 bảng) cho metadata; Parquet/JSON cho kết quả clustering trên đĩa | ✅ |
| SC-4 | **Độ trễ đọc API** | p95 < 10 ms | `/api/datasets` p95 **3.54 ms**; `/api/results` p95 **3.20 ms** (n=200) | ✅ |
| SC-5 | **Thời gian pipeline** | < 60 s cho ~40k dòng × 5 thuật toán | **22.416 s** cho 39,774 dòng, peak RSS **683 MB** | ✅ |
| SC-6 | **Tỷ lệ test pass** | 100% (không fail) | **3,716 passed · 1 skipped · 0 failed** (696 s) | ✅ |
| SC-7 | **Coverage web tier** | ≥ 80% | **93.1%** (297/319 statements) | ✅ |
| SC-8 | **RBAC** | admin ghi, marketer chỉ đọc | API: marketer → 403 ở 4 endpoint ghi; UI: nút disabled. E2E 11 ảnh xác nhận | ✅ |
| SC-9 | **Tái lập (determinism)** | cùng seed → cùng kết quả | Seed 42; ARI stability đo trên mọi cặp (dataset, algorithm) | ✅ |
| SC-10 | **Bảo mật cơ bản** | 0 CVE production, không SQLi/traversal | npm audit prod deps **0**; không phát hiện SQLi/path traversal; 2 điểm cần xử lý trước deploy (JWT secret, CORS) | ⚠️ một phần |

> **Kết luận tiêu chí:** 9/10 đạt hoàn toàn; SC-10 đạt ở mức "cơ bản" nhưng còn 2 việc bắt buộc trước khi deploy công khai (đặt JWT secret thật, siết CORS) + khuyến nghị rate-limit và TLS.

---

## 3. Bằng chứng định lượng cốt lõi

### 3.1 Quy mô thực nghiệm

| Chỉ số | Giá trị |
| --- | ---: |
| Số bộ dữ liệu thô | 7 |
| Tổng dòng thô (lớn nhất VN Marketplace 1,361,486) | hàng triệu dòng |
| Số khách hàng đưa vào benchmark (lớn nhất REES46 80,698) | 80,698 |
| Số features sau kỹ thuật đặc trưng | 19 – 24 |
| Số cấu hình (dataset × thuật toán) | 7 × 5 = **35** |
| Số giá trị k thử cho chọn k | k = 2..6 |

### 3.2 Chất lượng kỹ thuật phần mềm

| Chỉ số | Giá trị | Nguồn |
| --- | ---: | --- |
| Test pass | 3,716 / 3,716 (1 skip có chủ đích) | log pytest |
| Coverage web tier | 93.1% | coverage.json |
| Coverage module lõi | 72–100% | coverage.json |
| Lỗi phát hiện & đã sửa | 3 (2 thật + 1 flake) | test_report |
| Latency p95 API | 3.20–3.54 ms | load_smoke.json |
| Peak RSS pipeline | 683 MB | load_smoke.json |

---

## 4. Hành trình thực nghiệm (tóm tắt, chi tiết ở các tài liệu sau)

1. **Nạp đa schema** → `SchemaMapper` + 4 adapter đặc thù (Olist, REES46, Amazon, VN) quy về 8 cột canonical. Xem [dataset_analysis.md](dataset_analysis.md).
2. **Lưu trữ lai** → metadata SQL, kết quả file. Xem [SDD](../03_sdd/sdd.md).
3. **Phân cụm 5 thuật toán** → kết quả 35 cấu hình. Xem [benchmark_interpretation.md](benchmark_interpretation.md).
4. **Gợi ý Marketing** → archetype rule-based, non-binding. Xem [marketing_implications.md](marketing_implications.md).
5. **Giao diện web RBAC** → 11 ảnh E2E. Xem [STD-03](../04_std_testing/e2e_ui_report.md).

---

## 5. Kết luận PoC

**Khả thi và đã được kiểm chứng.** PoC chứng minh rằng trong phạm vi một đồ án sinh viên có thể:
- xử lý **7 bộ dữ liệu TMĐT khác nhau** qua một schema chuẩn duy nhất;
- chạy **5 thuật toán phân cụm** với đánh giá định lượng đầy đủ (nội bộ + ổn định + chi phí);
- đóng gói thành **ứng dụng web RBAC** hoạt động được, có kiểm thử tự động ở mức ~93% coverage web tier;
- duy trì **tính tái lập** (seed, SHA-256, manifest).

**Hạn chế đã ghi nhận trung thực:** DBSCAN suy biến trên 2 dataset lớn; khuyến nghị Marketing chưa qua A/B testing; load smoke chạy in-process; k=2 thắng theo silhouette nội bộ trên hầu hết dataset (cần diễn giải thận trọng, xem [benchmark_interpretation.md §5](benchmark_interpretation.md)).

---

## 6. Hướng phát triển tiếp theo

| # | Hướng | Giá trị khoa học |
| --- | --- | --- |
| N-1 | **Multi-seed `mean ± std`** thay vì một seed | Báo cáo khoảng bất định của mọi metric, đạt chuẩn công bố |
| N-2 | **Kiểm định thống kê** Friedman + hậu kiểm Wilcoxon có hiệu chỉnh Holm | Kết luận "thuật toán nào khác biệt có ý nghĩa" thay vì chỉ so trung bình |
| N-3 | **A/B testing Marketing thực tế** | Nâng khuyến nghị từ `PROPOSAL` lên bằng chứng nhân quả |
| N-4 | **CI/CD + production secrets** | Tự động hoá test suite, quản lý JWT secret/CORS an toàn |
| N-5 | **Mutation testing** | Đo chất lượng thực của test suite chứ không chỉ coverage |
| N-6 | **Tách worker (Celery/Redis)** | Mở rộng quy mô 100k–1M+ dòng |

```mermaid
flowchart LR
    NOW["PoC hiện tại<br/>7 dataset · 5 thuật toán<br/>1 seed · PROPOSAL"] --> N1["N-1 Multi-seed<br/>mean ± std"]
    N1 --> N2["N-2 Friedman / Wilcoxon<br/>có hiệu chỉnh"]
    N2 --> N3["N-3 A/B testing<br/>Marketing thật"]
    NOW --> N4["N-4 CI/CD + secrets"]
    NOW --> N5["N-5 Mutation testing"]
    NOW --> N6["N-6 Celery/Redis<br/>100k–1M+"]
```
