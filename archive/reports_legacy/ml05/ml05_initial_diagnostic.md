# ML-05 — Gaussian Mixture Model (GMM) Initial Diagnostic Runs

> **Tài liệu này là báo cáo vận hành (diagnostic report) cho lần chạy
> GMM đầu tiên trên Final Clustering Dataset của FE-06.**
> Đây KHÔNG phải evaluation phase, KHÔNG so sánh thuật toán,
> KHÔNG so sánh n_components / covariance_type / init_params,
> KHÔNG chọn best K, KHÔNG chọn best covariance, KHÔNG chọn best algorithm.
> Working configuration là WORKING_ASSUMPTION, chưa được mentor approve.

## 1. Tổng quan

- Trạng thái primary run: **THÀNH CÔNG**
- Primary experiment ID: `ML-05-GMM-k4-full-kmeans-seed42`
- Algorithm: `gmm` (sklearn, version `sklearn_1.9.1`)
- Algorithm family: `model_based` (hard label + soft posterior probabilities)
- Dataset version: `FE06-v1.0`
- Số customers: **4371**
- Số features: **14**

## 2. Configuration (working defaults; WORKING_ASSUMPTION)

- `n_components = 4` (working default; WORKING_ASSUMPTION)
- `covariance_type = full` (working default; WORKING_ASSUMPTION)
- `init_params = kmeans` (working default; WORKING_ASSUMPTION)
- `tol = 0.001`, `reg_covar = 1e-06`, `max_iter = 100`, `n_init = 1` (working defaults)
- `random_state` requested = `42`
- `random_state` used = `42` (GMM consumes random_state for EM initialisation; supports_random_state=True)

## 3. GMM theory recap (documentation)

- Mỗi cluster/component được mô hình hóa bằng một Gaussian distribution:
  `N(x | μ_k, Σ_k)` với `μ_k` là mean vector và `Σ_k` là covariance matrix.
- Mixture distribution: `p(x) = Σ_{k=1..K} π_k · N(x | μ_k, Σ_k)`.
- Posterior responsibility (soft assignment): `γ_ik = P(z_i = k | x_i) = [π_k · N(x_i | μ_k, Σ_k)] / [Σ_j π_j · N(x_i | μ_j, Σ_j)]`.
- Hard label = `argmax_k γ_ik` (sklearn `predict` chính là argmax của `predict_proba`).
- Expectation-Maximization (EM) lặp lại E-step (tính `γ_ik` theo parameters hiện tại) và M-step (update `π_k`, `μ_k`, `Σ_k` để tối đa expected complete-data log-likelihood dưới `γ_ik` hiện tại) cho đến khi hội tụ hoặc đạt `max_iter`.
- `init_params`: `kmeans` chạy một pass K-Means để seed means; `random` sample responsibilities từ Dirichlet đều rồi derive means / covariances / weights.

## 4. Covariance type

- `full`: mỗi component có covariance matrix riêng (linh hoạt nhất, nhiều parameter nhất).
- `tied`: tất cả components dùng chung một covariance matrix (trung gian).
- `diag`: mỗi component có covariance diagonal (bỏ correlation giữa features).
- `spherical`: mỗi component có một variance scalar (ít parameter nhất).
- KHÔNG có covariance type nào được kết luận là 'best' trong tài liệu này.

## 5. Kết quả primary run

- Số components: **4**
- Số clusters tìm được (hard label): **4**
- `covariance_type`: **full**
- `init_params`: **kmeans**
- `converged`: **True**
- `n_iter`: **19**
- `lower_bound`: **12.288323**
- AIC: **-106475.6460** (diagnostic only)
- BIC: **-103418.3101** (diagnostic only)
- Mixture weights (π_k): `[0.218431256123732, 0.4730409719362807, 0.05951109202755004, 0.24901667991243737]`
- Component sizes (từ hard label): `{'0': 952, '1': 2068, '2': 255, '3': 1096}`
- Execution time: **0.6564 s**

### 5.1 Soft clustering (responsibility matrix)

- Responsibility matrix shape: `[4371, 4]`
- Row-sum min/max: **1.000000000000** / **1.000000000000** (kỳ vọng xấp xỉ 1.0)
- Max-probability per row min/max/mean: **0.500531** / **1.000000** / **0.989108**

## 6. Per-covariance-type diagnostic runs

Bốn initial diagnostic runs đã chạy (một cho mỗi covariance type), cùng `n_components` và `init_params`. Đây KHÔNG phải controlled sweep — chỉ để verify adapter hỗ trợ đầy đủ các covariance type đã quảng cáo và thu thập GMM-specific diagnostics.

