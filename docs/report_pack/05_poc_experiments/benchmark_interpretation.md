# POC-02 · Diễn giải Benchmark: 5 thuật toán × 7 bộ dữ liệu

> **Nguồn:** `reports/paper_tables/benchmark_all_datasets.csv` (35 dòng = 7 dataset × 5 thuật toán), `k_selection.csv`, `benchmark_run.json`
> **Cấu hình:** seed = 42 · DBSCAN PCA = 3 thành phần · Agglomerative cap 5,000 · metric cap 20,000 · k = 2..6
> Mọi con số dưới đây chép nguyên từ bảng CSV. `--` = không áp dụng / không tính (ví dụ ARI cho DBSCAN khi nhãn noise).

---

## 1. Bảng kết quả đầy đủ (35 cấu hình)

`n` = n_samples; `used` = n_samples_used; `#C` = n_clusters; `noise` = noise_ratio; `Sil` = silhouette; `DBI` = Davies–Bouldin; `CH` = Calinski–Harabasz; `ARI`/`AMI` = stability; `t(s)` = runtime; `Mem(MB)` = peak memory.

### Online Retail (n = 4,338 · 19 features)

| Thuật toán | used | #C | noise | Sil | DBI | CH | WCSS | ARI | AMI | t(s) | Mem(MB) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| K-Means | 4,338 | 2 | 0 | 0.2992 | 1.2669 | 2334.76 | 24,454.4 | 0.9635 | 0.9358 | 0.037 | 1.33 |
| Agglomerative | 4,338 | 2 | 0 | 0.2783 | 1.3400 | 1985.55 | 25,805.3 | 0.3341 | 0.3827 | 0.610 | 81.38 |
| DBSCAN | 4,338 | 2 | 0.0108 | 0.4453 | 0.5250 | 25.90 | 11,942.6 | -- | -- | 3.120 | 141.05 |
| GMM | 4,338 | 2 | 0 | 0.2361 | 1.5416 | 1519.05 | 27,861.3 | 0.9440 | 0.8988 | 0.148 | 2.16 |
| Fuzzy C-Means | 4,338 | 2 | 0 | 0.2996 | 1.2669 | 2331.67 | 24,465.7 | 0.9665 | 0.9396 | 0.023 | 1.21 |

### Online Retail II (n = 5,878 · 19 features)

| Thuật toán | used | #C | noise | Sil | DBI | CH | WCSS | ARI | AMI | t(s) | Mem(MB) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| K-Means | 5,878 | 2 | 0 | 0.3105 | 1.2156 | 3361.85 | 32,988.1 | 0.9186 | 0.8805 | 0.041 | 1.77 |
| Agglomerative | **5,000** | 2 | 0 | 0.2983 | 1.2458 | 2714.82 | 28,494.3 | 0.4630 | 0.4665 | 0.645 | 108.04 |
| DBSCAN | 5,878 | 2 | 0.0131 | 0.5859 | 0.4006 | 75.98 | 15,769.0 | -- | -- | 4.189 | 257.43 |
| GMM | 5,878 | 2 | 0 | 0.2648 | 1.4104 | 2395.16 | 36,843.5 | **0.9898** | 0.9763 | 0.182 | 2.88 |
| Fuzzy C-Means | 5,878 | 2 | 0 | 0.3107 | 1.2152 | 3357.68 | 33,002.9 | 0.9456 | 0.9138 | 0.024 | 1.64 |

### Synthetic e-commerce (n = 14,993 · 19 features)

