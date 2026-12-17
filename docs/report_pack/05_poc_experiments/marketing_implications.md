# POC-03 · Ý nghĩa Kinh doanh & Ứng dụng Marketing

> **Nguồn mã:** `src/customer_segmentation/marketing/engine.py` (MKT-01..MKT-05) · `frontend/src/components/SegmentCards.jsx`, `MarketingPanel.jsx`
> **Ngày lập:** 2026-12-17

---

## 1. Cơ chế ánh xạ: từ cụm khách hàng → archetype kinh doanh

Trái tim của phần này là một chuỗi 5 bước **MKT-01..MKT-05**, tất cả **rule-based và minh bạch** (không phải mô hình học hộp đen):

```mermaid
flowchart TB
    A["Cụm khách hàng<br/>(từ clustering)"] --> B["Thống kê RFM mỗi cụm<br/>mean Recency/Frequency/Monetary"]
    B --> C["MKT-01 SegmentClassifier<br/>điểm hoá 4 chiều"]
    C --> D["MKT-02 CampaignPlanner<br/>archetype → chiến dịch"]
    D --> E["MKT-03 BudgetAllocator<br/>size × priority"]
    E --> F["MKT-04 KpiTargeter<br/>mục tiêu KPI (giả định)"]
    F --> G["MKT-05 build_marketing_brief<br/>PROPOSAL · binding=False"]
```

### 1.1 Chuẩn hoá tương đối (relative scoring)

Mỗi cụm không được chấm bằng giá trị tuyệt đối mà bằng **tỷ lệ so với trung bình toàn bộ khách**:

\[
r_{\text{rel}} = \frac{\text{mean của cụm}}{\text{mean toàn bộ khách (trọng số theo kích thước cụm)}}
\]

(r_rel > 1 = "nhiều hơn mức trung bình".) Điều này làm điểm so sánh được giữa các bộ dữ liệu có đơn vị tiền tệ khác nhau (VND, BRL, GBP, USD).

### 1.2 Bốn điểm thành phần (đều kẹp về [0,1])

| Điểm | Công thức (engine.py) | Ý nghĩa |
| --- | --- | --- |
| `value` | \(\text{clamp}(\text{monetary\_rel} / 3)\) | Khách chi tiền nhiều hơn mức trung bình đến đâu |
| `loyalty` | \(\text{clamp}(\text{frequency\_rel} / 3)\) | Mua thường xuyên đến đâu |
| `freshness` | \(1 - \text{clamp}((\text{recency\_rel} - 1)/4)\) | Mới mua gần đây đến đâu (Recency càng nhỏ càng "tươi") |
| `size` | \(\text{clamp}(\text{size\_pct} / 0.2)\) | Cụm chiếm tỷ trọng khách đến đâu |

> Việc chia cho 3 / 4 là các hệ số chuẩn hoá đã chọn trong code để đưa tỷ lệ thực tế về khoảng [0,1]; chúng là **thông số kỹ thuật của heuristic**, không phải hằng số đã hiệu chỉnh thống kê.

### 1.3 Luật phân loại (first match wins)

| Archetype | Điều kiện | Ý nghĩa kinh doanh |
| --- | --- | --- |
| `VIP_CHAMPION` | `value ≥ 0.6` và `loyalty ≥ 0.5` | Chi nhiều **và** mua thường xuyên → giữ chân, biến thành đại sứ |
| `LOYAL` | `loyalty ≥ 0.5` và `freshness ≥ 0.5` | Mua thường xuyên và còn mới → tăng giỏ hàng |
| `PROMISING_NEW` | `freshness ≥ 0.6` và `size ≤ 0.8` | Mới, còn ít lịch sử → kích hoạt đơn thứ hai |
| `AT_RISK` | `value ≥ 0.3` và `freshness ≤ 0.4` | Từng giá trị nhưng lâu không mua → tái kích hoạt |
| `HIBERNATING` | `freshness ≤ 0.2` | Ngủ đông → win-back nhẹ hoặc sunset |
| `OTHER` | còn lại | Không có mẫu RFM nổi trội → nuôi dưỡng |

**Độ tin cậy (confidence)** = độ chênh giữa điểm cao nhất và nhì: `HIGH` ≥ 0.3, `MEDIUM` ≥ 0.15, còn lại `LOW`.

---

## 2. Bảng chiến lược Marketing theo phân khúc

Tổng hợp từ `_PLAYBOOK` và `_KPI_BY_ARCHETYPE` (nguồn: engine.py) + bổ sung cách diễn giải nghiệp vụ.

| Archetype | Mục tiêu | Kênh | Ưu đãi | Thông điệp | Ưu tiên ngân sách | KPI theo dõi (uplift giả định) |
| --- | --- | --- | --- | --- | ---: | --- |
| **VIP_CHAMPION** | Giữ chân & đại sứ | email, loyalty app, hỗ trợ riêng | Truy cập sớm BST mới + concierge | "Bạn là một trong những khách hàng hàng đầu" | **1.00** | retention 5% · repeat 3% · AOV 2% |
| **LOYAL** | Tăng share-of-wallet | email, push, loyalty app | Bundle bậc thang 2+1 ngành hay mua | "Ưu đãi thành viên dựa trên thứ bạn mua nhiều nhất" | 0.90 | retention 4% · repeat 6% · AOV 3% |
| **PROMISING_NEW** | Kích hoạt đơn 2 | email, push, SMS | Voucher mua lại cho đơn thứ hai | "Đây là quà cho đơn tiếp theo của bạn" | 0.80 | second-purchase 8% · repeat 5% |
| **AT_RISK** | Tái kích hoạt | email, SMS, retargeting | Giảm giá có hạn cho món từng mua | "Món yêu thích của bạn vẫn đang chờ" | **0.95** | reactivation 7% · retention 3% |
| **HIBERNATING** | Win-back hoặc sunset | email, retargeting | Giảm sâu một best-seller | "Lời mời cuối trước khi gỡ hồ sơ" | 0.60 | reactivation 3% |
| **OTHER** | Nuôi dưỡng | email | Nội dung editorial + bản tin | "Cảm hứng theo cách bạn đã xem" | 0.50 | engagement 2% |

