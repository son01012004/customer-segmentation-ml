# ML-04 — DBSCAN Initial Diagnostic Runs

> **Tài liệu này là báo cáo vận hành (diagnostic report) cho
> lần chạy DBSCAN đầu tiên trên Final Clustering Dataset của FE-06.**
> Đây KHÔNG phải evaluation phase, KHÔNG so sánh thuật toán,
> KHÔNG so sánh eps/min_samples/metric, KHÔNG chọn best eps,
> KHÔNG chọn best min_samples, KHÔNG chọn best algorithm.
> Working configuration là WORKING_ASSUMPTION, chưa được mentor
> approve.

## 1. Tổng quan

- Trạng thái primary run: **THÀNH CÔNG**
- Primary experiment ID: `ML-04-DBSCAN-eps0.5-ms5-euclidean-seedcfg`
- Algorithm: `dbscan` (sklearn, version `sklearn_1.9.1`)
- Algorithm family: `density_based` (hard labels + noise label `-1`)
- Dataset version: `FE06-v1.0`
- Số customers: **4371**
- Số features: **14**

## 2. Configuration (working defaults; WORKING_ASSUMPTION)

- `eps = 0.5` (working default; WORKING_ASSUMPTION)
- `min_samples = 5` (working default; WORKING_ASSUMPTION)
- `metric = euclidean` (working default; WORKING_ASSUMPTION)
- `noise_label = -1` (sklearn convention; preserved verbatim)
- `random_state` requested = `42`
- `random_state` used = `None` (DBSCAN in sklearn is deterministic; supports_random_state=False)

## 3. DBSCAN theory recap (documentation)

- **Epsilon-neighbourhood** của điểm `x`: `N_eps(x) = {x_j | d(x, x_j) <= eps}`.
- **Core point**: điểm `x` là core nếu `|N_eps(x)| >= min_samples` (đếm cả chính nó, theo sklearn).
- **Border point**: không phải core nhưng nằm trong eps-neighbourhood của một core point.
- **Noise point**: không phải core, không phải border → label `-1`.
- **Cluster**: tập density-connected tối đại mà không phải noise.

## 4. Kết quả primary run

- Số cluster tìm được (loại trừ noise): **17**
- Execution time: **0.1329 s**
- Noise count: **3177**
- Noise ratio: **0.726836**
- `has_noise`: **True**, `all_noise`: **False**, `has_single_cluster`: **False**
- Core sample count: **1037**, core sample ratio: **0.237245**
- Cluster sizes (loại trừ noise): `{'0': 5, '1': 1042, '2': 7, '3': 6, '4': 5, '5': 10, '6': 37, '7': 5, '8': 13, '9': 19, '10': 6, '11': 6, '12': 3, '13': 7, '14': 4, '15': 6, '16': 13}`
- Label distribution (bao gồm noise `-1`): `{'-1': 3177, '0': 5, '1': 1042, '2': 7, '3': 6, '4': 5, '5': 10, '6': 37, '7': 5, '8': 13, '9': 19, '10': 6, '11': 6, '12': 3, '13': 7, '14': 4, '15': 6, '16': 13}`

## 5. Per-metric diagnostic runs

Một số diagnostic runs đã chạy với các metric khác nhau (cùng `eps`, `min_samples`). Đây KHÔNG phải controlled sweep — chỉ để verify adapter hỗ trợ đầy đủ các metric đã quảng cáo và thu thập DBSCAN-specific diagnostics.

| Label | Metric | Status | n_clusters | noise_count | noise_ratio | core_sample_count | Execution time (s) |
|-------|--------|--------|-----------:|------------:|------------:|------------------:|-------------------:|
| diagnostic | euclidean | SUCCESS | 17 | 3177 | 0.7268 | 1037 | 0.1167 |
| diagnostic | manhattan | SUCCESS | 18 | 3914 | 0.8954 | 295 | 0.1046 |
| diagnostic | cosine | SUCCESS | 1 | 0 | 0.0000 | 4371 | 0.7124 |

## 6. Provenance

- Input SHA-256: `ba54033e45525bf5123c2d9d3684b110676a84e81d4d505bb781a3be10980f9c`
- Metadata SHA-256: `c2a42b3c8b035dcf6a5af8e4b6afb6a444099e6ad0e12a271ea59d95c7382ad2`
- Config SHA-256: `352199f370a5520f9fea99e8f60d6f7f89d0c483c7a4d456226f6b58624e5271`
- Input path: `/home/hoangson301223/NCKH/EPU_CNS_SG_SV_2026_PHASE_2_PROJECT_13/customer-segmentation-ml/data/processed/final_clustering_dataset.parquet`
- Metadata path: `/home/hoangson301223/NCKH/EPU_CNS_SG_SV_2026_PHASE_2_PROJECT_13/customer-segmentation-ml/data/processed/customer_metadata.parquet`
- Config path: `/home/hoangson301223/NCKH/EPU_CNS_SG_SV_2026_PHASE_2_PROJECT_13/customer-segmentation-ml/configs/clustering.yaml`

