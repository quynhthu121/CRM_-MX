# BÁO CÁO KIỂM TRA HIỆN TRẠNG DỰ ÁN CRM ĐIỆN MÁY XANH

- **Thư mục gốc dự án:** `D:\HK5\QUẢN TRỊ QUAN HỆ KHÁCH HÀNG VÀ NHÀ CUNG CẤP\Đồ án\CRM_-MX-main`
- **Ngày kiểm tra:** 2026-12-01
- **Phạm vi:** Chỉ đọc mã nguồn, cấu hình Docker, script Python/Shell, plugin/theme WordPress, dữ liệu CSV/backup và tài liệu hiện có trong repo (không sửa code, không tác động database).

---

## 1. Cấu trúc thư mục & các container/service Docker

### 1.1. Cấu trúc thư mục chính
```text
CRM_-MX-main/
├── .env                          # Biến môi trường Docker (đã đưa vào .gitignore)
├── .gitignore                    # Bỏ qua frappe-bench, sites, .env, *.docx local, g1_survey_report.txt
├── AUDIT_AND_FIX_REPORT.md       # Báo cáo audit & fix ngày 2026-11-30
├── README.md                     # Tài liệu hướng dẫn cài đặt & vận hành (A4.2.1, GĐ2, Dispatch)
├── docker-compose.yml            # Stack Frappe CRM + ERPNext v15 (project: crm-dmx)
├── docker-compose.wordpress.yml  # Stack WordPress + WooCommerce (port 8085)
├── apps/
│   └── dmx_crm_custom/           # Custom Frappe App của nhóm
├── assets/                       # avatar_quynhthu.png, logo_dienmayxanh.png
├── backup/                       # 2 bộ snapshot Frappe (20261129_144648 & 20261130_202329)
├── data/
│   ├── shopee_sample_orders.csv  # 7 đơn mẫu Shopee (8 dòng gồm header)
│   ├── shopee_sample_orders.json # Dữ liệu JSON đơn mẫu Shopee
│   └── csv_a422/                 # 9 file CSV chuẩn A4.2.2 + README_IMPORT.md
├── docker/
│   └── init.sh                   # Entrypoint khởi tạo bench, restore backup, chạy setup_phase2.sh
├── docs/
│   ├── api_tests/                # Postman collection, test_apis.py, README_API_TESTS.md
│   ├── screenshots/              # 8 ảnh minh chứng A4.2.1 (01..08)
│   ├── Bao_cao_A4.2.2_Nhap_lieu_va_Cau_hinh.md
│   ├── Tieu_chi_do_an_CRM_2025.pdf
│   └── dmx_crm_custom_Nhom12.zip # Bản nén custom app
├── screenshots/                  # 12 ảnh minh chứng GĐ2 & Dispatch (09..20)
├── scripts/                      # Bộ script Python/Shell cấu hình, seed, backup, verify, chụp ảnh
├── stitch_design/                # Tài liệu thiết kế Stitch (DESIGN.md, code.html, screen.png)
└── wordpress/
    ├── plugins/dmx-lead-form.php # Plugin kết nối Lead Form & Webhook WooCommerce
    ├── themes/dmx-storefront/    # Child theme Storefront Điện Máy Xanh
    ├── woocommerce_10_products.csv
    └── woocommerce_dmx_products.csv
```

### 1.2. Các container/service cấu hình trong Docker
Hai file Compose dùng chung bridge network `crm-dmx-net` để WordPress gọi trực tiếp `http://frappe:8000` và ngược lại:

