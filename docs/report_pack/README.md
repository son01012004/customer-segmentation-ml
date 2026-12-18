# Report Pack · Bộ hồ sơ báo cáo NCKH

> **Dự án:** Customer Segmentation ML (EPU–CNS–SG–SV–2026 · Phase 2 · Project 13)
> **Cập nhật:** 2026-12-18 (v2.0 Enterprise & Paper-ready: export CSV/XLSX, compare runs, audit log, CI, hardening figures, paper outline; trước đó Peer-Review Hardening Phase 1–3: kiểm định thống kê, data lineage 7 bộ, sửa BUG-04 cascade delete) · **Tổng:** 73 tài liệu/bảng/hình gộp + 33 file hình đơn lẻ + 2 file số liệu thô

Bộ hồ sơ tài liệu phục vụ viết **báo cáo NCKH / đồ án / bài báo quốc tế**. Mỗi thư mục ứng với một sản phẩm tài liệu phần mềm chuẩn: user stories → SRS → SDD → STD → POC, cộng kho asset bảng/hình.

---

## 1. Cây thư mục

```text
docs/report_pack/
├── README.md                          # ← file này (bản đồ điều hướng)
├── 01_user_stories/
│   └── user_stories.md                # 21 User Stories, 7 Epic, MoSCoW, AC, Mermaid
├── 02_srs/
│   └── srs.md                         # IEEE 830 SRS: FR/NFR + Traceability Matrix
├── 03_sdd/
│   ├── sdd.md                         # 3-tier arch, 18 API, sequence diagrams
│   ├── erd_database.md                # ERD 9 bảng (audit_logs) + Data Dictionary
│   └── algorithm_diagrams/
│       ├── pipeline_end_to_end.md     # Pipeline đầu-cuối (Mermaid)
│       └── clustering_algorithms.md   # Công thức + ví dụ 5 thuật toán
├── 04_std_testing/
│   ├── std_overview.md                # Chiến lược test, kim tự tháp, so sánh 5 loại
│   ├── whitebox_report.md             # Coverage + unit test matrix
│   ├── blackbox_report.md             # BB-01..34 + Bug Log
│   ├── e2e_ui_report.md               # Kịch bản Admin/Marketer + 15 ảnh
│   ├── performance_report.md          # Load smoke + Security Assessment
│   └── screenshots/                   # 15 ảnh UI thật (Playwright)
├── 05_poc_experiments/
│   ├── poc_summary.md                 # Mục tiêu PoC + Success Criteria
│   ├── dataset_analysis.md            # Phân tích 7 bộ dữ liệu
│   ├── benchmark_interpretation.md    # Diễn giải 5×7 + bảng khuyến nghị
│   ├── statistical_validation.md     # Peer-review hardening: size distribution, multi-seed, Friedman/Wilcoxon, ablation
│   ├── data_lineage_per_dataset.md   # Data lineage 7 bộ: adapter · cleaning · features · ma trận đối chiếu
│   ├── paper_draft_outline_vi.md     # Dàn ý bài báo quốc tế (tiếng Việt) + 3 câu phản biện
│   └── marketing_implications.md      # Archetype → chiến lược + giới hạn
└── 06_assets/
    ├── metrics_raw_for_plotting.md      # số liệu thô đầy đủ để tự vẽ lại hình
    ├── metrics_raw_for_plotting.csv     # bản CSV import Excel/Origin/R/Matplotlib
    ├── tables/                        # benchmark_{all,per-dataset,k_selection}.{csv,md,tex} + run.json + 4 bảng hardening (size distribution, multi-seed, statistical tests, ablation)
    └── figures/                       # 12 hình gộp (4 hình × {pdf,svg,png 300 DPI})
        └── individual/                # 11 hình đơn lẻ × {png 300 DPI, pdf, svg} + README chỉ mục
```

---

## 2. Mục lục điều hướng

### 2.1 Tài liệu

