# Dàn ý bài báo quốc tế (bản tiếng Việt) · Paper Draft Outline

> **Mục đích:** dàn ý viết bài hội nghị/tạp chí theo chuẩn IEEE / Springer / Scopus, gắn sẵn link
> tương đối tới từng bảng `.tex`/`.csv` và hình `.pdf`/`.png` trong `06_assets/` để viết bài
> ngay không cần dò tìm.
> **Trạng thái nghiên cứu:** kết quả benchmark là `CANDIDATE`; các kết luận thuật toán nào "tốt hơn"
> vẫn `PENDING_REVIEW` (AGENTS.md §2.5). Bài báo **không** tuyên bố winner.
> **Nguồn số liệu:** `05_poc_experiments/{benchmark_interpretation,statistical_validation,data_lineage_per_dataset}.md`

---

## 0. Tiêu đề đề xuất

| Ngôn ngữ | Tiêu đề |
| --- | --- |
| **Tiếng Việt** | Phân khúc khách hàng thương mại điện tử đa bộ dữ liệu bằng học không giám sát: một khung đánh giá tái lập được cho 5 thuật toán trên 7 bộ dữ liệu |
| **Tiếng Anh** | Multi-Dataset Customer Segmentation with Unsupervised Learning: A Reproducible Evaluation Framework for Five Algorithms on Seven E-Commerce Datasets |

**Từ khoá:** customer segmentation, RFM, clustering, unsupervised learning, reproducibility, benchmark, DBSCAN tuning, statistical validation.

---

## 1. Tóm tắt (Abstract) · ~200 từ

Cấu trúc gợi ý:

1. **Bối cảnh:** phân khúc khách hàng là bước đầu của mọi chiến lược giữ chân trong thương mại điện tử, nhưng hầu hết nghiên cứu chỉ thử một thuật toán trên một bộ dữ liệu.
2. **Khoảng trống:** thiếu một đánh giá *chéo bộ dữ liệu*, *công bằng* (cùng feature, cùng k), *tái lập* (seed, SHA-256) và có kiểm định thống kê.
3. **Việc làm:** chuẩn hoá 7 bộ dữ liệu về schema giao dịch chung → RFM + đặc trưng hành vi → tiền xử lý C7 (Median + Yeo-Johnson + RobustScaler) → 5 thuật toán (K-Means, Agglomerative, DBSCAN, GMM, FCM) × 35 cấu hình → đa chỉ số (Silhouette, DBI, CH, ARI, runtime, bộ nhớ).
4. **Kết quả định lượng:** Friedman significant cho Silhouette (p = 0.0302) và DBI (p = 0.0062); K-Means > GMM theo Wilcoxon (p = 0.0312); DBSCAN tuning giảm noise từ 68.86%/65.86% xuống 1.08%/1.31%; ARI qua 5 seed ≥ 0.9809.
5. **Đóng góp:** khung đánh giá mở + cảnh báo "Silhouette thôi là chưa đủ" (cluster size distribution).

---

## 2. Đặt vấn đề (Introduction)

- Thương mại điện tử sinh dữ liệu giao dịch khổng lồ; phân khúc khách hàng trả lời câu hỏi "ai là ai".
- RFM kinh điển (Hughes 1994) nhưng ngày càng nhiều thuật toán; chọn thuật toán nào là câu hỏi *thực nghiệm*, không phải khẩu vị.
- **Vấn đề 1:** đánh giá trên một bộ dữ liệu không khái quát hoá được → cần 7 bộ (5 thật + 1 tổng hợp + 1 mô phỏng VN).
- **Vấn đề 2:** so sánh "không công bằng" (k khác nhau, tập điểm khác nhau do noise) → cần cùng k, cùng feature, ghi rõ giới hạn.
- **Vấn đề 3:** thiếu kiểm định thống kê → cần Friedman + Wilcoxon.
- **Vấn đề 4:** không tái lập → seed cố định, SHA-256 đầu vào/đầu ra, `benchmark_run.json`.
- **Câu hỏi nghiên cứu (RQ):**
  - **RQ1** Phân khúc khách hàng nào tồn tại trên 7 bộ dữ liệu và có ổn định qua seed?
  - **RQ2** Thuật toán nào cho phân hoạch ổn định nhất theo từng cấu trúc dữ liệu (kết quả `CANDIDATE`, chưa kết luận)?
  - **RQ3** Các metric nội bộ có đồng thuận với nhau và với kiểm định thống kê không?