| File Compose | Service | Image | Port / Volume chính | Ghi chú |
|---|---|---|---|---|
| `docker-compose.yml` | `mariadb` | `mariadb:10.11` | Volume `mariadb-data:/var/lib/mysql` | UTF8MB4, có healthcheck |
| `docker-compose.yml` | `redis` | `redis:7-alpine` | Nội bộ `6379` | Cache, queue, socketio |
| `docker-compose.yml` | `frappe` | `frappe/bench:latest` | `${HTTP_PORT:-8000}:8000` (`.env` đặt `8088`), `9000:9000`; mount `.:/workspace` | Chạy `bash /workspace/docker/init.sh` |
| `docker-compose.wordpress.yml` | `wp-db` | `mariadb:10.11` | Volume `wp-db-data:/var/lib/mysql` | DB riêng cho WordPress |
| `docker-compose.wordpress.yml` | `wordpress` | `wordpress:6.7-php8.2-apache` | `8085:80`; mount `wp-html-data`, `dmx-lead-form.php`, `dmx-storefront`, `woocommerce_10_products.csv` | Mount plugin/theme dạng `:ro` |

---

## 2. Custom Fields, Scripts, Webhooks, Cost Centers, Activity Types & Dữ liệu CSV

### 2.1. Custom Fields & Property Setters
- **Trên `CRM Lead` & `CRM Deal`** (`scripts/setup_custom_fields.py`):
  - `custom_dmx_section` (*Section Break* — Thông tin Điện Máy Xanh)
  - `custom_product_interest` (*Sản phẩm quan tâm*)
  - `custom_payment_method` (*Phương thức thanh toán*: Tiền mặt COD, Chuyển khoản / QR, Thẻ tín dụng, Trả góp 0%, Công nợ B2B)
  - `custom_installation_survey` (*Nhu cầu giao lắp & khảo sát*)
  - `custom_vip_tier` (*Hạng khách hàng / Phân khúc*)
- **Trên `CRM Lead`** (`scripts/setup_lead_form.py`):
  - `custom_customer_note` (*Small Text* — Ghi chú của khách)
- **Nhóm ABC Costing & CLV trên `CRM Lead` & `CRM Deal`** (`scripts/seed_part2_data.py`):
  - `custom_sales_team` (*Data* — Đội Kinh doanh)
  - `custom_dmx_abc_section` (*Section Break* — Quản trị Chi phí ABC & CLV (DMX))
  - `custom_marketing_cost`, `custom_sales_consult_cost`, `custom_install_warranty_cost` (*Currency*)
  - `custom_abc_col_break` (*Column Break*)
  - `custom_total_abc_cost` (*Currency*, `read_only=1`)
  - `custom_estimated_clv` (*Currency*)
  - `custom_net_profit` (*Currency*, `read_only=1`)
- **Property Setters:** Tùy biến form `CRM Lead` và `User` (đổi nhãn `first_name` thành `"Họ và tên"`, ẩn `middle_name`, `last_name`, `lead_name`, `full_name`, `salutation` trong `setup_lead_form.py`), `Employee.department` (`in_list_view=1`), `Quotation` & `Sales Invoice` (`default_print_format` trong `configure_a421.py`).

### 2.2. Server Scripts
| Tên Server Script | `api_method` | Nguồn định nghĩa | Trạng thái thiết kế |
|---|---|---|---|
| `DMX WordPress Lead Webhook` | `dmx_wp_lead` | `scripts/setup_a48.py` | **Đã thay thế/disable** bởi Whitelisted API `api_webhook.wp_lead_webhook` |
| `DMX WooCommerce Order Webhook` | `dmx_woo_order` | `scripts/setup_a48.py` | **Đã thay thế/disable** bởi Whitelisted API `api_webhook.woo_order_webhook` |
| `DMX Check Warranty API` | `dmx_check_warranty` | `apps/dmx_crm_custom/dmx_crm_custom/api_a49.py` | Đang dùng (`allow_guest=1`, tra cứu `DMX Customer Appliance` theo SĐT) |

