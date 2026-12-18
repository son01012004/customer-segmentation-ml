# Statistical Validation (Peer-Review Hardening · Phase 1)

> **Vai trò:** tài liệu phản biện thống kê cho các kết quả benchmark trong
> [`benchmark_interpretation.md`](benchmark_interpretation.md).
> **Sinh bởi:** `scripts/run_statistical_validation.py` (tái sử dụng adapter &
> clustering core của dự án, cùng feature pipeline với
> `scripts/run_cross_dataset_benchmark.py`).
> **Bảng số liệu:** `reports/paper_tables/` và bản sao trong
> [`../06_assets/tables/`](../06_assets/tables/).
> **Mọi con số dưới đây là output thật của lần chạy 2026-12-18**, không có số
> liệu nào được viết tay hay làm tròn khác nguồn.

---

## 0. Vì sao cần bốn phân tích này

Một bảng benchmark gồm 5 thuật toán × 7 dataset, mỗi ô chỉ chạy **một lần với
một seed**, chưa đủ để đứng trước phản biện. Cụ thể, bốn câu hỏi thường bị
reviewer hỏi nhất là:

| Câu hỏi phản biện | Rủi ro nếu không trả lời | Phân tích tương ứng |
| --- | --- | --- |
| Silhouette cao có phải do dồn khách vào 1 cụm khổng lồ và tách vài outlier? | Chỉ số nội tại đẹp nhưng vô nghĩa về phân khúc | **A. Cluster Size Distribution** |
| Kết quả có ổn định khi đổi seed hay chỉ là một lần may mắn? | Không thể khái quát, không có error bar | **B. Multi-seed** |
| Chênh lệch giữa các thuật toán có ý nghĩa thống kê hay chỉ là nhiễu? | Ranking không có cơ sở khoa học | **C. Friedman / Wilcoxon** |
| Pipeline tiền xử lý và tuning DBSCAN đóng góp được bao nhiêu? | Không chứng minh được giá trị của C7 và k-distance | **D. Ablation** |

Toàn bộ phân tích chạy trên cùng một feature pipeline
(14+ feature RFM-extended, median imputation → Yeo-Johnson → RobustScaler) và
các cap an toàn giống harness: Agglomerative ≤ 5 000 điểm, DBSCAN tuning
≤ 10 000, silhouette ≤ 20 000 điểm chấm. Bộ nhớ được giải phóng sau mỗi dataset
(`gc.collect()`), nên chạy được trên máy đơn mà không OOM.

---

## 1. Part A — Cluster Size Distribution

**Mục đích:** kiểm tra xem Silhouette cao là cấu trúc thật hay là hiệu ứng
"sát sao + bụi" (một cụm chiếm gần 100 % khách, phần còn lại là vài điểm
tách xa). Silhouette chỉ đo mức tách biệt tương đối, nên một cụm thiểu số
rất nhỏ, rất xa sẽ đẩy điểm trung bình lên mà không phản ánh phân khúc có ý
nghĩa.

Cột trong `cluster_size_distribution.csv`:
`n_clusters_actual` (không tính noise), `pct_largest_cluster`,
`pct_smallest_cluster`, `noise_pct`, `cluster_sizes` (mảng `[n_0, n_1, …]`
sort giảm dần).

### 1.1 Tóm tắt các dòng đáng chú ý

