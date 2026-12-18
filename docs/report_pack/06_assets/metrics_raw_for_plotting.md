# Raw Metrics for Plotting

> **Mục đích:** file tổng hợp số liệu thô (đã đo) để tự vẽ lại mọi biểu đồ trong bài báo / báo cáo
> bằng Excel, Origin, Matplotlib, R/ggplot2 hoặc TikZ. **Không có số nào được bịa hoặc suy diễn**
> trong file này: toàn bộ giá trị được đọc trực tiếp từ bảng benchmark và k-selection đã công bố.

| Hạng mục | Giá trị |
| --- | --- |
| Nguồn số liệu | `reports/paper_tables/benchmark_all_datasets.csv`, `reports/paper_tables/k_selection.csv` |
| Bản sao trong report pack | `docs/report_pack/06_assets/tables/` (byte-identical) |
| Provenance đầy đủ | `06_assets/tables/benchmark_run.json` (seed, raw rows, sampling caps, phiên bản thư viện) |
| Bản CSV để import | [`metrics_raw_for_plotting.csv`](metrics_raw_for_plotting.csv) |
| Số dòng benchmark | 35 (5 thuật toán × 7 dataset) |
| Số dòng k_selection | 35 (7 dataset × k ∈ {2,3,4,5,6}) |

## 0. Quy ước đọc số liệu

- `—` (dấu gạch ngang, trong CSV là ô trống) = **metric không xác định / không áp dụng**, không phải 0.
- `noise_ratio` trong nguồn là tỉ lệ [0,1]; bảng dưới biểu diễn dạng **%** (`noise_pct = noise_ratio × 100`).
- `Agglomerative` bị giới hạn **5,000 mẫu** (`agglomerative_subsample_cap`); `metric_cap = 20,000`.
- `DBSCAN` chạy trên **PCA 3 thành phần**; label `-1` (noise) bị loại khỏi internal metrics và WCSS.
- Hai trường hợp `DEGENERATE` (DBSCAN trên `olist`, `vn_marketplace`) chỉ tạo **1 cụm** nên
  Silhouette / DBI / CH / ARI không định nghĩa được.
- `n_clusters` là số cụm thuật toán tìm được, **không phải** k được chọn trước (trừ K-Means/GMM/
  FCM/Agglomerative chạy với k=2 cấu hình hiện hành).
- Mọi con số là **kết quả đo** trên một lần chạy (seed 42); chưa có khoảng tin cậy.

## 1. Bảng đầy đủ: thuật toán × dataset (internal metrics + runtime + bộ nhớ)

Mỗi dòng = 1 lần chạy của 1 thuật toán trên 1 dataset. Cột `ARI` là độ ổn định gán cụm qua nhiều seed
(Hungarian-matched).