### 2.3. Client Scripts & Giao diện JS
Không sử dụng bản ghi `Client Script` trong DB; logic phía client được đóng gói trực tiếp trong `apps/dmx_crm_custom`:
- `public/js/crm_deal_dmx.js` (nạp qua `hooks.py` `doctype_js["CRM Deal"]`): gọi `dmx_crm_custom.api_a49.get_urgent_social_interactions`, hiển thị thông báo nổi và banner đỏ đầu form `CRM Deal` khi khách có tương tác MXH khẩn cấp chưa xử lý.
- JS theo DocType/Page/Report: `dmx_dispatch.js` (Desk Page `dmx-dispatch`), `dmx_customer_appliance_list.js`, `dmx_social_interaction_list.js`, `dmx_shopee_order_importer.js`, cùng 3 file JS cho 3 Script Report.

### 2.4. Webhooks & API Endpoints
- Không cấu hình DocType `Webhook` (outbound) trong repo.
- Tích hợp nhận webhook (inbound) qua 2 Whitelisted Python API (`allow_guest=True`) trong `apps/dmx_crm_custom/dmx_crm_custom/api_webhook.py`:
  1. `POST /api/method/dmx_crm_custom.api_webhook.wp_lead_webhook` — nhận Lead từ WordPress Form `[dmx_lead_form]`.
  2. `POST /api/method/dmx_crm_custom.api_webhook.woo_order_webhook` — nhận Webhook `order.created` / `order.updated` từ WooCommerce.
  - Cả 2 endpoint đều chuẩn hóa SĐT VN 10 số, chống trùng Lead/Customer/Organization, tạo `CRM Lead` / `CRM Deal` + `FCRM Note`, kích hoạt `Assignment Rule` (Round Robin) và ghi log `Integration Request`.

### 2.5. Cost Centers & Activity Types (ABC Costing — `scripts/configure_abc_costing.py`)
- **Cost Center gốc:** `Công ty CP Thế Giới Di Động - Điện Máy Xanh - DMX` (`is_group=1`)
  1. `Trung tâm Chi phí Kinh doanh & Tư vấn - DMX`
  2. `Trung tâm Chi phí Giao lắp Tận Tâm - DMX`
  3. `Trung tâm Chi phí Chăm sóc Khách hàng & Bảo hành - DMX`
  4. `Trung tâm Chi phí Marketing - DMX`
- **4 Activity Types kèm `costing_rate`:**
  1. `Tư vấn bán hàng` — `80,000 VNĐ/giờ`
  2. `Khảo sát lắp đặt` — `150,000 VNĐ/giờ`
  3. `Giao hàng & Lắp đặt Tận Tâm` — `180,000 VNĐ/giờ`
  4. `Bảo hành & Hỗ trợ kỹ thuật` — `160,000 VNĐ/giờ`

### 2.6. File dữ liệu demo / CSV / Backup
- **`data/csv_a422/`** (9 file CSV UTF-8 BOM):
  - `01_items.csv` (46 dòng), `02_customers.csv` (36 dòng), `03_crm_leads.csv` (101 dòng), `04_crm_deals.csv` (46 dòng), `05_quotations.csv` (31 dòng), `06_sales_orders.csv` (26 dòng), `07_sales_invoices.csv` (21 dòng), `08_timesheets.csv` (51 dòng), `09_crm_call_logs.csv` (36 dòng).
- **`data/shopee_sample_orders.csv`** (8 dòng) & **`data/shopee_sample_orders.json`**.
- **`wordpress/woocommerce_10_products.csv`** (11 dòng = 10 SKU) & **`wordpress/woocommerce_dmx_products.csv`** (21 dòng = 20 SKU).
- **`backup/`**: 2 bộ snapshot đầy đủ (`database.sql.gz`, `files.tar`, `private-files.tar`, `site_config_backup.json`) tại mốc `20261129_144648` và `20261130_202329`.

---

## 3. Tình trạng tích hợp WordPress / WooCommerce

