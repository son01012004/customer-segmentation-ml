# ML-06 — Fuzzy C-Means (FCM) Initial Diagnostic Runs

> **Tài liệu này là báo cáo vận hành (diagnostic report) cho
> lần chạy Fuzzy C-Means đầu tiên trên Final Clustering Dataset của FE-06.**
> Đây KHÔNG phải evaluation phase, KHÔNG so sánh thuật toán,
> KHÔNG so sánh n_clusters / m / max_iter / error, KHÔNG chọn best c,
> KHÔNG chọn best m, KHÔNG chọn best algorithm.
> Working configuration là WORKING_ASSUMPTION, chưa được mentor
> approve.

## 1. Tổng quan

- Trạng thái primary run: **THÀNH CÔNG**
- Primary experiment ID: `ML-06-FCM-c4-m2-err0.0001-mi300-seed42`
- Algorithm: `fuzzy_cmeans` (custom numpy-based Bezdek FCM core, version `custom_v1`)
- Algorithm family: `fuzzy` (soft membership matrix + derived hard label)
- Dataset version: `FE06-v1.0`
- Số customers: **4371**
- Số features: **14**

## 2. Configuration (working defaults; WORKING_ASSUMPTION)

- `n_clusters = 4` (working default; WORKING_ASSUMPTION; cũng gọi là `c`)
- `m = 2.0` (working default; WORKING_ASSUMPTION; fuzziness parameter)
- `max_iter = 300` (working default; WORKING_ASSUMPTION)
- `error = 0.0001` (working default; WORKING_ASSUMPTION)
- `random_state` requested = `42`
- `random_state` used = `42` (custom Bezdek FCM core consumes random_state for the membership-matrix Dirichlet initialisation; supports_random_state=True)

## 3. Fuzzy C-Means theory recap (documentation)

- Mỗi observation `x_i` có một *membership degree* `u_ik ∈ [0, 1]` đối với mỗi fuzzy cluster `k`.
- Constraints: `Σ_{k=1..c} u_ik = 1` cho mỗi observation (row sum = 1); `u_ik ∈ [0, 1]`.
- **Objective function**: `J_m(U, V) = Σ_i Σ_k (u_ik)^m · ||x_i - v_k||²`.
- **Fuzzy centroid**: `v_k = [Σ_i (u_ik)^m · x_i] / [Σ_i (u_ik)^m]` (weighted mean).
- **Membership update** (canonical Bezdek form, Euclidean distance): `u_ik = 1 / Σ_j (d_ik / d_ij)^(2/(m-1))`. Exponent `p = 2/(m-1)` positive vì `m > 1`.
- **Iterative**: initialize U → compute V → compute distances → update U → check convergence → repeat.
- **Convergence criterion**: max-norm change của membership matrix |u_ik_new - u_ik_old| < `error`. (Final objective J_m được ghi nhận làm diagnostic, không dùng làm convergence trigger.)
- **Hard label**: `label_i = argmax_k u_ik` (lossy projection của fuzzy membership).

## 4. Implementation

- Custom Bezdek FCM core trên numpy (không thêm dependency `scikit-fuzzy` vì AGENTS.md §5 cấm thêm dependency mới không qua ADR). Implementation deterministic dưới fixed `random_state`.
- Edge cases được xử lý: empty cluster (denominator floor), zero-distance observations (full membership cho cluster trùng), numerical clipping để row sum luôn ≈ 1, negative squared distance (clip về 0).
- `n_clusters <= n_samples` được enforce (giống sklearn K-Means).

## 5. Kết quả primary run

- Số clusters (hard label): **4**
- Fuzziness m: **2.0**
- max_iter: **300**
- error: **0.0001**
- converged: **True**
- n_iter: **60**
- final_objective J_m: **110009.667260**
- objective_history_length: **60**
- Execution time: **0.0652 s**

### 5.1 Membership matrix integrity

- centroid_shape: `[4, 14]`
- membership_shape: `[4371, 4]`
- membership min/max: **0.000467** / **0.995239** (kỳ vọng trong `[0, 1]`)
- row-sum min/max: **1.000000000000** / **1.000000000000** (kỳ vọng xấp xỉ 1.0)

### 5.2 Soft clustering (membership confidence summary)

- per-row max-membership min/max/mean: **0.262439** / **0.995239** / **0.615160**
- Higher mean → partition closer to hard (clear cluster boundaries); lower mean → partition closer to uniform 1/c (fuzzy boundary).

### 5.3 Cluster sizes từ hard label

- Cluster sizes: `{'0': 1337, '1': 529, '2': 1928, '3': 577}`

## 6. Per-fuzziness diagnostic runs

Bốn initial diagnostic runs đã chạy với các giá trị `m` khác nhau (cùng `n_clusters`, `max_iter`, `error`). Đây KHÔNG phải controlled sweep — chỉ để verify adapter hỗ trợ đầy đủ các giá trị `m` đã quảng cáo và thu thập FCM-specific diagnostics.

