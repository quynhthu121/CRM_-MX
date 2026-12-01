# Từ điển Dữ liệu & Danh sách Giả định – Dataset Mở rộng ĐMX (`EXT-2026-12`)

## 1. Quy ước định danh (Marker) & Idempotent

- **Mã lô dữ liệu (`dmx_seed_batch`):** `EXT-2026-12`
- **Mã tình huống (`dmx_case_id`):** khớp 1-1 với danh mục mục 5 (`TG-01..19`, `TI-01..19`, `BH-01..16`, `DT-01..06`, `KN-01..13`, `BC-01..17`, `J-01..06`, cùng các mã mở rộng dashboard). Khi 1 case có nhiều bản ghi cùng DocType, hậu tố `:v1`, `:v2`, `:down`, `:loan`, `:cn` được dùng để chống trùng.
- **Custom Field marker:** được tạo tự động bằng `create_custom_fields` (read-only, `search_index=1`, `no_copy=1`) trên 27 DocType chuẩn/hiện có (`CRM Lead`, `CRM Deal`, `Customer`, `Quotation`, `Sales Order`, `Delivery Note`, `Sales Invoice`, `Payment Entry`, `Stock Entry`, `Serial No`, `Issue`, `Warranty Claim`, `Timesheet`, `Communication`, `ToDo`, `DMX Service Order`, `DMX Customer Appliance`, `DMX Social Interaction`, `Journal Entry`…).
- **Quy ước fallback:** tiền tố `[EXT-<CASE>]` ở subject/remarks, `po_no = EXT-<CASE>` trên SO/SI.
- **Dữ liệu hư cấu:** SĐT dải `0900000001`–`0900000042` (0 trùng lặp), email `@example.com`, serial `IMEI-TEST-*`, không lưu số CCCD/thẻ thật.

---

## 2. 7 DocType mới trong app `dmx_crm_custom`

Tất cả đều là DocType độc lập (`istable = 0`, không dùng child table), module `DMX CRM Custom`:

1. **`DMX Installment Plan`** (`autoname: field:plan_code`): danh mục gói trả góp (đối tác tài chính `Link -> Supplier`, hình thức `Công ty tài chính / Thẻ tín dụng / Ví trả sau`, kỳ hạn, lãi suất %/tháng, % trả trước tối thiểu, phí thu hộ/tháng, đơn tối thiểu, giấy tờ yêu cầu).
2. **`DMX Installment Application`** (`DMX-TG-{YYYY}-{#####}`): hồ sơ trả góp liên kết `Customer`, `CRM Deal`, `Quotation`, `Sales Order`, `Sales Invoice`, `DMX Installment Plan`; quản lý 10 trạng thái (`Chờ làm hồ sơ` → `Hoàn tất` / `Từ chối` / `Khách hủy` / `Hết hạn`), SLA gọi lại 2h/12h (`callback_due_at`, `callback_met`), cờ `documents_verified`, `cardholder_verified`, tự tính `loan_amount` & `monthly_payment`.
3. **`DMX Trade-in Price Table`** (`autoname: field:rule_code`): bảng giá chuẩn thu cũ 6 ngành hàng × 4 hạng (`A/B/C/D`), hệ số tình trạng, mức trợ giá tối đa.
4. **`DMX Trade-in Appraisal`** (`DMX-TI-{YYYY}-{#####}`): phiếu thẩm định thu cũ đổi mới khớp 6 gateway BPMN (G1–G6): cờ kiểm tra kỹ thuật (`power_ok`, `screen_ok`, `touch_ok`, `no_icloud_lock`, `no_knox_lock`, pin/chu kỳ sạc, cam kết sở hữu `ownership_pledge_signed`), định giá & chênh lệch (`trade_in_value`, `subsidy_amount`, `customer_pay_diff`), cờ cần quản lý duyệt (`requires_manager_approval`), vòng lặp định giá lại (`revaluation_count`), hạng thực tế khi thu hồi & giá điều chỉnh (`actual_grade_on_pickup`, `adjusted_trade_in_value`), đích xử lý (`Tân trang bán lại / Tái chế / Trả khách`), liên kết `Stock Entry`, `Sales Invoice`, `DMX Service Order`.
5. **`DMX Return Request`** (`DMX-RR-{YYYY}-{#####}`): yêu cầu bảo hành / đổi trả / bảo giá lưu quyết định chính sách (`days_since_purchase`, `request_type`, `root_cause`, `otp_verified`, `service_package`, `applied_policy`, `fee_percent`, `decision`, `refund_or_diff_amount`, `sla_due_date`, `is_sla_breached`), liên kết `Issue`, `Warranty Claim`, `Credit Note`.
6. **`DMX Cross-sell Rule`** (`autoname: field:rule_code`): quy tắc gợi ý bán chéo (nhóm hàng gốc, sản phẩm/dịch vụ đề xuất, ưu tiên, cửa sổ bán kèm, ưu đãi %/VNĐ, điều kiện tương thích).
7. **`DMX Cross-sell Offer`** (`DMX-CS-{YYYY}-{#####}`): nhật ký đề xuất bán chéo; `validate()` tự đặt `cooldown_until = +90 ngày` khi `result = Từ chối` và **chặn cứng** mọi đề xuất mới cho cùng khách trong thời gian cooldown (đã kiểm chứng ở `BC-16`).

---

## 3. Danh sách các tham số `[Giả định]` đã áp dụng (để nhóm chốt trong báo cáo)

| Nhóm | Tham số `[Giả định]` | Giá trị áp dụng trong dataset |
|---|---|---|
| **Trả góp** | Mức trả trước / lãi có phí / phí thu hộ / hiệu lực hồ sơ | Trả trước 0–30%; lãi có phí 1,5–1,9%/tháng; phí thu hộ 12.000đ/tháng; hiệu lực hồ sơ 7 ngày; tên ngân hàng thẻ (ACB, Techcombank, VPBank) là minh họa |
| **Thu cũ đổi mới** | Hạng & hệ số tình trạng | A: 1,00 · B: 0,85 · C: 0,65 · D: 0,25 (tái chế, không trợ giá) |
| **Thu cũ đổi mới** | Ngưỡng quản lý duyệt (G3) | Giá thu cũ > 5.000.000đ **hoặc** trợ giá > 2.000.000đ |
| **Thu cũ đổi mới** | Ngưỡng pin laptop (`TI-17`) & thu gom tái chế (`TI-18`) | Pin < 85% hoặc > 400 chu kỳ → giảm hạng; thu gom tái chế áp dụng tại TP.HCM (thực tế ĐMX thí điểm tại Hà Nội từ 08/2025) |
| **Khiếu nại – BH** | SLA khiếu nại & tổng đài | Ghi nhận ngay; phản hồi đầu ≤ 24h; xác minh ≤ 3 ngày làm việc; giải quyết ≤ 7 ngày làm việc (≤ 15 ngày phức tạp). Tổng đài dùng thống nhất `1800.1061` |
| **Bán chéo** | Thời gian chặn đề xuất sau từ chối (`BC-04`, `BC-16`) | 90 ngày (thực thi trực tiếp trong `DMXCrosssellOffer.validate()`) |