| ID | Tài liệu | File | Nội dung tóm tắt |
| --- | --- | --- | --- |
| US | User Stories | [01_user_stories/user_stories.md](01_user_stories/user_stories.md) | 21 stories, 7 epic, MoSCoW, AC Given/When/Then, use-case & sequence |
| SRS | Đặc tả yêu cầu | [02_srs/srs.md](02_srs/srs.md) | FR-A1..FR-I11, NFR hiệu năng/bảo mật/CI, Traceability Matrix |
| SDD | Thiết kế hệ thống | [03_sdd/sdd.md](03_sdd/sdd.md) | Kiến trúc 3 tầng, Hybrid Storage, 18 API contract, 4 sequence diagram |
| ERD | Thiết kế CSDL | [03_sdd/erd_database.md](03_sdd/erd_database.md) | ERD 9 bảng (thêm `audit_logs`), Data Dictionary, lý do lưu trữ lai |
| PIPE | Pipeline đầu-cuối | [03_sdd/algorithm_diagrams/pipeline_end_to_end.md](03_sdd/algorithm_diagrams/pipeline_end_to_end.md) | 7 dataset → Marketing PROPOSAL, module mapping |
| ALGO | Chi tiết 5 thuật toán | [03_sdd/algorithm_diagrams/clustering_algorithms.md](03_sdd/algorithm_diagrams/clustering_algorithms.md) | Công thức LaTeX, flowchart, ví dụ tính tay, độ phức tạp |
| STD-00 | Tổng quan kiểm thử | [04_std_testing/std_overview.md](04_std_testing/std_overview.md) | Kim tự tháp, so sánh White/Black/E2E/Perf/Security, tổng hợp kết quả |
| STD-01 | Hộp trắng | [04_std_testing/whitebox_report.md](04_std_testing/whitebox_report.md) | Coverage đầy đủ + 6 nhóm unit test cốt lõi |
| STD-02 | Hộp đen | [04_std_testing/blackbox_report.md](04_std_testing/blackbox_report.md) | EP/BVA/Decision table, BB-01..34, Bug Log BUG-01..04 |
| STD-03 | E2E UI | [04_std_testing/e2e_ui_report.md](04_std_testing/e2e_ui_report.md) | 2 kịch bản + bảng bước + **15 ảnh nhúng** |
| STD-04 | Hiệu năng & bảo mật | [04_std_testing/performance_report.md](04_std_testing/performance_report.md) | Latency/p95, nút thắt, khuyến nghị scale, Security Assessment |
| POC-00 | Tổng quan PoC | [05_poc_experiments/poc_summary.md](05_poc_experiments/poc_summary.md) | Mục tiêu, Success Criteria (SC-1..10), hướng phát triển |
| POC-01 | Phân tích dữ liệu | [05_poc_experiments/dataset_analysis.md](05_poc_experiments/dataset_analysis.md) | 7 bộ dữ liệu chi tiết + khái quát hóa |
| POC-02 | Diễn giải benchmark | [05_poc_experiments/benchmark_interpretation.md](05_poc_experiments/benchmark_interpretation.md) | Bảng 5×7 đầy đủ + DBSCAN + REES46 + đánh đổi + khuyến nghị |
| POC-03 | Ứng dụng Marketing | [05_poc_experiments/marketing_implications.md](05_poc_experiments/marketing_implications.md) | Cơ chế MKT-01..05, bảng chiến lược, giới hạn PROPOSAL |
| POC-04 | Kiểm định thống kê | [05_poc_experiments/statistical_validation.md](05_poc_experiments/statistical_validation.md) | Cluster size distribution, multi-seed `mean ± std`, Friedman/Wilcoxon, ablation C7 & DBSCAN tuning |
| POC-05 | Data lineage | [05_poc_experiments/data_lineage_per_dataset.md](05_poc_experiments/data_lineage_per_dataset.md) | Nguồn · join/subsample · cleaning · features cho cả 7 bộ + ma trận đối chiếu |
| PAPER | Dàn ý bài báo | [05_poc_experiments/paper_draft_outline_vi.md](05_poc_experiments/paper_draft_outline_vi.md) | Cấu trúc IEEE/Springer/Scopus + trả lời 3 câu phản biện + link tới bảng/hình |

