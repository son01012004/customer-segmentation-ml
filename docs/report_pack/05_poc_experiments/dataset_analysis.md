# POC-01 · Phân tích 7 bộ dữ liệu

> **Nguồn:** `reports/paper_tables/benchmark_run.json` (rows thô, n_samples, n_features), `docs/architecture/data_sources.md`, `docs/architecture/data_sources_and_benchmark.md`, `docs/architecture/multi_dataset_pipeline.md`, `docs/research/ML01_clustering_experiment_framework.md`
> **Nguyên tắc:** Chỉ nêu con số có trong repo. Ô nào không được lưu trong repo ghi rõ "không ghi trong repo" thay vì suy đoán.

---

## 1. Bảng so sánh tổng quan

| Bộ dữ liệu | Nguồn gốc | Loại hình TMĐT | Dòng thô (đơn vị gốc) | Khách hàng hợp lệ (benchmark) | Features | Khoảng thời gian (theo repo) | Đặc điểm nổi bật | Lưu ý tiền xử lý |
| --- | --- | --- | ---: | ---: | ---: | --- | --- | --- |
| **Online Retail** | UCI ML Repository | Bán lẻ quà tặng UK | 541,909 | **4,338** | 19 | đến ~2011-12-09 (reference 2011-12-10) | Dataset chuẩn kinh điển; khách buôn lớn, hủy đơn, giá âm | Hủy đơn (số âm), NA CustomerID, trùng dòng |
| **Online Retail II** | UCI ML Repository | Bán lẻ UK (2 sheet) | 1,067,371 | **5,878** | 19 | không ghi trong repo (2 sheet hợp nhất) | Bản mở rộng 2 năm; dữ liệu lớn hơn | Hợp nhất 2 sheet, xử lý khoảng trống giữa hai kỳ |
| **Synthetic e-commerce** | Sinh bởi `generate_synthetic_ecommerce.py` | Mô phỏng chung | 631,885 | **14,993** | 19 | không ghi trong repo (sinh tổng hợp) | Ground-truth ngầm; kiểm tra tính đúng của pipeline | Giả định phân bố mô phỏng, không phải dữ liệu thật |
| **Olist** | Kaggle (Brazilian E-Commerce) | Marketplace đa người bán, Brazil | 112,101 (sau join) · 112,650 items | **94,983** | 24 | không ghi trong repo | Đa người bán, nhiều bảng quan hệ; review, thanh toán, installment | Gom theo `customer_unique_id` (không phải `customer_id`/đơn); loại đơn canceled/unavailable khỏi transactions |
| **REES46** | Kaggle clickstream | Clickstream hành vi | 127,835 (sau lấy mẫu) · 8.6M events gốc | **80,698** | 24 | **2019-11** (file `2019-Nov.csv`) | Dữ liệu hành vi: view/cart/purchase; đa số 1 giao dịch | Đọc theo chunk 1M dòng; giữ toàn bộ purchase/cart + 2% view |
| **Amazon** | Amazon-style orders | Sàn TMĐT lớn | 100,000 | **43,233** | 23 | không ghi trong repo | Schema phẳng 20 cột; discount/shipping/cancel | Map 8 cột canonical; NaN monetary impute median |
| **Synthetic VN Marketplace** | Sinh bởi `generate_synthetic_vn_marketplace.py` | Marketplace đa ngành Việt Nam | 1,361,486 dòng · 500,000 đơn | **27,872** | 24 | mô phỏng nhiều năm (sale 11.11/12.12, Tết) | Sale kép 01.01/09.09/10.10/11.11/12.12, COD ~60%, hoàn hàng cao | Giả định mô phỏng VN; COD hoàn/hủy cao hơn prepaid |

> **Đọc cột "Khách hàng hợp lệ":** đây là `n_samples` trong `benchmark_all_datasets.csv` — số khách hàng *còn lại sau* tiền xử lý và lọc, đưa vào phân cụm. Không bằng số khách hàng thô ban đầu.

```mermaid
flowchart LR
    subgraph REAL["Dữ liệu thật"]
        R1["UK retail<br/>Online Retail / II"]
        R2["Marketplace Brazil<br/>Olist"]
        R3["Clickstream<br/>REES46"]
        R4["Sàn TMĐT<br/>Amazon"]
    end
    subgraph SYN["Dữ liệu tổng hợp"]
        S1["Synthetic chung"]
        S2["Synthetic VN<br/>Marketplace"]
    end
    REAL --> M["SchemaMapper / Adapter<br/>→ 8 cột canonical"]
    SYN --> M
    M --> F["Feature engineering<br/>19–24 features"]
    F --> B["Benchmark<br/>5 thuật toán"]
```

