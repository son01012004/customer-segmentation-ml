# ML-03 — Agglomerative (Hierarchical) Clustering Initial Diagnostic Runs

> **Tài liệu này là báo cáo vận hành (diagnostic report) cho
> lần chạy Agglomerative clustering đầu tiên trên Final Clustering Dataset của FE-06.**
> Đây KHÔNG phải evaluation phase, KHÔNG so sánh thuật toán,
> KHÔNG so sánh linkage, KHÔNG chọn best K, KHÔNG chọn best algorithm.
> Working configuration là WORKING_ASSUMPTION, chưa được mentor
> approve.

## 1. Tổng quan

- Trạng thái primary run: **THÀNH CÔNG**
- Primary experiment ID: `ML-03-Agglo-k4-ward-euclidean-cd1-seedcfg`
- Algorithm: `agglomerative` (sklearn, version `sklearn_1.9.1`)
- Algorithm family: `hard` (mỗi customer thuộc đúng 1 cluster)
- Dataset version: `FE06-v1.0`
- Số customers: **4371**
- Số features: **14**

## 2. Configuration

- `n_clusters = 4` (working default; WORKING_ASSUMPTION)
- `linkage = ward` (working default; WORKING_ASSUMPTION)
- `metric = euclidean` (working default; WORKING_ASSUMPTION)
- `compute_distances = True`
- `random_state` requested = `42`
- `random_state` used = `None` (Agglomerative in n_clusters mode is deterministic; supports_random_state=False)

## 3. Kết quả primary run

- Số cluster tìm được: **4**
- Execution time: **0.6810 s**
- Linkage: **ward**
- Metric: **euclidean**
- `n_merges`: **4370**
- `n_leaves`: **4371**
- max merge distance: **805.9028**
- min merge distance: **0.0057**
- median merge distance: **1.1521**
- Cluster sizes: `{0: 511, 1: 155, 2: 3040, 3: 665}`

## 4. Per-linkage diagnostic runs

Bốn initial diagnostic runs đã chạy (một cho mỗi linkage). Đây KHÔNG phải controlled sweep — chỉ để verify adapter hỗ trợ đầy đủ các linkage đã quảng cáo và thu thập algorithm-specific diagnostics.

| Linkage | Status | n_clusters | max_merge_distance | Execution time (s) |
|---------|--------|-----------:|-------------------:|-------------------:|
| ward | SUCCESS | 4 | 805.9028 | 0.6924 |
| complete | SUCCESS | 4 | 167.9850 | 0.6922 |
| average | SUCCESS | 4 | 88.2105 | 0.7702 |
| single | SUCCESS | 4 | 59.5179 | 0.1565 |

## 5. Provenance

- Input SHA-256: `ba54033e45525bf5123c2d9d3684b110676a84e81d4d505bb781a3be10980f9c`
- Metadata SHA-256: `c2a42b3c8b035dcf6a5af8e4b6afb6a444099e6ad0e12a271ea59d95c7382ad2`
- Config SHA-256: `7acbcddce99cac817324f6832dbc9d9d514a25cf9ed8c2134b594c73a0078660`
- Input path: `/home/hoangson301223/NCKH/EPU_CNS_SG_SV_2026_PHASE_2_PROJECT_13/customer-segmentation-ml/data/processed/final_clustering_dataset.parquet`
- Metadata path: `/home/hoangson301223/NCKH/EPU_CNS_SG_SV_2026_PHASE_2_PROJECT_13/customer-segmentation-ml/data/processed/customer_metadata.parquet`
- Config path: `/home/hoangson301223/NCKH/EPU_CNS_SG_SV_2026_PHASE_2_PROJECT_13/customer-segmentation-ml/configs/clustering.yaml`

## 6. Artifacts

### 6.1 Primary run

- `cluster_labels`: `/home/hoangson301223/NCKH/EPU_CNS_SG_SV_2026_PHASE_2_PROJECT_13/customer-segmentation-ml/data/processed/clustering_experiments/cluster_labels_ML-03-Agglo-k4-ward-euclidean-cd1-seedcfg.parquet`
- `experiment_log`: `/home/hoangson301223/NCKH/EPU_CNS_SG_SV_2026_PHASE_2_PROJECT_13/customer-segmentation-ml/data/processed/clustering_experiments/experiment_log_ML-03-Agglo-k4-ward-euclidean-cd1-seedcfg.json`

