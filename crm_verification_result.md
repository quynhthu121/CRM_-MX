# KẾT QUẢ NGHIỆM THU KỸ THUẬT HỆ THỐNG CRM ĐIỆN MÁY XANH

- **Thư mục gốc:** `D:\HK5\QUẢN TRỊ QUAN HỆ KHÁCH HÀNG VÀ NHÀ CUNG CẤP\Đồ án\CRM_-MX-main`
- **Ngày nghiệm thu:** 2026-12-01
- **Site:** `dmx.localhost` (`http://dmx.localhost:8088` / `http://localhost:8088`)

---

## 1. Cập nhật Container & Khởi động lại dịch vụ

- **`crm-dmx-wordpress-1`:** Đã recreate bằng `docker compose -p crm-dmx -f docker-compose.wordpress.yml up -d`. Xác nhận bên trong container đã mount `/tmp/woocommerce_dmx_products.csv` (`21` dòng = header + 20 SKU).
- **`crm-dmx-frappe-1`:** Đã `docker compose restart frappe` và chờ `http://127.0.0.1:8000/api/method/ping` sẵn sàng để nạp bản `api_webhook.py` mới.

---

## 2. Kết quả chạy `scripts/verify_crm_system.py` (**15/16 PASS**)

| # | Hạng mục kiểm tra | Trạng thái | Chi tiết thực tế |
|---|---|---|---|
| 1 | P0. Tắt gửi mail thật (`mute_emails` & `outgoing=0`) | **PASS** | `mute_emails=1, outgoing_accounts=0` |
| 2 | P0. Đã disable 4 user Gmail cũ | **PASS** | `enabled_gmail_users=0` |
| 3 | P1. Assignment Rule >= 2 | **PASS** | `count=2` |
| 4 | P1. SLA >= 2 (CRM + ERPNext) | **PASS** | `CRM_SLA=2, ERP_SLA=2` |
| 5 | P1. CRM Lost Reason >= 5 | **PASS** | `count=11` |
| 6 | P1. Print Format Báo giá & Hóa đơn DMX | **PASS** | `exists=True` |
| 7 | P2. Khối lượng dữ liệu (>=100 Lead, >=60 Deal, >=45 Org, >=20 Item) | **PASS** | `Lead=115, Deal=72, Org=47, Item=46, Note=56, Task=45` |
| 8 | P2. 0 Lead/Deal/Item thiếu trường bắt buộc | **FAIL** | `lead_bad=0, deal_bad=10, item_bad=0` *(chi tiết bên dưới)* |
| 9 | P2. Dữ liệu rải >= 6 tháng liên tiếp | **PASS** | `lead_months=6, deal_months=7` |
| 10 | P3. 2 Server Script cũ đã disable | **PASS** | `active_old_scripts=0` |
| 11 | P3. Webhook WooCommerce HTTP 200 & tạo CRM Lead/Deal | **PASS** | `HTTP=200, deal=CRM-DEAL-2026-00064, owner=sales02@dmx.vn, ir=hclhet8h7v` |
| 12 | P4. Script Report `DMX CRM Profitability Report` | **PASS** | `rows=52, has_chart=True` |
| 13 | P4. Script Report `DMX CLV and ABC Costing Report` | **PASS** | `rows=8, has_chart=True` |
| 14 | P4. Script Report `DMX CRM Conversion Funnel Report` | **PASS** | `rows=6, has_chart=True` |
| 15 | P4. Tất cả KPI Number Cards > 0 | **PASS** | `conversion_rate=62.6, sla_rate=82.9, won_revenue=390690000.0, aov=24417361` |
| 16 | P4. Dashboard tổng hợp DMX & Charts/Cards | **PASS** | `dashboard=True, charts=8, cards=5` |

### Phân tích 1 mục FAIL (`deal_bad=10`)
Truy vấn chỉ đọc trên `tabCRM Deal` cho thấy **10 bản ghi `CRM-DEAL-2026-00065` đến `CRM-DEAL-2026-00074`** (trạng thái `Tiếp nhận nhu cầu`, `territory = "TP. Hồ Chí Minh"`) đang thiếu `source` (`null`) và có `deal_value = 0.0`. Nếu muốn `verify_crm_system.py` đạt **16/16 PASS**, cần chạy lại `scripts/seed_part2_data.py` (hoặc bổ sung `source` + `deal_value > 0` cho 10 Deal này).

---

## 3. Kiểm tra nhanh Script Reports, Desk Page `dmx-dispatch` & Webhook `@gmail.com`

| Hạng mục | Kết quả | Chi tiết |
|---|---|---|
| 3 Script Reports (`dmx_crm_custom`) | **PASS** | Cả 3 report chạy qua `frappe.desk.query_report.run` đều trả về dữ liệu (`52`, `8`, `6` dòng) kèm `chart=True`, không lỗi Python/SQL. |
| Desk Page `dmx-dispatch` & API | **PASS** | `Page("dmx-dispatch")` tồn tại; `api.get_crm_overview()` trả về đủ 14 khóa dữ liệu; `api.get_dispatch_stats()` trả về `{"total": 6, "open": 5, "blocked": 1, "waiting_reconcile": 0, "done": 1}`; `api.get_orders()` chạy bình thường. |
| `api_webhook.wp_lead_webhook` giữ nguyên `@gmail.com` | **PASS** | Gửi HTTP POST với `email: "verify.gmail.keep@gmail.com"` → HTTP `200`, `status: "ok"`, `CRM Lead` lưu chính xác `verify.gmail.keep@gmail.com` (`preserved_gmail: true`). Đã xóa sạch bản ghi test (`CRM-LEAD-2026-00116`, `FCRM Note`, `Integration Request`) sau khi kiểm tra. |