---

## 2. Phân tích từng bộ dữ liệu

### 2.1 Online Retail (UCI, bán lẻ UK)

**Phân bố hành vi chính.** Giao dịch bán lẻ quà tặng: nhiều dòng hóa đơn, có khách buôn (số lượng lớn), có hủy đơn (Quantity âm), có dòng không ghi CustomerID. Sau làm sạch còn **4,338 khách hàng**, **19 features**.

**Lý do dùng.** Là dataset chuẩn mực của bài toán RFM khách hàng bán lẻ, cho phép so sánh với tài liệu; và làm điểm khởi đầu (primary dataset) của toàn dự án.

**Lưu ý tiền xử lý.** Dòng Quantity ≤ 0 (hủy/hoàn) bị xử lý riêng; khách hàng thiếu CustomerID bị loại; UnitPrice âm/0 được xử lý ở tầng làm sạch.

> **Minh bạch về `4,371` vs `4,338`.** `docs/research/ML01_clustering_experiment_framework.md` ghi ma trận đặc trưng cuối `(4371, 14)` còn bảng benchmark ghi **4,338** khách. Chênh **33 khách** do **tiêu chí lọc chặt hơn của `SchemaMapper`** trong đường nạp dữ liệu (bắt buộc đủ trường canonical và loại bản ghi không hợp lệ), so với tập cuối của pipeline prototype cũ. Cả hai đều đúng *trong ngữ cảnh của nó*; báo cáo dùng **4,338** (số của benchmark hiện hành).

### 2.2 Online Retail II (UCI, bán lẻ UK)

**Phân bố hành vi chính.** Cùng bản chất nhưng quy mô lớn hơn (2 sheet, 1,067,371 dòng), phủ nhiều năm; sau làm sạch **5,878 khách**, 19 features.

**Lý do dùng.** Kiểm chứng **tính khái quát hóa và ổn định** của thuật toán khi dữ liệu lớn hơn: đây là bộ mà **GMM đạt ARI rất cao (0.9898)** và là nơi DBSCAN có silhouette 0.5859.

**Lưu ý tiền xử lý.** Hai sheet được hợp nhất; cần xử lý khoảng trống/trùng giữa hai kỳ và các dòng hủy.

### 2.3 Synthetic e-commerce (sinh tổng hợp)

**Phân bố hành vi chính.** 631,885 dòng, **14,993 khách**, 19 features — bộ lớn thứ ba về khách sau REES46/Olist.

**Lý do dùng.** Dữ liệu tổng hợp có **cấu trúc biết trước**, dùng để kiểm tra pipeline có hồi phục được cấu trúc cụm không (sanity check) và thử các thuật toán ở n trung bình nhanh. Đây là bộ duy nhất DBSCAN chọn **3 cụm** (thay vì 2).

**Lưu ý.** Vì là mô phỏng, kết quả "đẹp" ở đây **không** chứng minh chất lượng trên dữ liệu thật; cần đọc cùng các bộ thật.

### 2.4 Olist (Brazilian E-Commerce)

**Phân bố hành vi chính.** Join 6 bảng về cấp dòng hàng rồi gom khách theo `customer_unique_id` → **94,983 khách**, **24 features** (5 extras: orders, cancelled ratio, avg review, installments, avg payment).

**Lý do dùng.** Đại diện **marketplace đa người bán** với dữ liệu quan hệ phức tạp và nhiều trường hành vi (trade-off giữa số đơn và rủi ro hủy).

**Lưu ý tiền xử lý.** **Điểm then chốt:** `customer_id` trong Olist là *theo đơn* (99,441 giá trị cho 96,096 khách thật) → nếu gom theo nó sẽ phóng đại số khách; adapter gom theo `customer_unique_id`. Đơn canceled/unavailable bị loại khỏi transactions nhưng vẫn tính cho extras.

**Hiện tượng:** trên Olist, **DBSCAN suy biến (1 cụm, DEGENERATE)** — xem giải thích ở [benchmark_interpretation.md §4](benchmark_interpretation.md).

### 2.5 REES46 (clickstream)

