# BÁO CÁO XÁC MINH DATABASE & TÓM TẮT SỬA LỖI HỆ THỐNG CRM ĐMX

- **Thư mục gốc:** `D:\HK5\QUẢN TRỊ QUAN HỆ KHÁCH HÀNG VÀ NHÀ CUNG CẤP\Đồ án\CRM_-MX-main`
- **Ngày thực hiện:** 2026-12-01
- **Site Frappe:** `dmx.localhost` (`http://dmx.localhost:8088` / `http://localhost:8088`)

---

## 1. Trạng thái Container Docker sau khi khởi động (`docker compose start`)

Đã khởi động lại toàn bộ 5 container hiện có (không dùng `down -v`, giữ nguyên toàn bộ volume dữ liệu):

| Container | Trạng thái | Ports |
|---|---|---|
| `crm-dmx-frappe-1` | `Up` | `8088->8000`, `9000->9000` |
| `crm-dmx-mariadb-1` | `Up (healthy)` | `3306` |
| `crm-dmx-redis-1` | `Up` | `6379` |
| `crm-dmx-wordpress-1` | `Up` | `8085->80` |
| `crm-dmx-wp-db-1` | `Up` | `3306` |

*(Lưu ý: Khi chạy `docker compose -f docker-compose.wordpress.yml start`, cần truyền `-p crm-dmx` để khớp tên project `crm-dmx` chứa container `crm-dmx-wordpress-1` và `crm-dmx-wp-db-1`.)*

---

## 2. Số liệu Database thực tế (truy vấn chỉ đọc)

### 2.1. Số lượng bản ghi theo DocType

| DocType | Số bản ghi thực tế |
|---|---:|
| `CRM Lead` | 115 |
| `CRM Deal` | 72 |
| `Customer` | 43 |
| `Issue` | 7 |
| `Sales Order` | 31 |
| `Cost Center` | 6 |
| `Activity Type` | 9 |
| `Email Account` | 1 |

### 2.2. Cấu hình Email & `mute_emails`
- **`site_config.json` -> `mute_emails`:** `1` (đang bật chế độ chặn gửi email thật ra ngoài).
- **`Email Account`:** 1 bản ghi `Điện Máy Xanh CSKH` (`email_id: cskh@dmx.vn`, `enable_outgoing: 0`, `enable_incoming: 0`, `default_outgoing: 0`).

### 2.3. Danh sách `User` (16 bản ghi: 12 đang bật, 4 đã vô hiệu hóa)

| Email / Username | Họ tên (`full_name`) | Trạng thái (`enabled`) | Loại (`user_type`) | Avatar (`user_image`) |
|---|---|---|---|---|
| `Administrator` | Administrator | `1` | System User | `/files/logodmx.jpg` |
| `24521756@gm.uit.edu.vn` | Thạch Thanh Thủy | `1` | System User | `/files/logodmx.jpg` |
| `admin.dmx@dmx.vn` | Đinh Thị Quỳnh Thư | `1` | System User | `/files/avatar_quynhthu.png` |
| `manager.sales@dmx.vn` | Nguyễn Ngô Gia Hân | `1` | System User | *(trống)* |
| `cskh01@dmx.vn` | Nguyễn Châu Hoàng Phương | `1` | System User | *(trống)* |
| `cskh02@dmx.vn` | Võ Thị Mỹ Linh | `1` | System User | *(trống)* |
| `marketing01@dmx.vn` | Thạch Thanh Thủy | `1` | System User | *(trống)* |
| `sales01@dmx.vn` | Nguyễn Minh Khôi | `1` | System User | *(trống)* |
| `sales02@dmx.vn` | Trần Thị Bảo Ngọc | `1` | System User | *(trống)* |
| `sales03@dmx.vn` | Lê Quốc Huy | `1` | System User | *(trống)* |
| `sales04@dmx.vn` | Phạm Thu Hà | `1` | System User | *(trống)* |
| `Guest` | Guest | `1` | Website User | *(trống)* |
| `quynhthu3677@gmail.com` | Đinh Thị Quỳnh Thư | `0` *(Disabled)* | System User | `/files/avatar_quynhthu.png` |
| `nnghan23@gmail.com` | Nguyễn Ngô Gia Hân | `0` *(Disabled)* | System User | *(trống)* |
| `nchphuong06@gmail.com` | Nguyễn Châu Hoàng Phương | `0` *(Disabled)* | System User | *(trống)* |
| `thachthanhthuy287@gmail.com` | Thạch Thanh Thủy | `0` *(Disabled)* | System User | `/files/1795945731155_545222298238685472_7046579736610253947_d7e46794fb253c698cfea4d26b0fbd0f.jpg` |

---

## 3. Tóm tắt 3 thay đổi đã áp dụng (đã kiểm tra bằng `git diff`)

1. **`scripts/setup_phase2.sh`:**
   - Bỏ lời gọi `setup_a48.run_setup()` (vốn tự tạo/bật lại 2 Server Script cũ).
   - Thay bằng lệnh đảm bảo 2 Server Script cũ (`DMX WordPress Lead Webhook`, `DMX WooCommerce Order Webhook`) luôn ở trạng thái `disabled = 1` để không xung đột với `dmx_crm_custom.api_webhook` và vượt qua kiểm tra `verify_crm_system.py`.
2. **`apps/dmx_crm_custom/dmx_crm_custom/api_webhook.py`:**
   - Xóa đoạn tự động đổi `@gmail.com` → `@example.com` trong cả `wp_lead_webhook()` và `woo_order_webhook()`, giữ nguyên email gốc khách hàng nhập từ form/đơn hàng.
3. **`docker-compose.wordpress.yml`:**
   - Cập nhật volume mount từ `./wordpress/woocommerce_10_products.csv:/tmp/woocommerce_10_products.csv:ro` sang `./wordpress/woocommerce_dmx_products.csv:/tmp/woocommerce_dmx_products.csv:ro` (khớp bộ 20 SKU chuẩn).

---

## 4. Giải thích về `mute_emails` (`docker/init.sh`) cho Demo A4.2.1 vs Bảo mật

`docker/init.sh` được **giữ nguyên** theo yêu cầu. Khi vận hành và quay video demo cần phân biệt 2 chế độ:

- **Nên đặt `mute_emails = 1` (chế độ mặc định an toàn hiện tại):**
  - Khi chạy dữ liệu mẫu, test webhook/workflow tự động, hoặc chạy `scripts/verify_crm_system.py` (tiêu chí P0 yêu cầu `mute_emails == 1` và `enable_outgoing == 0` để tránh gửi thư hàng loạt ra các email giả/mẫu).
  - Trong trường hợp này, dù `.env` có `GMAIL_APP_PASSWORD`, sau khi dựng mới container nên giữ `mute_emails = 1` (hoặc chạy `part0_secure.py`).
- **Nên đặt `mute_emails = 0` (chỉ bật tạm thời khi demo gửi mail thật A4.2.1):**
  - Khi cần quay minh chứng **gửi email thật qua Gmail SMTP** cho tiêu chí cấu hình Email Account (A4.2.1): bật `enable_outgoing = 1` trên `Email Account`, điền Gmail + App Password, và chạy `bench --site dmx.localhost set-config mute_emails 0`.
  - Sau khi quay xong phần mail thật A4.2.1, nên đặt lại `mute_emails = 1` và `enable_outgoing = 0` trước khi chạy bộ test tự động hoặc chia sẻ backup.