| Thuật toán | used | #C | noise | Sil | DBI | CH | WCSS | ARI | AMI | t(s) | Mem(MB) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| K-Means | 14,993 | 2 | 0 | 0.3957 | 0.9626 | 14,461.77 | 57,215.5 | 0.9783 | 0.9575 | 0.057 | 4.42 |
| Agglomerative | **5,000** | 2 | 0 | 0.3894 | 0.9645 | 4646.75 | 19,983.2 | 0.8267 | 0.7373 | 0.628 | 108.04 |
| DBSCAN | 14,993 | **3** | 0.0035 | 0.4931 | 0.6296 | 281.01 | 42,251.5 | 0.8113 | 0.8077 | 10.796 | 754.18 |
| GMM | 14,993 | 2 | 0 | 0.3890 | 0.9736 | 13,783.58 | 58,564.0 | 0.9708 | 0.9420 | 0.165 | 7.19 |
| Fuzzy C-Means | 14,993 | 2 | 0 | 0.3942 | 0.9648 | 14,443.41 | 57,251.2 | 0.9814 | 0.9628 | 0.061 | 4.16 |

### Olist (n = 94,983 · 24 features)

| Thuật toán | used | #C | noise | Sil | DBI | CH | WCSS | ARI | AMI | t(s) | Mem(MB) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| K-Means | 94,983 | 2 | 0 | 0.3642 | 1.0090 | 17,007.09 | 252,849 | 0.9701 | 0.9492 | 0.381 | 34.85 |
| Agglomerative | **5,000** | 2 | 0 | 0.3275 | 1.0196 | 2966.35 | 15,453 | 0.2283 | 0.3111 | 0.625 | 108.23 |
| DBSCAN | 94,983 | **1** | 0.0009 | -- | -- | -- | 283,962 | -- | -- | 17.870 | 754.19 |
| GMM | 94,983 | 2 | 0 | 0.1640 | 3.1164 | 1099.94 | 445,929 | 0.9860 | 0.9636 | 2.601 | 55.91 |
| Fuzzy C-Means | 94,983 | 2 | 0 | 0.3635 | 1.0125 | 17,017.29 | 252,885 | 0.9667 | 0.9411 | 0.514 | 29.90 |

> **DBSCAN trên Olist: `DEGENERATE`** — 1 cụm, noise 0.09%.

### REES46 (n = 80,698 · 24 features)

| Thuật toán | used | #C | noise | Sil | DBI | CH | WCSS | ARI | AMI | t(s) | Mem(MB) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| K-Means | 80,698 | 2 | 0 | **0.7626** | 0.3640 | 97,072.66 | 385,844 | **1.0000** | 1.0000 | 0.250 | 29.62 |
| Agglomerative | **5,000** | 2 | 0 | 0.7606 | 0.3665 | 23,618.55 | 24,167.7 | 1.0000 | 1.0000 | 0.678 | 108.23 |
| DBSCAN | 80,698 | **4** | 0.0012 | 0.5514 | 0.7436 | 12,994.79 | 82,369.5 | 0.9914 | 0.9598 | 21.367 | 754.78 |
| GMM | 80,698 | 2 | 0 | **0.7626** | 0.3640 | 97,072.66 | 385,888 | 1.0000 | 1.0000 | 1.193 | 47.52 |
| Fuzzy C-Means | 80,698 | 2 | 0 | **0.7626** | 0.3640 | 97,072.66 | 385,844 | 1.0000 | 1.0000 | 0.234 | 25.41 |

### Amazon (n = 43,233 · 23 features)

| Thuật toán | used | #C | noise | Sil | DBI | CH | WCSS | ARI | AMI | t(s) | Mem(MB) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| K-Means | 43,233 | 2 | 0 | 0.3009 | 1.3229 | 10,317.21 | 225,076 | 0.9517 | 0.9140 | 0.578 | 15.24 |
| Agglomerative | **5,000** | 2 | 0 | 0.2359 | 1.4265 | 2050.88 | 28,183.5 | 0.5323 | 0.4679 | 0.786 | 108.19 |
| DBSCAN | 43,233 | 2 | 0.0042 | 0.2628 | 0.5548 | 2.80 | 128,330 | -- | -- | 8.638 | 751.95 |
| GMM | 43,233 | 2 | 0 | 0.2137 | 1.4832 | 7028.80 | 251,892 | **0.9997** | 0.9989 | 1.776 | 24.52 |
| Fuzzy C-Means | 43,233 | 2 | 0 | 0.2976 | 1.3321 | 10,276.65 | 225,358 | 0.9758 | 0.9509 | 0.267 | 13.29 |