| Label | m | Status | converged | n_iter | final_objective | row_sum_min | mean_confidence | Execution time (s) |
|-------|--:|--------|-----------|-------:|---------------:|------------:|----------------:|-------------------:|
| diagnostic | 1.5 | SUCCESS | True | 41 | 154974.8005 | 1.000000000000 | 0.946707 | 0.0551 |
| diagnostic | 2 | SUCCESS | True | 60 | 110009.6673 | 1.000000000000 | 0.615160 | 0.0688 |
| diagnostic | 2.5 | SUCCESS | True | 100 | 63855.7596 | 1.000000000000 | 0.497554 | 0.1327 |
| diagnostic | 3 | SUCCESS | True | 45 | 35051.7537 | 1.000000000000 | 0.458693 | 0.0518 |

Quan sát: cùng `random_state` và cùng input, các `m` khác nhau cho objective và confidence khác nhau (m lớn → partition mềm hơn → confidence mean thấp hơn; m gần 1 → partition cứng hơn → confidence mean cao hơn). KHÔNG kết luận 'best m' trong tài liệu này — đó là EPIC-07 scope.

## 7. Provenance

- Input SHA-256: `ba54033e45525bf5123c2d9d3684b110676a84e81d4d505bb781a3be10980f9c`
- Metadata SHA-256: `c2a42b3c8b035dcf6a5af8e4b6afb6a444099e6ad0e12a271ea59d95c7382ad2`
- Config SHA-256: `d5172c4640d7bc2cbbaa0bc22b9de9353c4e851bbf21dec2e801bf06951abd79`
- Input path: `/home/hoangson301223/NCKH/EPU_CNS_SG_SV_2026_PHASE_2_PROJECT_13/customer-segmentation-ml/data/processed/final_clustering_dataset.parquet`
- Metadata path: `/home/hoangson301223/NCKH/EPU_CNS_SG_SV_2026_PHASE_2_PROJECT_13/customer-segmentation-ml/data/processed/customer_metadata.parquet`
- Config path: `/home/hoangson301223/NCKH/EPU_CNS_SG_SV_2026_PHASE_2_PROJECT_13/customer-segmentation-ml/configs/clustering.yaml`

## 8. Artifacts

### 8.1 Primary run

- `cluster_labels`: `/home/hoangson301223/NCKH/EPU_CNS_SG_SV_2026_PHASE_2_PROJECT_13/customer-segmentation-ml/data/processed/clustering_experiments/cluster_labels_ML-06-FCM-c4-m2-err0.0001-mi300-seed42.parquet`
- `experiment_log`: `/home/hoangson301223/NCKH/EPU_CNS_SG_SV_2026_PHASE_2_PROJECT_13/customer-segmentation-ml/data/processed/clustering_experiments/experiment_log_ML-06-FCM-c4-m2-err0.0001-mi300-seed42.json`
- `algorithm_output`: `/home/hoangson301223/NCKH/EPU_CNS_SG_SV_2026_PHASE_2_PROJECT_13/customer-segmentation-ml/data/processed/clustering_experiments/algorithm_output_ML-06-FCM-c4-m2-err0.0001-mi300-seed42.parquet`

### 8.2 Per-fuzziness diagnostic runs

- m `1.5` — `ML-06-FCM-diag-c4-m1.5-err0.0001-mi300-seed42`:
    - `cluster_labels`: `/home/hoangson301223/NCKH/EPU_CNS_SG_SV_2026_PHASE_2_PROJECT_13/customer-segmentation-ml/data/processed/clustering_experiments/cluster_labels_ML-06-FCM-diag-c4-m1.5-err0.0001-mi300-seed42.parquet`
    - `experiment_log`: `/home/hoangson301223/NCKH/EPU_CNS_SG_SV_2026_PHASE_2_PROJECT_13/customer-segmentation-ml/data/processed/clustering_experiments/experiment_log_ML-06-FCM-diag-c4-m1.5-err0.0001-mi300-seed42.json`
    - `algorithm_output`: `/home/hoangson301223/NCKH/EPU_CNS_SG_SV_2026_PHASE_2_PROJECT_13/customer-segmentation-ml/data/processed/clustering_experiments/algorithm_output_ML-06-FCM-diag-c4-m1.5-err0.0001-mi300-seed42.parquet`
