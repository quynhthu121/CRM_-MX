# Quy tắc Giao diện (Microcopy & Closed-Set) — `dmx_crm_custom`

Tài liệu này khóa cứng toàn bộ **nhãn hiển thị (UI Label)**, **giá trị Database / API (`fieldname`, `options`, tham số query)** và **quy tắc microcopy** của hệ thống `dmx_crm_custom` để bất kỳ ai đọc thư mục hoặc code/thiết kế giao diện đều map đúng 1-1 với backend, không tự bịa option hay placeholder giả.

---

## 1. Quy tắc Chữ trên Giao diện (Chống văn AI)

1. **Phong cách microcopy**: Ngắn, gọn, thực dụng như phần mềm nội bộ doanh nghiệp Việt Nam (Odoo / Frappe / KiotViet).
2. **Không viết subtitle giải thích**: Tuyệt đối không đặt câu mô tả dài dưới tiêu đề card hoặc đầu trang.
3. **Độ dài tiêu đề & nút bấm**:
   - Tiêu đề mục: tối đa **4 chữ**.
   - Nút bấm: tối đa **3–4 chữ**, chỉ dùng cấu trúc **Động từ + Danh từ** (ví dụ: `Tạo đơn`, `Lưu lịch`, `Phân công`, `Hoàn tất`, `Đổi lịch hẹn`, `Gọi khách`).
4. **Badge trạng thái**: Tối đa **2–3 chữ** (ví dụ: `Chờ xử lý`, `Trễ hẹn`, `Khẩn cấp`, `Đã xong`). Không dùng từ quảng cáo (`Thông minh`, `Siêu tốc`, `Gemini Active`, `Rất nóng`).
5. **Thuật ngữ vận hành thật**: Dùng đúng `KTV`, `SĐT`, `COD`, `Serial`, `Kho xuất`, `Ghi chú`, `SL`.
6. **Dữ liệu mẫu**: Dùng số tiền lẻ thực tế (`8.990.000 ₫`, `14.450.000 ₫`), giờ thực tế (`08:15`, `14:20`), tin nhắn khách hàng tự nhiên, ngắn gọn.

---

## 2. Phân hệ 1: Điều phối đơn dịch vụ (`dmx-dispatch`)

Nguồn code:
- UI: `apps/dmx_crm_custom/dmx_crm_custom/dmx_crm_custom/page/dmx_dispatch/dmx_dispatch.js`
- API: `apps/dmx_crm_custom/dmx_crm_custom/api.py` (`get_filter_options`, `get_orders`)
- DocType: `DMX Service Order` (`dmx_service_order.json`) & `DMX Service Batch` (`dmx_service_batch.json`)

### 2.1. Tabs & Sub-routes
- **Tabs chính trên đầu trang (`tabs()`)**:
  - `Tổng quan CRM` (`v = "overview"`)
  - `Danh sách điều phối` (`v = "list"`, mặc định)
- **Các màn hình chi tiết mở từ đơn/đợt (`route()`)**:
  - `order`: Chi tiết đơn
  - `reschedule`: Đề xuất lịch mới
  - `assign`: Phân công thực hiện
  - `handover`: Theo dõi nhận hàng / bàn giao
  - `reconcile`: Đối soát thu tiền / COD
  - `aftersales`: Chăm sóc sau bán
  - `survey`: Khảo sát khách hàng

### 2.2. Thanh tìm kiếm & Bộ lọc (Closed-Set + Logic Backend)