| Dataset | Algorithm | n_samples | n_used | n_feat | k | Noise % | Silhouette | DBI | CH | WCSS | ARI | AMI | Runtime (s) | Peak Mem (MB) | Status |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| online_retail | K-Means | 4338 | 4338 | 19 | 2 | 0.00 | 0.2992 | 1.2669 | 2,334.7594 | 24,454.4033 | 0.9635 | 0.9358 | 0.0370 | 1.3264 | SUCCESS |
| online_retail | Agglomerative | 4338 | 4338 | 19 | 2 | 0.00 | 0.2783 | 1.3400 | 1,985.5487 | 25,805.2965 | 0.3341 | 0.3827 | 0.6101 | 81.3810 | SUCCESS |
| online_retail | DBSCAN | 4338 | 4338 | 19 | 2 | 1.08 | 0.4453 | 0.5250 | 25.8961 | 11,942.6234 | — | — | 3.1197 | 141.0488 | SUCCESS |
| online_retail | GMM | 4338 | 4338 | 19 | 2 | 0.00 | 0.2361 | 1.5416 | 1,519.0468 | 27,861.3384 | 0.9440 | 0.8988 | 0.1482 | 2.1573 | SUCCESS |
| online_retail | Fuzzy C-Means | 4338 | 4338 | 19 | 2 | 0.00 | 0.2996 | 1.2669 | 2,331.6696 | 24,465.7352 | 0.9665 | 0.9396 | 0.0231 | 1.2117 | SUCCESS |
| online_retail_ii | K-Means | 5878 | 5878 | 19 | 2 | 0.00 | 0.3105 | 1.2156 | 3,361.8467 | 32,988.0688 | 0.9186 | 0.8805 | 0.0409 | 1.7727 | SUCCESS |
| online_retail_ii | Agglomerative | 5878 | 5000 | 19 | 2 | 0.00 | 0.2983 | 1.2458 | 2,714.8242 | 28,494.2605 | 0.4630 | 0.4665 | 0.6447 | 108.0388 | SUCCESS |
| online_retail_ii | DBSCAN | 5878 | 5878 | 19 | 2 | 1.31 | 0.5859 | 0.4006 | 75.9824 | 15,768.9504 | — | — | 4.1891 | 257.4273 | SUCCESS |
| online_retail_ii | GMM | 5878 | 5878 | 19 | 2 | 0.00 | 0.2648 | 1.4104 | 2,395.1584 | 36,843.5360 | 0.9898 | 0.9763 | 0.1822 | 2.8832 | SUCCESS |
| online_retail_ii | Fuzzy C-Means | 5878 | 5878 | 19 | 2 | 0.00 | 0.3107 | 1.2152 | 3,357.6846 | 33,002.9381 | 0.9456 | 0.9138 | 0.0242 | 1.6359 | SUCCESS |
| synthetic | K-Means | 14993 | 14993 | 19 | 2 | 0.00 | 0.3957 | 0.9626 | 14,461.7718 | 57,215.5207 | 0.9783 | 0.9575 | 0.0573 | 4.4152 | SUCCESS |
| synthetic | Agglomerative | 14993 | 5000 | 19 | 2 | 0.00 | 0.3894 | 0.9645 | 4,646.7472 | 19,983.1576 | 0.8267 | 0.7373 | 0.6278 | 108.0386 | SUCCESS |
| synthetic | DBSCAN | 14993 | 14993 | 19 | 3 | 0.35 | 0.4931 | 0.6296 | 281.0118 | 42,251.5091 | 0.8113 | 0.8077 | 10.7964 | 754.1815 | SUCCESS |
| synthetic | GMM | 14993 | 14993 | 19 | 2 | 0.00 | 0.3890 | 0.9736 | 13,783.5834 | 58,564.0337 | 0.9708 | 0.9420 | 0.1649 | 7.1904 | SUCCESS |
| synthetic | Fuzzy C-Means | 14993 | 14993 | 19 | 2 | 0.00 | 0.3942 | 0.9648 | 14,443.4064 | 57,251.2199 | 0.9814 | 0.9628 | 0.0612 | 4.1565 | SUCCESS |
| olist | K-Means | 94983 | 94983 | 24 | 2 | 0.00 | 0.3642 | 1.0090 | 17,007.0891 | 252,848.5988 | 0.9701 | 0.9492 | 0.3812 | 34.8523 | SUCCESS |
| olist | Agglomerative | 94983 | 5000 | 24 | 2 | 0.00 | 0.3275 | 1.0196 | 2,966.3492 | 15,453.0024 | 0.2283 | 0.3111 | 0.6251 | 108.2292 | SUCCESS |
| olist | DBSCAN | 94983 | 94983 | 24 | 1 | 0.09 | — | — | — | 283,961.8212 | — | — | 17.8704 | 754.1854 | DEGENERATE |
| olist | GMM | 94983 | 94983 | 24 | 2 | 0.00 | 0.1640 | 3.1164 | 1,099.9420 | 445,929.2791 | 0.9860 | 0.9636 | 2.6013 | 55.9101 | SUCCESS |
| olist | Fuzzy C-Means | 94983 | 94983 | 24 | 2 | 0.00 | 0.3635 | 1.0125 | 17,017.2906 | 252,884.7548 | 0.9667 | 0.9411 | 0.5135 | 29.9039 | SUCCESS |
| rees46 | K-Means | 80698 | 80698 | 24 | 2 | 0.00 | 0.7626 | 0.3640 | 97,072.6574 | 385,844.2621 | 1.0000 | 1.0000 | 0.2500 | 29.6210 | SUCCESS |
| rees46 | Agglomerative | 80698 | 5000 | 24 | 2 | 0.00 | 0.7606 | 0.3665 | 23,618.5469 | 24,167.6898 | 1.0000 | 1.0000 | 0.6782 | 108.2291 | SUCCESS |
| rees46 | DBSCAN | 80698 | 80698 | 24 | 4 | 0.12 | 0.5514 | 0.7436 | 12,994.7894 | 82,369.5195 | 0.9914 | 0.9598 | 21.3667 | 754.7844 | SUCCESS |
| rees46 | GMM | 80698 | 80698 | 24 | 2 | 0.00 | 0.7626 | 0.3640 | 97,072.6574 | 385,887.9709 | 1.0000 | 1.0000 | 1.1930 | 47.5155 | SUCCESS |
| rees46 | Fuzzy C-Means | 80698 | 80698 | 24 | 2 | 0.00 | 0.7626 | 0.3640 | 97,072.6574 | 385,844.2621 | 1.0000 | 1.0000 | 0.2335 | 25.4051 | SUCCESS |
| amazon | K-Means | 43233 | 43233 | 23 | 2 | 0.00 | 0.3009 | 1.3229 | 10,317.2059 | 225,076.4727 | 0.9517 | 0.9140 | 0.5781 | 15.2412 | SUCCESS |
| amazon | Agglomerative | 43233 | 5000 | 23 | 2 | 0.00 | 0.2359 | 1.4265 | 2,050.8817 | 28,183.5454 | 0.5323 | 0.4679 | 0.7860 | 108.1908 | SUCCESS |
| amazon | DBSCAN | 43233 | 43233 | 23 | 2 | 0.42 | 0.2628 | 0.5548 | 2.7984 | 128,330.1584 | — | — | 8.6377 | 751.9470 | SUCCESS |
| amazon | GMM | 43233 | 43233 | 23 | 2 | 0.00 | 0.2137 | 1.4832 | 7,028.8027 | 251,891.5181 | 0.9997 | 0.9989 | 1.7757 | 24.5175 | SUCCESS |
| amazon | Fuzzy C-Means | 43233 | 43233 | 23 | 2 | 0.00 | 0.2976 | 1.3321 | 10,276.6504 | 225,357.9444 | 0.9758 | 0.9509 | 0.2669 | 13.2876 | SUCCESS |
| vn_marketplace | K-Means | 27872 | 27872 | 24 | 2 | 0.00 | 0.3352 | 1.4206 | 8,455.5133 | 206,135.4620 | 0.9695 | 0.9376 | 0.1219 | 10.2755 | SUCCESS |
| vn_marketplace | Agglomerative | 27872 | 5000 | 24 | 2 | 0.00 | 0.3128 | 1.5813 | 1,776.1731 | 39,200.0148 | 0.8427 | 0.7481 | 0.7830 | 108.2289 | SUCCESS |
| vn_marketplace | DBSCAN | 27872 | 27872 | 24 | 1 | 0.07 | — | — | — | 83,020.3533 | — | — | 13.9042 | 761.9332 | DEGENERATE |
| vn_marketplace | GMM | 27872 | 27872 | 24 | 2 | 0.00 | 0.3180 | 1.5288 | 7,642.7043 | 211,917.1449 | 0.9680 | 0.9348 | 1.5685 | 16.4867 | SUCCESS |
| vn_marketplace | Fuzzy C-Means | 27872 | 27872 | 24 | 2 | 0.00 | 0.3076 | 1.4590 | 8,303.2297 | 207,227.7059 | 0.9757 | 0.9491 | 0.2199 | 8.7842 | SUCCESS |