### Synthetic VN Marketplace (n = 27,872 · 24 features)

| Thuật toán | used | #C | noise | Sil | DBI | CH | WCSS | ARI | AMI | t(s) | Mem(MB) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| K-Means | 27,872 | 2 | 0 | 0.3352 | 1.4206 | 8455.51 | 206,135 | 0.9695 | 0.9376 | 0.122 | 10.28 |
| Agglomerative | **5,000** | 2 | 0 | 0.3128 | 1.5813 | 1776.17 | 39,200 | 0.8427 | 0.7481 | 0.783 | 108.23 |
| DBSCAN | 27,872 | **1** | 0.0007 | -- | -- | -- | 83,020.4 | -- | -- | 13.904 | 761.93 |
| GMM | 27,872 | 2 | 0 | 0.3180 | 1.5288 | 7642.70 | 211,917 | 0.9680 | 0.9348 | 1.569 | 16.49 |
| Fuzzy C-Means | 27,872 | 2 | 0 | 0.3076 | 1.4590 | 8303.23 | 207,228 | 0.9757 | 0.9491 | 0.220 | 8.78 |

> **DBSCAN trên VN Marketplace: `DEGENERATE`** — 1 cụm, noise 0.07%.

---

## 2. Sơ đồ tổng quan kết quả

```mermaid
quadrantChart
    title Silhouette vs Runtime (5 thuật toán, gộp 7 dataset)
    x-axis "Nhanh (s)" --> "Chậm (s)"
    y-axis "Silhouette thấp" --> "Silhouette cao"
    quadrant-1 "Chậm nhưng tốt"
    quadrant-2 "Nhanh và tốt"
    quadrant-3 "Nhanh, thấp"
    quadrant-4 "Chậm, thấp"
    "K-Means": [0.15, 0.40]
    "Fuzzy C-Means": [0.12, 0.40]
    "GMM": [0.55, 0.38]
    "Agglomerative": [0.68, 0.33]
    "DBSCAN": [8.0, 0.50]
```

> Trục là *vị trí tương đối* minh hoạ xu hướng chung (trung bình 7 dataset), không phải một con số đơn lẻ; số chính xác nằm ở bảng §1.

---

## 3. Vì sao REES46 có Silhouette rất cao (~0.763)?

Đây là **bẫy diễn giải** quan trọng nhất của bộ số liệu. Ba thuật toán (K-Means, GMM, FCM) đều cho silhouette **0.7626** và ARI **1.0** trên REES46.

**Giải thích khoa học.** Silhouette đo mức *tách biệt* giữa các cụm: \(s = \frac{b-a}{\max(a,b)}\), với \(a\) = khoảng cách trung bình tới cùng cụm, \(b\) = tới cụm gần nhất. Nếu tập điểm có **cấu trúc dồn cụm mạnh** (đa số điểm gần như trùng nhau hoặc nằm dọc một trục), thì khoảng cách trong cụm \(a \approx 0\) và \(s \to 1\) một cách *tầm thường*.

REES46 là clickstream: **đa số khách chỉ có 1 giao dịch** (một purchase/cart). Khi đó các feature phái sinh từ số giao dịch (frequency, monetary, conversion…) gần như bằng nhau → vector đặc trưng **dồn thành một khối (sparse/degenerate skew)**. K-Means/GMM/FCM chỉ cần cắt khối đó làm 2 là được silhouette gần hoàn hảo.

> **Kết luận đúng đắn:** silhouette 0.763 **KHÔNG** chứng minh "phân cụm kinh doanh tốt hơn". Nó phản ánh **đặc tính phân bố của dữ liệu**, không phải chất lượng phân khúc có ý nghĩa. Đây chính là lý do STD-00 nhấn mạnh "silhouette cao không có nghĩa là tốt hơn" và vì sao cần đọc silhouette *cùng* với phân bố dữ liệu. Một báo cáo trung thực phải nêu đây là hiện tượng suy biến, không phải thành tích.