- **Plugin (`wordpress/plugins/dmx-lead-form.php` v1.2.0):**
  - Cung cấp shortcode `[dmx_lead_form]` kèm chống bot (honeypot `dmx_website`), validate SĐT VN 10 số, gửi JSON tới `dmx_crm_custom.api_webhook.wp_lead_webhook`.
  - Cho phép `wp_safe_remote_post()` gọi host nội bộ `frappe` và `dmx.localhost`, tự gắn header `Host: dmx.localhost` + Authorization token (nếu cấu hình trong WP Admin), đồng thời tắt async webhook (`woocommerce_webhook_deliver_async = false`) để bắn webhook ngay lập tức khi demo.
  - Có sẵn hook `phpmailer_init` đọc cấu hình SMTP từ `wp_options`.
- **Theme (`wordpress/themes/dmx-storefront/`):**
  - Child theme của Storefront, tùy biến Header/Footer và `front-page.php` theo nhận diện Điện Máy Xanh, kèm bộ ảnh sản phẩm tại `assets/products/`.
- **Đồng bộ sản phẩm:**
  - Trong nội bộ Frappe: `scripts/configure_product_sync.py` bật `Bidirectional Product Sync` giữa `CRM Product` và ERPNext `Item`.
  - Giữa Frappe và WooCommerce: đồng bộ **thủ công qua CSV** (`woocommerce_10_products.csv` / `woocommerce_dmx_products.csv`), chưa có cơ chế đẩy/kéo sản phẩm tự động real-time giữa 2 hệ thống.
- **Đồng bộ đơn hàng:**
  - Webhook `order.created` từ WooCommerce (lưu trong `wp_wc_webhooks` của DB WordPress) trỏ về `http://frappe:8000/api/method/dmx_crm_custom.api_webhook.woo_order_webhook` để tạo `CRM Lead` + `CRM Deal` + `FCRM Note` + `Integration Request`. (Lưu ý: endpoint mới không tạo chứng từ `Sales Order` trong ERPNext như `setup_a48.py` cũ).

---

## 4. Custom App, Tài liệu, Báo cáo & Sơ đồ

### 4.1. Custom Frappe App (`apps/dmx_crm_custom/`)
App `DMX CRM Custom` (tên đóng gói `docs/dmx_crm_custom_Nhom12.zip`) bao gồm:
- **9 DocTypes:** `DMX Service Order`, `DMX Service Batch` (child), `DMX Service Log` (child), `DMX Service Resource`, `DMX Service Survey`, `DMX Survey Material` (child), `DMX Customer Appliance`, `DMX Shopee Order Importer`, `DMX Social Interaction`.
- **1 Desk Page & 1 Workspace:** `dmx-dispatch` (9 màn hình điều phối giao nhận & lắp đặt), Workspace `Điều phối DMX`.
- **3 Script Reports:** `DMX CRM Profitability Report`, `DMX CLV and ABC Costing Report`, `DMX CRM Conversion Funnel Report`.
- **Backend API & Hooks:** `api.py`, `api_a49.py`, `api_dashboard.py`, `api_webhook.py`, `permissions.py` (row-level permission cho `CRM Lead` & `CRM Deal`), `hooks.py` (nạp CSS/JS, `on_submit` của `Sales Invoice` và scheduler job `daily`).