| Dataset | Thuật toán | K | Số cụm thực | % lớn nhất | % nhỏ nhất | % noise | Mảng kích thước |
| --- | --- | --- | --- | --- | --- | --- | --- |
| rees46 | K-Means / GMM / FCM | 2 | 2 | **77,2 %** | 22,8 % | 0,0 % | `[62314, 18384]` |
| rees46 | Agglomerative (5 000 mẫu) | 2 | 2 | 77,6 % | 22,4 % | 0,0 % | `[3882, 1118]` |
| rees46 | DBSCAN (tuned) | – | 4 | 58,6 % | 8,4 % | 0,12 % | `[47227, 15050, 11587, 6735]` |
| online_retail_ii | DBSCAN (tuned) | – | 2 | **99,86 %** | **0,14 %** | 1,31 % | `[5793, 8]` |
| online_retail | DBSCAN (tuned) | – | 2 | 99,88 % | 0,12 % | 1,08 % | `[4286, 5]` |
| amazon | DBSCAN (tuned) | – | 2 | 99,99 % | 0,01 % | 0,42 % | `[43046, 5]` |
| synthetic | DBSCAN (tuned) | – | 3 | 99,4 % | 0,05 % | 0,35 % | `[14852, 81, 8]` |
| olist | GMM | 2 | 2 | 83,8 % | 16,2 % | 0,0 % | `[79569, 15414]` |
| olist | DBSCAN (tuned) | – | 1 | 100 % | 100 % | 0,09 % | `[94893]` |
| vn_marketplace | DBSCAN (tuned) | – | 1 | 100 % | 100 % | 0,07 % | `[27852]` |

K-Means, GMM, FCM, Agglomerative trên 7 dataset nhìn chung **cân bằng**, cụm
lớn nhất dao động 50–84 %. Ngoại lệ là REES46 (77 %) và Olist-GMM (84 %).

### 1.2 REES46 (Silhouette ≈ 0,763)

- **Không** phải hiện tượng 95–99 % dồn một cụm: cụm lớn nhất chỉ **77,2 %**
  (62 314 khách), cụm nhỏ **22,8 %** (18 384 khách).
- Silhouette 0,7626 giống tới 4 chữ số ở cả K-Means, GMM và FCM (xem Part B),
  tức hai cụm rất tách biệt và gần như lồi, tối ưu cục bộ ổn định.
- **Diễn giải chuẩn trong bài báo:** đây là *separation* thật giữa hai nhóm
  hành vi, nhưng chỉ với k = 2. Vì silhouette của K-Means chọn k, giá trị
  0,76 không nói rằng "có 2 phân khúc chính xác"; nó nói rằng *trong các k được
  thử*, k = 2 tách biệt nhất. REES46 là dữ liệu clickstream đã qua aggregation
  nên các feature bị chặn dưới (nhiều khách chỉ có 1 sự kiện) tạo một nhóm
  "khách hàng mới / ít hoạt động" rất đặc trưng. Ta báo cáo 0,76 kèm cảnh báo
  rằng **độ cao của silhouette phản ánh hình học của hai cụm, không phải số
  phân khúc tối ưu**, và với k lớn hơn (DBSCAN tìm 4 cụm) silhouette chỉ còn
  0,55.
- Vì vậy trong benchmark, REES46 phải được đọc cùng mảng kích thước
  `[62314, 18384]` (chia 77/23), không phải như một bằng chứng "hai phân khúc
  cân bằng".

### 1.3 DBSCAN trên Online Retail II (Silhouette ≈ 0,586)

- Số liệu xác nhận nghi ngờ: mảng kích thước là **`[5793, 8]`** — 99,86 % khách
  ở một cụm, 8 khách ở cụm còn lại, 1,31 % noise.
- Silhouette 0,5859 **không đo chất lượng phân khúc** mà đo mức tách biệt của
  8 điểm cực trị khỏi khối 5 793 điểm. Cụm thứ hai quá nhỏ để có ý nghĩa kinh
  doanh.
- Cùng pattern xuất hiện ở Online Retail (`[4286, 5]`, sil 0,445) và Amazon
  (`[43046, 5]`, sil 0,263). Các con số này **không nên được đặt cạnh**
  silhouette của K-Means trong một bảng ranking như thể cùng đại lượng.
- **Diễn giải chuẩn:** báo cáo DBSCAN bằng bộ ba (noise %, số cụm, % cụm lớn
  nhất), đánh dấu DEGENERATE khi cụm lớn nhất > 99 % và cụm nhỏ nhất
  < 1 %, và ghi silhouette của DBSCAN là "so sánh trong nội bộ DBSCAN", không
  so được với partition-based. Olist và VN Marketplace còn rõ hơn: DBSCAN cho
  đúng **1 cụm** (100 %), tức Silhouette không xác định.

