# Bộ Kiểm Thử REST API & Webhook — Điện Máy Xanh CRM (Tiêu chí A4.7 & A4.8)

## Danh sách 6 kịch bản API

| # | Kịch bản | Method | Endpoint |
|---|---|---|---|
| 1 | Lấy danh sách CRM Lead | `GET` | `/api/resource/CRM Lead` |
| 2 | Hứng Lead từ WordPress Lead Form | `POST` | `/api/method/dmx_crm_custom.api_webhook.wp_lead_webhook` |
| 3 | Hứng đơn hàng WooCommerce Webhook (tạo Lead + Deal + Sales Order) | `POST` | `/api/method/dmx_crm_custom.api_webhook.woo_order_webhook` |
| 4 | Cập nhật trạng thái CRM Deal (dùng ``deal_name`` từ bước 3) | `PUT` | `/api/resource/CRM Deal/<deal_name>` |
| 5 | Tra cứu lịch sử thiết bị & bảo hành theo SĐT | `GET` | `/api/method/dmx_crm_custom.api_a49.dmx_check_warranty?phone=...` |
| 6 | Truy vấn báo cáo CLV / ABC Costing | `POST` | `/api/method/frappe.desk.query_report.run` |

## Cách chạy nhanh

1. **Bằng Python:**
```bash
python docs/api_tests/test_apis.py --base http://localhost:8088 --host dmx.localhost
```

2. **Bằng Postman:** Import file `DMX_CRM_API_Tests.postman_collection.json`, chạy request `0. Đăng nhập` trước, sau đó chạy lần lượt các request `1` → `6` (request `3` tự lưu biến `deal_name` cho request `4`). Script Python mặc định tự dọn bản ghi test, thêm `--keep-data` để giữ lại.

3. **Ví dụ `curl` gọi Webhook WooCommerce giả lập:**
```bash
curl -X POST http://localhost:8088/api/method/dmx_crm_custom.api_webhook.woo_order_webhook \
  -H "Host: dmx.localhost" \
  -H "Content-Type: application/json" \
  -d '{"id":99001,"status":"processing","currency":"VND","total":"13490000","billing":{"first_name":"Trần Minh","last_name":"Quân","phone":"+84918222333","email":"tranminhquan@example.com","city":"TP. Hồ Chí Minh"},"line_items":[{"sku":"ML-PN-15HP","name":"Máy lạnh Panasonic Inverter 1.5 HP","quantity":1,"price":13490000,"total":"13490000"}]}'
```
Mọi request webhook đều được ghi log tại **Integration Request** (`/app/integration-request`).