### 4.2. Tài liệu, Báo cáo, Test API & Ảnh trong repo
- **Markdown / PDF:** `README.md`, `AUDIT_AND_FIX_REPORT.md`, `docs/Bao_cao_A4.2.2_Nhap_lieu_va_Cau_hinh.md`, `docs/Tieu_chi_do_an_CRM_2025.pdf`, `data/csv_a422/README_IMPORT.md`, `stitch_design/DESIGN.md`, `docs/api_tests/README_API_TESTS.md`.
- **API Tests:** `docs/api_tests/DMX_CRM_API_Tests.postman_collection.json`, `docs/api_tests/test_apis.py`.
- **Ảnh `.png`:** `docs/screenshots/01..08_*.png` (8 ảnh), `screenshots/09..20_*.png` (12 ảnh), `assets/avatar_quynhthu.png`, `assets/logo_dienmayxanh.png`, `stitch_design/screen.png`, `wordpress/themes/dmx-storefront/assets/logo_dienmayxanh.png`.
- **File `.docx` & `.bpmn`:** **Không tồn tại trong repo `CRM_-MX-main`** (`.gitignore` cũng chặn `docs/Bao_cao_*.docx`). Các file `.docx` và `.bpmn` thực tế đang nằm ở thư mục cha `Đồ án\` bên ngoài repo (ví dụ `Bao_cao_A4.2.1_Nhom_DienMayXanh.docx`, `practice 1 - 7.docx`, `Ban cheo Ve sinh May lanh va Thay loi Loc nuoc - 24521756 - Thach Thanh Thuy.bpmn`).

---

## 5. Các lỗi cấu hình hoặc file còn dang dở dễ thấy

1. **Xung đột script `setup_phase2.sh` và `verify_crm_system.py`:**
   - `scripts/setup_phase2.sh` (dòng 39) vẫn gọi `setup_a48.run_setup()`, thao tác này sẽ **tạo/bật lại 2 Server Script cũ** (`DMX WordPress Lead Webhook`, `DMX WooCommerce Order Webhook`).
   - Trong khi đó, `AUDIT_AND_FIX_REPORT.md` và `scripts/verify_crm_system.py` (dòng 84–85) yêu cầu 2 Server Script cũ phải **disabled** (`active_old_scripts == 0`). Nếu chạy lại `setup_phase2.sh` (hoặc `docker/init.sh` khi dựng mới), bước kiểm thử P3 sẽ bị FAIL.
   - Tương tự, `apps/dmx_crm_custom/dmx_crm_custom/setup/g1_install_a48.py` vẫn trỏ về `setup_a48.py` cũ.
2. **Xung đột cấu hình chặn email (`mute_emails`) trong `.env` và `docker/init.sh`:**
   - Phần 0 (`scripts/part0_secure.py`) chủ đích đặt `mute_emails = 1` để chặn gửi mail thật.
   - Tuy nhiên `.env` hiện vẫn có giá trị `GMAIL_APP_PASSWORD` khác rỗng, nên nếu `docker/init.sh` (dòng 102–103) chạy khi khởi tạo container mới sẽ tự đặt lại `mute_emails = 0`, làm trái với cấu hình bảo mật ở `part0_secure.py`. (Ngoài ra cần lưu ý không để lộ `GMAIL_APP_PASSWORD` trong `.env` khi chia sẻ máy/repo).
3. **Lệch file CSV sản phẩm WooCommerce trong `docker-compose.wordpress.yml`:**
   - `docker-compose.wordpress.yml` (dòng 34) đang mount `./wordpress/woocommerce_10_products.csv` (10 SKU), trong khi `scripts/seed_part2_data.py` đã xuất bộ 20 SKU chuẩn sang `./wordpress/woocommerce_dmx_products.csv`.
4. **Tự động đổi domain email khách hàng trong `api_webhook.py`:**
   - Tại `apps/dmx_crm_custom/dmx_crm_custom/api_webhook.py` (dòng 193 và 259), mọi email `@gmail.com` gửi từ form WordPress hoặc đơn WooCommerce đều bị thay thành `@example.com`. Việc này giúp tránh gửi nhầm mail thật khi test, nhưng sẽ làm sai lệch email khách hàng nếu dùng cho kịch bản demo gửi mail/chăm sóc khách hàng thật.
5. **Khác biệt giữa `wp_lead_webhook` và `custom_customer_note`:**
   - `setup_lead_form.py` tạo trường `custom_customer_note` trên `CRM Lead`, nhưng `api_webhook.wp_lead_webhook()` đang lưu ghi chú khách hàng vào `FCRM Note` mà chưa điền vào `custom_customer_note`.