---

## 4. Hành trình sửa DBSCAN

**Bối cảnh (từ hồ sơ phát triển thực nghiệm).** DBSCAN là thuật toán *density-based* nhạy cảm cực lớn với hai tham số `eps` (bán kính) và `min_samples` (số láng giềng). Với `eps` mặc định trên dữ liệu đã chuẩn hóa nhiều chiều, khoảng cách giữa các điểm gần như đều nhau (*curse of dimensionality*) → mọi điểm bị coi là nhiễu: **trạng thái ban đầu là 100% noise** (không có cụm nào).

**Ba kỹ thuật đã khắc phục:**

1. **PCA xuống 3 chiều** (`dbscan_pca_components = 3`): giảm chiều 19–24 → 3, làm khoảng cách có ý nghĩa lại, giảm hiệu ứng curse of dimensionality.
2. **k-distance graph**: sắp xếp khoảng cách tới láng giềng thứ `k` và tìm "khuỷu" (knee) để chọn `eps` có căn cứ thay vì mặc định.
3. **Grid search** trên lưới `(eps, min_samples)`, chọn cặp cho silhouette tốt nhất (chấm điểm trên ≤ 10,000 điểm, fit cuối trên toàn bộ).

**Kết quả đo được (từ bảng §1):** noise trên các bộ không suy biến còn **0.35%–1.31%** (synthetic 0.35%, Amazon 0.42%, VN 0.07%*, Olist 0.09%*, REES46 0.12%, Online Retail 1.08%, Online Retail II 1.31%). (*hai bộ suy biến có noise rất thấp nhưng vô nghĩa vì chỉ 1 cụm.)

**Vì sao DBSCAN vẫn suy biến (1 cụm) trên Olist và VN Marketplace?** Đây là hạn chế *bản chất* của DBSCAN, không phải lỗi cấu hình:
- Hai bộ này có **mật độ điểm phân bố liên tục, không có "khoảng trống" mật độ** rõ ràng giữa các nhóm (khác retail có các cụm rời). Với bất kỳ `eps` đủ lớn để không gán toàn noise, vùng lân cận của các điểm nối liền nhau thành **một thành phần liên thông duy nhất** → 1 cụm.
- DBSCAN không có khái niệm "chia một khối mật độ đều thành k phần" như K-Means; nếu dữ liệu là một khối liên tục, nó trả về đúng 1 khối.
- Grid search chọn theo silhouette sẽ không tìm được cấu hình "nhiều cụm" tốt hơn → kết cục là 1 cụm.

> **Bài học:** DBSCAN phù hợp dữ liệu có cụm mật độ *tách rời* + nhiễu; không phù hợp dữ liệu lớn, đồng nhất mật độ. Với Olist/VN nên dùng K-Means/FCM/GMM (xem §6).

---

## 5. Đánh đổi: tốc độ vs ổn định (ARI) vs bộ nhớ

| Tiêu chí | K-Means | Fuzzy C-Means | GMM | Agglomerative | DBSCAN |
| --- | --- | --- | --- | --- | --- |
| Runtime điển hình | rất thấp (~0.04–0.58 s) | **thấp nhất** (~0.02–0.51 s) | thấp–trung bình (0.15–2.60 s) | trung bình (0.61–0.79 s *trên 5,000*) | **cao** (3.1–21.4 s) |
| ARI ổn định (trung bình) | cao (~0.95) | **cao nhất** (~0.966) | cao, đỉnh trên Retail II (0.9898) & Amazon (0.9997) | **thấp** (0.23–0.53 ở 3 bộ; do subsample) | không có ARI (noise) |
| Bộ nhớ đỉnh | **thấp nhất** (~1–35 MB) | thấp (~1–30 MB) | trung bình (2–56 MB) | ~108 MB (do subsample 5,000) | **cao nhất** (~141–762 MB) |
| Điểm mạnh | nhanh, ổn định, nhẹ | nhanh nhất, ổn định nhất, thành viên mềm | xác suất mềm, ARI đỉnh khi cụm hình elip | không cần k, phân cấp | tìm cụm mật độ + nhãn nhiễu |
| Điểm yếu | cần k, giả định cầu | cần c, nhạy khởi tạo | nhạy khởi tạo, chậm hơn | **O(n²) → xấp xỉ 5,000**, ARI thấp | chậm, tốn bộ nhớ, suy biến |