**Cách phân bổ ngân sách (MKT-03):**
\[
\text{budget}_i = B \cdot \frac{\max(\text{size}_i, 1)\cdot \text{priority}(\text{archetype}_i)}{\sum_j \max(\text{size}_j,1)\cdot \text{priority}(\text{archetype}_j)}
\]
Tức ưu tiên cụm **lớn** và archetype **giá trị cao** (AT_RISK 0.95 gần VIP vì chi phí tái kích hoạt thấp hơn chinh phục khách mới).

---

## 3. Ví dụ minh hoạ: brief thực tế từ UI (ảnh 07)

Panel Marketing hiển thị trên dashboard sau khi chạy pipeline sinh ra:
- Các **segment card** (archetype, confidence, KPI, message angle) — `SegmentCards.jsx`;
- **Đề xuất chiến dịch** với `status = PROPOSAL` — `MarketingPanel.jsx`.

Ảnh `07_admin_marketing_cards.png` (xem [STD-03 §4.7](../04_std_testing/e2e_ui_report.md#img-07)) là bằng chứng trực quan rằng toàn chuỗi MKT-01..05 render được trên web thật.

Cấu trúc JSON trả về (theo `build_marketing_brief`):
```json
{
  "status": "PROPOSAL",
  "binding": false,
  "n_segments": 3,
  "total_budget": 10000,
  "allocated_budget": 10000.0,
  "archetype_counts": { "...": 1 },
  "segments": [
    {
      "segment_id": 0, "segment_size": 1234, "segment_size_pct": 0.42,
      "archetype": "AT_RISK", "confidence": "MEDIUM",
      "scores": {"value": 0.5, "loyalty": 0.3, "freshness": 0.2, "size": 0.9},
      "campaign": {"channels": ["email","sms","retargeting_ads"], "...": "..."},
      "budget": 3120.5,
      "kpi_targets": [{"kpi": "reactivation_rate", "target_uplift": 0.07, "assumption": "planning assumption, not measured"}]
    }
  ],
  "assumptions": ["..."],
  "limitations": ["..."]
}
```
*(giá trị minh hoạ cấu trúc, không phải một run cụ thể đã lưu)*

---

## 4. Ghi chú trung thực về phạm vi (QUAN TRỌNG cho bài báo)

Đây là phần không được phép thổi phồng:

1. **Trạng thái `PROPOSAL`, `binding = False`.** Mọi khuyến nghị ngân sách/chiến dịch là **rule-based advisory** cho con người xem xét. Chúng **không phải** quyết định nghiên cứu và **không** được ghi vào manifest nghiên cứu DEV-07 (engine.py docstring nói rõ).
2. **KPI uplift là giả định lập kế hoạch, không phải đo lường.** Các con số như "retention 5%" là `_KPI_BY_ARCHETYPE` hard-coded (comment: *"planning assumption, not measured"*). Baseline mặc định = 0.0 nếu không được cung cấp.
3. **Chưa A/B testing trên chiến dịch thật.** Không có thử nghiệm nhân quả nào được chạy → **không có bằng chứng** rằng các chiến dịch này tăng KPI. Đây là *giả thuyết cần kiểm chứng*, không phải kết quả.
4. **RFM dùng giá trị sau tiền xử lý (đã scale).** So sánh *tương đối* giữa cụm hợp lệ, nhưng giá trị *tuyệt đối* không còn đơn vị kinh doanh (VND, GBP...) → không diễn giải "khách chi X đồng".
5. **Tên archetype là nhãn kinh doanh tham khảo**, không phải phát hiện nghiên cứu.

> **Cách trình bày đúng trong bài báo quốc tế:** mô tả hệ thống như một **decision-support framework** (khung hỗ trợ ra quyết định): nó *đề xuất* các chiến dịch có căn cứ RFM minh bạch để chuyên viên cân nhắc, chứ **không** tuyên bố đã tối ưu hóa chiến dịch thật. Các đề xuất là *falsifiable hypotheses* sẵn sàng cho A/B test.

---

## 5. Đường nâng cấp (từ PROPOSAL lên bằng chứng)

| Bước | Hiện tại | Mục tiêu |
| --- | --- | --- |
| Uplift | Giả định hard-coded | Đo từ A/B test trên một tập khách thật |
| Baseline | 0.0 placeholder | Baseline KPI thật từ lịch sử |
| Causal | Không | Thiết kế thử nghiệm (control/treatment) + kiểm định |
| Ngân sách | Heuristic size×priority | Tối ưu hoá lợi nhuận biên (uplift/cost) |
| Phê duyệt | Con người xem | Vòng lặp phản hồi học từ kết quả chiến dịch |
