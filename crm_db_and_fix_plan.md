# KẾ HOẠCH KIỂM TRA DATABASE & ĐỀ XUẤT SỬA LỖI HỆ THỐNG CRM ĐMX

- **Thư mục gốc:** `D:\HK5\QUẢN TRỊ QUAN HỆ KHÁCH HÀNG VÀ NHÀ CUNG CẤP\Đồ án\CRM_-MX-main`
- **Ngày kiểm tra:** 2026-12-01
- **Trạng thái:** Chỉ đọc — chưa chỉnh sửa mã nguồn hay database.

---

## 1. Trạng thái Docker & Kết quả kiểm tra Database (chỉ đọc)

### 1.1. Kết quả `docker ps -a`
Tất cả 5 container của stack `crm-dmx` hiện đang ở trạng thái **Exited** (đã dừng ~5 phút trước thời điểm kiểm tra):

| Container | Image | Trạng thái |
|---|---|---|
| `crm-dmx-frappe-1` | `frappe/bench:latest` | `Exited (143) 5 minutes ago` |
| `crm-dmx-mariadb-1` | `mariadb:10.11` | `Exited (0) 5 minutes ago` |
| `crm-dmx-redis-1` | `redis:7-alpine` | `Exited (0) 5 minutes ago` |
| `crm-dmx-wordpress-1` | `wordpress:6.7-php8.2-apache` | `Exited (0) 5 minutes ago` |
| `crm-dmx-wp-db-1` | `mariadb:10.11` | `Exited (0) 5 minutes ago` |

*(Ngoài ra có 4 container thuộc dự án khác `typee-*` cũng đang `Exited`.)*

### 1.2. Trạng thái truy vấn DB trực tiếp
Vì `crm-dmx-mariadb-1` và `crm-dmx-frappe-1` đang **Exited**, chưa thể chạy truy vấn SQL/bench console trực tiếp vào DB sống mà không khởi động container.

Nếu bạn đồng ý cho phép chạy `docker compose start mariadb redis frappe` (không làm mất dữ liệu), lệnh **chỉ đọc** sau sẽ đếm đầy đủ các bảng theo yêu cầu:

```bash
docker compose exec frappe bash -c 'cd /home/frappe/frappe-bench/sites && ../env/bin/python - << "PY"
import frappe
frappe.init(site="dmx.localhost")
frappe.connect()
for dt in ["Lead", "CRM Lead", "CRM Deal", "Customer", "Issue", "Sales Order", "Cost Center", "Activity Type", "User"]:
    print(f"{dt}: {frappe.db.count(dt)}")
print("\n--- Admin & @dmx.vn Users ---")
for u in frappe.get_all("User", filters={"enabled": 1}, fields=["name", "full_name", "user_image", "user_type"]):
    if u.name in ("Administrator", "Guest") or "@dmx.vn" in u.name or "@gm.uit.edu.vn" in u.name:
        print(u)
frappe.destroy()
PY'
```

---

## 2. Phân tích chi tiết các dòng gây xung đột

### Lỗi 1: `scripts/setup_phase2.sh` bật lại 2 Server Script cũ (trái với `verify_crm_system.py`)
- **File:** `scripts/setup_phase2.sh` (dòng 39)
  ```bash
  (cd sites && "$BENCH/env/bin/python" -c 'import sys, frappe; sys.path.insert(0, "/workspace/scripts"); frappe.init(site="'"$SITE"'", sites_path="."); frappe.connect(); frappe.set_user("Administrator"); import setup_a48; setup_a48.run_setup(); frappe.destroy()') || true
  ```
- **Xung đột:** `setup_a48.run_setup()` tạo/bật lại `DMX WordPress Lead Webhook` và `DMX WooCommerce Order Webhook` với `disabled = 0`, trong khi `scripts/verify_crm_system.py` (dòng 84–85) kiểm tra `old_ss_active == 0` vì đã chuyển sang `dmx_crm_custom.api_webhook.*`.

### Lỗi 2: `api_webhook.py` tự động đổi `@gmail.com` thành `@example.com`
- **File:** `apps/dmx_crm_custom/dmx_crm_custom/api_webhook.py`
  - Dòng 193–194 (trong `wp_lead_webhook`):
    ```python
    if email.endswith("@gmail.com"):
        email = email.replace("@gmail.com", "@example.com")
    ```
  - Dòng 260–261 (trong `woo_order_webhook`):
    ```python
    if email.endswith("@gmail.com"):
        email = email.replace("@gmail.com", "@example.com")
    ```
- **Ảnh hưởng:** Khách hàng đăng ký từ WordPress/WooCommerce bằng Gmail thật bị biến đổi email sang `@example.com`, gây sai lệch dữ liệu CRM.

### Lỗi 3: `docker-compose.wordpress.yml` mount file CSV 10 SKU thay vì 20 SKU
- **File:** `docker-compose.wordpress.yml` (dòng 34)
  ```yaml
  - ./wordpress/woocommerce_10_products.csv:/tmp/woocommerce_10_products.csv:ro
  ```
- **Xung đột:** Bộ SKU chuẩn mới do `scripts/seed_part2_data.py` xuất ra nằm ở `./wordpress/woocommerce_dmx_products.csv` (20 SKU), còn file 10 SKU là bản cũ.

### Lỗi 4: `docker/init.sh` tắt `mute_emails` khi `.env` có `GMAIL_APP_PASSWORD`
- **File:** `docker/init.sh` (dòng 102–106)
  ```bash
  if [ -n "${GMAIL_APP_PASSWORD:-}" ]; then
    bench --site "$SITE" set-config mute_emails 0
  else
    bench --site "$SITE" set-config mute_emails 1
  fi
  ```