---

## 3. Nghiên cứu liên quan (Related Work)

Gợi ý 4 nhóm:

1. **RFM & feature engineering trong segmentation** — biến thể RFM mở rộng (RFM + CLV, RFM + hành vi).
2. **So sánh thuật toán clustering cho khách hàng** — K-Means phổ biến; GMM cho cụm elip; FCM cho thành viên mềm; DBSCAN cho cụm mật độ + outlier.
3. **Đánh giá clustering** (internal metrics, stability ARI) và các hạn chế đã biết của Silhouette với cụm không cầu.
4. **Reproducibility & benchmarking** trong ML (data lineage, seed control, mã nguồn mở).

Khi viết: chỉ trích dẫn tài liệu thật, **không bịa** (AGENTS.md §2.1).

---

## 4. Kiến trúc hệ thống & Quy trình xử lý dữ liệu

### 4.1 Kiến trúc 3 tầng

```text
Frontend React/Vite ── REST ── FastAPI web tier (JWT/RBAC) ── PostgreSQL 16 (metadata)
                                          │                    └─ Parquet/JSON (artefact lớn)
                                          └── Research Core: src/customer_segmentation/
```

- Sơ đồ chi tiết: [`../03_sdd/sdd.md`](../03_sdd/sdd.md) §1.
- ERD 9 bảng (gồm `audit_logs`): [`../03_sdd/erd_database.md`](../03_sdd/erd_database.md) §2.
- Luồng pipeline đầu-cuối: [`../03_sdd/algorithm_diagrams/pipeline_end_to_end.md`](../03_sdd/algorithm_diagrams/pipeline_end_to_end.md).

### 4.2 Data Lineage 7 bộ

Bảng tóm tắt (nguồn/join/subsample/cleaning/features đầy đủ ở
[`data_lineage_per_dataset.md`](data_lineage_per_dataset.md)):

| Dataset | Nguồn | Vai trò trong nghiên cứu |
| --- | --- | --- |
| Online Retail | UCI, UK retail | Bộ tham chiếu kinh điển, ~4.3k khách sau lọc |
| Online Retail II | UCI mở rộng | Cùng cấu trúc, khác giai đoạn → kiểm tra generalization |
| Synthetic | Sinh mô phỏng | Ground truth biết trước, kiểm tra pipeline |
| Olist | Brazil marketplace | Đa quốc gia, lớn (~95k), join nhiều bảng |
| REES46 | Kaggle e-commerce | Lớn (~81k), hình học cụm rõ |
| Amazon | Amazon reviews/meta | Khác nền tảng, nhiều hành vi |
| VN Marketplace | Mô phỏng Việt Nam | Ngữ cảnh địa phương, schema tiếng Việt |

- Ma trận đặc trưng và số cột mỗi bộ: xem §"Ma trận đối chiếu" trong `data_lineage_per_dataset.md`.
- Edge-case dữ liệu thật (returns, giá 0, CustomerID NA, CSV UTF-8 BOM): [`../04_std_testing/blackbox_report.md`](../04_std_testing/blackbox_report.md) BB-13, BB-18.

### 4.3 Pipeline

```text
raw → SchemaMapper (canonical 8 cột) → build_customer_features (RFM + behaviour)
    → prepare_matrix → C7 (Median → Yeo-Johnson → RobustScaler) → 5 thuật toán → metrics
```

- Công thức 5 thuật toán + ví dụ tính tay: [`../03_sdd/algorithm_diagrams/clustering_algorithms.md`](../03_sdd/algorithm_diagrams/clustering_algorithms.md).
- C7 chi tiết: [`../../src/customer_segmentation/transformation/pipeline.py`](../../../src/customer_segmentation/transformation/pipeline.py).

---

## 5. Thiết lập thực nghiệm (Experimental Setup)