| Tên bộ lọc trên UI | Tham số API (`get_orders`) | Mặc định | Danh sách Option Closed-Set | Logic lọc thực tế trong `api.py` / DB |
| :--- | :--- | :--- | :--- | :--- |
| Ô tìm kiếm | `search` | `""` | Placeholder: `"Tìm mã đơn, tên khách hoặc SĐT…"` | `o.order_code LIKE %q% OR o.customer_name LIKE %q% OR o.phone LIKE %q%` |
| **Trạng thái đơn** | `order_status` | `"Trạng thái đơn"` (`""`) | `["Đang mở", "Chờ đối soát", "Chờ điều phối", "Đang xử lý", "Đã chốt lịch", "Hoàn thành"]` *(từ `get_filter_options`)* | - `"Đang mở"` → `o.status NOT IN ('Hoàn thành', 'Đã đóng')`<br>- Các giá trị khác → `o.status = %(ost)s`<br>*(Lưu ý: `DMX Service Order.status` trong DB gồm `["Chờ điều phối", "Đang xử lý", "Đã chốt lịch", "Chờ đối soát", "Hoàn thành", "Đã đóng"]`)* |
| **Cửa hàng** | `store` | `"Cửa hàng"` (`""`) | Danh sách động `o.store` trong DB (ví dụ: `ĐMX 3 Tháng 2, Q.10`, `ĐMX Cộng Hòa, Tân Bình`, `ĐMX Lý Thường Kiệt`) | `o.store = %(store)s` |
| **Ngày hẹn** | `date_range` | `"Ngày hẹn"` (`""`) | `["Hôm nay", "Quá hạn", "7 ngày tới"]` | - `"Hôm nay"` → `o.nearest_at IS NOT NULL AND DATE(o.nearest_at) = today`<br>- `"Quá hạn"` → `o.nearest_at IS NOT NULL AND DATE(o.nearest_at) < today AND o.status NOT IN ('Hoàn thành', 'Đã đóng')`<br>- `"7 ngày tới"` → `o.nearest_at IS NOT NULL AND DATE(o.nearest_at) BETWEEN today AND today + 7 ngày` |
| **Hình thức** | `service_type` | `"Hình thức"` (`""`) | `["Nhận tại cửa hàng", "Chỉ giao tận nơi", "Giao kèm lắp", "Chỉ dịch vụ tại nhà"]` | `EXISTS (... tabDMX Service Batch b WHERE b.parent = o.name AND b.batch_type = %(st)s)` |
| **Trạng thái đợt** | `batch_status` | `"Trạng thái đợt"` (`""`) | `["Chờ chuẩn bị hàng", "Đang chuẩn bị", "Sẵn sàng để nhận", "Chờ chốt lịch", "Kỹ thuật hết khung giờ", "Đang điều phối", "Đã chốt lịch · Chờ phân công", "Đã phân công", "Hoàn tất", "Đã đóng yêu cầu"]` | `EXISTS (... tabDMX Service Batch b WHERE b.parent = o.name AND b.batch_status = %(bs)s)` |
| Nút phụ | *(Reset state)* | — | `Xóa lọc` | Xóa toàn bộ state lọc và gọi lại `loadRows()` |

### 2.3. Nút hành động có điều kiện (`batchActions`)

- **Luôn hiện ở cấp dòng đơn**: `Chi tiết` (`data-v="order"`)
- **Theo trạng thái từng đợt (`DMX Service Batch`)**:
  - `batch_status` thuộc `["Kỹ thuật hết khung giờ", "Chờ chốt lịch"]` → `Đổi lịch hẹn` (primary, `data-v="reschedule"`) + `Gọi khách` (`tel:`)
  - `batch_type === "Nhận tại cửa hàng"` và `batch_status` thuộc `["Chờ chuẩn bị hàng", "Đang chuẩn bị", "Sẵn sàng để nhận"]` → `Theo dõi nhận hàng` (primary, `data-v="handover"`)
  - `batch_status` thuộc `["Đã chốt lịch · Chờ phân công", "Đang điều phối"]` → `Gán nhân sự` (primary, `data-v="assign"`)
  - `batch_status === "Đã phân công"` → `Xem phân công` (`data-v="assign"`)
  - Các trạng thái còn lại → `Xem` (`data-v="order"`)

### 2.4. Modal `"Tạo đơn điều phối mới"` (`newOrder()`)

| Nhãn hiển thị (Label) | Fieldname API | Loại | Bắt buộc / Điều kiện | Closed-Set Options |
| :--- | :--- | :--- | :--- | :--- |
| `Khách hàng` | `customer_name` | Data | Bắt buộc | — |
| `Số điện thoại` | `phone` | Data | Bắt buộc | — |
| `Cửa hàng phụ trách` | `store` | Select | Bắt buộc | Danh sách `stores` từ `get_filter_options` |
| `Hình thức phục vụ` | `batch_type` | Select | Bắt buộc, mặc định `Nhận tại cửa hàng` | `["Nhận tại cửa hàng", "Chỉ giao tận nơi", "Giao kèm lắp", "Chỉ dịch vụ tại nhà"]` |
| `Lịch khách yêu cầu` | `requested_at` | Datetime | Tùy chọn | — |
| `Thiết bị / Sản phẩm` | `items_desc` | Small Text | Bắt buộc | — |
| `Địa chỉ giao / lắp đặt` | `address` | Small Text | Chỉ hiện khi `batch_type != 'Nhận tại cửa hàng'` | — |
| Nút Submit | — | Primary | — | `Tạo đơn` |