### 1.4 Kết luận Part A

- Silhouette cao ở REES46 là **tách biệt thật** của hai cụm lệch 77/23, không
  phải dồn 95–99 %.
- Silhouette cao của DBSCAN trên Retail II (và Retail, Amazon) **là artefact**
  của cụm suy biến `[n−8, 8]`; chỉ số này không dùng để xếp hạng thuật toán.
- Agglomerative chỉ chạy trên 5 000 mẫu với dataset lớn (cap bộ nhớ) — kích
  thước cụm của nó mô tả mẫu con, không phải toàn bộ khách hàng; phải ghi rõ
  điều này mỗi khi trích dẫn.

---

## 2. Part B — Multi-seed validation (`mean ± std`)

**Thiết kế:** 5 seed cố định `[42, 101, 202, 303, 404]` cho các thuật toán
ngẫu nhiên (K-Means, GMM, Fuzzy C-Means) trên cả 7 dataset. `k` được cố định
cho mỗi dataset (chọn bằng silhouette của K-Means ở seed gốc) để so sánh
"cùng bài toán, khác seed". Với mỗi cặp seed, tính **ARI** (Adjusted Rand
Index) giữa hai partition; báo cáo mean, std, min.

Bảng đầy đủ: `multiseed_summary.{csv,md,tex}`.

| Dataset | Thuật toán | Silhouette (mean ± std) | DBI (mean ± std) | ARI (mean ± std, min) |
| --- | --- | --- | --- | --- |
| online_retail | K-Means | 0,2992 ± 0,0000 | 1,2669 ± 0,0000 | 0,9983 ± 0,0014 (0,9972) |
| online_retail | GMM | 0,2361 ± 0,0000 | 1,5416 ± 0,0000 | 1,0000 ± 0,0000 |
| online_retail | FCM | 0,2996 ± 0,0000 | 1,2669 ± 0,0000 | 0,9994 ± 0,0005 |
| online_retail_ii | K-Means | 0,3105 ± 0,0000 | 1,2156 ± 0,0000 | 1,0000 ± 0,0000 |
| online_retail_ii | GMM | 0,2648 ± 0,0000 | 1,4104 ± 0,0000 | 1,0000 ± 0,0000 |
| online_retail_ii | FCM | 0,3107 ± 0,0000 | 1,2152 ± 0,0000 | 1,0000 ± 0,0000 |
| synthetic | K-Means | 0,3957 ± 0,0000 | 0,9626 ± 0,0000 | 0,9999 ± 0,0001 |
| synthetic | GMM | 0,3890 ± 0,0002 | 0,9736 ± 0,0000 | 0,9923 ± 0,0098 (0,9809) |
| synthetic | FCM | 0,3942 ± 0,0000 | 0,9648 ± 0,0000 | 1,0000 ± 0,0000 |
| olist | K-Means | 0,3642 ± 0,0001 | 1,0092 ± 0,0003 | 0,9942 ± 0,0053 (0,9874) |
| olist | GMM | 0,1640 ± 0,0000 | 3,1164 ± 0,0000 | 1,0000 ± 0,0000 |
| olist | FCM | 0,3635 ± 0,0000 | 1,0125 ± 0,0000 | 1,0000 ± 0,0000 |
| rees46 | K-Means | 0,7626 ± 0,0000 | 0,3640 ± 0,0000 | 1,0000 ± 0,0000 |
| rees46 | GMM | 0,7626 ± 0,0000 | 0,3640 ± 0,0000 | 1,0000 ± 0,0000 |
| rees46 | FCM | 0,7626 ± 0,0000 | 0,3640 ± 0,0000 | 1,0000 ± 0,0000 |
| amazon | K-Means | 0,3009 ± 0,0000 | 1,3229 ± 0,0001 | 0,9988 ± 0,0006 (0,9977) |
| amazon | GMM | 0,2137 ± 0,0000 | 1,4832 ± 0,0000 | 1,0000 ± 0,0000 |
| amazon | FCM | 0,2976 ± 0,0000 | 1,3321 ± 0,0000 | 0,9999 ± 0,0000 |
| vn_marketplace | K-Means | 0,3352 ± 0,0001 | 1,4207 ± 0,0001 | 0,9987 ± 0,0009 (0,9977) |
| vn_marketplace | GMM | 0,3180 ± 0,0000 | 1,5288 ± 0,0000 | 0,9999 ± 0,0001 |
| vn_marketplace | FCM | 0,3076 ± 0,0000 | 1,4590 ± 0,0000 | 0,9999 ± 0,0001 |