## 2. Silhouette theo dataset

_Cao hơn tốt hơn. Không dùng để xếp hạng thuật toán mật độ (DBSCAN)._

| Dataset | K-Means | Agglomerative | DBSCAN | GMM | Fuzzy C-Means |
| --- | --- | --- | --- | --- | --- |
| online_retail | 0.2992 | 0.2783 | 0.4453 | 0.2361 | 0.2996 |
| online_retail_ii | 0.3105 | 0.2983 | 0.5859 | 0.2648 | 0.3107 |
| synthetic | 0.3957 | 0.3894 | 0.4931 | 0.3890 | 0.3942 |
| olist | 0.3642 | 0.3275 | — | 0.1640 | 0.3635 |
| rees46 | 0.7626 | 0.7606 | 0.5514 | 0.7626 | 0.7626 |
| amazon | 0.3009 | 0.2359 | 0.2628 | 0.2137 | 0.2976 |
| vn_marketplace | 0.3352 | 0.3128 | — | 0.3180 | 0.3076 |

## 3. Davies–Bouldin (DBI) theo dataset

_Thấp hơn tốt hơn._

| Dataset | K-Means | Agglomerative | DBSCAN | GMM | Fuzzy C-Means |
| --- | --- | --- | --- | --- | --- |
| online_retail | 1.2669 | 1.3400 | 0.5250 | 1.5416 | 1.2669 |
| online_retail_ii | 1.2156 | 1.2458 | 0.4006 | 1.4104 | 1.2152 |
| synthetic | 0.9626 | 0.9645 | 0.6296 | 0.9736 | 0.9648 |
| olist | 1.0090 | 1.0196 | — | 3.1164 | 1.0125 |
| rees46 | 0.3640 | 0.3665 | 0.7436 | 0.3640 | 0.3640 |
| amazon | 1.3229 | 1.4265 | 0.5548 | 1.4832 | 1.3321 |
| vn_marketplace | 1.4206 | 1.5813 | — | 1.5288 | 1.4590 |