### 2.2 Bảng số liệu (`06_assets/tables/`)

| Nhóm | File | Dùng khi |
| --- | --- | --- |
| Tổng hợp 7 dataset × 5 thuật toán | [benchmark_all_datasets.csv](06_assets/tables/benchmark_all_datasets.csv) · [.md](06_assets/tables/benchmark_all_datasets.md) · [.tex](06_assets/tables/benchmark_all_datasets.tex) | Bảng chính của chương thực nghiệm |
| Từng dataset | [online_retail](06_assets/tables/benchmark_online_retail.md) · [online_retail_ii](06_assets/tables/benchmark_online_retail_ii.md) · [synthetic](06_assets/tables/benchmark_synthetic.md) · [olist](06_assets/tables/benchmark_olist.md) · [rees46](06_assets/tables/benchmark_rees46.md) · [amazon](06_assets/tables/benchmark_amazon.md) · [vn_marketplace](06_assets/tables/benchmark_vn_marketplace.md) | Mỗi mục phân tích dataset |
| Tổng hợp gộp | [benchmark_combined.md](06_assets/tables/benchmark_combined.md) | Bảng phụ lục |
| Chọn k | [k_selection.md](06_assets/tables/k_selection.md) · [.tex](06_assets/tables/k_selection.tex) | Phần chọn số cụm, elbow |
| Provenance | [benchmark_run.json](06_assets/tables/benchmark_run.json) | Tái lập: seed, raw rows, sampling caps |
| Cluster size distribution | [cluster_size_distribution.csv](06_assets/tables/cluster_size_distribution.csv) · [.md](06_assets/tables/cluster_size_distribution.md) | Cụm lớn/nhỏ nhất, noise %, mảng kích thước |
| Multi-seed | [multiseed_summary.csv](06_assets/tables/multiseed_summary.csv) · [.md](06_assets/tables/multiseed_summary.md) · [.tex](06_assets/tables/multiseed_summary.tex) | `mean ± std` Silhouette/DBI/CH + ARI giữa seed |
| Kiểm định thống kê | [statistical_tests.csv](06_assets/tables/statistical_tests.csv) · [.md](06_assets/tables/statistical_tests.md) | Friedman + pairwise Wilcoxon (α = 0,05) |
| Ablation | [ablation_study.csv](06_assets/tables/ablation_study.csv) · [.md](06_assets/tables/ablation_study.md) · [.tex](06_assets/tables/ablation_study.tex) | StandardScaler vs C7; DBSCAN default vs tuned |

> Mỗi bảng có 3 định dạng: `.csv` (xử lý số), `.md` (đọc/dán nhanh), `.tex` (dán thẳng LaTeX cho bài báo).

### 2.3 Hình vẽ (`06_assets/figures/`)

| Hình | Định dạng | Dùng khi |
| --- | --- | --- |
| `comparison_bars` | [pdf](06_assets/figures/comparison_bars.pdf) · [svg](06_assets/figures/comparison_bars.svg) · [png](06_assets/figures/comparison_bars.png) | So sánh thuật toán (metric) |
| `elbow_silhouette` | [pdf](06_assets/figures/elbow_silhouette.pdf) · [svg](06_assets/figures/elbow_silhouette.svg) · [png](06_assets/figures/elbow_silhouette.png) | Chọn k (elbow + silhouette) |
| `pca_clusters` | [pdf](06_assets/figures/pca_clusters.pdf) · [svg](06_assets/figures/pca_clusters.svg) · [png](06_assets/figures/pca_clusters.png) | Trực quan cụm PCA |
| `rfm_radar` | [pdf](06_assets/figures/rfm_radar.pdf) · [svg](06_assets/figures/rfm_radar.svg) · [png](06_assets/figures/rfm_radar.png) | Hồ sơ RFM theo phân khúc |

