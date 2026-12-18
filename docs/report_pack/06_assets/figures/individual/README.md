# Individual Figures · Chỉ mục biểu đồ đơn lẻ

Thư mục này chứa **từng biểu đồ đơn lẻ** (một panel / một metric / một file) được tách từ biểu đồ gộp
`../comparison_bars.*` và `../elbow_silhouette.*`, để chèn riêng vào bài báo, slide hoặc báo cáo.

- **Nguồn dữ liệu:** chỉ đọc bảng đã đo `06_assets/tables/benchmark_all_datasets.csv` và
  `06_assets/tables/k_selection.csv`. **Không chạy lại thuật toán phân cụm**, không load dataset.
- **Sinh lại toàn bộ:**
  ```bash
  .venv/bin/python scripts/export_individual_figures.py
  # hoặc chỉ một hình: --which silhouette,runtime
  ```
- **Định dạng:** mỗi hình có 3 file cùng tên:
  - `.png` — 300 DPI, dùng cho Word / PowerPoint / slide.
  - `.pdf` — vector, dùng cho LaTeX (`\includegraphics`).
  - `.svg` — vector chỉnh sửa được, dùng cho Illustrator / Inkscape / web.
- **Quy ước màu cố định** (mọi hình dùng chung): K-Means xanh dương · Agglomerative cam ·
  DBSCAN xanh lá · GMM đỏ · Fuzzy C-Means tím.
- **Quy ước dataset** (trục x): Online Retail · Online Retail II · Synthetic · Olist · REES46 ·
  Amazon · VN Marketplace.
- `n/a` trên cột nghĩa là metric không xác định (DBSCAN degenerate / DBSCAN không có ARI), **không phải 0**.

---

## 1. Danh sách hình

| # | File (gốc) | Loại biểu đồ | Metric / dữ liệu nguồn | Ý nghĩa & gợi ý luận điểm |
| - | --- | --- | --- | --- |
| 1 | `fig_silhouette_by_dataset` | Grouped bar | `benchmark_all_datasets.csv` → `silhouette` | Độ tách cụm (cao hơn tốt hơn). Gợi ý: DBSCAN thường cao nhất nhưng so sánh này không công bằng vì DBSCAN khác cả k lẫn tập điểm (loại noise); hãy nêu giới hạn đó thay vì kết luận "DBSCAN tốt nhất". |
| 2 | `fig_dbi_by_dataset` | Grouped bar | `davies_bouldin` | Davies–Bouldin (thấp hơn tốt hơn). Gợi ý: DBSCAN và GMM cực trị ở hai phía; đối chiếu với bảng Silhouette để thấy metric nội bộ có thể không đồng thuận. |
| 3 | `fig_ch_by_dataset` | Grouped bar, **log scale** | `calinski_harabasz` | Calinski–Harabasz (cao hơn tốt hơn). Chênh lệch giữa dataset lên tới 5 bậc → trục log. Gợi ý: K-Means/FCM/Agglomerative cao hơn DBSCAN rõ rệt vì CH phạt cụm không cầu. |
| 4 | `fig_ari_stability_by_dataset` | Grouped bar | `ari_stability` | Độ ổn định gán cụm qua các seed. Gợi ý: K-Means/GMM/FCM ổn định cao; Agglomerative thấp hơn do subsample 5,000; DBSCAN để trống (deterministic, không tính ARI). |
| 5 | `fig_runtime_by_dataset` | Grouped bar, **log scale** | `runtime_seconds` | Thời gian chạy. Gợi ý: DBSCAN đắt nhất (tới ~21 s trên REES46); K-Means/FCM nhanh nhất; Agglomerative bị cap ~0.6–0.8 s do subsample. |
| 6 | `fig_dbscan_noise_comparison` | Bar + trạng thái | `noise_ratio`, `status` của DBSCAN | Tỉ lệ noise (%). Màu đỏ = `DEGENERATE` (chỉ 1 cụm → Silhouette/DBI/CH không định nghĩa). Gợi ý: đây là bằng chứng cho thấy DBSCAN cần tuning `eps/min_samples` theo từng dataset. |
| 7 | `fig_k_selection_curves` | 2-panel line | `k_selection.csv` → `wcss`, `silhouette` | Elbow (WCSS, log) và Silhouette theo k ∈ {2..6}. Gợi ý: silhouette giảm khi tăng k ở hầu hết dataset, WCSS giảm đơn điệu → elbow không rõ ràng, ủng hộ việc k=2 chỉ là `WORKING_ASSUMPTION`. |

> File cùng tên có 3 đuôi: ví dụ `fig_silhouette_by_dataset.png`, `.pdf`, `.svg` (tổng 7 × 3 = 21 file).

---

## 2. Gợi ý chèn vào bài báo

| Mục bài báo | Hình nên dùng |
| --- | --- |
| Chương thực nghiệm — so sánh tổng quát | 1, 2, 3 (internal metrics) |
| Chương thực nghiệm — độ ổn định | 4 |
| Chương thực nghiệm — hiệu năng | 5 |
| Phần thảo luận DBSCAN | 6 (noise/degenerate) |
| Phần chọn số cụm k | 7 (k-selection curves) |

Khi chèn, giữ caption đúng nguyên văn metric và đơn vị, tránh gắn nhãn "best"/"winner" cho bất kỳ thuật toán nào
(AGENTS.md §2.5) — dự án chưa có final research approval.