## 4. Calinski–Harabasz (CH) theo dataset

_Cao hơn tốt hơn; chênh lệch giữa dataset rất lớn → nên vẽ log scale._

| Dataset | K-Means | Agglomerative | DBSCAN | GMM | Fuzzy C-Means |
| --- | --- | --- | --- | --- | --- |
| online_retail | 2,334.7594 | 1,985.5487 | 25.8961 | 1,519.0468 | 2,331.6696 |
| online_retail_ii | 3,361.8467 | 2,714.8242 | 75.9824 | 2,395.1584 | 3,357.6846 |
| synthetic | 14,461.7718 | 4,646.7472 | 281.0118 | 13,783.5834 | 14,443.4064 |
| olist | 17,007.0891 | 2,966.3492 | — | 1,099.9420 | 17,017.2906 |
| rees46 | 97,072.6574 | 23,618.5469 | 12,994.7894 | 97,072.6574 | 97,072.6574 |
| amazon | 10,317.2059 | 2,050.8817 | 2.7984 | 7,028.8027 | 10,276.6504 |
| vn_marketplace | 8,455.5133 | 1,776.1731 | — | 7,642.7043 | 8,303.2297 |

## 5. WCSS / inertia theo dataset

_Thấp hơn = cụm chặt hơn, nhưng phụ thuộc số cụm k._

| Dataset | K-Means | Agglomerative | DBSCAN | GMM | Fuzzy C-Means |
| --- | --- | --- | --- | --- | --- |
| online_retail | 24,454.4033 | 25,805.2965 | 11,942.6234 | 27,861.3384 | 24,465.7352 |
| online_retail_ii | 32,988.0688 | 28,494.2605 | 15,768.9504 | 36,843.5360 | 33,002.9381 |
| synthetic | 57,215.5207 | 19,983.1576 | 42,251.5091 | 58,564.0337 | 57,251.2199 |
| olist | 252,848.5988 | 15,453.0024 | 283,961.8212 | 445,929.2791 | 252,884.7548 |
| rees46 | 385,844.2621 | 24,167.6898 | 82,369.5195 | 385,887.9709 | 385,844.2621 |
| amazon | 225,076.4727 | 28,183.5454 | 128,330.1584 | 251,891.5181 | 225,357.9444 |
| vn_marketplace | 206,135.4620 | 39,200.0148 | 83,020.3533 | 211,917.1449 | 207,227.7059 |

## 6. ARI stability theo dataset

_Độ ổn định gán cụm qua các seed; DBSCAN không có (deterministic)._

| Dataset | K-Means | Agglomerative | DBSCAN | GMM | Fuzzy C-Means |
| --- | --- | --- | --- | --- | --- |
| online_retail | 0.9635 | 0.3341 | — | 0.9440 | 0.9665 |
| online_retail_ii | 0.9186 | 0.4630 | — | 0.9898 | 0.9456 |
| synthetic | 0.9783 | 0.8267 | 0.8113 | 0.9708 | 0.9814 |
| olist | 0.9701 | 0.2283 | — | 0.9860 | 0.9667 |
| rees46 | 1.0000 | 1.0000 | 0.9914 | 1.0000 | 1.0000 |
| amazon | 0.9517 | 0.5323 | — | 0.9997 | 0.9758 |
| vn_marketplace | 0.9695 | 0.8427 | — | 0.9680 | 0.9757 |

## 7. Noise ratio (%) theo dataset

_Chỉ DBSCAN; > 0 là có điểm bị gán -1._