## 7. Artifacts

### 7.1 Primary run

- `cluster_labels`: `/home/hoangson301223/NCKH/EPU_CNS_SG_SV_2026_PHASE_2_PROJECT_13/customer-segmentation-ml/data/processed/clustering_experiments/cluster_labels_ML-04-DBSCAN-eps0.5-ms5-euclidean-seedcfg.parquet`
- `experiment_log`: `/home/hoangson301223/NCKH/EPU_CNS_SG_SV_2026_PHASE_2_PROJECT_13/customer-segmentation-ml/data/processed/clustering_experiments/experiment_log_ML-04-DBSCAN-eps0.5-ms5-euclidean-seedcfg.json`

### 7.2 Per-metric diagnostic runs

- metric `euclidean` — `ML-04-DBSCAN-diag-eps0.5-ms5-euclidean-seedcfg`:
    - `cluster_labels`: `/home/hoangson301223/NCKH/EPU_CNS_SG_SV_2026_PHASE_2_PROJECT_13/customer-segmentation-ml/data/processed/clustering_experiments/cluster_labels_ML-04-DBSCAN-diag-eps0.5-ms5-euclidean-seedcfg.parquet`
    - `experiment_log`: `/home/hoangson301223/NCKH/EPU_CNS_SG_SV_2026_PHASE_2_PROJECT_13/customer-segmentation-ml/data/processed/clustering_experiments/experiment_log_ML-04-DBSCAN-diag-eps0.5-ms5-euclidean-seedcfg.json`
- metric `manhattan` — `ML-04-DBSCAN-diag-eps0.5-ms5-manhattan-seedcfg`:
    - `cluster_labels`: `/home/hoangson301223/NCKH/EPU_CNS_SG_SV_2026_PHASE_2_PROJECT_13/customer-segmentation-ml/data/processed/clustering_experiments/cluster_labels_ML-04-DBSCAN-diag-eps0.5-ms5-manhattan-seedcfg.parquet`
    - `experiment_log`: `/home/hoangson301223/NCKH/EPU_CNS_SG_SV_2026_PHASE_2_PROJECT_13/customer-segmentation-ml/data/processed/clustering_experiments/experiment_log_ML-04-DBSCAN-diag-eps0.5-ms5-manhattan-seedcfg.json`
- metric `cosine` — `ML-04-DBSCAN-diag-eps0.5-ms5-cosine-seedcfg`:
    - `cluster_labels`: `/home/hoangson301223/NCKH/EPU_CNS_SG_SV_2026_PHASE_2_PROJECT_13/customer-segmentation-ml/data/processed/clustering_experiments/cluster_labels_ML-04-DBSCAN-diag-eps0.5-ms5-cosine-seedcfg.parquet`
    - `experiment_log`: `/home/hoangson301223/NCKH/EPU_CNS_SG_SV_2026_PHASE_2_PROJECT_13/customer-segmentation-ml/data/processed/clustering_experiments/experiment_log_ML-04-DBSCAN-diag-eps0.5-ms5-cosine-seedcfg.json`

## 8. Decision status

- `TECHNICALLY_IMPLEMENTED`: DBSCAN adapter và diagnostic runs đã chạy.
- `WORKING_ASSUMPTION`: `eps = 0.5`, `min_samples = 5`, `metric = 'euclidean'`.
- `OUT_OF_SCOPE`: evaluation metric, algorithm comparison, (eps, min_samples) sweep, segment profiling, K-distance viz, research comparison viz.
- `OUT_OF_SCOPE`: chọn `best eps` / `best min_samples` / `best metric`.

## 9. Notes

- DBSCAN trong sklearn là deterministic; `supports_random_state()` trả về `False`. Framework runner KHÔNG pass seed vào adapter.
- Noise label `-1` được bảo toàn verbatim trong `cluster_result.cluster_labels` và trong file `cluster_labels_*.parquet` (`IsNoise = ClusterLabel == -1`).
- `cluster_result.extra` ghi `noise_count`, `noise_ratio`, `core_sample_count`, `core_sample_ratio`, `cluster_sizes`, `labels_value_counts`, `all_noise`, `has_noise`, `has_single_cluster`.
- K-distance plot là diagnostic optional cho EPIC-06; ML-04 chưa sinh viz này. EPIC-06 diagnostic viz (nếu cần) sẽ consume trực tiếp từ sklearn model qua `adapter.get_model()`.
- KHÔNG kết luận "best eps", "best min_samples", "best metric", "best algorithm" trong tài liệu này.

_Báo cáo này được sinh tự động từ execution thực tế. SHA-256 và execution_time lấy trực tiếp từ `experiment_log_ML-04-DBSCAN-eps0.5-ms5-euclidean-seedcfg.json`._