- **Xung đột:** `.env` hiện có `GMAIL_APP_PASSWORD` khác rỗng, nên nếu `init.sh` chạy lại sẽ đặt `mute_emails = 0`, trái với `scripts/part0_secure.py` và làm FAIL kiểm tra P0 trong `scripts/verify_crm_system.py` (dòng 33–37: yêu cầu `mute_emails == 1`).

---

## 3. Đề xuất Diff sửa 4 lỗi trên (chờ duyệt trước khi áp dụng)

### Diff 1 — `scripts/setup_phase2.sh`
```diff
--- a/scripts/setup_phase2.sh
+++ b/scripts/setup_phase2.sh
@@ -36,7 +36,10 @@ log "5.5/6 Custom Fields + Dữ liệu mẫu A4.2.2 + Webhook A4.8 (idempotent)"
 (cd sites && "$BENCH/env/bin/python" "$SCRIPTS/setup_custom_fields.py" "$SITE") || true
 (cd sites && "$BENCH/env/bin/python" "$SCRIPTS/setup_lead_form.py" "$SITE") || true
 (cd sites && "$BENCH/env/bin/python" "$SCRIPTS/import_a422_csv.py" "$SITE") || true
-(cd sites && "$BENCH/env/bin/python" -c 'import sys, frappe; sys.path.insert(0, "/workspace/scripts"); frappe.init(site="'"$SITE"'", sites_path="."); frappe.connect(); frappe.set_user("Administrator"); import setup_a48; setup_a48.run_setup(); frappe.destroy()') || true
+# Đảm bảo 2 Server Script cũ đã tắt để không xung đột với dmx_crm_custom.api_webhook
+(cd sites && "$BENCH/env/bin/python" -c 'import frappe; frappe.init(site="'"$SITE"'", sites_path="."); frappe.connect(); frappe.set_user("Administrator"); [frappe.db.set_value("Server Script", n, "disabled", 1) for n in ("DMX WordPress Lead Webhook", "DMX WooCommerce Order Webhook") if frappe.db.exists("Server Script", n)]; frappe.db.commit(); frappe.destroy()') || true
```

### Diff 2 — `apps/dmx_crm_custom/dmx_crm_custom/api_webhook.py`
```diff
--- a/apps/dmx_crm_custom/dmx_crm_custom/api_webhook.py
+++ b/apps/dmx_crm_custom/dmx_crm_custom/api_webhook.py
@@ -190,8 +190,6 @@ def wp_lead_webhook():
         full_name = (payload.get("full_name") or payload.get("name") or "").strip()
         phone = _normalize_phone(payload.get("phone") or payload.get("mobile_no"))
         email = (payload.get("email") or "").strip().lower()
-        if email.endswith("@gmail.com"):
-            email = email.replace("@gmail.com", "@example.com")
         product = (payload.get("product_interest") or payload.get("product") or "").strip()
         payment = (payload.get("payment_method") or "").strip()
         note_text = (payload.get("note") or "").strip()
@@ -257,8 +255,6 @@ def woo_order_webhook():
         full_name = f"{billing.get('first_name', '')} {billing.get('last_name', '')}".strip() or "Khách hàng WooCommerce"
         phone = _normalize_phone(billing.get("phone"))
         email = (billing.get("email") or "").strip().lower()
-        if email.endswith("@gmail.com"):
-            email = email.replace("@gmail.com", "@example.com")
         city = (billing.get("city") or "").lower()
```

### Diff 3 — `docker-compose.wordpress.yml`
```diff
--- a/docker-compose.wordpress.yml
+++ b/docker-compose.wordpress.yml
@@ -31,7 +31,7 @@ services:
       - wp-html-data:/var/www/html
       - ./wordpress/plugins/dmx-lead-form.php:/var/www/html/wp-content/plugins/dmx-lead-form/dmx-lead-form.php:ro
       - ./wordpress/themes/dmx-storefront:/var/www/html/wp-content/themes/dmx-storefront:ro
-      - ./wordpress/woocommerce_10_products.csv:/tmp/woocommerce_10_products.csv:ro
+      - ./wordpress/woocommerce_dmx_products.csv:/tmp/woocommerce_dmx_products.csv:ro
     networks:
       - crm-dmx-net
```

### Diff 4 — `docker/init.sh`
```diff
--- a/docker/init.sh
+++ b/docker/init.sh
@@ -99,7 +99,7 @@ fi
 # Giai đoạn 2: developer_mode, dmx_crm_custom, Product Sync, Cost Center & Activity Type (idempotent)
 bash /workspace/scripts/setup_phase2.sh
 
-if [ -n "${GMAIL_APP_PASSWORD:-}" ]; then
+if [ "${MUTE_EMAILS:-1}" = "0" ] && [ -n "${GMAIL_APP_PASSWORD:-}" ]; then
   bench --site "$SITE" set-config mute_emails 0
 else
   bench --site "$SITE" set-config mute_emails 1
```

---

## 4. Bước tiếp theo đề xuất
1. Bạn xác nhận có muốn **bật lại các container `crm-dmx-*`** (`docker compose start`) để chạy truy vấn đếm bản ghi DB thực tế hay không.
2. Bạn duyệt **4 diff** ở Mục 3 để tiến hành áp dụng và chạy lại `scripts/verify_crm_system.py` kiểm chứng.