> `.pdf` cho LaTeX, `.svg` cho chỉnh sửa vector, `.png` (300 DPI) cho Word/PowerPoint/slide.

### 2.4 Số liệu thô để tự vẽ hình (`06_assets/`)

| File | Dùng khi |
| --- | --- |
| [metrics_raw_for_plotting.md](06_assets/metrics_raw_for_plotting.md) | Bảng đầy đủ 5 thuật toán × 7 dataset (Silhouette, DBI, CH, WCSS, ARI, Noise %, Runtime, Peak Memory, n_samples_used) + k-selection, kèm quy ước đọc số và snippet code vẽ |
| [metrics_raw_for_plotting.csv](06_assets/metrics_raw_for_plotting.csv) | Import thẳng vào Excel / Origin / R / Matplotlib / TikZ (70 dòng: 35 benchmark + 35 k-selection) |

### 2.5 Hình đơn lẻ (`06_assets/figures/individual/`)

7 biểu đồ đơn lẻ × {`.png` 300 DPI, `.pdf`, `.svg`}, kèm [README chỉ mục](06_assets/figures/individual/README.md)
(loại biểu đồ, nguồn dữ liệu, gợi ý luận điểm): `fig_silhouette_by_dataset`, `fig_dbi_by_dataset`,
`fig_ch_by_dataset`, `fig_ari_stability_by_dataset`, `fig_runtime_by_dataset`,
`fig_dbscan_noise_comparison`, `fig_k_selection_curves`.

v2.0 bổ sung 4 biểu đồ hardening (tổng 11 biểu đồ × 3 định dạng = 33 file):
`fig_cluster_size_balance`, `fig_ablation_c7_vs_standard`, `fig_ablation_dbscan_tuning`,
`fig_multiseed_stability` (sinh bằng `scripts/export_hardening_figures.py`).

### 2.6 Ảnh UI (`04_std_testing/screenshots/`)

11 ảnh gốc: từ `01_login_empty.png` (đăng nhập) → `04_admin_upload_invalid_400.png` (lỗi upload) → `05..07` (kết quả & marketing admin) → `08` (ingestion admin) → `09..11` (giao diện marketer read-only). v2.0 bổ sung `12_v2_export_buttons.png`, `13_v2_compare_runs.png`, `14_v2_admin_audit_logs.png`, `15_v2_marketer_audit_locked.png`. Xem chú thích từng ảnh tại [e2e_ui_report.md §4](04_std_testing/e2e_ui_report.md).

---

## 3. Bản đồ lấy nhanh tư liệu khi viết báo / làm slide