CH (Calinski-Harabasz) có trong file CSV đầy đủ.

### 2.1 Đọc kết quả

- **Độ ổn định rất cao:** std của silhouette và DBI gần như bằng 0 trên mọi ô
  (lớn nhất 0,0002), ARI giữa các seed ≥ 0,9809 và trung bình ≥ 0,9923. Với
  dữ liệu đã impute + scale và k nhỏ, các thuật toán hội tụ về cùng một
  partition bất kể seed.
- Hệ quả **trung thực** cần viết rõ: trên 7 dataset này, seed **không** phải
  nguồn biến thiên chính. Error bar nhỏ không chứng minh thuật toán "tốt", chỉ
  chứng minh nó *ổn định*. Nguồn biến thiên thực sự là lựa chọn `k`, lựa chọn
  scaler và cách xử lý outlier/cap mẫu.
- GMM trên Olist là ngoại lệ rõ rệt: silhouette 0,164 (so với 0,364 của
  K-Means) và DBI 3,12 (so với 1,01). GMM với `full` covariance bị một
  component co lại quanh một nhóm nhỏ (xem Part A: `[79569, 15414]`), nên tệ
  hơn hẳn hai thuật toán còn lại trên dataset này. Đây là điều cần báo cáo
  trung thực, không nên lờ đi.
- REES46 cho K-Means = GMM = FCM tới 4 chữ số: hai cụm gần như cầu, mọi
  phương pháp đều tìm ra cùng nghiệm.

---

## 3. Part C — Kiểm định thống kê (Friedman & Wilcoxon)

**Thiết kế:** đơn vị quan sát là **dataset** (n = 7). Với mỗi metric, xếp hạng
3 thuật toán trong từng dataset rồi kiểm định:

- **Friedman** (H₀: 3 thuật toán có phân phối hạng như nhau trên các dataset).
- **Pairwise Wilcoxon signed-rank** giữa từng cặp, hai phía, α = 0,05.

Bảng: `statistical_tests.{csv,md}`.

| Metric | Test | So sánh | n | statistic | p-value | Ý nghĩa (α = 0,05) |
| --- | --- | --- | --- | --- | --- | --- |
| Silhouette | Friedman | K-Means vs GMM vs FCM | 7 | 7,0000 | **0,0302** | Có |
| Silhouette | Wilcoxon | K-Means vs GMM | 7 | 0 | **0,0312** | Có |
| Silhouette | Wilcoxon | K-Means vs FCM | 7 | 3 | 0,1562 | Không |
| Silhouette | Wilcoxon | GMM vs FCM | 7 | 2 | 0,0938 | Không |
| DBI | Friedman | K-Means vs GMM vs FCM | 7 | 10,1739 | **0,0062** | Có |
| DBI | Wilcoxon | K-Means vs GMM | 7 | 0 | **0,0312** | Có |
| DBI | Wilcoxon | K-Means vs FCM | 7 | 1 | 0,1250 | Không |
| DBI | Wilcoxon | GMM vs FCM | 7 | 0 | **0,0312** | Có |

Mean rank (hạng trung bình, hạng 1 = tốt nhất theo giá trị):

- Silhouette (cao hơn tốt): K-Means 2,57 · FCM 2,14 · GMM 1,29.
- DBI (thấp hơn tốt): K-Means 1,36 · FCM 1,79 · GMM 2,86.

### 3.1 Câu trả lời trực tiếp

