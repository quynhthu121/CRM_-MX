# AUDIT & FIX REPORT — HỆ THỐNG CRM ĐIỆN MÁY XANH (Frappe CRM + ERPNext + WordPress/WooCommerce)

**Ngày thực hiện:** 2026-11-30  
**Môi trường:** Docker (`crm-dmx-frappe-1`, `crm-dmx-wordpress-1`, `crm-dmx-mariadb-1`, `crm-dmx-redis-1`, `crm-dmx-wp-db-1`)  
**Bản sao lưu trước khi sửa:** `backup/20261130_202329-dmx_localhost-*`

---

## 1. Tóm tắt thay đổi theo từng Phần

### Phần 0 — Bảo mật & Chặn gửi email thật
- **Script:** `scripts/part0_secure.py` (idempotent).
- Bật `mute_emails = 1` trong `site_config.json`; tắt `enable_outgoing` & `enable_incoming` của `Email Account` (`cskh@dmx.vn`), trỏ SMTP/IMAP về `localhost`, xóa `Email Domain` `gmail.com`, đưa toàn bộ `Email Queue` chưa gửi sang `Expired`, tắt toàn bộ `Notification` gửi mail và đổi mặc định `send_real_email=False` trong `api_a49.py`.
- Tạo 4 tài khoản `@dmx.vn` (`admin.dmx@dmx.vn`, `manager.sales@dmx.vn`, `cskh01@dmx.vn`, `marketing01@dmx.vn`), chuyển 1.937 tham chiếu dữ liệu sang `@dmx.vn` và **disable 4 user Gmail cũ** (giữ nguyên `Administrator` và `24521756@gm.uit.edu.vn` để đăng nhập quay video cá nhân A4.4).
- Loại bỏ địa chỉ Gmail cá nhân khỏi mã nguồn, file CSV seed và `scripts/configure_a421.py`.

### Phần 1 — Chuẩn hóa cấu hình hệ thống (A4.2.1)
- **Script & Module:** `scripts/configure_part1.py`, `apps/dmx_crm_custom/dmx_crm_custom/permissions.py` (gắn vào `hooks.py`).
- **Tổ chức & Phân quyền:** Đủ 4 phòng ban (`Phòng Kinh doanh Online`, `Phòng Kinh doanh Cửa hàng`, `Phòng Chăm sóc Khách hàng & Bảo hành`, `Phòng Marketing`), 4 `Sales Team` tương ứng và thêm 5 nhân viên `@dmx.vn` (`sales01..04@dmx.vn`, `cskh02@dmx.vn`). Gỡ quyền xóa dữ liệu lõi của vai trò nhân viên; áp dụng `permission_query_conditions` để nhân viên chỉ xem/sửa Lead & Deal được giao.
- **Danh mục META:** Chuẩn hóa 6 `CRM Lead Source` (`Website WooCommerce`, `Lead Form WordPress`, `Facebook`, `Hotline DMX`, `Cửa hàng trực tiếp`, `Zalo OA`), `Territory` 3 miền (`Miền Bắc`, `Miền Trung`, `Miền Nam`), và đầy đủ `CRM Lost Reason` / `Opportunity Lost Reason`.
- **Tự động hóa:** Tạo **2 `Assignment Rule`** (Round Robin cho kênh Online và Cửa hàng/Hotline) và **4 SLA** (2 `CRM Service Level Agreement` cho Lead 30 phút / Deal 2 giờ + 2 `Service Level Agreement` cho khiếu nại/bảo hành & đổi trả).
- **Print Format:** Cập nhật điều khoản bảo hành chính hãng 12–24 tháng, đổi mới 30 ngày cho `Báo giá Điện Máy Xanh` và `Hóa đơn Điện Máy Xanh`.

### Phần 2 — Làm sạch & Đồng bộ hóa dữ liệu + ABC/CLV (A4.2.2 & A4.5)
- **Script:** `scripts/seed_part2_data.py` (idempotent).
- **Master Data & COGS:** Cập nhật `valuation_rate` (giá vốn COGS) cho toàn bộ 46 `Item` và xuất 20 SKU chuẩn sang `wordpress/woocommerce_dmx_products.csv` để import đồng bộ sang WooCommerce.
- **Dữ liệu CRM sạch 100%:** Chuẩn hóa 114+ `CRM Lead`, 61+ `CRM Deal`, 46+ `CRM Organization`, 81+ `Contact` (0 bản ghi thiếu SĐT/nguồn/lãnh thổ/owner/giá trị/lý do thất bại), rải ngày tạo tự nhiên trên **6 tháng liên tiếp (`2026-06` → `2026-11`)**, gắn `sla_status` (~90% Fulfilled) và tạo thêm **50 `FCRM Note`** + **45 `CRM Task`**.
- **Trường ABC & CLV (A4.5):** Bổ sung Custom Fields trên `CRM Lead` & `CRM Deal` (`custom_sales_team`, `custom_marketing_cost`, `custom_sales_consult_cost`, `custom_install_warranty_cost`, `custom_total_abc_cost`, `custom_estimated_clv`, `custom_net_profit`) và tính tự động cho toàn bộ bản ghi.

### Phần 3 — Tích hợp WordPress / WooCommerce & Bộ API/Webhook (A4.7 & A4.8)
- **Custom App API:** `apps/dmx_crm_custom/dmx_crm_custom/api_webhook.py` với 2 endpoint chính thức:
  - `POST /api/method/dmx_crm_custom.api_webhook.wp_lead_webhook`
  - `POST /api/method/dmx_crm_custom.api_webhook.woo_order_webhook`