| Label | Covariance | Status | converged | n_iter | lower_bound | AIC | BIC | Execution time (s) |
|-------|------------|--------|-----------|-------:|------------:|----:|----:|-------------------:|
| diagnostic | full | SUCCESS | True | 19 | 12.2883 | -106475.65 | -103418.31 | 0.8795 |
| diagnostic | tied | SUCCESS | True | 5 | -0.9738 | 8835.95 | 9882.72 | 0.2635 |
| diagnostic | diag | SUCCESS | True | 18 | -9.7671 | 85608.65 | 86342.66 | 0.0615 |
| diagnostic | spherical | SUCCESS | True | 16 | -23.6452 | 206827.06 | 207229.17 | 0.0777 |

## 7. Provenance

- Input SHA-256: `ba54033e45525bf5123c2d9d3684b110676a84e81d4d505bb781a3be10980f9c`
- Metadata SHA-256: `c2a42b3c8b035dcf6a5af8e4b6afb6a444099e6ad0e12a271ea59d95c7382ad2`
- Config SHA-256: `d5172c4640d7bc2cbbaa0bc22b9de9353c4e851bbf21dec2e801bf06951abd79`
- Input path: `/home/hoangson301223/NCKH/EPU_CNS_SG_SV_2026_PHASE_2_PROJECT_13/customer-segmentation-ml/data/processed/final_clustering_dataset.parquet`
- Metadata path: `/home/hoangson301223/NCKH/EPU_CNS_SG_SV_2026_PHASE_2_PROJECT_13/customer-segmentation-ml/data/processed/customer_metadata.parquet`
- Config path: `/home/hoangson301223/NCKH/EPU_CNS_SG_SV_2026_PHASE_2_PROJECT_13/customer-segmentation-ml/configs/clustering.yaml`

## 8. Artifacts

### 8.1 Primary run

- `cluster_labels`: `/home/hoangson301223/NCKH/EPU_CNS_SG_SV_2026_PHASE_2_PROJECT_13/customer-segmentation-ml/data/processed/clustering_experiments/cluster_labels_ML-05-GMM-k4-full-kmeans-seed42.parquet`
- `experiment_log`: `/home/hoangson301223/NCKH/EPU_CNS_SG_SV_2026_PHASE_2_PROJECT_13/customer-segmentation-ml/data/processed/clustering_experiments/experiment_log_ML-05-GMM-k4-full-kmeans-seed42.json`
- `algorithm_output`: `/home/hoangson301223/NCKH/EPU_CNS_SG_SV_2026_PHASE_2_PROJECT_13/customer-segmentation-ml/data/processed/clustering_experiments/algorithm_output_ML-05-GMM-k4-full-kmeans-seed42.parquet`

### 8.2 Per-covariance-type diagnostic runs

- covariance `full` — `ML-05-GMM-diag-k4-full-kmeans-seed42`:
    - `cluster_labels`: `/home/hoangson301223/NCKH/EPU_CNS_SG_SV_2026_PHASE_2_PROJECT_13/customer-segmentation-ml/data/processed/clustering_experiments/cluster_labels_ML-05-GMM-diag-k4-full-kmeans-seed42.parquet`
    - `experiment_log`: `/home/hoangson301223/NCKH/EPU_CNS_SG_SV_2026_PHASE_2_PROJECT_13/customer-segmentation-ml/data/processed/clustering_experiments/experiment_log_ML-05-GMM-diag-k4-full-kmeans-seed42.json`
    - `algorithm_output`: `/home/hoangson301223/NCKH/EPU_CNS_SG_SV_2026_PHASE_2_PROJECT_13/customer-segmentation-ml/data/processed/clustering_experiments/algorithm_output_ML-05-GMM-diag-k4-full-kmeans-seed42.parquet`
- covariance `tied` — `ML-05-GMM-diag-k4-tied-kmeans-seed42`:
    - `cluster_labels`: `/home/hoangson301223/NCKH/EPU_CNS_SG_SV_2026_PHASE_2_PROJECT_13/customer-segmentation-ml/data/processed/clustering_experiments/cluster_labels_ML-05-GMM-diag-k4-tied-kmeans-seed42.parquet`
    - `experiment_log`: `/home/hoangson301223/NCKH/EPU_CNS_SG_SV_2026_PHASE_2_PROJECT_13/customer-segmentation-ml/data/processed/clustering_experiments/experiment_log_ML-05-GMM-diag-k4-tied-kmeans-seed42.json`
    - `algorithm_output`: `/home/hoangson301223/NCKH/EPU_CNS_SG_SV_2026_PHASE_2_PROJECT_13/customer-segmentation-ml/data/processed/clustering_experiments/algorithm_output_ML-05-GMM-diag-k4-tied-kmeans-seed42.parquet`