- m `2` — `ML-06-FCM-diag-c4-m2-err0.0001-mi300-seed42`:
    - `cluster_labels`: `/home/hoangson301223/NCKH/EPU_CNS_SG_SV_2026_PHASE_2_PROJECT_13/customer-segmentation-ml/data/processed/clustering_experiments/cluster_labels_ML-06-FCM-diag-c4-m2-err0.0001-mi300-seed42.parquet`
    - `experiment_log`: `/home/hoangson301223/NCKH/EPU_CNS_SG_SV_2026_PHASE_2_PROJECT_13/customer-segmentation-ml/data/processed/clustering_experiments/experiment_log_ML-06-FCM-diag-c4-m2-err0.0001-mi300-seed42.json`
    - `algorithm_output`: `/home/hoangson301223/NCKH/EPU_CNS_SG_SV_2026_PHASE_2_PROJECT_13/customer-segmentation-ml/data/processed/clustering_experiments/algorithm_output_ML-06-FCM-diag-c4-m2-err0.0001-mi300-seed42.parquet`
- m `2.5` — `ML-06-FCM-diag-c4-m2.5-err0.0001-mi300-seed42`:
    - `cluster_labels`: `/home/hoangson301223/NCKH/EPU_CNS_SG_SV_2026_PHASE_2_PROJECT_13/customer-segmentation-ml/data/processed/clustering_experiments/cluster_labels_ML-06-FCM-diag-c4-m2.5-err0.0001-mi300-seed42.parquet`
    - `experiment_log`: `/home/hoangson301223/NCKH/EPU_CNS_SG_SV_2026_PHASE_2_PROJECT_13/customer-segmentation-ml/data/processed/clustering_experiments/experiment_log_ML-06-FCM-diag-c4-m2.5-err0.0001-mi300-seed42.json`
    - `algorithm_output`: `/home/hoangson301223/NCKH/EPU_CNS_SG_SV_2026_PHASE_2_PROJECT_13/customer-segmentation-ml/data/processed/clustering_experiments/algorithm_output_ML-06-FCM-diag-c4-m2.5-err0.0001-mi300-seed42.parquet`
- m `3` — `ML-06-FCM-diag-c4-m3-err0.0001-mi300-seed42`:
    - `cluster_labels`: `/home/hoangson301223/NCKH/EPU_CNS_SG_SV_2026_PHASE_2_PROJECT_13/customer-segmentation-ml/data/processed/clustering_experiments/cluster_labels_ML-06-FCM-diag-c4-m3-err0.0001-mi300-seed42.parquet`
    - `experiment_log`: `/home/hoangson301223/NCKH/EPU_CNS_SG_SV_2026_PHASE_2_PROJECT_13/customer-segmentation-ml/data/processed/clustering_experiments/experiment_log_ML-06-FCM-diag-c4-m3-err0.0001-mi300-seed42.json`
    - `algorithm_output`: `/home/hoangson301223/NCKH/EPU_CNS_SG_SV_2026_PHASE_2_PROJECT_13/customer-segmentation-ml/data/processed/clustering_experiments/algorithm_output_ML-06-FCM-diag-c4-m3-err0.0001-mi300-seed42.parquet`

## 9. Decision status

- `TECHNICALLY_IMPLEMENTED`: FCM adapter và diagnostic runs đã chạy.
- `WORKING_ASSUMPTION`: `n_clusters = 4`, `m = 2.0`, `max_iter = 300`, `error = 1e-4`.
- `OUT_OF_SCOPE`: evaluation metric, algorithm comparison, (n_clusters, m, max_iter, error) sweep, model-selection comparison, segment profiling, research comparison viz.
- `OUT_OF_SCOPE`: chọn `best n_clusters` / `best m` / `best algorithm`.

## 10. Notes

- FCM consume `random_state` cho membership-matrix Dirichlet initialisation; `supports_random_state()` trả về `True`. Framework runner pass seed vào adapter.
- Soft clustering output được bảo toàn: `cluster_labels_{experiment_id}.parquet` chứa `Membership_k` columns cho mỗi cluster; `algorithm_output_{experiment_id}.parquet` chứa ma trận membership đầy đủ cho downstream consumers.
- Hard label = `argmax` của membership matrix. Adapter ghi nhận cả hard label và full soft membership matrix.
- `final_objective` (J_m), `converged`, `n_iter`, membership confidence summary được ghi nhận trong `cluster_result.extra` là **diagnostics only**. Không dùng để tuyên bố một configuration là 'best'.
- Per-fuzziness diagnostics KHÔNG được dùng để kết luận 'best m' — đó là EPIC-07 scope.
- Reproducibility: cùng input + config + random_state + library version → membership matrix / centroids / final objective / converged / n_iter giống nhau. Raw label equality KHÔNG được dùng làm reproducibility check vì cluster permutation có thể xảy ra giữa các lần chạy (cùng seed nhưng FCM partition có thể khác).
- KHÔNG kết luận "best n_clusters", "best m", "best algorithm" trong tài liệu này.

_Báo cáo này được sinh tự động từ execution thực tế. SHA-256 và execution_time lấy trực tiếp từ `experiment_log_ML-06-FCM-c4-m2-err0.0001-mi300-seed42.json`._