**Phân bố hành vi chính.** Clickstream hành vi (view/cart/purchase), file gốc 1.1 GB / 8.6M events, đọc theo chunk; giữ toàn bộ purchase/cart + **2% mẫu view** (nhân bù) → 127,835 dòng, **80,698 khách**, 24 features (5 extras: views, carts, purchases, conversion, cart abandonment).

**Lý do dùng.** Đại diện **dữ liệu hành vi/clickstream** (khác dữ liệu giao dịch thuần); quy mô khách lớn nhất; và là nơi có **Silhouette rất cao (~0.763)**.

**Lưu ý tiền xử lý.** Lấy mẫu view phải có seed tất định để conversion/abandonment không lệch; memory được giữ phẳng nhờ streaming.

**Cảnh báo diễn giải:** silhouette cao ở REES46 **không** đồng nghĩa phân cụm kinh doanh tốt hơn (đa số khách 1 giao dịch → vector dồn cụm). Xem [benchmark_interpretation.md §3](benchmark_interpretation.md).

### 2.6 Amazon (order lines)

**Phân bố hành vi chính.** File phẳng 100,000 dòng × 20 cột → **43,233 khách**, **23 features** (4 extras: cancelled ratio, avg discount, avg shipping, avg order value).

**Lý do dùng.** Đại diện **sàn TMĐT lớn** với schema phẳng, kiểm tra khả năng nạp trực tiếp và độ ổn định cực cao (**GMM ARI = 0.9997**).

**Lưu ý tiền xử lý.** Map 8 cột canonical; các trường tiền tệ optional thiếu được impute median (`NaN`).

### 2.7 Synthetic VN Marketplace (TMĐT Việt Nam)

**Phân bố hành vi chính.** 1,361,486 dòng / 500,000 đơn → **27,872 khách**, 24 features (5 extras: COD ratio, return rate, double-day ratio, voucher ratio, avg line value).

**Lý do dùng.** Đại diện **bối cảnh Việt Nam** đúng yêu cầu đề tài: mô phỏng chu kỳ tuần, **pay-day spike**, **Tết slowdown**, **sale kép 01.01 / 09.09 / 10.10 / 11.11 / 12.12**; phương thức thanh toán **COD (~60%)** vs MoMo/ZaloPay/VNPay/bank; và đặc thù **COD bị hoàn/hủy cao hơn** prepaid (~10% vs ~2.4% hoàn; ~5% vs ~1.5% hủy). Có các phân khúc tiềm ẩn (bargain hunter, loyal, electronics splurger, family grocer, newcomer, at-risk).

**Lưu ý & minh bạch.** Đây là **dữ liệu mô phỏng** (giả định mô hình), không phải log thật của một sàn VN. Giá trị của nó: kiểm tra pipeline trên đặc trưng VN (COD, sale kép, Tết) và cung cấp **ground-truth cụm tiềm ẩn** để đánh giá hồi phục. Kết luận về hành vi VN thật cần dữ liệu thật. Giống Olist, **DBSCAN suy biến** trên bộ này.

---

## 3. Vì sao chọn bộ 7 này: mục tiêu khái quát hóa

Bảy bộ được chọn để phủ các trục **khác biệt về bản chất dữ liệu**, không phải để "nhiều cho vui":

| Trục | Bộ đại diện |
| --- | --- |
| Bán lẻ truyền thống (UK) | Online Retail, Online Retail II |
| Marketplace đa người bán | Olist (Brazil), Amazon |
| Clickstream hành vi | REES46 |
| Tổng hợp có ground-truth | Synthetic e-commerce, Synthetic VN Marketplace |
| Bối cảnh Việt Nam | Synthetic VN Marketplace |
| Quy mô nhỏ → rất lớn | 4,338 → 80,698 khách |

Nếu một thuật toán (hay khuyến nghị Marketing) hoạt động nhất quán trên cả 7 bộ đa dạng này, kết luận có **tính khái quát hóa** mạnh hơn nhiều so với chỉ một bộ.

---

## 4. Giới hạn của dữ liệu (trung thực)

1. Hai trong bảy bộ là **tổng hợp** (mô phỏng) → kết quả không phải bằng chứng về thị trường thật.
2. **Khoảng thời gian** của phần lớn bộ không được lưu trong repo → báo cáo không nêu; chỉ REES46 (2019-11) và mốc cuối Online Retail (~2011-12) có căn cứ.
3. **Khác biệt 4,371 vs 4,338** đã ghi rõ ở §2.1.
4. Các con số khách hàng là *sau lọc*, nên không dùng để mô tả quy mô thô của nguồn.