- covariance `diag` — `ML-05-GMM-diag-k4-diag-kmeans-seed42`:
    - `cluster_labels`: `/home/hoangson301223/NCKH/EPU_CNS_SG_SV_2026_PHASE_2_PROJECT_13/customer-segmentation-ml/data/processed/clustering_experiments/cluster_labels_ML-05-GMM-diag-k4-diag-kmeans-seed42.parquet`
    - `experiment_log`: `/home/hoangson301223/NCKH/EPU_CNS_SG_SV_2026_PHASE_2_PROJECT_13/customer-segmentation-ml/data/processed/clustering_experiments/experiment_log_ML-05-GMM-diag-k4-diag-kmeans-seed42.json`
    - `algorithm_output`: `/home/hoangson301223/NCKH/EPU_CNS_SG_SV_2026_PHASE_2_PROJECT_13/customer-segmentation-ml/data/processed/clustering_experiments/algorithm_output_ML-05-GMM-diag-k4-diag-kmeans-seed42.parquet`
- covariance `spherical` — `ML-05-GMM-diag-k4-spherical-kmeans-seed42`:
    - `cluster_labels`: `/home/hoangson301223/NCKH/EPU_CNS_SG_SV_2026_PHASE_2_PROJECT_13/customer-segmentation-ml/data/processed/clustering_experiments/cluster_labels_ML-05-GMM-diag-k4-spherical-kmeans-seed42.parquet`
    - `experiment_log`: `/home/hoangson301223/NCKH/EPU_CNS_SG_SV_2026_PHASE_2_PROJECT_13/customer-segmentation-ml/data/processed/clustering_experiments/experiment_log_ML-05-GMM-diag-k4-spherical-kmeans-seed42.json`
    - `algorithm_output`: `/home/hoangson301223/NCKH/EPU_CNS_SG_SV_2026_PHASE_2_PROJECT_13/customer-segmentation-ml/data/processed/clustering_experiments/algorithm_output_ML-05-GMM-diag-k4-spherical-kmeans-seed42.parquet`

## 9. Decision status

- `TECHNICALLY_IMPLEMENTED`: GMM adapter và diagnostic runs đã chạy.
- `WORKING_ASSUMPTION`: `n_components = 4`, `covariance_type = 'full'`, `init_params = 'kmeans'`, `tol = 1e-3`, `reg_covar = 1e-6`, `max_iter = 100`, `n_init = 1`.
- `OUT_OF_SCOPE`: evaluation metric, algorithm comparison, (n_components, covariance_type, init_params) sweep, AIC/BIC/log-likelihood model-selection, segment profiling, research comparison viz.
- `OUT_OF_SCOPE`: chọn `best n_components` / `best covariance_type` / `best init_params` / `best algorithm`.

## 10. Notes

- GMM consume `random_state` cho EM initialisation; `supports_random_state()` trả về `True`. Framework runner pass seed vào adapter.
- Soft clustering output được bảo toàn: `cluster_labels_{experiment_id}.parquet` chứa `Probability_k` columns cho mỗi component; `algorithm_output_{experiment_id}.parquet` chứa ma trận responsibility đầy đủ cho downstream consumers.
- Hard label = `argmax` của responsibility matrix (sklearn GaussianMixture.predict chính là argmax của predict_proba). Adapter ghi nhận cả hard label và full soft probabilities.
- `lower_bound` (negative variational lower bound), `AIC`, `BIC` được ghi nhận trong `cluster_result.extra` là **diagnostics only**. Không dùng để tuyên bố một configuration là 'best'.
- Per-covariance-type diagnostics KHÔNG được dùng để kết luận 'best covariance_type' — đó là EPIC-07 scope.
- Reproducibility: cùng input + config + random_state + library version → responsibilities / mixture weights / lower_bound / AIC / BIC / converged / n_iter giống nhau. Raw label equality KHÔNG được dùng làm reproducibility check vì component permutation có thể xảy ra giữa các lần chạy (cùng seed nhưng local maxima khác nhau).
- KHÔNG kết luận "best n_components", "best covariance_type", "best init_params", "best algorithm" trong tài liệu này.

_Báo cáo này được sinh tự động từ execution thực tế. SHA-256 và execution_time lấy trực tiếp từ `experiment_log_ML-05-GMM-k4-full-kmeans-seed42.json`._