**"Chênh lệch giữa K-Means, FCM, GMM có ý nghĩa thống kê không?"**

- **Có, khi so cả ba thuật toán cùng lúc** (Friedman): p = 0,0302 cho
  Silhouette và p = 0,0062 cho DBI → bác bỏ H₀ ở α = 0,05.
- **K-Means vs GMM: có** (p = 0,0312 trên cả hai metric) và GMM kém hơn ở cả
  hai (Silhouette thấp hơn, DBI cao hơn), nhất là trên Olist.
- **K-Means vs FCM: không** (p = 0,1562 và 0,1250) → không đủ bằng chứng để
  nói hai thuật toán này khác nhau trên 7 dataset.
- **GMM vs FCM:** không ý nghĩa theo Silhouette (p = 0,0938), nhưng **có**
  theo DBI (p = 0,0312).

### 3.2 Giới hạn cần ghi (quan trọng cho phản biện)

- n = 7 dataset là nhỏ; với Wilcoxon exact, **p nhỏ nhất có thể đạt được khi
  n = 7 là 2/2⁷ ≈ 0,0156**, nên sức mạnh kiểm định hạn chế và các p-value
  quanh 0,03 phải được đọc thận trọng.
- Ba thuật toán ngẫu nhiên so ở đây **không gồm** Agglomerative và DBSCAN
  (Agglomerative chạy trên mẫu con 5 000; DBSCAN không so được silhouette vì
  cụm suy biến — xem Part A).
- Hạng được tính từ `silhouette_mean`/`davies_bouldin_mean` của Part B, nên
  chịu cùng một `k` cho mỗi dataset.
- Kết quả này **chỉ** nói "khác biệt có hệ thống", **không** nói thuật toán
  nào là "tốt nhất" cho mọi mục đích. Theo AGENTS.md §2.5–2.6, đây là
  `PENDING_REVIEW` cho quyết định methodology, không phải kết luận chọn thuật
  toán.

---

## 4. Part D — Ablation Study

Chạy trên 3 dataset nhẹ/đại diện: **Online Retail, Online Retail II,
VN Marketplace**. Bảng: `ablation_study.{csv,md,tex}`.

### 4.1 Preprocessing pipeline: `StandardScaler` vs `C7` (K-Means)

`StandardScaler` = median imputation + StandardScaler (không power transform).
`C7` = median imputation + Yeo-Johnson + RobustScaler.

| Dataset | Pipeline | k | Silhouette | DBI | CH |
| --- | --- | --- | --- | --- | --- |
| online_retail | StandardScaler | 2 | 0,3227 | 1,3504 | 1114,45 |
| online_retail | C7 | 2 | 0,2992 | **1,2669** | **2334,76** |
| online_retail_ii | StandardScaler | 2 | 0,3290 | 1,3273 | 1505,23 |
| online_retail_ii | C7 | 2 | 0,3105 | **1,2156** | **3361,85** |
| vn_marketplace | StandardScaler | 3 | **0,3885** | **1,2699** | 7564,23 |
| vn_marketplace | C7 | 2 | 0,3352 | 1,4206 | **8455,51** |

**Đọc trung thực:**

- C7 **không** làm Silhouette cao hơn trên 3 dataset này; thực tế thấp hơn
  (giảm 0,023 / 0,019 / 0,053). Vì vậy không được tuyên bố "C7 tăng chất lượng cụm"
  dựa trên silhouette.
- C7 **cải thiện DBI** trên hai bộ UCI Retail (1,350 → 1,267; 1,327 →
  1,216) và tăng mạnh CH trên cả ba (gấp ~2,1× và ~2,2× cho hai bộ UCI).
  Nghĩa là phân bố điểm gọn và đều hơn trong không gian đã chuẩn hóa.
- Trên VN Marketplace, C7 chọn k = 2 thay vì k = 3 và DBI kém hơn → không có
  bằng chứng C7 tốt hơn ở đây.
