# Giai đoạn 0 – Báo cáo Khảo sát Hiện trạng Hệ thống (CHỈ ĐỌC)

- **Site:** `dmx.localhost`
- **Ngày khảo sát:** `2026-12-01`
- **Script khảo sát:** [00_survey.py](file:///c:/Users/ASUS/Documents/UIT/CRM_-MX/scripts/seed_ext/00_survey.py) (read-only, dữ liệu gốc: [00_survey_raw.json](file:///c:/Users/ASUS/Documents/UIT/CRM_-MX/docs/dataset_ext/00_survey_raw.json))
- **Ghi chú quan trọng:** Chưa ghi hoặc sửa bất kỳ bản ghi nào trong DB.

---

## 1. Số lượng bản ghi hiện có theo DocType

| Nhóm | DocType | Số lượng hiện có | Ghi chú |
|---|---|---:|---|
| CRM | `CRM Lead` | 108 | |
| CRM | `CRM Deal` | 53 | |
| CRM | `CRM Organization` | 41 | |
| CRM | `Contact` | 75 | |
| CRM | `CRM Call Log` | 35 | |
| CRM | `FCRM Note` / `CRM Task` | 0 / 0 | |
| Bán hàng | `Customer` | 35 | |
| Bán hàng | `Item` / `Item Price` | 45 / 45 | Đều thuộc `Standard Selling` |
| Bán hàng | `Quotation` | 33 | |
| Bán hàng | `Sales Order` | 25 | |
| Bán hàng | `Delivery Note` | 0 | |
| Bán hàng | `Sales Invoice` | 20 | 20/20 đều `docstatus = 1`, `is_return = 0` |
| Bán hàng | `Payment Entry` | 0 | |
| Bán hàng | `Mode of Payment` | 5 | `Cash`, `Cheque`, `Credit Card`, `Wire Transfer`, `Bank Draft` (chỉ `Cash` có account `Cash - DMX`) |
| Kho & Serial | `Warehouse` | 5 | `All Warehouses - DMX` (group), `Stores - DMX`, `Finished Goods - DMX`, `Goods In Transit - DMX`, `Work In Progress - DMX` |
| Kho & Serial | `Stock Entry` / `Serial No` | 0 / 0 | |
| Hậu mãi | `Issue` / `Issue Type` | 0 / 0 | Chưa chạy `seed_aftersales_data.py` trên DB hiện tại |
| Hậu mãi | `Warranty Claim` | 0 | |
| Hậu mãi | `Service Level Agreement` / `CRM SLA` | 0 / 0 | |
| SRM & KM | `Supplier` / `Supplier Group` | 0 / 8 | Chưa có nhà cung cấp nào |
| SRM & KM | `Product Bundle` / `Pricing Rule` / `Coupon Code` | 0 / 0 / 0 | |
| Chi phí & HĐ | `Timesheet` | 50 | `Activity Type`: 9 (đủ 4 loại DMX có `costing_rate`) |
| Chi phí & HĐ | `Communication` / `ToDo` / `Note` | 0 / 161 / 0 | |
| App DMX | `DMX Service Order` | 6 | `ORD-2026-8801..8806` |
| App DMX | `DMX Service Resource` / `DMX Service Survey` | 11 / 1 | |
| App DMX | `DMX Customer Appliance` / `DMX Social Interaction` | 0 / 0 | |
| Email | `Email Queue` | **0** | **Mốc nền so sánh sau seed** |

### Danh mục chuẩn đang có trong DB
- **Company:** `Công ty CP Thế Giới Di Động - Điện Máy Xanh` (abbr `DMX`, `VND`, `Debtors - DMX`, `Sales - DMX`).
- **CRM Lead Status (5):** `Mới`, `Đã liên hệ`, `Đang chăm sóc`, `Qualified`, `Không tiềm năng`.
- **CRM Deal Status (6):** `Tiếp nhận nhu cầu` → `Tư vấn sản phẩm` → `Gửi báo giá` → `Chốt đơn & Giao lắp` → `Hoàn tất` / `Thất bại`.
- **CRM Lead Source (8):** `Website Điện Máy Xanh`, `Zalo OA`, `Tổng đài 1800.1061`, `Cửa hàng trực tiếp`, `Khách hàng giới thiệu`, `Facebook Fanpage`, `Shopee`, `Bảo dưỡng`.
- **CRM Lost Reason (6):** `Chính sách trả góp không phù hợp`, `Giá cao hơn đối thủ (Nguyễn Kim/Chợ Lớn)`, `Hết hàng/Không có sẵn model`, `Khách thay đổi nhu cầu`, `Không liên lạc được khách`, `Thời gian giao lắp chậm`.
- **CRM Territory (3):** `TP. Hồ Chí Minh`, `Hà Nội`, `Đà Nẵng`.
- **Customer Group DMX (4):** `Khách lẻ`, `Khách VIP`, `Doanh nghiệp B2B`, `Khách nhạy giá`.
- **Item Group DMX (2):** `Điện tử - Điện máy`, `Gia dụng` (cùng nhóm chuẩn ERPNext `Services`, `Consumable`, `Products`…).
- **Sales Person (4 cá nhân + 2 nhóm):** `Đinh Thị Quỳnh Thư`, `Nguyễn Ngô Gia Hân`, `Nguyễn Châu Hoàng Phương`, `Thạch Thanh Thủy`.
- **Kiểm tra trùng SĐT dải `0900000001`–`0900000199`:** **0 trùng lặp** trên `Customer`, `CRM Lead`, `Contact`.

### Người dùng (`User`, `enabled = 1`) – PHÁT HIỆN QUAN TRỌNG
DB hiện tại **chỉ có 6 user đang bật**, **chưa có** nhóm user `@dmx.vn` (`admin.dmx@dmx.vn`, `manager.sales@dmx.vn`, `cskh01..02@dmx.vn`, `marketing01@dmx.vn`, `sales01..04@dmx.vn`, `24521756@gm.uit.edu.vn`):

| User (`name`) | Họ tên | Loại | Số Role |
|---|---|---|---:|
| `Administrator` | Administrator | System User | 47 |
| `Guest` | Guest | Website User | 1 |
| `quynhthu3677@gmail.com` | Đinh Thị Quỳnh Thư | System User | 44 |
| `nnghan23@gmail.com` | Nguyễn Ngô Gia Hân | System User | 5 |
| `nchphuong06@gmail.com` | Nguyễn Châu Hoàng Phương | System User | 3 |
| `thachthanhthuy287@gmail.com` | Thạch Thanh Thủy | System User | 3 |

*(Nguyên nhân: DB hiện tại của container có vẻ đang ở bản trước khi chạy `scripts/setup_phase2.sh` / `part0_secure.py` / `seed_part2_data.py` / `seed_aftersales_data.py`.)*

---

## 2. Metadata thực tế các DocType chính

| DocType | Submittable | Trường bắt buộc (`reqd = 1`) | Custom Field đang có |
|---|---:|---|---|
| `CRM Lead` | 0 | `first_name`, `status` | `custom_product_interest`, `custom_payment_method`, `custom_installation_survey`, `custom_vip_tier`, `custom_customer_note` |
| `CRM Deal` | 0 | `status`, `expected_deal_value`, `expected_closure_date` | `custom_product_interest`, `custom_payment_method`, `custom_installation_survey`, `custom_vip_tier`, `erpnext_customer` *(chưa có `custom_sales_team`)* |
| `CRM Contacts` (child `contacts` của Deal) | 0 | *(không)* | `contact`, `full_name`, `email`, `mobile_no`, `is_primary` |
| `Quotation` | 1 | `naming_series`, `quotation_to`, `transaction_date`, `order_type`, `company`, `currency`, `conversion_rate`, `selling_price_list`, `price_list_currency`, `plc_conversion_rate`, `items`, `status` | `crm_deal` (Data) |
| `Sales Order` | 1 | `naming_series`, `customer`, `order_type`, `transaction_date`, `company`, `currency`, `conversion_rate`, `selling_price_list`, `price_list_currency`, `plc_conversion_rate`, `items`, `status` | *(trống)* |
| `Sales Invoice` | 1 | `naming_series`, `company`, `posting_date`, `currency`, `conversion_rate`, `selling_price_list`, `price_list_currency`, `plc_conversion_rate`, `items`, `base_net_total`, `base_grand_total`, `grand_total`, `debit_to` | *(trống)* |
| `Payment Entry` | 1 | `naming_series`, `payment_type`, `posting_date`, `company`, `paid_from`, `paid_from_account_currency`, `paid_to`, `paid_to_account_currency`, `paid_amount`, `source_exchange_rate`, `base_paid_amount`, `received_amount`, `target_exchange_rate`, `base_received_amount` | `custom_remarks` |
| `Issue` | 0 | `subject` | *(trống)* |
| `Warranty Claim` | 0 | `naming_series`, `status`, `complaint_date`, `customer`, `complaint`, `company` | *(trống)* |
| `Serial No` | 0 | `serial_no`, `item_code`, `company` | *(trống)* |
| `Stock Entry` | 1 | `naming_series`, `stock_entry_type`, `company`, `items` | *(trống)* |
| `Timesheet` | 1 | `naming_series`, `time_logs` | *(trống)* |
| `DMX Service Order` | 0 | `customer_name`, `phone`, `store` | *(23 field)* |
| `DMX Customer Appliance` | 0 | `customer`, `item_code`, `purchase_date`, `maintenance_cycle`, `next_due_date`, `reminder_status` | *(16 field)* |
| `DMX Social Interaction` | 0 | `channel`, `interaction_time`, `status`, `urgency`, `message_content` | *(10 field)* |

- Options hiện có của `custom_payment_method` (giữ nguyên, không sửa): `Tiền mặt (COD)`, `Chuyển khoản / QR`, `Thẻ tín dụng`, `Trả góp 0% (Đối tác tài chính)`, `Công nợ B2B`.

---

## 3. Kiểm tra An toàn Email & Scheduler

| Hạng mục | Giá trị thực tế | Trạng thái |
|---|---|---|
| `site_config.mute_emails` | `1` | Đạt |
| `Email Account`: `Điện Máy Xanh CSKH` (`quynhthu3677@gmail.com`) | `enable_incoming = 0`, **`enable_outgoing = 1`**, `default_outgoing = 1` | **CẢNH BÁO – cần đặt `enable_outgoing = 0` trước khi seed** |
| `pause_scheduler` / `scheduler_inactive` | `None` / **`False` (đang bật)** | **CẢNH BÁO – nên tạm dừng scheduler trước khi seed** |
| `Email Queue` (mốc nền) | **0** | Đạt |

---

## 4. Selling Settings, Stock Settings & Print Format

- **Selling Settings:** `allow_negative_rates_for_items = 0`, `selling_price_list = Standard Selling`, `so_required = No`, `dn_required = No`.
  - Để dùng dòng sản phẩm giá âm (`Trừ giá trị thu cũ`) trên `Quotation` / `Sales Order` / `Sales Invoice`, cần bật `allow_negative_rates_for_items = 1` **hoặc** dùng trường chuẩn `discount_amount` (Additional Discount).
- **Stock Settings:** `allow_negative_stock = 0`, `default_warehouse = Stores - DMX`, `valuation_method = FIFO`.
- **Print Format:** Cả `Báo giá Điện Máy Xanh` (`Quotation`) và `Hóa đơn Điện Máy Xanh` (`Sales Invoice`) đều tồn tại (`disabled = 0`, `custom_format = 1`) và hiển thị trực tiếp `row.rate`, `row.amount` (hiển thị đẹp cả số âm `-4.500.000`) lẫn `doc.discount_amount` (dòng `Khuyến mãi`).

---

## 5. Kết quả nền `scripts/verify_crm_system.py`

Chạy nguyên trạng trên DB hiện tại → **2/10 PASS trước khi dừng tại P3 (HTTP 500)**:
- `[FAIL] P0`: `mute_emails=1, outgoing_accounts=1` (Email Account đang bật outgoing)
- `[FAIL] P0`: `enabled_gmail_users=4` (4 user Gmail cũ vẫn đang bật)
- `[FAIL] P1`: `Assignment Rule = 0`, `CRM_SLA = 0`, `ERP_SLA = 0`
- `[PASS] P1`: `CRM Lost Reason = 6`, `Print Format Báo giá & Hóa đơn DMX = True`
- `[FAIL] P2`: `Lead=108, Deal=53 (<60), Org=41 (<45), Item=45, Note=0, Task=0`; `lead_bad=8`, `item_bad=45`; `lead_months=1`
- `[FAIL] P3`: `active_old_scripts=2`; Webhook WooCommerce trả `HTTP 500`

*(Đây là dấu hiệu rõ ràng DB hiện tại chưa chạy bộ `setup_phase2.sh` / hoặc chưa restore bản backup sau Phase 2.)*

---

## 6. Bảng Gap & Đề xuất Tên Cuối Cùng

| Thành phần | Hiện trạng | Hành động đề xuất (Additive) | Tên / Quy ước đề xuất |
|---|---|---|---|
| **Marker Custom Fields** | Chưa có | Tạo trên các DocType chạm tới (`CRM Lead`, `CRM Deal`, `Customer`, `Quotation`, `Sales Order`, `Delivery Note`, `Sales Invoice`, `Payment Entry`, `Stock Entry`, `Serial No`, `Issue`, `Warranty Claim`, `Timesheet`, `DMX Service Order`, `DMX Customer Appliance`, `DMX Social Interaction`) | `dmx_case_id` (Data, read-only, search_index), `dmx_seed_batch` (Data, read-only, search_index, giá trị `EXT-2026-12`); fallback `[EXT-<CASE>]` ở subject/remarks/`po_no`/Comment |
| **Items / SKU mới** | Đã có 45 SKU điện máy + 5 dịch vụ (`DV-LAPDAT`, `DV-VESINH-ML`, `DV-THAYLOI-LN`, `DV-KHAOSAT`, `DV-BAOHANH`) | Tái sử dụng 45 SKU cũ; chỉ thêm SKU thiếu cho điện thoại/laptop/phụ kiện/vật tư/dịch vụ mới + `Item Price` (`Standard Selling`) | `EXT-IP16-128`, `EXT-IP13-OLD`, `EXT-SS-A55`, `EXT-LT-ASUS15`, `EXT-PK-GIATREO`, `EXT-PK-LOATHANH`, `EXT-PK-OCAM`, `EXT-PK-OPLUNG`, `EXT-PK-CUONGLUC`, `EXT-PK-SACDP`, `EXT-PK-ONGTHOAT`, `EXT-VT-ONGDONG`, `EXT-VT-DAYDIEN`, `EXT-VT-CB`, `EXT-VT-GIADO`, `EXT-DV-BHMR12`, `EXT-DV-BH1D1`, `EXT-DV-BHRV6`, `EXT-DV-BHRV12`, `EXT-DV-VSMG`, `EXT-DV-LAPML`, `EXT-DV-TREOTV`, `EXT-DV-THAODO`, `EXT-DV-THUGOM`, `EXT-TI-TRU-GIA`, `EXT-TI-VOUCHER` |
| **Warehouse** | Đã có `Stores - DMX` (hàng mới) | Tạo thêm 3 kho chuyên biệt | `Kho máy cũ - tân trang - DMX`, `Kho thu hồi - tái chế - DMX`, `Kho bảo hành - chờ hãng - DMX` |
| **CRM Lost Reason** | Đã có 6 lý do cũ | Giữ nguyên 6 lý do cũ; thêm 6 lý do mới | `Hồ sơ trả góp không được duyệt`, `Giá thu cũ thấp / không đồng ý`, `Máy cũ không đủ điều kiện thu`, `Khách từ chối báo giá trade-in`, `Khách hủy sau khi được duyệt`, `Khách chọn nơi bán khác` |
| **Issue Type** | Đang có 0 | Tạo đủ 3 loại nền + 7 loại mới | `Lỗi lắp đặt`, `Giao sai mẫu`, `Lỗi sản phẩm` + `Bảo hành`, `Đổi trả`, `Dịch vụ & thái độ`, `Trả góp / Tài chính`, `Giao hàng trễ`, `Giá & khuyến mãi`, `Bồi thường thiệt hại` |
| **Mode of Payment** | Có 5 bản ghi chuẩn (chỉ `Cash` có account) | Thêm các Mode of Payment cho ĐMX & trả góp (gắn account ngân hàng/tiền mặt DMX) | `Tiền mặt (DMX)`, `Chuyển khoản / QR`, `Thẻ tín dụng / POS`, `Trả góp – Home Credit`, `Trả góp – Kredivo`, `Trả góp – Thẻ tín dụng`, `Ví trả sau – MWG Paylater`, `Ví trả sau – MoMo` |
| **SRM (Supplier Group & Supplier)** | `Supplier = 0` | Tạo 4 Supplier Group + ~15 Supplier | Groups: `Đối tác tài chính`, `Hãng & Trung tâm bảo hành`, `Đối tác tái chế thu cũ`, `Nhà cung cấp phụ kiện – vật tư` |
| **7 DocType mới trong `dmx_crm_custom`** | Chưa có | Tạo mới (không dùng child table) + `bench migrate` | `DMX Installment Plan`, `DMX Installment Application`, `DMX Trade-in Price Table`, `DMX Trade-in Appraisal`, `DMX Return Request`, `DMX Cross-sell Rule`, `DMX Cross-sell Offer` |
| **Selling Settings** | `allow_negative_rates_for_items = 0` | Chờ duyệt bật `= 1` hoặc dùng `Additional Discount` | Đề xuất: bật `allow_negative_rates_for_items = 1` để khớp BPMN Trade-in (dòng `Trừ giá trị thu cũ` âm) |
| **SLA cho Issue** | Đang có 0 | Tạo `Service Level Agreement` chuẩn ERPNext nếu khả dụng, đồng thời lưu hạn SLA trên `DMX Return Request` | `DMX SLA Khiếu nại - Bảo hành` |

---

## 7. Các câu hỏi cần bạn chốt trước khi sang Giai đoạn 1

1. **Trạng thái DB hiện tại & danh sách User phân công:**
   - Hiện tại DB chỉ có 4 user Gmail cũ (`quynhthu3677@gmail.com`, `nnghan23@gmail.com`, `nchphuong06@gmail.com`, `thachthanhthuy287@gmail.com`) và **chưa có** các user `@dmx.vn` (`sales01..04`, `cskh01..02`, `manager.sales`, `admin.dmx`), đồng thời `Email Account` đang bật `enable_outgoing = 1`, `scheduler` chưa tắt, và `verify_crm_system.py` đang FAIL nền.
   - Bạn muốn:
     - **(A – Khuyến nghị)** Bạn tự restore bản backup đã chạy Phase 2 / hoặc cho phép mình chạy `scripts/setup_phase2.sh` (hoặc `part0_secure.py`) trước để có đủ user `@dmx.vn`, tắt `enable_outgoing = 0`, tắt scheduler rồi mới vào Giai đoạn 1?
     - **(B)** Giữ nguyên DB hiện tại, cho phép mình chỉ tắt `enable_outgoing = 0` + `pause_scheduler = 1` và phân công toàn bộ dataset mở rộng cho 4 user đang bật hiện có (`quynhthu3677@gmail.com`, `nnghan23@gmail.com`, `nchphuong06@gmail.com`, `thachthanhthuy287@gmail.com`)?
2. **Dòng "Trừ giá trị thu cũ" trên Quotation/SO/SI:**
   - Cho phép bật `Selling Settings.allow_negative_rates_for_items = 1` để hiển thị dòng `EXT-TI-TRU-GIA` giá âm đúng theo BPMN Trade-in, hay giữ `= 0` và dùng trường `Additional Discount`?
3. **Số tổng đài dùng thống nhất trong dataset:**
   - Dùng `1800.1061` (đồng bộ với toàn bộ tài liệu dự án & Print Format hiện có) hay `1800.1063` cho riêng nhánh khiếu nại?
4. **Chốt các giá trị `[Giả định]`:**
   - Bạn đồng ý giữ nguyên bộ giá trị `[Giả định]` trong prompt (hạng A/B/C/D hệ số 1,00 / 0,85 / 0,65 / 0,25; ngưỡng quản lý duyệt > 5 triệu thu cũ hoặc > 2 triệu trợ giá; trả trước 0–40%, lãi có phí 1,2–2,5%/tháng, hiệu lực hồ sơ 7 ngày; SLA khiếu nại 24h/3d/7d/15d; chặn bán chéo 90 ngày; pin laptop 85% / 400 chu kỳ; thu gom tái chế áp dụng TP.HCM) không?