| Hạng mục | Giá trị | Nguồn |
| --- | --- | --- |
| Số dataset | 7 | [`benchmark_all_datasets.csv`](../06_assets/tables/benchmark_all_datasets.csv) |
| Thuật toán | K-Means, Agglomerative, DBSCAN, GMM, FCM | 5 |
| Số cấu hình | 35 (5 × 7) | [`benchmark_combined.tex`](../06_assets/tables/benchmark_combined.tex) |
| k | chọn bằng silhouette trên K-Means, dùng chung mọi thuật toán | [`k_selection.tex`](../06_assets/tables/k_selection.tex) |
| Seed | 42 (benchmark); 5 seed cho stability | [`benchmark_run.json`](../06_assets/tables/benchmark_run.json) |
| Triển khai | Python ≥ 3.11, scikit-learn, numpy, pandas | `pyproject.toml` |
| Subsampling | Agglomerative ≤ 5,000; silhouette cap 20,000 | `cross_dataset.py` |
| Metric | Silhouette, DBI, CH, WCSS, ARI, noise %, runtime, peak memory | [`metrics_raw_for_plotting.csv`](../06_assets/metrics_raw_for_plotting.csv) |

---

## 6. Kết quả & Thảo luận

### 6.1 Benchmark tổng quát 5 × 7

- Bảng chính: [`benchmark_all_datasets.tex`](../06_assets/tables/benchmark_all_datasets.tex) · [`benchmark_all_datasets.csv`](../06_assets/tables/benchmark_all_datasets.csv).
- Hình gộp: [`comparison_bars.pdf`](../06_assets/figures/comparison_bars.pdf) · [`comparison_bars.png`](../06_assets/figures/comparison_bars.png).
- Hình đơn lẻ: [`fig_silhouette_by_dataset.pdf`](../06_assets/figures/individual/fig_silhouette_by_dataset.pdf), [`fig_dbi_by_dataset.pdf`](../06_assets/figures/individual/fig_dbi_by_dataset.pdf), [`fig_ch_by_dataset.pdf`](../06_assets/figures/individual/fig_ch_by_dataset.pdf).
- Per dataset: [`benchmark_online_retail.tex`](../06_assets/tables/benchmark_online_retail.tex), [`benchmark_online_retail_ii.tex`](../06_assets/tables/benchmark_online_retail_ii.tex), [`benchmark_synthetic.tex`](../06_assets/tables/benchmark_synthetic.tex), [`benchmark_olist.tex`](../06_assets/tables/benchmark_olist.tex), [`benchmark_rees46.tex`](../06_assets/tables/benchmark_rees46.tex), [`benchmark_amazon.tex`](../06_assets/tables/benchmark_amazon.tex), [`benchmark_vn_marketplace.tex`](../06_assets/tables/benchmark_vn_marketplace.tex).

**Gợi ý luận điểm:** không metric nào thắng mọi dataset; Silhouette và DBI có thể xếp hạng ngược nhau → phải đọc nhiều metric.

### 6.2 Chọn k

- [`k_selection.tex`](../06_assets/tables/k_selection.tex) · [`fig_k_selection_curves.pdf`](../06_assets/figures/individual/fig_k_selection_curves.pdf) · [`elbow_silhouette.pdf`](../06_assets/figures/elbow_silhouette.pdf).
- Silhouette giảm khi tăng k ở hầu hết dataset, elbow không rõ → k=2 chỉ là `WORKING_ASSUMPTION`.

### 6.3 Độ ổn định qua seed

- [`multiseed_summary.tex`](../06_assets/tables/multiseed_summary.tex) · [`fig_multiseed_stability.pdf`](../06_assets/figures/individual/fig_multiseed_stability.pdf).
- ARI ≥ 0.9809, std rất thấp (≤ 0.0098) cho K-Means/GMM/FCM trên 7 bộ → khác biệt metric *không* đến từ seed.

### 6.4 Kiểm định thống kê

- Bảng: [`statistical_tests.csv`](../06_assets/tables/statistical_tests.csv) · [`statistical_tests.md`](../06_assets/tables/statistical_tests.md).
- Friedman (Silhouette) p = 0.0302; Friedman (DBI) p = 0.0062 → bác H0 "3 thuật toán tương đương".
- Wilcoxon: K-Means > GMM p = 0.0312 (Sil) và p = 0.0312 (DBI); GMM vs FCM (DBI) p = 0.0312; **K-Means vs FCM chưa significant** (p = 0.1562 Sil / 0.1250 DBI).
- Lưu ý mẫu nhỏ (n = 7): p-values là bằng chứng yếu-trung bình, không phải kết luận tuyệt đối.

### 6.5 Ablation