| Dataset | K-Means | Agglomerative | DBSCAN | GMM | Fuzzy C-Means |
| --- | --- | --- | --- | --- | --- |
| online_retail | 0.0000 | 0.0000 | 1.0800 | 0.0000 | 0.0000 |
| online_retail_ii | 0.0000 | 0.0000 | 1.3100 | 0.0000 | 0.0000 |
| synthetic | 0.0000 | 0.0000 | 0.3500 | 0.0000 | 0.0000 |
| olist | 0.0000 | 0.0000 | 0.0900 | 0.0000 | 0.0000 |
| rees46 | 0.0000 | 0.0000 | 0.1200 | 0.0000 | 0.0000 |
| amazon | 0.0000 | 0.0000 | 0.4200 | 0.0000 | 0.0000 |
| vn_marketplace | 0.0000 | 0.0000 | 0.0700 | 0.0000 | 0.0000 |

## 8. Runtime (s) theo dataset

_Thời gian chạy; nên vẽ log scale._

| Dataset | K-Means | Agglomerative | DBSCAN | GMM | Fuzzy C-Means |
| --- | --- | --- | --- | --- | --- |
| online_retail | 0.0370 | 0.6101 | 3.1197 | 0.1482 | 0.0231 |
| online_retail_ii | 0.0409 | 0.6447 | 4.1891 | 0.1822 | 0.0242 |
| synthetic | 0.0573 | 0.6278 | 10.7964 | 0.1649 | 0.0612 |
| olist | 0.3812 | 0.6251 | 17.8704 | 2.6013 | 0.5135 |
| rees46 | 0.2500 | 0.6782 | 21.3667 | 1.1930 | 0.2335 |
| amazon | 0.5781 | 0.7860 | 8.6377 | 1.7757 | 0.2669 |
| vn_marketplace | 0.1219 | 0.7830 | 13.9042 | 1.5685 | 0.2199 |

## 9. Peak memory (MB) theo dataset

_Đỉnh bộ nhớ của riêng bước clustering (không gồm ETL)._

| Dataset | K-Means | Agglomerative | DBSCAN | GMM | Fuzzy C-Means |
| --- | --- | --- | --- | --- | --- |
| online_retail | 1.3264 | 81.3810 | 141.0488 | 2.1573 | 1.2117 |
| online_retail_ii | 1.7727 | 108.0388 | 257.4273 | 2.8832 | 1.6359 |
| synthetic | 4.4152 | 108.0386 | 754.1815 | 7.1904 | 4.1565 |
| olist | 34.8523 | 108.2292 | 754.1854 | 55.9101 | 29.9039 |
| rees46 | 29.6210 | 108.2291 | 754.7844 | 47.5155 | 25.4051 |
| amazon | 15.2412 | 108.1908 | 751.9470 | 24.5175 | 13.2876 |
| vn_marketplace | 10.2755 | 108.2289 | 761.9332 | 16.4867 | 8.7842 |

## 10. k-selection (Elbow + Silhouette)

Nguồn: `06_assets/tables/k_selection.csv`. Mỗi dataset chạy K-Means với k ∈ {2,3,4,5,6};
`wcss` dùng cho biểu đồ elbow, `silhouette` cho biểu đồ silhouette-vs-k.

### 10.1 Silhouette theo k

| Dataset | k=2 | k=3 | k=4 | k=5 | k=6 |
| --- | --- | --- | --- | --- | --- |
| online_retail | 0.2992 | 0.2183 | 0.2185 | 0.2160 | 0.2162 |
| online_retail_ii | 0.3105 | 0.2226 | 0.2134 | 0.2080 | 0.1900 |
| synthetic | 0.3957 | 0.2860 | 0.2080 | 0.1671 | 0.1686 |
| olist | 0.4423 | 0.3685 | 0.3449 | 0.3321 | 0.3090 |
| rees46 | 0.3362 | 0.3872 | 0.3513 | 0.3682 | 0.3816 |
| amazon | 0.3543 | 0.3382 | 0.2987 | 0.2748 | 0.2637 |
| vn_marketplace | 0.3980 | 0.3505 | 0.2644 | 0.2769 | 0.2434 |

### 10.2 WCSS / inertia theo k

