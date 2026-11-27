# Hướng dẫn Import dữ liệu mẫu A4.2.2 (Nhóm 12 — Điện Máy Xanh)

Thư mục `data/csv_a422/` chứa trọn bộ **9 file CSV chuẩn UTF-8 with BOM (`utf-8-sig`)** đồng bộ khóa ngoại 100% với:
- Cấu hình nền A4.2.1 (`scripts/configure_a421.py`)
- Cấu hình Costing ABC & Product Sync Giai đoạn 2 (`scripts/configure_abc_costing.py`, `scripts/configure_product_sync.py`)
- 10 sản phẩm WooCommerce (`wordpress/woocommerce_10_products.csv`)

## Danh sách 9 file CSV
| Thứ tự | Tệp CSV | Số lượng | Mục đích |
|---|---|---:|---|
| 1 | `01_items.csv` | 45 | 10 SKU khớp WooCommerce + 35 sản phẩm/dịch vụ điện máy & bảo dưỡng |
| 2 | `02_customers.csv` | 35 | 4 phân khúc: VIP, Doanh nghiệp B2B, Khách lẻ B2C, Khách nhạy giá |
| 3 | `03_crm_leads.csv` | 100 | Đủ 5 trạng thái, 6 nguồn, 4 thành viên & 4 Custom Fields |
| 4 | `04_crm_deals.csv` | 45 | Đủ 6 giai đoạn Kanban, mùa vụ 2026 & deal B2B ≥ 30 triệu |
| 5 | `05_quotations.csv` | 30 | Báo giá dùng Print Format `Báo giá Điện Máy Xanh` |
| 6 | `06_sales_orders.csv` | 25 | Đơn đặt hàng năm 2026 |
| 7 | `07_sales_invoices.csv` | 20 | Hóa đơn có mốc 90/180 ngày trước 27/11/2026 cho A4.10 |
| 8 | `08_timesheets.csv` | 50 | Giờ công theo 4 Activity Type & Cost Center ABC (A4.5 / A4.9.2) |
| 9 | `09_crm_call_logs.csv` | 35 | Lịch sử cuộc gọi đến/đi gắn SĐT khách hàng |

## Lệnh chạy 1 lần trên máy cá nhân (cho 3 thành viên còn lại)
Sau khi `git pull` và khởi động Docker (`docker compose up -d`), chạy 1 lệnh duy nhất sau tại thư mục gốc `CRM_-MX-main`:

```bash
docker compose exec frappe bash -c "cd /home/frappe/frappe-bench/sites && ../env/bin/python /workspace/scripts/configure_abc_costing.py dmx.localhost && ../env/bin/python /workspace/scripts/setup_custom_fields.py dmx.localhost && ../env/bin/python /workspace/scripts/import_a422_csv.py dmx.localhost"
```

Tất cả các script đều **idempotent** (chạy lại nhiều lần sẽ tự động bỏ qua bản ghi đã có, không gây trùng lặp dữ liệu).