### 6.2 Per-linkage diagnostic runs

- ward — `ML-03-Agglo-diag-k4-ward-euclidean-cd1-seedcfg`:
    - `cluster_labels`: `/home/hoangson301223/NCKH/EPU_CNS_SG_SV_2026_PHASE_2_PROJECT_13/customer-segmentation-ml/data/processed/clustering_experiments/cluster_labels_ML-03-Agglo-diag-k4-ward-euclidean-cd1-seedcfg.parquet`
    - `experiment_log`: `/home/hoangson301223/NCKH/EPU_CNS_SG_SV_2026_PHASE_2_PROJECT_13/customer-segmentation-ml/data/processed/clustering_experiments/experiment_log_ML-03-Agglo-diag-k4-ward-euclidean-cd1-seedcfg.json`
- complete — `ML-03-Agglo-diag-k4-complete-euclidean-cd1-seedcfg`:
    - `cluster_labels`: `/home/hoangson301223/NCKH/EPU_CNS_SG_SV_2026_PHASE_2_PROJECT_13/customer-segmentation-ml/data/processed/clustering_experiments/cluster_labels_ML-03-Agglo-diag-k4-complete-euclidean-cd1-seedcfg.parquet`
    - `experiment_log`: `/home/hoangson301223/NCKH/EPU_CNS_SG_SV_2026_PHASE_2_PROJECT_13/customer-segmentation-ml/data/processed/clustering_experiments/experiment_log_ML-03-Agglo-diag-k4-complete-euclidean-cd1-seedcfg.json`
- average — `ML-03-Agglo-diag-k4-average-euclidean-cd1-seedcfg`:
    - `cluster_labels`: `/home/hoangson301223/NCKH/EPU_CNS_SG_SV_2026_PHASE_2_PROJECT_13/customer-segmentation-ml/data/processed/clustering_experiments/cluster_labels_ML-03-Agglo-diag-k4-average-euclidean-cd1-seedcfg.parquet`
    - `experiment_log`: `/home/hoangson301223/NCKH/EPU_CNS_SG_SV_2026_PHASE_2_PROJECT_13/customer-segmentation-ml/data/processed/clustering_experiments/experiment_log_ML-03-Agglo-diag-k4-average-euclidean-cd1-seedcfg.json`
- single — `ML-03-Agglo-diag-k4-single-euclidean-cd1-seedcfg`:
    - `cluster_labels`: `/home/hoangson301223/NCKH/EPU_CNS_SG_SV_2026_PHASE_2_PROJECT_13/customer-segmentation-ml/data/processed/clustering_experiments/cluster_labels_ML-03-Agglo-diag-k4-single-euclidean-cd1-seedcfg.parquet`
    - `experiment_log`: `/home/hoangson301223/NCKH/EPU_CNS_SG_SV_2026_PHASE_2_PROJECT_13/customer-segmentation-ml/data/processed/clustering_experiments/experiment_log_ML-03-Agglo-diag-k4-single-euclidean-cd1-seedcfg.json`

## 7. Decision status

- `TECHNICALLY_IMPLEMENTED`: Agglomerative adapter và diagnostic runs đã chạy.
- `WORKING_ASSUMPTION`: `n_clusters = 4`, `linkage = 'ward'`, `metric = 'euclidean'`.
- `OUT_OF_SCOPE`: evaluation metric, algorithm comparison, K sweep, linkage comparison, segment profiling, dendrogram rendering.

## 8. Notes

- Agglomerative clustering trong `n_clusters` mode là deterministic trong sklearn hiện đại; `supports_random_state()` trả về `False`.
- Per-merge linkage distances được capture trong `cluster_result.extra` (`max/min/median_merge_distance`, `merge_distances_summary`). Mảng `distances_` đầy đủ KHÔNG được serialise vào log để giữ kích thước log nhỏ; EPIC-06 diagnostic viz (nếu cần) sẽ consume trực tiếp từ `sklearn` model qua `adapter.get_model()`.
- Per-linkage diagnostics KHÔNG được dùng để kết luận 'best linkage' — đó là EPIC-07 scope.
- KHÔNG kết luận "best K", "best linkage", "best algorithm" trong tài liệu này.

_Báo cáo này được sinh tự động từ execution thực tế. SHA-256 và execution_time lấy trực tiếp từ `experiment_log_ML-03-Agglo-k4-ward-euclidean-cd1-seedcfg.json`._