| Bạn cần… | Mở file |
| --- | --- |
| **Viết phần Kiến trúc hệ thống** | [03_sdd/sdd.md](03_sdd/sdd.md) (3 tầng, sequence diagram) + [pipeline_end_to_end.md](03_sdd/algorithm_diagrams/pipeline_end_to_end.md) |
| **Mô tả CSDL / ERD** | [03_sdd/erd_database.md](03_sdd/erd_database.md) |
| **Công thức toán & ví dụ tính tay thuật toán** | [03_sdd/algorithm_diagrams/clustering_algorithms.md](03_sdd/algorithm_diagrams/clustering_algorithms.md) |
| **Bảng LaTeX số liệu (chương thực nghiệm)** | [06_assets/tables/benchmark_all_datasets.tex](06_assets/tables/benchmark_all_datasets.tex) (và các `benchmark_<dataset>.tex`) |
| **Biểu đồ vector cho bài báo** | [06_assets/figures/](06_assets/figures/) → chọn `.pdf` (LaTeX) hoặc `.svg` |
| **Biểu đồ đơn lẻ (1 metric/hình)** | [06_assets/figures/individual/](06_assets/figures/individual/README.md) → chọn đúng metric cần |
| **Số liệu thô để tự vẽ lại** | [06_assets/metrics_raw_for_plotting.md](06_assets/metrics_raw_for_plotting.md) · [.csv](06_assets/metrics_raw_for_plotting.csv) |
| **Biểu đồ cho slide PowerPoint** | [06_assets/figures/](06_assets/figures/) → chọn `.png` (300 DPI) |
| **Ảnh chụp UI cho phần demo** | [04_std_testing/screenshots/](04_std_testing/screenshots/) (11 ảnh) + chú thích trong [STD-03](04_std_testing/e2e_ui_report.md) |
| **Bảng test case & bug log** | [04_std_testing/blackbox_report.md](04_std_testing/blackbox_report.md) |
| **Coverage & unit test matrix** | [04_std_testing/whitebox_report.md](04_std_testing/whitebox_report.md) |
| **Số liệu hiệu năng & bảo mật** | [04_std_testing/performance_report.md](04_std_testing/performance_report.md) |
| **Yêu cầu chức năng / truy vết** | [02_srs/srs.md](02_srs/srs.md) + [01_user_stories/user_stories.md](01_user_stories/user_stories.md) |
| **Phân tích 7 dataset (khái quát hóa)** | [05_poc_experiments/dataset_analysis.md](05_poc_experiments/dataset_analysis.md) |
| **Diễn giải kết quả benchmark / chọn thuật toán** | [05_poc_experiments/benchmark_interpretation.md](05_poc_experiments/benchmark_interpretation.md) |
| **Kiểm định thống kê / phản biện kết quả** | [05_poc_experiments/statistical_validation.md](05_poc_experiments/statistical_validation.md) |
| **Data lineage 7 bộ dữ liệu** | [05_poc_experiments/data_lineage_per_dataset.md](05_poc_experiments/data_lineage_per_dataset.md) |
| **Phần ứng dụng kinh doanh / marketing** | [05_poc_experiments/marketing_implications.md](05_poc_experiments/marketing_implications.md) |
| **Kết luận tính khả thi (PoC)** | [05_poc_experiments/poc_summary.md](05_poc_experiments/poc_summary.md) |
| **Dàn ý bài báo + trả lời phản biện** | [05_poc_experiments/paper_draft_outline_vi.md](05_poc_experiments/paper_draft_outline_vi.md) |
| **Lịch sử phiên bản** | [CHANGELOG.md](../../CHANGELOG.md) |

---

## 4. Nguồn dữ liệu tham chiếu gốc

Các tài liệu trên được biên soạn từ các nguồn thật trong repo (không bịa số):

- **Benchmark:** `reports/paper_tables/`, `reports/paper_figures/` (đồng bộ vào `06_assets/`).
- **Kiểm thử:** `docs/testing/test_report.md`, `docs/testing/screenshots/`, `reports/testing/{coverage.json,load_smoke.json}`.
- **Kiến trúc & dữ liệu:** `docs/architecture/` (`data_sources.md`, `multi_dataset_pipeline.md`…).
- **Quyết định kiến trúc:** `docs/decisions/` (ADR).

---

## 5. Trạng thái bộ hồ sơ

| Thư mục | Trạng thái |
| --- | --- |
| 01_user_stories | ✅ hoàn chỉnh |
| 02_srs | ✅ hoàn chỉnh |
| 03_sdd (+ algorithm_diagrams) | ✅ hoàn chỉnh |
| 04_std_testing (+ screenshots) | ✅ hoàn chỉnh |
| 05_poc_experiments | ✅ hoàn chỉnh |
| 06_assets (tables + figures) | ✅ đã đồng bộ |

> **Lưu ý trung thực:** các kết luận dựa trên dữ liệu tổng hợp (Synthetic, VN Marketplace) và khuyến nghị Marketing ở trạng thái `PROPOSAL` chưa qua A/B testing. Chi tiết giới hạn nằm ở từng tài liệu tương ứng.