| Dataset | k=2 | k=3 | k=4 | k=5 | k=6 |
| --- | --- | --- | --- | --- | --- |
| online_retail | 24,454.4033 | 20,712.6781 | 18,066.8300 | 16,417.3805 | 15,192.7749 |
| online_retail_ii | 32,988.0688 | 27,787.4342 | 24,356.9220 | 22,292.9366 | 20,628.7377 |
| synthetic | 57,215.5207 | 45,586.5202 | 41,472.4452 | 38,603.4959 | 36,151.3064 |
| olist | 153,383.1669 | 104,711.4473 | 81,030.8872 | 68,692.4592 | 59,292.2720 |
| rees46 | 208,458.2775 | 140,884.3756 | 113,428.3131 | 89,631.8045 | 75,666.9057 |
| amazon | 160,758.4866 | 124,842.0810 | 98,742.4708 | 85,294.3855 | 77,439.9055 |
| vn_marketplace | 131,186.4293 | 105,087.6016 | 87,403.9416 | 77,362.4111 | 70,002.2868 |

### 10.3 Bảng k-selection dài (dán trực tiếp vào Excel)

| dataset | k | silhouette | wcss |
| --- | --- | --- | --- |
| online_retail | 2 | 0.2992 | 24,454.4033 |
| online_retail | 3 | 0.2183 | 20,712.6781 |
| online_retail | 4 | 0.2185 | 18,066.8300 |
| online_retail | 5 | 0.2160 | 16,417.3805 |
| online_retail | 6 | 0.2162 | 15,192.7749 |
| online_retail_ii | 2 | 0.3105 | 32,988.0688 |
| online_retail_ii | 3 | 0.2226 | 27,787.4342 |
| online_retail_ii | 4 | 0.2134 | 24,356.9220 |
| online_retail_ii | 5 | 0.2080 | 22,292.9366 |
| online_retail_ii | 6 | 0.1900 | 20,628.7377 |
| synthetic | 2 | 0.3957 | 57,215.5207 |
| synthetic | 3 | 0.2860 | 45,586.5202 |
| synthetic | 4 | 0.2080 | 41,472.4452 |
| synthetic | 5 | 0.1671 | 38,603.4959 |
| synthetic | 6 | 0.1686 | 36,151.3064 |
| olist | 2 | 0.4423 | 153,383.1669 |
| olist | 3 | 0.3685 | 104,711.4473 |
| olist | 4 | 0.3449 | 81,030.8872 |
| olist | 5 | 0.3321 | 68,692.4592 |
| olist | 6 | 0.3090 | 59,292.2720 |
| rees46 | 2 | 0.3362 | 208,458.2775 |
| rees46 | 3 | 0.3872 | 140,884.3756 |
| rees46 | 4 | 0.3513 | 113,428.3131 |
| rees46 | 5 | 0.3682 | 89,631.8045 |
| rees46 | 6 | 0.3816 | 75,666.9057 |
| amazon | 2 | 0.3543 | 160,758.4866 |
| amazon | 3 | 0.3382 | 124,842.0810 |
| amazon | 4 | 0.2987 | 98,742.4708 |
| amazon | 5 | 0.2748 | 85,294.3855 |
| amazon | 6 | 0.2637 | 77,439.9055 |
| vn_marketplace | 2 | 0.3980 | 131,186.4293 |
| vn_marketplace | 3 | 0.3505 | 105,087.6016 |
| vn_marketplace | 4 | 0.2644 | 87,403.9416 |
| vn_marketplace | 5 | 0.2769 | 77,362.4111 |
| vn_marketplace | 6 | 0.2434 | 70,002.2868 |

## 11. Công thức vẽ nhanh

```python
import pandas as pd
df = pd.read_csv('docs/report_pack/06_assets/metrics_raw_for_plotting.csv')
bench = df[df.source_table == 'benchmark_all_datasets']
sil = bench.pivot(index='dataset', columns='algorithm', values='silhouette')
sil.plot.bar()
```

```r
# R / ggplot2
df <- read.csv('docs/report_pack/06_assets/metrics_raw_for_plotting.csv')
library(ggplot2)
ggplot(subset(df, source_table=='benchmark_all_datasets'),
       aes(dataset, silhouette, fill=algorithm)) +
  geom_col(position='dodge') + theme_minimal()
```

> **Lưu ý học thuật:** các bảng này **không** kèm xếp hạng hay nhãn "best". Mọi so sánh cần dẫn
> tới `05_poc_experiments/benchmark_interpretation.md` và trạng thái `WORKING_SELECTED` vẫn chờ
> duyệt theo methodology của dự án.
