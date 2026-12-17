# 5 Thuật toán phân cụm · Đặc tả toán học & thực nghiệm

> **Dự án:** Customer Segmentation ML · **Phiên bản:** 1.0 · **Ngày:** 2026-12-17
> **Nguồn đối chiếu:** `src/customer_segmentation/clustering/{kmeans,agglomerative,dbscan,gmm,fuzzy_cmeans}.py`,
> `clustering/dbscan_tuning.py`, `benchmark/cross_dataset.py`, `scripts/run_cross_dataset_benchmark.py`
> **Nguyên tắc (AGENTS.md §2.1, §2.5):** không tuyên bố thuật toán nào là "best/optimal/winner";
> mọi so sánh dựa trên bằng chứng đa chỉ số.

---

## Mục lục

- [0. Bối cảnh chung & quy ước toán học](#0-bối-cảnh-chung--quy-ước-toán-học)
- [1. K-Means](#1-k-means)
- [2. Agglomerative Clustering (Hierarchical)](#2-agglomerative-clustering-hierarchical)
- [3. DBSCAN (kèm PCA 3D · k-distance · grid search)](#3-dbscan-kèm-pca-3d--k-distance--grid-search)
- [4. Gaussian Mixture Model (GMM)](#4-gaussian-mixture-model-gmm)
- [5. Fuzzy C-Means (FCM)](#5-fuzzy-c-means-fcm)
- [6. Bảng so sánh tổng hợp](#6-bảng-so-sánh-tổng-hợp)
- [7. Các chỉ số đánh giá](#7-các-chỉ-số-đánh-giá)

---

## 0. Bối cảnh chung & quy ước toán học

**Ma trận đầu vào.** Sau C7, mỗi khách hàng là một vector $x_i \in \mathbb{R}^p$ (p = 19–24).
$X \in \mathbb{R}^{n \times p}$ là ma trận đặc trưng đã chuẩn hoá (không chứa ID). Mọi adapter trong
repo cam kết **không mutate** `X`.

**Ký hiệu chung**

| Ký hiệu | Ý nghĩa |
| --- | --- |
| $n$ | Số khách hàng (mẫu) |
| $p$ | Số đặc trưng |
| $K$ hoặc $c$ | Số cụm / số component / số cụm mờ |
| $c_i$ | Nhãn cụm cứng của điểm $i$ |
| $\mu_k$ / $v_k$ | Tâm cụm thứ $k$ |
| $\lVert x\rVert_2$ | Chuẩn Euclid |
| $\mathbb{1}(\cdot)$ | Hàm chỉ thị |
| $-1$ | Nhãn nhiễu (chỉ DBSCAN) |

**Ví dụ RFM dùng chung (đã minh hoạ trực quan).** Để dễ hình dung, các ví dụ dùng 5 khách hàng với
2 đặc trưng đã chuẩn hoá `Frequency (F)` và `Monetary (M)` (đơn vị tuỳ ý sau RobustScaler):

| Khách | F | M | Mô tả nghiệp vụ |
| --- | ---: | ---: | --- |
| A | 0.0 | 0.0 | Mua ít, chi thấp |
| B | 0.5 | 1.0 | Mua trung bình, chi khá |
| C | 1.0 | 0.8 | Mua nhiều, chi khá |
| D | 4.0 | 4.0 | Mua rất nhiều, chi rất cao |
| E | 4.5 | 3.6 | Mua rất nhiều, chi cao |

Cấu trúc trực quan: {A, B, C} gần gốc, {D, E} xa gốc → trực giác 2 cụm.

---

## 1. K-Means

### 1.1 Khái niệm & Bản chất toán học

K-Means tìm cách chia $n$ điểm thành $K$ cụm sao cho tổng bình phương khoảng cách trong cụm
(Within-Cluster Sum of Squares, WCSS/inertia) là nhỏ nhất.

**Hàm mục tiêu:**

$$
J(\{c_i\}, \{\mu_k\}) = \sum_{i=1}^{n}\sum_{k=1}^{K} \mathbb{1}(c_i=k)\,\lVert x_i-\mu_k\rVert_2^2
= \sum_{k=1}^{K}\sum_{i:\,c_i=k}\lVert x_i-\mu_k\rVert_2^2
$$

**Hai bước luân phiên (Lloyd):**

1. **Assignment:** $c_i \leftarrow \arg\min_{k} \lVert x_i-\mu_k\rVert_2^2$
2. **Update:** $\mu_k \leftarrow \dfrac{1}{\lvert C_k\rvert}\sum_{i\in C_k} x_i$

**Tính chất hội tụ.** Mỗi bước không tăng $J$: bước gán chọn tâm gần nhất cho từng điểm; bước cập nhật
chọn trung bình là điểm tối thiểu hoá tổng bình phương cho cụm cố định (đạo hàm = 0:
$\nabla_\mu \sum_{i\in C_k}\lVert x_i-\mu\rVert^2 = -2\sum(x_i-\mu) = 0$). Do $J$ bị chặn dưới bởi 0 và
giảm đơn điệu, dãy hội tụ về **cực tiểu địa phương** (hữu hạn phân hoạch).

**Siêu tham số chính trong repo** (`kmeans.py`):

| Tham số | Mặc định | Ghi chú |
| --- | --- | --- |
| `n_clusters` ($K$) | bắt buộc truyền | $1 \le K < n$ |
| `init` | `"k-means++"` | hoặc `"random"` |
| `n_init` | `10` | số lần khởi tạo lại, giữ inertia thấp nhất |
| `max_iter` | `300` | số vòng tối đa mỗi lần khởi tạo |
| `tol` | `1e-4` | ngưỡng hội tụ (thay đổi tâm tương đối) |
| `random_state` | truyền từ seed job | tái lập được |

### 1.2 Sơ đồ luồng hoạt động

```mermaid
flowchart TD
    A(["Input X (n×p), K, init, n_init, max_iter, tol, seed"]) --> V["Validate: X 2-D · 2 ≤ K < n · init hợp lệ"]
    V --> INIT{"init = k-means++?"}
    INIT -- Có --> PP["Chọn tâm 1 ngẫu nhiên<br/>tâm tiếp theo ~ D(x)² (khoảng cách tới tâm gần nhất)"]
    INIT -- Không --> RD["Chọn K điểm ngẫu nhiên làm tâm"]
    PP --> ASSIGN
    RD --> ASSIGN
    ASSIGN["Assignment: c_i = argmin_k ||x_i − μ_k||²"] --> UPD["Update: μ_k = mean{x_i : c_i = k}"]
    UPD --> CONV{"Tâm đổi < tol?<br/>hoặc đạt max_iter?"}
    CONV -- Chưa --> ASSIGN
    CONV -- Rồi --> SCORE["Tính inertia J"]
    SCORE --> MORE{"Đã đủ n_init lần?"}
    MORE -- Chưa --> INIT
    MORE -- Rồi --> KEEP["Giữ lần có J nhỏ nhất"]
    KEEP --> OUT(["ClusterResult: labels, wcss, n_iter, n_init thực dùng"])
```

### 1.3 Ví dụ minh hoạ từng bước

Dùng 5 khách {A,B,C,D,E} ở §0, $K=2$, `init="random"` chọn tạm $\mu_1 = B=(0.5,1.0)$, $\mu_2 = D=(4.0,4.0)$.

**Vòng 1 · Assignment** (bình phương khoảng cách Euclid):

| Điểm | $d^2$ tới $\mu_1$ | $d^2$ tới $\mu_2$ | Gán |
| --- | ---: | ---: | --- |
| A (0,0) | 0.25+1.00 = 1.25 | 16+16 = 32.0 | **1** |
| B (0.5,1.0) | 0 | 12.25+9 = 21.25 | **1** |
| C (1.0,0.8) | 0.25+0.04 = 0.29 | 9+10.24 = 19.24 | **1** |
| D (4.0,4.0) | 12.25+9 = 21.25 | 0 | **2** |
| E (4.5,3.6) | 16+6.76 = 22.76 | 0.25+0.16 = 0.41 | **2** |

Cụm 1 = {A,B,C}, cụm 2 = {D,E}.

**Vòng 1 · Update:**

$$
\mu_1 = \tfrac{1}{3}[(0,0)+(0.5,1.0)+(1.0,0.8)] = (0.5,\,0.6), \qquad
\mu_2 = \tfrac{1}{2}[(4.0,4.0)+(4.5,3.6)] = (4.25,\,3.8)
$$

**Inertia sau vòng 1:**

$$
J = \underbrace{(1.25+0+0.29)}_{\text{tới }\mu_1'} + \underbrace{(0.0625+0.0625)}_{\text{tới }\mu_2'} \approx 1.67
$$

**Vòng 2 · Assignment lại** với tâm mới: A,B,C vẫn gần $\mu_1$; D,E gần $\mu_2$ → gán không đổi
→ **hội tụ**. Nhãn cuối: {A,B,C}=cụm 1, {D,E}=cụm 2. Trực giác khớp cấu trúc dữ liệu.

### 1.4 Cách áp dụng trong repo & cấu hình thực tế

- **File cài đặt:** `src/customer_segmentation/clustering/kmeans.py` (`KMeansAdapter`).
- **Wrapper sklearn:** `sklearn.cluster.KMeans` với `init="k-means++"`, `n_init=10`, `max_iter=300`, `tol=1e-4`.
- **Validate:** `n_clusters` nguyên ≥ 1; fit kiểm `n_samples ≥ 2`, `n_clusters < n_samples`, `n_features ≥ 1`.
- **Cơ chế tối ưu:** `k-means++` + `n_init=10` giảm rủi ro cực tiểu địa phương so với khởi tạo ngẫu nhiên.
- **Trong benchmark:** `KMeansAdapter(n_clusters=chosen_k, random_state=seed)`; `chosen_k` do `_k_selection` quyết định; K-Means cũng là thuật toán dùng để chọn $k$ và để tính silhouette trong bước chọn.
- **Diagnostics ghi lại:** `wcss`, `n_iter`, `init_strategy`, `cluster_sizes`.

### 1.5 Ưu điểm, Nhược điểm & Độ phức tạp

| Ưu điểm | Nhược điểm |
| --- | --- |
| Nhanh, dễ hiểu, dễ tái lập | Giả định cụm cầu (spherical), đều kích thước |
| Tâm cụm diễn giải được | Nhạy outlier (dùng bình phương khoảng cách) |
| Chỉ 1 siêu tham số $K$ | Phải chọn $K$ trước; chỉ cực tiểu địa phương |
| Dùng chuẩn để chọn $k$ (silhouette) | Không biểu diễn được nhiễu |

**Độ phức tạp** (mỗi vòng, $t$ vòng, $r$ lần khởi tạo):

- Thời gian: $O(n \cdot K \cdot p)$ mỗi vòng → $O(n K p \cdot t \cdot r)$. Với $K \ll n$, gần **$O(n p)$** mỗi vòng.
- Bộ nhớ: $O(n p + K p)$ (dữ liệu + tâm).

### 1.6 Khi nào nên dùng / Lưu ý trên 7 dataset

- **Phù hợp** khi dữ liệu đã chuẩn hoá và kỳ vọng cụm tương đối compact: `online_retail` (4,338), `synthetic` (14,993) là môi trường gọn để kiểm chứng.
- **Cẩn trọng** với `olist` (94,983) / `rees46` (80,698): đuôi dài và mật độ không đều khiến cụm cầu kém mô tả; so sánh với DBSCAN/GMM để thấy khác biệt.
- **Luôn** đọc kèm WCSS + silhouette; WCSS giảm theo $K$ nên không dùng một mình.

---

## 2. Agglomerative Clustering (Hierarchical)

### 2.1 Khái niệm & Bản chất toán học

Agglomerative là tiếp cận **bottom-up**: mỗi điểm là một cụm đơn, lặp lại việc **gộp** hai cụm
"gần nhau nhất" theo tiêu chí liên kết (linkage) cho tới khi còn $K$ cụm.

**Khoảng cách giữa hai cụm** $D(A,B)$ theo tiêu chí liên kết:

$$
\begin{aligned}
\text{Single:} \quad & D(A,B)=\min_{a\in A,\,b\in B} d(a,b) \\
\text{Complete:} \quad & D(A,B)=\max_{a\in A,\,b\in B} d(a,b) \\
\text{Average (UPGMA):} \quad & D(A,B)=\frac{1}{\lvert A\rvert\lvert B\rvert}\sum_{a\in A}\sum_{b\in B} d(a,b) \\
\text{Ward:} \quad & D(A,B)=\Delta\mathrm{ESS} = \mathrm{ESS}(A\cup B)-\mathrm{ESS}(A)-\mathrm{ESS}(B)
\end{aligned}
$$

với $\mathrm{ESS}(C)=\sum_{x\in C}\lVert x-\mu_C\rVert^2$ là tổng bình phương lỗi trong cụm.
**Ward tối thiểu hoá mức tăng phương sai trong cụm sau mỗi lần gộp** và trong sklearn chỉ hợp lệ với metric Euclidean (L2).

**Siêu tham số chính trong repo** (`agglomerative.py`):

| Tham số | Mặc định | Ghi chú |
| --- | --- | --- |
| `n_clusters` | bắt buộc | $\ge 2$ |
| `linkage` | `"ward"` | `ward`/`complete`/`average`/`single` |
| `metric` | `"euclidean"` | ward bắt buộc euclidean |
| `compute_distances` | `True` | phục vụ dendrogram diagnostics |

### 2.2 Sơ đồ luồng hoạt động

```mermaid
flowchart TD
    A(["Input X (n×p), K, linkage, metric"]) --> V["Validate: K ≥ 2 · K < n · linkage ∈ tập hỗ trợ · ward⇒euclidean"]
    V --> INIT["Khởi tạo: n cụm đơn"]
    INIT --> DIST["Tính khoảng cách cặp/ma trận liên kết"]
    DIST --> PICK["Chọn cặp cụm (A,B) có D(A,B) nhỏ nhất theo linkage"]
    PICK --> MERGE["Gộp A∪B thành cụm mới<br/>(cập nhật cây children_)"]
    MERGE --> CHECK{"Số cụm > K?"}
    CHECK -- Có --> DIST
    CHECK -- Không --> OUT(["ClusterResult: labels tại K cụm, merge distances, kích thước cụm"])
```

### 2.3 Ví dụ minh hoạ từng bước

5 khách {A,B,C,D,E}, Ward linkage, mục tiêu $K=2$. Khoảng cách Euclid.

**Bước 1 · Các cặp gần nhất** (đoán theo trực quan RFM):

| Cặp | $d$ | ESS tăng nếu gộp |
| --- | ---: | ---: |
| (B,C) | $\sqrt{0.5^2+0.2^2}=\sqrt{0.29}\approx0.539$ | nhỏ |
| (D,E) | $\sqrt{0.5^2+0.4^2}=\sqrt{0.41}\approx0.640$ | nhỏ |
| (A,B) | $\sqrt{0.25+1.0}=\sqrt{1.25}\approx1.118$ | lớn hơn |

Ward gộp cặp có **mức tăng ESS nhỏ nhất**, thực tế là **(B,C)**:

$$
\mu_{BC} = (0.75, 0.9), \quad \mathrm{ESS}(BC) = \lVert B-\mu_{BC}\rVert^2 + \lVert C-\mu_{BC}\rVert^2 \approx 0.145
$$

Cây: `BC = merge(B, C)`.

**Bước 2 · Cụm hiện có** {A}, {BC}, {D}, {E}. Cặp gộp kế tiếp theo Ward là **(D,E)** (rất gần nhau):

$$
\mu_{DE}=(4.25,3.8), \quad \mathrm{ESS}(DE)\approx 0.325
$$

**Bước 3 · Cụm** {A}, {BC}, {DE}. Cặp Ward kế là **(A, BC)** (A sát gốc, BC gần gốc):

$$
\mu_{ABC} \approx (0.5, 0.6), \quad \mathrm{ESS}(ABC) \approx 1.0
$$

Sau bước này còn **2 cụm** {ABC} và {DE} → dừng tại $K=2$. Nhãn cuối: {A,B,C}=0, {D,E}=1
— **trùng kết quả K-Means**, nhưng Agglomerative không cần chọn tâm ban đầu.

### 2.4 Cách áp dụng trong repo & cấu hình thực tế

- **File cài đặt:** `src/customer_segmentation/clustering/agglomerative.py` (`AgglomerativeAdapter`).
- **Wrapper sklearn:** `AgglomerativeClustering(n_clusters, linkage="ward", metric="euclidean", compute_distances=True)`.
- **Cơ chế tối ưu:** `compute_distances=True` lưu mảng khoảng cách gộp để phục vụ dendrogram (kernel), nhưng **không** serialise toàn bộ mảng vào log (chỉ summary: max/min/median + first/last 5).
- **Dữ liệu lớn:** Agglomerative chi phí $O(n^2)$ bộ nhớ/thời gian → benchmark áp **`_AGGLOMERATIVE_CAP = 5_000`**: nếu vượt, lấy subsample tất định theo seed (`rng.choice`), ghi `extra["n_samples_used"]` và `subsampled=True`.
- **Không nhận seed:** `supports_random_state() = False` vì $K$-mode của sklearn's Agglomerative là tất định.
- **Diagnostics:** linkage, metric, n_leaves, n_merges, merge distances, cluster_sizes.

### 2.5 Ưu điểm, Nhược điểm & Độ phức tạp

| Ưu điểm | Nhược điểm |
| --- | --- |
| Không cần chọn tâm khởi tạo; tất định | $O(n^2)$ bộ nhớ → phải subsample |
| Dendrogram diễn giải cấu trúc phân cấp | Quyết định gộp không thể hoàn tác (greedy) |
| Ward cho cụm compact, cân bằng | Nhạy linkage/metric; ward bắt buộc euclidean |
| Có thể chọn $K$ hậu nghiệm từ cây | Chậm khi $n$ lớn |

**Độ phức tạp** (naive, ma trận khoảng cách đầy đủ):

- Thời gian: $O(n^2 p)$ để tính khoảng cách ban đầu + $O(n^2 \log n)$ khi dùng heap cho chuỗi gộp (tổng quát $O(n^3)$ với cài đặt naive).
- Bộ nhớ: **$O(n^2)$** cho ma trận khoảng cách → đây là lý do cap 5,000.

### 2.6 Khi nào nên dùng / Lưu ý trên 7 dataset

- **Phù hợp** khi muốn khám phá cấu trúc phân cấp và dendrogram như công cụ trình bày trong báo cáo.
- **Với `olist`/`rees46`/`amazon`** (> 43k khách), kết quả thực chất là trên subsample 5,000 → không so sánh kích thước cụm tuyệt đối với thuật toán chạy full; luôn đọc `subsampled`.
- **Ward + Euclidean** là cấu hình mặc định; nếu đổi linkage phải kiểm tra metric tương thích.

---

## 3. DBSCAN (kèm PCA 3D · k-distance · grid search)

### 3.1 Khái niệm & Bản chất toán học

DBSCAN tìm cụm mật độ dựa trên 2 siêu tham số: `eps` ($\varepsilon$, bán kính) và `min_samples`
($\mathrm{minPts}$, số điểm tối thiểu trong lân cận, tính cả chính điểm).

**Định nghĩa:**

$$
N_\varepsilon(x)=\{\,x_j : d(x,x_j)\le \varepsilon\,\}
$$

- **Core point:** $\lvert N_\varepsilon(x)\rvert \ge \mathrm{minPts}$.
- **Border point:** không core nhưng nằm trong $N_\varepsilon$ của một core.
- **Noise:** không core, không border → nhãn $-1$.
- **Density-reachable:** $p$ đạt được từ $q$ nếu có chuỗi $q=p_1,\dots,p_m=p$ với $p_{t+1}\in N_\varepsilon(p_t)$ và $p_t$ core.
- **Density-connected:** $p,q$ liên thông nếu $\exists o$ sao cho cả $p,q$ đạt được từ $o$.
- **Cụm** = tập tối đa các điểm density-connected.

DBSCAN **không** cần $K$; số cụm hình thành tự nhiên; tuy nhiên `eps`/`min_samples` quyết định kết quả.

**Siêu tham số & cơ chế trong repo** (`dbscan.py` + `dbscan_tuning.py` + `cross_dataset.py::_dbscan_params`):

| Thành phần | Giá trị thực tế |
| --- | --- |
| Adapter | `DBSCANAdapter(eps>0, min_samples≥1, metric)`; giữ nhãn $-1$ nguyên vẹn |
| PCA trước DBSCAN (benchmark) | `dbscan_pca_components=3`, **whiten=True** |
| k cho k-distance | `k=5` |
| eps seed | quantile **0.90** của đường k-distance |
| eps grid | seed × {0.5, 0.75, 1.0, 1.25, 1.5, 2.0} |
| min_samples grid | {5, 10} |
| Ngưỡng noise chấp nhận | `max_noise_ratio=0.5` |
| Điểm dùng tuning | subsample ≤ **10,000** (silhouette $O(n^2)$) |
| Luật chọn (tất định) | Trong grid không degenerate, có ≥ 2 cụm và noise ≤ 0.5 → chọn **silhouette cao nhất**; nếu không có → eps lớn nhất có ≥ 2 cụm; cuối cùng → (eps seed, k) |

### 3.2 Sơ đồ luồng hoạt động

```mermaid
flowchart TD
    A(["Input X (n×p)"]) --> PCA["PCA(n_components=3, whiten=True)<br/>reduce_for_dbscan"]
    PCA --> CAP{"n > tune_cap 10,000?"}
    CAP -- Có --> SUB["Subsample tất định theo seed"]
    CAP -- Không --> KD
    SUB --> KD["k-distance graph (k=5)<br/>sắp xếp khoảng cách tới láng giềng thứ k"]
    KD --> KNEE["Knee estimate (max dist tới chord)<br/>+ quantile(0.90) làm eps seed"]
    KNEE --> GRID["Grid search<br/>eps ∈ seed×{0.5,...,2.0} · min_samples ∈ {5,10}"]
    GRID --> EVALP["Với mỗi cặp: DBSCAN.fit_predict<br/>đếm n_clusters, n_noise, noise_ratio<br/>silhouette/DBI/CH trên điểm không noise"]
    EVALP --> DEGEN{"Degenerate?<br/>0 cụm / 1 cụm / noise>0.5"}
    DEGEN -- Có --> FLAG["Đánh dấu degenerate + lý do<br/>(vẫn giữ trong bảng)"]
    DEGEN -- Không --> USABLE["Điểm dùng được"]
    FLAG --> NEXT["Tiếp cặp grid"]
    USABLE --> NEXT
    NEXT --> SEL{"Có điểm dùng được<br/>n_clusters ≥ 2?"}
    SEL -- Có --> BEST["Chọn silhouette cao nhất"]
    SEL -- Không --> FB["Fallback: eps lớn nhất có ≥ 2 cụm<br/>hoặc (eps seed, k)"]
    BEST --> FIT["Fit DBSCAN full data với eps, min_samples đã chọn"]
    FB --> FIT
    FIT --> OUT(["ClusterResult: labels (−1 = noise),<br/>noise_count/ratio, core stats, cluster sizes"])
```

### 3.3 Ví dụ minh hoạ từng bước

5 khách {A,B,C,D,E} trên mặt phẳng (F,M), minh hoạ trên 2 chiều (repo dùng PCA 3D trên dữ liệu thật).

**Bước 1 · Chọn eps, min_samples.** Giả sử $\varepsilon = 1.0$, $\mathrm{minPts}=2$.

**Bước 2 · Lân cận $\varepsilon$:**

| Điểm | Hàng xóm trong bán kính 1.0 (kể cả mình) | Core? |
| --- | --- | --- |
| A (0,0) | {A} — B cách 1.118 > 1 | Không (1 < 2) |
| B (0.5,1.0) | {B, C ($d=0.539$), A? 1.118>1 không} → {B,C} | **Có** (2) |
| C (1.0,0.8) | {C, B (0.539)} → {C,B} | **Có** (2) |
| D (4,4) | {D, E (0.640)} → {D,E} | **Có** (2) |
| E (4.5,3.6) | {E, D (0.640)} → {E,D} | **Có** (2) |

**Bước 3 · Lan truyền mật độ:**
- Từ B → C (cùng cụm). A không đạt được từ B vì B core nhưng $d(A,B)>1$ → **A là noise** ($-1$).
- Từ D → E (cùng cụm).
- Kết quả: {B,C} = cụm 0, {D,E} = cụm 1, **A = noise**.

So với K-Means/Agglomerative (A bị gán vào cụm gần nhất), DBSCAN **cô lập A** như điểm thưa — đây
là khác biệt bản chất của phương pháp mật độ.

**Bước 4 · Grid.** Với $\varepsilon=0.7$: B,C có $d=0.539\le0.7$ → core; D,E $0.640\le0.7$ → core; A vẫn
noise. Với $\varepsilon=0.4$: B–C ($0.539>0.4$) tách rời → nhiều điểm noise hơn, có thể toàn noise →
`degenerate`. Bảng grid ghi lại từng cặp kèm noise_ratio và silhouette để người đọc tự đánh giá đánh đổi.

### 3.4 Cách áp dụng trong repo & cấu hình thực tế

- **File cài đặt:** `clustering/dbscan.py` (`DBSCANAdapter`), `clustering/dbscan_tuning.py` (`k_distance_graph`, `grid_search`, `tune_dbscan`, `reduce_for_dbscan`, `suggest_eps_from_quantile`), `benchmark/cross_dataset.py::_dbscan_params`.
- **Xử lý "curse of dimensionality":** PCA 3D + whitening trước DBSCAN. Trong không gian nhiều chiều, khoảng cách co cụm khiến mọi điểm gần như đẳng khoảng cách → DBSCAN gắn gần hết là noise. PCA giữ các hướng phương sai lớn, khôi phục độ tương phản.
- **Seeding eps:** elbow (knee) kém ổn định khi đường k-distance gần tuyến tính ở chiều cao; repo dùng thêm **quantile 0.90** làm seed bền hơn.
- **Chống "100% noise":** mọi cặp grid được đánh dấu `degenerate` với lý do `all_noise`/`single_cluster`/`noise_ratio_too_high`; loại khỏi bước chọn. Nếu không có cặp dùng được, fallback đảm bảo trả về cấu hình có ≥ 2 cụm hoặc seed mặc định thay vì kết quả toàn noise.
- **Không xếp hạng:** `dbscan_tuning.grid_search` trả **toàn bộ** bảng, không tuyên bố "best"; `_dbscan_params` là luật chọn tất định có tài liệu cho benchmark.

### 3.5 Ưu điểm, Nhược điểm & Độ phức tạp

| Ưu điểm | Nhược điểm |
| --- | --- |
| Không cần $K$; phát hiện cụm hình dạng bất kỳ | Nhạy `eps`/`min_samples`; khó chọn |
| Xử lý nhiễu tường minh (nhãn $-1$) | Kém khi mật độ biến thiên lớn |
| Chạy nhanh với index không gian | Co cụm khoảng cách ở chiều cao → cần PCA |
| Kết quả tất định | Không biểu diễn được nhiều mật độ khác nhau |

**Độ phức tạp** (không index, khoảng cách đầy đủ): thời gian $O(n^2 p)$; bộ nhớ $O(n^2)$ (hoặc $O(n)$ nếu tính lân cận theo lô). Với cây không gian (kd-tree/ball-tree) trung bình còn $\approx O(n \log n)$ khi chiều thấp. Repo giới hạn tuning ở ≤ 10,000 điểm để kiểm soát $O(n^2)$.

### 3.6 Khi nào nên dùng / Lưu ý trên 7 dataset

- **Phù hợp** khi dữ liệu có cụm mật độ rõ và nhiễu cần tách riêng; hữu ích trên `olist`/`rees46` để thấy phần khách hàng "ngoài lề".
- **Luôn** báo cáo kèm noise_ratio; silhouette cho DBSCAN phải tính sau khi loại noise (repo đã làm điều này qua `_safe_scores`/`_internal_metrics`).
- **Với `vn_marketplace`/`amazon`** (p = 24), PCA 3D là bắt buộc trên thực tế; không so sánh tuyệt đối `eps` giữa các dataset vì scale khác nhau sau C7.
- Nếu grid toàn degenerate: tăng `max_noise_ratio` hoặc mở rộng dải eps; ghi lại quyết định.

---

## 4. Gaussian Mixture Model (GMM)

### 4.1 Khái niệm & Bản chất toán học

GMM giả định dữ liệu sinh ra từ hỗn hợp $K$ phân phối Gaussian có trọng số:

$$
p(x)=\sum_{k=1}^{K}\pi_k\,\mathcal{N}(x\mid\mu_k,\Sigma_k), \qquad \pi_k\ge0,\ \sum_k\pi_k=1
$$

trong đó $\mathcal{N}(x\mid\mu,\Sigma)=\dfrac{1}{(2\pi)^{p/2}\lvert\Sigma\rvert^{1/2}}\exp\!\left(-\tfrac12(x-\mu)^\top\Sigma^{-1}(x-\mu)\right)$.

**Trách nhiệm hậu nghiệm** (soft assignment):

$$
\gamma_{ik}=P(z_i=k\mid x_i)=\frac{\pi_k\,\mathcal{N}(x_i\mid\mu_k,\Sigma_k)}{\sum_{j=1}^{K}\pi_j\,\mathcal{N}(x_i\mid\mu_j,\Sigma_j)}, \qquad \sum_k\gamma_{ik}=1
$$

**Nhãn cứng:** $c_i=\arg\max_k \gamma_{ik}$.

**Hàm mục tiêu (log-likelihood):**

$$
\mathcal{L}(\theta)=\sum_{i=1}^{n}\log p(x_i)=\sum_i\log\!\left(\sum_k \pi_k\,\mathcal{N}(x_i\mid\mu_k,\Sigma_k)\right)
$$

**EM:**

- *E-step:* tính $\gamma_{ik}$ từ tham số hiện tại.
- *M-step:*
$$
\pi_k=\frac{N_k}{n},\quad
\mu_k=\frac{1}{N_k}\sum_i\gamma_{ik}x_i,\quad
\Sigma_k=\frac{1}{N_k}\sum_i\gamma_{ik}(x_i-\mu_k)(x_i-\mu_k)^\top,
\quad N_k=\sum_i\gamma_{ik}
$$

$\mathcal{L}$ không giảm qua các vòng (Jensen/Baum-Eckart), hội tụ về cực đại địa phương. Với `covariance_type="full"`, mỗi component có covariance tổng quát.

**Siêu tham số chính trong repo** (`gmm.py`):

| Tham số | Mặc định |
| --- | --- |
| `n_components` ($K$) | bắt buộc |
| `covariance_type` | `"full"` |
| `init_params` | `"kmeans"` |
| `tol` | `1e-3` |
| `reg_covar` | `1e-6` |
| `max_iter` | `100` |
| `n_init` | `1` |
| `random_state` | từ seed job |

### 4.2 Sơ đồ luồng hoạt động

```mermaid
flowchart TD
    A(["Input X (n×p), K, covariance_type, init_params, seed"]) --> V["Validate: X 2-D · n ≥ 1 · p ≥ 1 · K ≥ 1 · tham số hợp lệ"]
    V --> INIT{"init_params"}
    INIT -- kmeans --> IK["Chạy K-Means(K) → khởi tạo μ, Σ, π"]
    INIT -- random --> IR["Gán trách nhiệm ngẫu nhiên (Dirichlet)<br/>→ suy μ, Σ, π"]
    IK --> E
    IR --> E
    E["E-step: γ_ik = π_k·N(x_i|μ_k,Σ_k) / Σ_j(...)"] --> M["M-step: cập nhật π_k, μ_k, Σ_k<br/>+ reg_covar trên đường chéo Σ"]
    M --> LL["Tính lower bound / log-likelihood"]
    LL --> CONV{"ΔLL < tol?<br/>hoặc đạt max_iter?"}
    CONV -- Chưa --> E
    CONV -- Rồi --> LAB["Nhãn cứng = argmax_k γ_ik<br/>Soft = Γ (n×K)"]
    LAB --> OUT(["ClusterResult: labels, soft_probabilities,<br/>lower_bound, aic, bic, mixture_weights"])
```

### 4.3 Ví dụ minh hoạ từng bước

5 khách {A,B,C,D,E}, $K=2$, `covariance_type="spherical"` để tay tính được, `init` cho $\mu_1=(0.75,0.9)$ (giữa B,C), $\mu_2=(4.25,3.8)$ (giữa D,E), $\pi_1=\pi_2=0.5$, phương sai chung $\sigma^2=1$.

**E-step · Ví dụ điểm A = (0,0):**

$$
\mathcal{N}(A\mid\mu_1,1)\propto e^{-\frac{(0-0.75)^2+(0-0.9)^2}{2}}=e^{-\frac{0.5625+0.81}{2}}=e^{-0.686}\approx 0.504
$$
$$
\mathcal{N}(A\mid\mu_2,1)\propto e^{-\frac{16+16}{2}}=e^{-16}\approx 1.1\times10^{-7}
$$
$$
\gamma_{A1}=\frac{0.5\times0.504}{0.5\times0.504+0.5\times1.1\times10^{-7}}\approx 0.9999998 \approx 1
$$

**Bảng trách nhiệm vòng 1 (minh hoạ):**

| Điểm | $\gamma_{i1}$ | $\gamma_{i2}$ | Nhãn cứng |
| --- | ---: | ---: | --- |
| A | ≈1.00 | ≈0.00 | 1 |
| B | ≈1.00 | ≈0.00 | 1 |
| C | ≈0.98 | ≈0.02 | 1 |
| D | ≈0.00 | ≈1.00 | 2 |
| E | ≈0.00 | ≈1.00 | 2 |

**M-step** (với $\gamma$ gần cứng như trên): $N_1\approx3$, $N_2\approx2$, $\pi_1\approx0.6$, $\pi_2\approx0.4$,
$\mu_1\approx(0.5,0.6)$, $\mu_2\approx(4.25,3.8)$.

**Vòng 2:** cập nhật lại $\gamma$, $\sigma^2$ theo dữ liệu; tiếp tục tới khi $\Delta\mathcal{L}<\text{tol}$.
Điểm khác K-Means: C có thể mang $\gamma_{C1}=0.9, \gamma_{C2}=0.1$ thay vì thuộc cứng một cụm — thông tin
"nằm ở biên" không bị mất.

### 4.4 Cách áp dụng trong repo & cấu hình thực tế

- **File cài đặt:** `src/customer_segmentation/clustering/gmm.py` (`GMMAdapter`).
- **Wrapper sklearn:** `sklearn.mixture.GaussianMixture(n_components, covariance_type="full", init_params="kmeans", random_state=seed, tol=1e-3, reg_covar=1e-6, max_iter=100, n_init=1)`.
- **Cơ chế tối ưu:** `reg_covar=1e-6` thêm vào đường chéo covariance tránh suy biến (ma trận singular khi một component co về một điểm); `init_params="kmeans"` cho khởi tạo tốt hơn random; `n_init=1` giữ chi phí thấp trong benchmark.
- **Soft output:** `predict_proba(X)` được giữ trong `ClusterResult.soft_probabilities`; artifact writer ghi cột `Probability_k`.
- **Hoán vị nhãn:** component $k$ giữa các lần chạy có thể đổi nhãn → tái lập phải so sánh đại lượng bất biến (responsibility, means, lower_bound), không so nhãn thô.
- **AIC/BIC:** chỉ là diagnostics ghi lại, **không** dùng để tuyên bố cấu hình "best" trong adapter.

### 4.5 Ưu điểm, Nhược điểm & Độ phức tạp

| Ưu điểm | Nhược điểm |
| --- | --- |
| Cụm ellipsoid, không bắt buộc cầu | Giả định Gaussian; nhạy khởi tạo/điểm kỳ dị |
| Cho soft assignment (xác suất) | Cần chọn $K$; có thể hội tụ cực tiểu địa phương |
| `covariance_type` linh hoạt | Nhãn không ổn định do hoán vị component |
| Có likelihood để so sánh mô hình (AIC/BIC) | Chi phí cao với `full` ở chiều lớn |

**Độ phức tạp** (mỗi vòng EM, `full` covariance):

- E-step: mỗi điểm tính $K$ mật độ Gaussian → $O(n K p^2)$ (đảo/nhân ma trận $p\times p$).
- M-step: $O(n K p^2)$.
- Tổng: $O(n K p^2 \cdot t \cdot r)$ ($t$ vòng, $r$ khởi tạo).
- Bộ nhớ: $O(n K + K p + K p^2)$ cho trách nhiệm + tham số; `full` tốn thêm $K p^2$.

### 4.6 Khi nào nên dùng / Lưu ý trên 7 dataset

- **Phù hợp** khi cụm có hình ellipsoid, kích thước khác nhau, hoặc cần soft membership để diễn giải "mức độ thuộc".
- **Với `olist`/`amazon`** (p = 23–24), `full` covariance có $p^2$ tham số/component → cần đủ mẫu; theo dõi `converged_`, `n_iter`.
- **Kỳ vọng hợp lý** ở dữ liệu đuôi dài: GMM có thể tách một cụm lớn thành vài component phụ; luôn đọc `mixture_weights`.
- **So sánh công bằng:** dùng cùng `chosen_k` với các thuật toán khác.

---

## 5. Fuzzy C-Means (FCM)

### 5.1 Khái niệm & Bản chất toán học

FCM (Dunn 1973; Bezdek 1981) tổng quát hoá K-Means bằng **bậc thuộc mờ** $u_{ik}\in[0,1]$ với
$\sum_{k=1}^{c}u_{ik}=1$ cho mỗi điểm.

**Hàm mục tiêu:**

$$
J_m(U,V)=\sum_{i=1}^{n}\sum_{k=1}^{c}u_{ik}^{m}\,\lVert x_i-v_k\rVert_2^2, \qquad m>1
$$

**Tâm mờ:**

$$
v_k=\frac{\sum_{i=1}^{n}u_{ik}^{m}x_i}{\sum_{i=1}^{n}u_{ik}^{m}}
$$

**Cập nhật thuộc (khi mọi khoảng cách $>0$):**

$$
u_{ik}=\frac{1}{\sum_{j=1}^{c}\left(\dfrac{\lVert x_i-v_k\rVert}{\lVert x_i-v_j\rVert}\right)^{2/(m-1)}}
= \frac{d_{ik}^{-2/(m-1)}}{\sum_j d_{ij}^{-2/(m-1)}}
$$

Nếu $d_{ik}=0$ (điểm trùng tâm): quy ước $u_{ik}=1$, $u_{ij}=0\ (j\ne k)$.

**Ý nghĩa $m$:** $m\to1^+$ tiến về K-Means cứng; $m\to\infty$ mọi $u_{ik}\to 1/c$. Repo dùng $m=2.0$ (kinh điển).

**Hội tụ:** $J_m$ đơn điệu không tăng qua các vòng; dừng khi $\max_{i,k}\lvert u_{ik}^{(t+1)}-u_{ik}^{(t)}\rvert < \text{error}$ hoặc đạt `max_iter`.

**Siêu tham số chính trong repo** (`fuzzy_cmeans.py`):

| Tham số | Mặc định |
| --- | --- |
| `n_clusters` ($c$) | bắt buộc, $1\le c\le n$ |
| `m` | `2.0` (bắt buộc $>1$) |
| `max_iter` | `300` |
| `error` | `1e-4` |
| `random_state` | từ seed job (khởi tạo Dirichlet) |

### 5.2 Sơ đồ luồng hoạt động

```mermaid
flowchart TD
    A(["Input X (n×p), c, m>1, max_iter, error, seed"]) --> V["Validate: X 2-D · 1 ≤ c ≤ n · m > 1 · error > 0"]
    V --> INIT["Khởi tạo U⁰ ~ Dirichlet(1) từng hàng<br/>(clip [0,1], mỗi hàng tổng = 1)"]
    INIT --> CENT["Tính tâm mờ v_k = Σ u_ik^m x_i / Σ u_ik^m"]
    CENT --> DIST["Tính d_ik² = ||x_i − v_k||²"]
    DIST --> OBJ["Tính mục tiêu J_m = ΣΣ u_ik^m d_ik²"]
    OBJ --> UPD["Cập nhật u_ik = d_ik^(−2/(m−1)) / Σ_j d_ij^(−2/(m−1))<br/>(d=0 → u=1 tại tâm đó)"]
    UPD --> NORM["Chuẩn hoá hàng = 1"]
    NORM --> CONV{"max |ΔU| < error?<br/>hoặc đạt max_iter?"}
    CONV -- Chưa --> CENT
    CONV -- Rồi --> HARD["Nhãn cứng = argmax_k u_ik"]
    HARD --> OUT(["ClusterResult: labels, soft_membership U,<br/>centroids, final_objective, n_iter, converged"])
```

### 5.3 Ví dụ minh hoạ từng bước

5 khách {A,B,C,D,E}, $c=2$, $m=2$. Khởi tạo hàng ngẫu nhiên (minh hoạ):

- $u_A=(0.9, 0.1)$, $u_B=(0.8,0.2)$, $u_C=(0.7,0.3)$, $u_D=(0.2,0.8)$, $u_E=(0.1,0.9)$.

**Bước 1 · Tâm mờ** (dùng $u^2$):

$$
v_1=\frac{\sum u_{i1}^2 x_i}{\sum u_{i1}^2},\qquad v_2=\frac{\sum u_{i2}^2 x_i}{\sum u_{i2}^2}
$$

Tính gần đúng với trọng số: $u_{A1}^2=0.81$, $u_{B1}^2=0.64$, $u_{C1}^2=0.49$, $u_{D1}^2=0.04$, $u_{E1}^2=0.01$:

$$
\sum u_{i1}^2 = 1.99,\quad
v_1 = \frac{0.81(0,0)+0.64(0.5,1)+0.49(1,0.8)+0.04(4,4)+0.01(4.5,3.6)}{1.99} \approx (0.51,0.52)
$$
$$
\sum u_{i2}^2 = 0.01+0.04+0.09+0.64+0.81 = 1.59,\quad
v_2 \approx (4.08,3.71)
$$

**Bước 2 · Khoảng cách** tới $v_1,v_2$:

| Điểm | $d_{i1}$ | $d_{i2}$ |
| --- | ---: | ---: |
| A (0,0) | ≈0.73 | ≈5.51 |
| E (4.5,3.6) | ≈5.14 | ≈0.42 |

**Bước 3 · Cập nhật thuộc** cho A ($m=2$, mũ $2/(m-1)=2$):

$$
u_{A1}=\frac{d_{A1}^{-2}}{d_{A1}^{-2}+d_{A2}^{-2}}=\frac{0.73^{-2}}{0.73^{-2}+5.51^{-2}}=\frac{1.88}{1.88+0.033}\approx 0.983
$$

Tương tự $u_{A2}\approx0.017$. Cho E:

$$
u_{E1}=\frac{5.14^{-2}}{5.14^{-2}+0.42^{-2}}\approx\frac{0.038}{0.038+5.67}\approx0.0067,\quad u_{E2}\approx0.993
$$

So với K-Means: A gán cứng cụm 1; FCM giữ $u_{A1}=0.983$ (gần chắc) nhưng E nhận $u_{E2}=0.993$ với phần dư nhỏ — thông tin "độ mờ" được bảo toàn qua các vòng tới khi hội tụ. Điểm nằm giữa (như một khách ở (2,2)) sẽ có $u\approx(0.5,0.5)$ thay vì buộc chọn một cụm.

### 5.4 Cách áp dụng trong repo & cấu hình thực tế

- **File cài đặt:** `src/customer_segmentation/clustering/fuzzy_cmeans.py` (`FuzzyCMeansAdapter` + `_fcm_core`).
- **Tự cài bằng numpy** thay vì `scikit-fuzzy`: tránh thêm dependency ngoài phạm vi (AGENTS.md §5 yêu cầu ADR nếu thêm dependency). Thuật toán Bezdek được tái hiện đầy đủ.
- **Khởi tạo:** `np.random.default_rng(random_state).dirichlet(alpha=ones(c), size=n)` → mỗi hàng là phân phối xác suất; clip [0,1] và chuẩn hoá lại phòng sai số.
- **Ổn định số học:** dùng dạng $d^{-p}$ với $p=2/(m-1)$; xử lý $d\approx0$ bằng quy ước $u=1$ tại tâm gần nhất; `denom_safe` tránh chia 0 khi cụm rỗng.
- **Tối ưu vector hoá:** $d_{ik}^2=\lVert x_i\rVert^2-2x_i^\top v_k+\lVert v_k\rVert^2$ (tính bằng phép nhân ma trận, tránh vòng lặp từng điểm).
- **Soft output:** ma trận $U$ lưu ở `ClusterResult.soft_membership`; nhãn cứng chỉ là `argmax` (lossy).
- **Diagnostics:** `final_objective`, `converged`, `n_iter`, `membership_row_sum_min/max`, `membership_confidence_min/max/mean`.

### 5.5 Ưu điểm, Nhược điểm & Độ phức tạp

| Ưu điểm | Nhược điểm |
| --- | --- |
| Thuộc mờ biểu diễn "nằm ở biên" | Cần chọn $c$ và $m$ |
| Tổng quát hoá K-Means ($m>1$) | Vẫn dựa khoảng cách Euclid → cụm cầu |
| Không thêm dependency (custom numpy) | Nhạy khởi tạo; có thể cực tiểu địa phương |
| Bảo toàn U cho downstream | Chi phí $O(n c p)$ mỗi vòng nhưng lặp nhiều vòng |

**Độ phức tạp** (mỗi vòng):

- Tâm: $O(n c p)$; khoảng cách $X V^\top$: $O(n c p)$; cập nhật $U$: $O(n c)$.
- Tổng: $O(n c p \cdot t)$ với $t$ vòng.
- Bộ nhớ: $O(n c + n p + c p)$.

### 5.6 Khi nào nên dùng / Lưu ý trên 7 dataset

- **Phù hợp** khi cần "mức độ thuộc" cho phân tích biên (khách ở ranh giới giữa các phân khúc) hoặc để xếp hạng mềm trong báo cáo.
- **Với `olist`/`amazon`/`rees46`**, đọc `membership_confidence_mean`: nếu thấp, nhiều khách nằm ở biên → $c$ có thể chưa phù hợp.
- **$m=2.0$** là điểm khởi đầu; $m$ lớn hơn làm U "nhoè" hơn, cần thận trọng khi diễn giải.
- **Luôn** so nhãn cứng với K-Means cùng $k$ để thấy khác biệt do tính mờ.

---

## 6. Bảng so sánh tổng hợp

| Tiêu chí | K-Means | Agglomerative | DBSCAN | GMM | Fuzzy C-Means |
| --- | --- | --- | --- | --- | --- |
| **Loại mô hình** | Centroid, cứng | Hierarchical, cứng | Density, cứng + nhiễu | Probabilistic / model-based, mềm | Fuzzy, mềm |
| **Cần số cụm trước?** | Có ($K$) | Có ($K\ge2$) | **Không** | Có ($K$ components) | Có ($c$) |
| **Hình dạng cụm** | Cầu, đều | Tuỳ linkage (Ward: compact) | Bất kỳ, mật độ rõ | Ellipsoid (covariance) | Cầu (Euclid) |
| **Xử lý nhiễu** | Không | Không | **Có** (nhãn $-1$) | Không tường minh | Không |
| **Phân cụm cứng/mềm** | Cứng | Cứng | Cứng | **Mềm** ($\gamma$) | **Mềm** ($u$) |
| **Nhạy khởi tạo** | Có (giảm nhờ k-means++/n_init) | Không | Không | Có | Có |
| **Tất định?** | Theo seed | Có | Có | Theo seed | Theo seed |
| **Thời gian (Big-O)** | $O(nKpt\cdot r)$ | $O(n^2p)$ tới $O(n^3)$ | $O(n^2p)$ (không index) | $O(nKp^2t\cdot r)$ | $O(ncpt)$ |
| **Bộ nhớ** | $O(np)$ | **$O(n^2)$** | $O(n^2)$ / $O(n)$ theo lô | $O(nK+Kp^2)$ | $O(nc+np)$ |
| **Cấu hình trong repo** | `init=k-means++`, `n_init=10`, `max_iter=300`, `tol=1e-4` | `linkage=ward`, `metric=euclidean`, `n_clusters≥2`, cap **5,000** | PCA **3D** whiten, $k=5$, eps seed q90, grid ×{0.5..2.0}, min_samples {5,10}, tune cap **10,000** | `full`, `init_params=kmeans`, `tol=1e-3`, `reg_covar=1e-6`, `max_iter=100`, `n_init=1` | custom numpy, `m=2.0`, `max_iter=300`, `error=1e-4` |
| **Dùng seed?** | Có | **Không** | **Không** | Có | Có |
| **Soft output lưu?** | Không | Không | Không | `soft_probabilities` | `soft_membership` |

> Bảng mô tả **đặc tính phương pháp**, không xếp hạng. Trên 7 dataset, mỗi thuật toán được đánh giá bằng cùng bộ chỉ số ở §7; kết luận "phù hợp dataset nào" phải dựa trên bảng benchmark được render (`reports/paper_tables/`).

---

## 7. Các chỉ số đánh giá

Cho $X=\{x_i\}_{i=1}^n$, nhãn $\ell_i$ (loại noise trước khi tính nếu có), $K$ cụm.

### 7.1 Silhouette

$$
a(i)=\frac{1}{\lvert C_{c_i}\rvert-1}\sum_{j\in C_{c_i},\,j\ne i}\lVert x_i-x_j\rVert,\quad
b(i)=\min_{k\ne c_i}\frac{1}{\lvert C_k\rvert}\sum_{j\in C_k}\lVert x_i-x_j\rVert
$$
$$
s(i)=\frac{b(i)-a(i)}{\max(a(i),b(i))}\in[-1,1],\qquad \bar{s}=\frac{1}{n}\sum_i s(i)
$$

Cao tốt. $O(n^2)$ → repo cap `metric_cap=20_000` điểm trên subsample tất định.

### 7.2 Davies-Bouldin Index

$$
\mathrm{DBI}=\frac{1}{K}\sum_{k=1}^{K}\max_{j\ne k}\frac{S_k+S_j}{M_{kj}},\quad
S_k=\frac{1}{\lvert C_k\rvert}\sum_{x\in C_k}\lVert x-\mu_k\rVert,\quad
M_{kj}=\lVert\mu_k-\mu_j\rVert
$$

Thấp tốt. Không tính noise.

### 7.3 Calinski-Harabasz

$$
\mathrm{CH}=\frac{\operatorname{tr}(B_K)/(K-1)}{\operatorname{tr}(W_K)/(n-K)},\quad
B_K=\sum_k \lvert C_k\rvert(\mu_k-\bar\mu)(\mu_k-\bar\mu)^\top,\quad
W_K=\sum_k\sum_{x\in C_k}(x-\mu_k)(x-\mu_k)^\top
$$

Cao tốt. Tăng theo $K$ nên chỉ so trong cùng $K$.

### 7.4 WCSS (inertia)

$$
\mathrm{WCSS}=\sum_{k}\sum_{x\in C_k}\lVert x-\mu_k\rVert^2
$$

Thấp tốt **trong cùng $K$**; giảm đơn điệu theo $K$ nên không dùng để chọn $K$ một mình (repo dùng kèm silhouette trong `_k_selection`).

### 7.5 ARI (độ ổn định)

Với hai phân hoạch $U,V$ và bảng đồng thời $n_{ij}$:

$$
\mathrm{ARI}=\frac{\sum_{ij}\binom{n_{ij}}{2}-\left[\sum_i\binom{a_i}{2}\sum_j\binom{b_j}{2}\right]/\binom{n}{2}}{\frac12\left[\sum_i\binom{a_i}{2}+\sum_j\binom{b_j}{2}\right]-\left[\sum_i\binom{a_i}{2}\sum_j\binom{b_j}{2}\right]/\binom{n}{2}}
$$

$=1$ khi trùng hoàn toàn, $\approx0$ khi ngang ngẫu nhiên. Repo so nhãn full-data với nhãn trên subsample (3 lần chia, seed + i) → thước đo stability.

### 7.6 Noise Ratio

$$
\mathrm{NoiseRatio}=\frac{\lvert\{i:\ell_i=-1\}\rvert}{n}
$$

Chỉ áp dụng DBSCAN. Không có ngưỡng "tốt" tuyệt đối; quá cao nghĩa là eps quá nhỏ hoặc dữ liệu thưa, quá thấp có thể eps quá lớn gộp mất cấu trúc. Repo đánh dấu degenerate khi > 0.5 trong tuning.

### 7.7 AMI (bổ trợ)

$$
\mathrm{AMI}=\frac{\mathrm{MI}(U,V)-\mathbb{E}[\mathrm{MI}]}{\operatorname{mean}(H(U),H(V))-\mathbb{E}[\mathrm{MI}]}
$$

Cao tốt; đọc cùng ARI. Runtime ($s$) và peak memory (MB, `tracemalloc`) được ghi cho mỗi thuật toán.

---

### Liên kết tài liệu

- Pipeline end-to-end: [`pipeline_end_to_end.md`](pipeline_end_to_end.md)
- SDD: [`../sdd.md`](../sdd.md)
- User Stories: [`../../01_user_stories/user_stories.md`](../../01_user_stories/user_stories.md)
