# ML-02 — K-Means Initial Diagnostic Run

> **Tài liệu này là báo cáo vận hành (diagnostic report) cho
> lần chạy K-Means đầu tiên trên Final Clustering Dataset của FE-06.**
> Đây KHÔNG phải evaluation phase, KHÔNG so sánh thuật toán,
> KHÔNG chọn best K, KHÔNG chọn best algorithm.
> Working configuration là WORKING_ASSUMPTION, chưa được mentor
> approve.

## 1. Tổng quan

- Trạng thái: **THÀNH CÔNG**
- Experiment ID: `ML-02-KMeans-k4-k_meansplusplus-ninit10-maxiter300-seedcfg`
- Algorithm: `kmeans` (sklearn, version `sklearn_1.9.1`)
- Dataset version: `FE06-v1.0`
- Số customers: **4371**
- Số features: **14**

## 2. Configuration

- `n_clusters = 4` (working default; WORKING_ASSUMPTION)
- `init = k-means++` (working default; WORKING_ASSUMPTION)
- `n_init = 10`
- `max_iter = 300`
- `random_state` requested = `42`
- `random_state` used = `42`

## 3. Kết quả

- Số cluster tìm được: **4**
- Execution time: **0.0554 s**
- WCSS (inertia, diagnostic only): **179859.0234**
- Số iteration: **11**
- Converged: **True**
- Cluster sizes: `{0: 3021, 1: 555, 2: 571, 3: 224}`

## 4. Provenance

- Input SHA-256: `ba54033e45525bf5123c2d9d3684b110676a84e81d4d505bb781a3be10980f9c`
- Metadata SHA-256: `c2a42b3c8b035dcf6a5af8e4b6afb6a444099e6ad0e12a271ea59d95c7382ad2`
- Config SHA-256: `9b5f3d55ae24cc4e359b337cd57f48d362f38f0831b0e94b810ff2a38741f941`
- Input path: `/home/hoangson301223/NCKH/EPU_CNS_SG_SV_2026_PHASE_2_PROJECT_13/customer-segmentation-ml/data/processed/final_clustering_dataset.parquet`
- Metadata path: `/home/hoangson301223/NCKH/EPU_CNS_SG_SV_2026_PHASE_2_PROJECT_13/customer-segmentation-ml/data/processed/customer_metadata.parquet`
- Config path: `/home/hoangson301223/NCKH/EPU_CNS_SG_SV_2026_PHASE_2_PROJECT_13/customer-segmentation-ml/configs/clustering.yaml`

## 5. Artifacts

- `cluster_labels`: `/home/hoangson301223/NCKH/EPU_CNS_SG_SV_2026_PHASE_2_PROJECT_13/customer-segmentation-ml/data/processed/clustering_experiments/cluster_labels_ML-02-KMeans-k4-k_meansplusplus-ninit10-maxiter300-seedcfg.parquet`
- `experiment_log`: `/home/hoangson301223/NCKH/EPU_CNS_SG_SV_2026_PHASE_2_PROJECT_13/customer-segmentation-ml/data/processed/clustering_experiments/experiment_log_ML-02-KMeans-k4-k_meansplusplus-ninit10-maxiter300-seedcfg.json`

## 6. Decision status

- `TECHNICALLY_IMPLEMENTED`: K-Means adapter và diagnostic run đã chạy.
- `WORKING_ASSUMPTION`: `n_clusters = 4`, `init = 'k-means++'`.
- `OUT_OF_SCOPE`: evaluation metric, algorithm comparison, K sweep, segment profiling.

## 7. Notes

- WCSS (inertia) chỉ là diagnostic; EPIC-08 sẽ compute silhouette, DBI, CH chính thức.
- Cluster sizes chỉ là diagnostic; EPIC-09 sẽ phân tích segment dựa trên labels.
- KHÔNG kết luận "best K" hay "best algorithm" trong tài liệu này.

_Báo cáo này được sinh tự động từ execution thực tế. SHA-256 và execution_time lấy trực tiếp từ `experiment_log_ML-02-KMeans-k4-k_meansplusplus-ninit10-maxiter300-seedcfg.json`._