- **Kết luận:** C7 là `RETAIN_CANDIDATE` với lợi ích là ổn định hóa phân bố
  (Yeo-Johnson giảm độ lệch nặng của Monetary/Quantity, RobustScaler bớt ảnh
  hưởng outlier), **không** phải một cải thiện nhất quán về silhouette. Lợi
  ích đo được là DBI/CH trên hai bộ UCI Retail; cần review thêm trước khi là
  quyết định final.

### 4.2 DBSCAN: mặc định (`eps=0.5`, full dims) vs tuned (PCA 3D + k-distance + grid)

| Dataset | Biến thể | Số cụm | Noise % | Silhouette |
| --- | --- | --- | --- | --- |
| online_retail | Default | 34 | **68,86 %** | −0,0400 |
| online_retail | Tuned | 2 | **1,08 %** | **0,4453** |
| online_retail_ii | Default | 48 | **65,86 %** | −0,1616 |
| online_retail_ii | Tuned | 2 | **1,31 %** | **0,5859** |
| vn_marketplace | Default | 9 | **99,81 %** | 0,6922 (trên 0,19 % điểm còn lại) |
| vn_marketplace | Tuned | 1 | 0,07 % | không xác định |

**Đọc trung thực:**

- `eps = 0.5` cố định trên full dimension **sụp đổ**: 66–69 % khách bị gán
  noise trên hai bộ UCI Retail, và **99,81 %** trên VN Marketplace. Silhouette
  âm ở hai bộ UCI chứng tỏ các cụm còn lại chồng lấn. Đây chính là "curse of
  dimensionality": khoảng cách co về một giá trị nên một `eps` toàn cục không
  còn hiệu lực.
- Tuned DBSCAN (PCA 3D + seed `eps` từ k-distance 90 % quantile + grid search
  có ràng buộc noise ≤ 50 %) **cứu** hai bộ UCI Retail: noise xuống 1–1,3 %,
  silhouette dương và lớn nhất trong toàn bộ ablation. Đây là bằng chứng mạnh
  rằng bước PCA + k-distance + grid là cần thiết, không phải tùy chọn.
- Trên VN Marketplace, tuned lại cho 1 cụm (0,07 % noise) → **không thành
  công**; silhouette của bản default (0,69) không so sánh được vì chỉ tính trên
  ~48 điểm không-noise (0,19 % của 27 872). Ghi nhận là failure case cần review
  (`PENDING_REVIEW`), không được che.
- Lưu ý: silhouette của DBSCAN dao động mạnh theo việc có bao nhiêu điểm bị
  loại làm noise, nên luôn đọc kèm noise %, số cụm và % cụm lớn nhất.

---

## 5. Tổng hợp

1. **Cluster size:** Silhouette cao của REES46 (0,763) đến từ hai cụm 77/23
   tách biệt thật, không phải dồn 95–99 %. Ngược lại, Silhouette cao của DBSCAN
   trên Retail II (0,586) là artefact của cụm `[5793, 8]` — 8 khách tạo ra
   toàn bộ độ "đẹp" của chỉ số.
2. **Multi-seed:** Silhouette/DBI std ≈ 0, ARI ≥ 0,98. Các thuật toán ngẫu
   nhiên rất ổn định với seed; GMM kém rõ rệt trên Olist.
3. **Friedman/Wilcoxon:** ba thuật toán khác nhau **có ý nghĩa** (p = 0,030
   Silhouette; p = 0,006 DBI). K-Means vs GMM khác biệt có ý nghĩa; K-Means vs
   FCM **không**. n = 7 nên sức mạnh thống kê còn hạn chế.
4. **Ablation:** C7 cải thiện DBI/CH trên hai bộ UCI Retail nhưng không luôn
   tăng Silhouette → `RETAIN_CANDIDATE`. DBSCAN tuning là điều kiện bắt buộc để
   DBSCAN chạy được (68,86 % → 1,08 % noise trên Online Retail), riêng VN
   Marketplace vẫn thất bại.

Các kết luận trên là **TECHNICALLY IMPLEMENTED**; quyết định methodology
(C7 là final, DBSCAN có được đưa vào benchmark chính thức) vẫn cần human
researcher approve.