**Diễn giải:**
- **K-Means / FCM** là "công thổ" nhanh–nhẹ–ổn định: cùng silhouette ~0.30 nhưng ARI ~0.96 và bộ nhớ ~1 MB. FCM nhỉnh hơn ở ARI trung bình do thành viên mềm.
- **GMM** trả giá thời gian gấp vài–chục lần nhưng đạt ARI **cao nhất** trên dataset có cụm hình elip (Retail II, Amazon 0.9997, Olist 0.986) và silhouette thấp hơn do giả định Gauss nhiều chiều.
- **Agglomerative** buộc phải subsample ở 4/7 bộ (n > 5,000); ARI thấp là **hệ quả của subsample** (nhãn trên 5,000 so với full-data refit), không hẳn là thuật toán kém. Đổi lại nó cần ~108 MB và O(n²).
- **DBSCAN** tốn nhất mọi mặt, nhưng là thuật toán duy nhất trả **nhãn nhiễu** và cho silhouette cao trên retail (0.45–0.59) nhờ bỏ outlier.

---

## 6. Khuyến nghị chọn thuật toán theo bài toán thực tế

| Tình huống | Thuật toán khuyến nghị | Lý do từ số liệu |
| --- | --- | --- |
| **Dữ liệu lớn / thời gian thực** (100k+, chạy thường xuyên) | **Fuzzy C-Means** hoặc **K-Means** | Nhanh nhất (0.02–0.5 s), nhẹ nhất, ARI ổn định nhất |
| **Cần phân cụm mềm** (gán mờ, xác suất thành viên cho cá nhân hóa) | **Fuzzy C-Means** hoặc **GMM** | FCM cho membership mờ nhanh; GMM cho xác suất theo mô hình Gauss |
| **Cần lọc nhiễu / phát hiện outlier trước** | **DBSCAN** (dữ liệu vừa, có cụm tách rời) | Duy nhất gán nhãn nhiễu; không dùng cho Olist/VN (suy biến) |
| **Dữ liệu có cụm hình elip, cần ARI cao** | **GMM** | ARI 0.9997 (Amazon), 0.9898 (Retail II), 0.986 (Olist) |
| **Cần số cụm không biết trước / phân cấp** | **Agglomerative** (với subsample) | Không cần k; nhưng ARI thấp khi subsample |
| **Báo cáo nghiên cứu, cần so sánh nội bộ công bằng** | Chạy **cả 5**, so Silhouette+DBI+CH+ARI | Mỗi thuật toán thắng một khía cạnh khác nhau |

---

## 7. Cảnh báo về chọn k (k selection)

Từ `k_selection.md`, silhouette theo k:
- **6/7 dataset**: k = 2 cho silhouette nội bộ cao nhất (Online Retail 0.2992, Retail II 0.3105, Synthetic 0.3957, Olist 0.4423, Amazon 0.3543, VN 0.3980).
- **REES46**: k = 3 (0.3872) cao nhất, k = 2 chỉ 0.3362.

**Diễn giải trung thực:** silhouette *nội bộ* ưu tiên k = 2 vì nó thưởng cho cụm tách biệt tối đa; điều này **không** có nghĩa 2 phân khúc là "đúng" về kinh doanh (2 cụm thường là "tốt/xấu" thô). Chọn k cho mục đích nghiên cứu nên dựa thêm vào độ diễn giải được, elbow của WCSS (giảm mạnh 2→3 rồi chậm lại trên hầu hết bộ), và bối cảnh kinh doanh. Đây là lý do bảng k-selection được giữ công khai thay vì chốt một k duy nhất.