---

## 3. Phân hệ 2: Tương tác Mạng xã hội (`DMX Social Interaction`)

Nguồn code: `apps/dmx_crm_custom/dmx_crm_custom/dmx_crm_custom/doctype/dmx_social_interaction/dmx_social_interaction.json`

| Nhãn / Thành phần UI | Field DB (`fieldname`) | Bắt buộc / Mặc định | Closed-Set Options (1-1 DB) |
| :--- | :--- | :--- | :--- |
| Kênh tương tác | `channel` | Bắt buộc | `["Zalo OA", "Facebook Fanpage", "TikTok", "Instagram"]` |
| Trạng thái | `status` | Bắt buộc, mặc định `Mới` | `["Mới", "Đang xử lý", "Đã giải quyết"]` |
| Mức độ | `urgency` | Bắt buộc, mặc định `Bình thường` | `["Bình thường", "Khẩn cấp"]` |

---

## 4. Phân hệ 3: Quy tắc Tự động hóa (`DMX Automation Rule` & `DMX Automation Action`)

Nguồn code:
- `apps/dmx_crm_custom/dmx_crm_custom/dmx_crm_custom/doctype/dmx_automation_rule/dmx_automation_rule.json`
- `apps/dmx_crm_custom/dmx_crm_custom/dmx_crm_custom/doctype/dmx_automation_action/dmx_automation_action.json`

| Nhãn / Thành phần UI | Field DB (`fieldname`) | Bắt buộc / Mặc định | Closed-Set Options (1-1 DB) |
| :--- | :--- | :--- | :--- |
| Đối tượng áp dụng | `target_doctype` | Bắt buộc, mặc định `CRM Deal` | `["CRM Lead", "CRM Deal"]` |
| Điều kiện kích hoạt | `trigger_type` | Bắt buộc, mặc định `On create` | `["On create", "On create and edit", "Stage is set to", "After creation", "After last update", "Based on date field", "On webhook"]` |
| Toán tử lọc | `filter_operator` | Mặc định `contains` | `["contains", "equals", "not equals", ">=", "<=", "in", "is set"]` |
| Loại hành động | `action_type` | Bắt buộc | `["Update Record", "Create Activity", "Send Message", "Add Followers", "Create Record", "Send Webhook Notification"]` |
| Loại hoạt động | `activity_type` | Mặc định `Call` *(hiện khi `action_type == 'Create Activity'`)* | `["Call", "To-Do", "Meeting"]` |

---

## 5. Phân hệ 4: Nhân viên ảo AI Agent (`DMX AI Agent Log` & `api_ai_agent.py`)

Nguồn code: `DMX AI Agent Log` DocType, `dmx_ai_agent_log_list.js`, `api_ai_agent.py`

| Thành phần UI | Field DB / Action | Bắt buộc / Ngữ cảnh | Closed-Set Values |
| :--- | :--- | :--- | :--- |
| Vai trò AI | `agent_role` | Bắt buộc | `["DMX Sales Copilot (Tư vấn & Chấm điểm)", "DMX Pipeline Auditor (Kiểm toán Pipeline & SLA)"]` |
| Đối tượng tham chiếu | `reference_doctype` | Tùy chọn | `["", "CRM Lead", "CRM Deal"]` |
| Nút ở List View Log | — | `dmx_ai_agent_log_list.js` | `Chạy AI Kiểm toán Pipeline & SLA` |
| Nút trên Form Lead/Deal | — | Form `CRM Lead` / `CRM Deal` | `Trợ lý AI Tư vấn & Chấm điểm` |
| Nút lưu hành động AI | `apply_actions: 1` | Modal kết quả Copilot | `Lưu Kịch bản & Tạo Lịch gọi` |