- C7 vs StandardScaler: [`ablation_study.tex`](../06_assets/tables/ablation_study.tex) · [`fig_ablation_c7_vs_standard.pdf`](../06_assets/figures/individual/fig_ablation_c7_vs_standard.pdf).
- DBSCAN tuning: [`fig_ablation_dbscan_tuning.pdf`](../06_assets/figures/individual/fig_ablation_dbscan_tuning.pdf).
- Noise 68.86% / 65.86% → 1.08% / 1.31% (Retail / Retail II); Silhouette từ âm lên 0.4453 / 0.5859.

### 6.6 Cân bằng kích thước cụm

- [`cluster_size_distribution.md`](../06_assets/tables/cluster_size_distribution.md) · [`fig_cluster_size_balance.pdf`](../06_assets/figures/individual/fig_cluster_size_balance.pdf).
- Dùng làm cảnh báo khi Silhouette cao nhưng phân hoạch suy biến.

### 6.7 Ứng dụng marketing

- [`marketing_implications.md`](marketing_implications.md) · [`rfm_radar.pdf`](../06_assets/figures/rfm_radar.pdf) · [`pca_clusters.pdf`](../06_assets/figures/pca_clusters.pdf).
- Nhấn mạnh đề xuất là `PROPOSAL`, `binding=False`, chưa A/B test.

---

## 7. Ba câu hỏi phản biện gắt nhất (trả lời nhanh)

> Đây là phần quan trọng nhất khi bảo vệ. Mỗi câu trả lời gắn bằng chứng cụ thể.

### 7.1 "REES46 Silhouette 0.763 cao bất thường — chẳng phải là do dồn 95–99% vào một cụm?"

**Không.** Trên REES46, cả K-Means, GMM và FCM đều cho 2 cụm `[62,314 | 18,384]` = **77.2% / 22.8%**,
không phải 95–99%. Silhouette 0.7626 là hình học thật của phân hoạch `k=2` trên không gian đặc trưng
đã chuẩn hoá của bộ này; nó cao vì hai cụm tách rời rõ, không vì một cụm nuốt gần hết dữ liệu.
Bằng chứng: [`cluster_size_distribution.csv`](../06_assets/tables/cluster_size_distribution.csv) (dòng
`rees46,kmeans`), [`fig_cluster_size_balance.pdf`](../06_assets/figures/individual/fig_cluster_size_balance.pdf).
**Lưu ý trung thực:** 77/23 vẫn lệch hơn 50/50, và tỷ trọng không đồng nghĩa chất lượng nghiệp vụ của
phân khúc; đây là lý do chúng tôi đọc Silhouette **cùng** size distribution chứ không đơn độc.

### 7.2 "DBSCAN trên Online Retail II cho Silhouette 0.586 — có đáng tin?"

**Có giới hạn.** Đó là **artefact** của phân hoạch `[5,793 | 8]` = **99.86% / 0.14%**: Silhouette được
tính sau khi bỏ noise, nên một cụm 8 điểm tách xa làm điểm trung bình cao giả tạo. Chúng tôi **thừa nhận**
điều này thay vì che: DBSCAN ở cấu hình mặc định tạo 65.86% noise trên Retail II (xem §6.5), và chỉ sau
tuning (PCA 3D + k-distance + grid) mới là `[5793, 8]` với 1.31% noise. Vì vậy quy tắc báo cáo của
chúng tôi là: **Silhouette của thuật toán mật độ chỉ đọc kèm Cluster Size Distribution và Noise %**
([`fig_dbscan_noise_comparison.pdf`](../06_assets/figures/individual/fig_dbscan_noise_comparison.pdf),
[`cluster_size_distribution.csv`](../06_assets/tables/cluster_size_distribution.csv) dòng `online_retail_ii,dbscan`).
Nói cách khác, con số 0.586 không chứng minh DBSCAN "tốt", nó chứng minh metric nội bộ không đủ một mình.

### 7.3 "Khác biệt giữa các thuật toán có ý nghĩa thống kê không?"

**Có một phần.** Friedman bác H0 cho cả Silhouette (**p = 0.0302**) và DBI (**p = 0.0062**). Theo cặp
Wilcoxon: K-Means > GMM có ý nghĩa (**p = 0.0312** cả hai metric); GMM vs FCM (DBI) p = 0.0312; nhưng
**K-Means vs FCM chưa có ý nghĩa** (p = 0.1562 Silhouette, p = 0.1250 DBI). Với n = 7 dataset, đây là
bằng chứng *gợi ý*, không phải kết luận chắc chắn; chúng tôi không gọi thuật toán nào là "best".
Bảng đầy đủ: [`statistical_tests.csv`](../06_assets/tables/statistical_tests.csv).