- **Tính năng:** Chuẩn hóa SĐT VN 10 số, chống trùng Lead/Customer/Organization, ánh xạ SKU `tabItem`, tính tổng VNĐ, tạo `CRM Lead` + `CRM Deal` + `FCRM Note`, kích hoạt `Assignment Rule` và ghi log vào `Integration Request`.
- **Chuyển đổi không xung đột:** Đã **disable 2 Server Script cũ** (`dmx_wp_lead`, `dmx_woo_order`), cập nhật plugin `wordpress/plugins/dmx-lead-form.php`, option WordPress `dmx_frappe_endpoint` và bảng `wp_wc_webhooks` trong MariaDB WordPress trỏ sang endpoint mới qua mạng Docker nội bộ (`http://frappe:8000`).
- **Bộ test API (A4.7):** `docs/api_tests/DMX_CRM_API_Tests.postman_collection.json`, `docs/api_tests/test_apis.py`, `docs/api_tests/README_API_TESTS.md`.

### Phần 4 — Module Custom & Hệ thống Báo cáo – Dashboard (A4.6, A4.9, A4.10)
- **A4.9.1 & A4.10:** Nâng cấp validation & đồng bộ 2 chiều cho `DMX Social Interaction` (`dmx_social_interaction.py`) kèm Indicator màu sắc (`dmx_social_interaction_list.js`). Toàn bộ code custom nằm gọn trong `apps/dmx_crm_custom/` (dễ nén `.zip` nộp bài).
- **A4.6 & A4.9.2:** Bổ sung 2 Script Report mới có bộ lọc động (`Từ ngày`, `Đến ngày`, `Đội Kinh doanh`, `Nhân viên`, `Nguồn kênh`, `Lãnh thổ`):
  - `DMX CLV and ABC Costing Report` (`apps/dmx_crm_custom/dmx_crm_custom/dmx_crm_custom/report/dmx_clv_and_abc_costing_report/`)
  - `DMX CRM Conversion Funnel Report` (`apps/dmx_crm_custom/dmx_crm_custom/dmx_crm_custom/report/dmx_crm_conversion_funnel_report/`)
- **Dashboard tổng hợp (`scripts/setup_part4_dashboard.py` + `api_dashboard.py`):** Tạo 5 KPI Number Cards, 8 Dashboard Charts đọc trực tiếp từ DB thật và gom vào **`DMX CRM Executive Dashboard`**.

---

## 2. Ánh xạ Tiêu chí Đồ án & Màn hình cần chụp đưa vào Word

| Tiêu chí | Đường dẫn trên hệ thống (`http://dmx.localhost:8088`) | Màn hình nên chụp |
|---|---|---|
| **A4.2.1** Cấu hình, phân quyền, SLA, Assignment Rule | `/app/department`, `/app/assignment-rule`, `/app/crm-service-level-agreement`, `/app/service-level-agreement`, `/app/crm-lost-reason` | Danh sách 2 Assignment Rule, 2 CRM SLA + 2 Support SLA, cây Sales Person & Print Format Báo giá/Hóa đơn |
| **A4.2.2** Dữ liệu nền & Giao dịch | `/crm/leads`, `/crm/deals`, `/app/item`, `/app/crm-task`, `/app/fcrm-note` | Danh sách Lead/Deal đầy đủ trường, Item có Giá bán & Valuation Rate, Note & Task gắn trong hồ sơ |
| **A4.5** Chi phí, CLV, ABC | `/app/query-report/DMX%20CLV%20and%20ABC%20Costing%20Report`, `/app/cost-center`, `/app/activity-type` | Báo cáo CLV & ABC theo Nguồn kênh / Đội Kinh doanh kèm biểu đồ so sánh Doanh thu – Chi phí – Lợi nhuận |
| **A4.6** Đọc báo cáo & Biểu đồ | `/app/dashboard-view/DMX%20CRM%20Executive%20Dashboard`, `/app/query-report/DMX%20CRM%20Conversion%20Funnel%20Report` | Toàn cảnh Dashboard (5 Number Cards + 8 biểu đồ: Phễu, Xu hướng 6 tháng, Theo Team/Sales, Nguồn, Lý do thất bại, ABC) |
| **A4.7** Khám phá & gọi API | `docs/api_tests/DMX_CRM_API_Tests.postman_collection.json`, `/app/integration-request` | Chạy Postman Collection hoặc `python docs/api_tests/test_apis.py` và chụp log `Integration Request` |
| **A4.8** Lead Form WP & WooCommerce | `http://localhost:8085` + `/app/integration-request` + `/crm/deals` | Điền form `[dmx_lead_form]`, đặt đơn WooCommerce và chụp Lead/Deal tự sinh + phân công Round Robin |
| **A4.9.1** Module chức năng | `/app/dmx-social-interaction`, `/app/dmx-shopee-order-importer`, `/app/dmx-customer-appliance` | Danh sách tương tác MXH có Indicator màu đỏ/cam/xanh, form import đơn Shopee, tra cứu bảo hành |
| **A4.9.2** Module báo cáo | `/app/query-report/DMX%20CRM%20Profitability%20Report`, `DMX CLV and ABC Costing Report`, `DMX CRM Conversion Funnel Report` | Kết quả chạy từng Script Report với bộ lọc động |
| **A4.10** Đề xuất khác biệt DMX | `/app/dmx-dispatch` | Giao diện điều phối giao lắp 3 bên (Tổng quan, Danh sách, Phân công, Bàn giao, Đối soát, Sau bán) |
