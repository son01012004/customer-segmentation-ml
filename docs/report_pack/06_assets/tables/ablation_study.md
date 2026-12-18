| dataset          | experiment             | variant                                   | algorithm   | k   |   n_clusters |   noise_pct | silhouette   | davies_bouldin   | calinski_harabasz   |
|:-----------------|:-----------------------|:------------------------------------------|:------------|:----|-------------:|------------:|:-------------|:-----------------|:--------------------|
| online_retail    | preprocessing_pipeline | StandardScaler                            | kmeans      | 2.0 |            2 |      0      | 0.3227       | 1.3504           | 1114.4489           |
| online_retail    | preprocessing_pipeline | C7 (Median+YJ+Robust)                     | kmeans      | 2.0 |            2 |      0      | 0.2992       | 1.2669           | 2334.7594           |
| online_retail    | dbscan_tuning          | DBSCAN default (eps=0.5, full dims)       | dbscan      | --  |           34 |      0.6886 | -0.04        | 1.0367           | 58.9391             |
| online_retail    | dbscan_tuning          | DBSCAN tuned (PCA 3D + k-distance + grid) | dbscan      | --  |            2 |      0.0108 | 0.4453       | 0.525            | 25.8961             |
| online_retail_ii | preprocessing_pipeline | StandardScaler                            | kmeans      | 2.0 |            2 |      0      | 0.329        | 1.3273           | 1505.2305           |
| online_retail_ii | preprocessing_pipeline | C7 (Median+YJ+Robust)                     | kmeans      | 2.0 |            2 |      0      | 0.3105       | 1.2156           | 3361.8467           |
| online_retail_ii | dbscan_tuning          | DBSCAN default (eps=0.5, full dims)       | dbscan      | --  |           48 |      0.6586 | -0.1616      | 1.0508           | 105.2387            |
| online_retail_ii | dbscan_tuning          | DBSCAN tuned (PCA 3D + k-distance + grid) | dbscan      | --  |            2 |      0.0131 | 0.5859       | 0.4006           | 75.9824             |
| vn_marketplace   | preprocessing_pipeline | StandardScaler                            | kmeans      | 3.0 |            3 |      0      | 0.3885       | 1.2699           | 7564.2262           |
| vn_marketplace   | preprocessing_pipeline | C7 (Median+YJ+Robust)                     | kmeans      | 2.0 |            2 |      0      | 0.3352       | 1.4206           | 8455.5133           |
| vn_marketplace   | dbscan_tuning          | DBSCAN default (eps=0.5, full dims)       | dbscan      | --  |            9 |      0.9981 | 0.6922       | 0.4157           | 841.6235            |
| vn_marketplace   | dbscan_tuning          | DBSCAN tuned (PCA 3D + k-distance + grid) | dbscan      | --  |            1 |      0.0007 | --           | --               | --                  |