---

## 8. Hạn chế (Limitations)

1. `k` cố định theo working assumption (k = 2 chủ yếu), chưa sweep rộng cho mọi thuật toán.
2. Agglomerative bị subsample 5,000 → không cùng tập điểm với các thuật toán khác.
3. DBSCAN có không gian tham số khác (eps/min_samples) → so sánh là "hướng dẫn", không tuyệt đối.
4. Mẫu thống kê nhỏ (n = 7) → power thấp.
5. Hai bộ dữ liệu (Synthetic, VN Marketplace) là tổng hợp/mô phỏng → kết luận nghiệp vụ cần dữ liệu thật.
6. Marketing là `PROPOSAL`, chưa A/B test.
7. Dataset lớn (REES46, Olist) đã lấy mẫu/cap ở một số bước → có thể mất đuôi phân bố.

---

## 9. Hướng phát triển (Future Work)

- Sweep `k` đầy đủ + gap statistic; xác định `k` bằng bootstrap stability.
- Thử silhouette trên không gian giảm chiều (UMAP) cho cụm mật độ.
- Kiểm định bổ sung: Nemenyi post-hoc, effect size (Cliff's delta), bootstrap CI.
- Đánh giá ngoài bằng dữ liệu nhãn thật (nếu có) hoặc uplift/A-B test cho marketing.
- Đa thuật toán lai (GMM khởi tạo FCM), thêm thuật toán (HDBSCAN) như nghiên cứu *bổ sung*, không thay bộ chuẩn.

---

## 10. Kết luận

- Khung đánh giá 7 bộ × 5 thuật toán, tái lập (seed + SHA-256), đa chỉ số + kiểm định thống kê.
- Kết quả: phân hoạch ổn định qua seed; khác biệt có ý nghĩa một phần; metric nội bộ cần đọc kèm size distribution.
- Đóng góp chính: cảnh báo phương pháp luận và bộ hồ sơ mở để tái lập.

---

## 11. Bảng ánh xạ "mục bài báo → file dùng ngay"

| Mục | Bảng | Hình |
| --- | --- | --- |
| Benchmark chính | [`benchmark_all_datasets.tex`](../06_assets/tables/benchmark_all_datasets.tex) | [`comparison_bars.pdf`](../06_assets/figures/comparison_bars.pdf) |
| Theo dataset | `benchmark_<dataset>.tex` | [`fig_silhouette_by_dataset.pdf`](../06_assets/figures/individual/fig_silhouette_by_dataset.pdf) |
| Chọn k | [`k_selection.tex`](../06_assets/tables/k_selection.tex) | [`fig_k_selection_curves.pdf`](../06_assets/figures/individual/fig_k_selection_curves.pdf), [`elbow_silhouette.pdf`](../06_assets/figures/elbow_silhouette.pdf) |
| Multi-seed | [`multiseed_summary.tex`](../06_assets/tables/multiseed_summary.tex) | [`fig_multiseed_stability.pdf`](../06_assets/figures/individual/fig_multiseed_stability.pdf) |
| Thống kê | [`statistical_tests.csv`](../06_assets/tables/statistical_tests.csv) | — |
| Ablation | [`ablation_study.tex`](../06_assets/tables/ablation_study.tex) | [`fig_ablation_c7_vs_standard.pdf`](../06_assets/figures/individual/fig_ablation_c7_vs_standard.pdf), [`fig_ablation_dbscan_tuning.pdf`](../06_assets/figures/individual/fig_ablation_dbscan_tuning.pdf) |
| Size balance | [`cluster_size_distribution.csv`](../06_assets/tables/cluster_size_distribution.csv) | [`fig_cluster_size_balance.pdf`](../06_assets/figures/individual/fig_cluster_size_balance.pdf) |
| Ứng dụng | [`marketing_implications.md`](marketing_implications.md) | [`rfm_radar.pdf`](../06_assets/figures/rfm_radar.pdf), [`pca_clusters.pdf`](../06_assets/figures/pca_clusters.pdf) |
