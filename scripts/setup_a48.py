"""
Script tự động cấu hình Tiêu chí A4.8 cho Frappe CRM + ERPNext (Nhóm 12 - Điện Máy Xanh):
1. Bổ sung 3 sản phẩm mới cho đủ 10 SKU trùng khớp WooCommerce.
2. Tạo Server Script API `dmx_wp_lead` nhận Lead từ WordPress Form.
3. Tạo Server Script API `dmx_woo_order` hứng Webhook `order.created` từ WooCommerce
   và tự động sinh Customer, Address, Sales Order (SO-WOO-...) và CRM Deal.
"""

import frappe

NEW_ITEMS = [
    {
        "item_code": "MLN-KR-10LOI",
        "item_name": "Máy lọc nước RO Karofi 10 lõi",
        "item_group": "Products",
        "stock_uom": "Nos",
        "rate": 6490000,
        "description": "Máy lọc nước RO Karofi 10 lõi, nhắc lịch thay lõi định kỳ 90 ngày.",
    },
    {
        "item_code": "NCKD-PL-6L2",
        "item_name": "Nồi chiên không dầu Philips 6.2 lít",
        "item_group": "Products",
        "stock_uom": "Nos",
        "rate": 3290000,
        "description": "Nồi chiên không dầu Philips 6.2 lít công nghệ Rapid Air.",
    },
    {
        "item_code": "ML-PN-15HP",
        "item_name": "Máy lạnh Panasonic Inverter 1.5 HP",
        "item_group": "Products",
        "stock_uom": "Nos",
        "rate": 13490000,
        "description": "Máy lạnh Panasonic Inverter 1.5 HP, nhắc vệ sinh định kỳ 180 ngày.",
    },
]

WP_LEAD_SCRIPT = """# Server Script API: dmx_wp_lead
# Nhận dữ liệu từ Lead Form WordPress và tạo CRM Lead (mỗi thông tin vào đúng trường, không nhét vào Bình luận)
data = frappe.form_dict

# Họ tên người Việt: lưu nguyên 1 ô first_name, không tách Họ/Tên
full_name = " ".join((data.get("full_name") or data.get("name") or "").split())
if not full_name:
    full_name = "Khách hàng Website"

# Chuẩn hóa SĐT Việt Nam: chỉ giữ chữ số, +84/84 -> 0
digits = ""
for ch in (data.get("phone") or ""):
    if ch.isdigit():
        digits = digits + ch
if digits.startswith("84") and len(digits) == 11:
    digits = "0" + digits[2:]
if len(digits) != 10 or not digits.startswith("0"):
    frappe.throw("Số điện thoại không hợp lệ. Vui lòng nhập 10 số, bắt đầu bằng 0.")

email = (data.get("email") or "").strip().lower()
product = (data.get("product_interest") or "").strip()
payment = (data.get("payment_method") or "").strip()
note = (data.get("note") or "").strip()

# Nguồn cố định (không nhận từ client để tránh tạo rác)
SOURCE = "Website WordPress"
if not frappe.db.exists("CRM Lead Source", SOURCE):
    src_doc = frappe.new_doc("CRM Lead Source")
    src_doc.source_name = SOURCE
    src_doc.insert(ignore_permissions=True)

lead_doc = frappe.new_doc("CRM Lead")
lead_doc.first_name = full_name
lead_doc.mobile_no = digits
if email:
    lead_doc.email = email
if lead_doc.meta.has_field("source"):
    lead_doc.source = SOURCE

# Trường nào chưa có trên site (chưa chạy setup_custom_fields / setup_lead_form) thì rơi về Bình luận
fallback = []

if product:
    if lead_doc.meta.has_field("custom_product_interest"):
        lead_doc.custom_product_interest = product
    else:
        fallback.append("Sản phẩm quan tâm: " + product)

if payment:
    p_low = payment.lower()
    if "trả góp" in p_low or "installment" in p_low or "tragop" in p_low:
        pay_value = "Trả góp 0% (Đối tác tài chính)"
    elif "chuyển khoản" in p_low or "transfer" in p_low or "qr" in p_low:
        pay_value = "Chuyển khoản / QR"
    elif "thẻ" in p_low or "card" in p_low or "credit" in p_low:
        pay_value = "Thẻ tín dụng"
    elif "b2b" in p_low or "công nợ" in p_low:
        pay_value = "Công nợ B2B"
    else:
        pay_value = "Tiền mặt (COD)"
    if lead_doc.meta.has_field("custom_payment_method"):
        lead_doc.custom_payment_method = pay_value
    else:
        fallback.append("Thanh toán dự kiến: " + payment)

if note:
    if lead_doc.meta.has_field("custom_customer_note"):
        lead_doc.custom_customer_note = note
    else:
        fallback.append("Ghi chú khách hàng: " + note)

if lead_doc.meta.has_field("custom_installation_survey"):
    n_low = note.lower()
    if "khảo sát" in n_low or "survey" in n_low:
        lead_doc.custom_installation_survey = "Cần khảo sát lắp đặt phức tạp"
    elif "lắp" in n_low or "install" in n_low or "ML-" in product or "MLN-" in product:
        lead_doc.custom_installation_survey = "Cần lắp đặt cơ bản"
    else:
        lead_doc.custom_installation_survey = "Không cần lắp đặt (Chỉ giao hàng)"
if lead_doc.meta.has_field("custom_vip_tier"):
    lead_doc.custom_vip_tier = "Khách mới"

lead_doc.insert(ignore_permissions=True)

if fallback:
    lead_doc.add_comment("Comment", "<br>".join(fallback))

frappe.response["message"] = {
    "status": "success",
    "lead_name": lead_doc.name,
    "full_name": full_name,
}
"""

WOO_ORDER_SCRIPT = """# Server Script API: dmx_woo_order
# Hứng Webhook order.created từ WooCommerce -> tự sinh Customer, Address, Sales Order & CRM Deal
payload = frappe.form_dict

# WooCommerce gửi ping kiểm tra khi bấm Lưu Webhook (chứa webhook_id, không có line_items)
if payload.get("webhook_id") and not payload.get("line_items"):
    frappe.response["message"] = {"status": "ping_ok", "webhook_id": payload.get("webhook_id")}
else:
    frappe.flags.ignore_permissions = True
    order_id = str(payload.get("id") or "TEST")
    billing = payload.get("billing") or {}
    first_name = (billing.get("first_name") or "").strip()
    last_name = (billing.get("last_name") or "").strip()
    customer_name = (first_name + " " + last_name).strip() or "Khách WooCommerce #" + order_id
    email = (billing.get("email") or "").strip()
    phone = (billing.get("phone") or "").strip()
    address_line = (billing.get("address_1") or "TP. Hồ Chí Minh").strip()
    city = (billing.get("city") or "TP. Hồ Chí Minh").strip()

    company = frappe.db.get_single_value("Global Defaults", "default_company") or frappe.db.get_value("Company", {}, "name")

    # 1. Tạo hoặc tìm Customer
    existing_customer = frappe.db.get_value("Customer", {"customer_name": customer_name}, "name")
    if existing_customer:
        cust_name = existing_customer
    else:
        cust = frappe.new_doc("Customer")
        cust.customer_name = customer_name
        cust.customer_type = "Individual"
        cust.customer_group = frappe.db.get_value("Customer Group", {"is_group": 0}, "name") or "Individual"
        cust.territory = frappe.db.get_value("Territory", {"is_group": 0}, "name") or "Vietnam"
        cust.insert(ignore_permissions=True)
        cust_name = cust.name

    # 2. Tạo Address giao hàng gắn với Customer
    addr = frappe.new_doc("Address")
    addr.address_title = customer_name
    addr.address_type = "Shipping"
    addr.address_line1 = address_line
    addr.city = city
    addr.country = "Vietnam"
    if email:
        addr.email_id = email
    if phone:
        addr.phone = phone
    addr.append("links", {"link_doctype": "Customer", "link_name": cust_name})
    addr.insert(ignore_permissions=True)

    # 3. Tạo Sales Order (mã tham chiếu SO-WOO-<order_id>)
    so_items = []
    total_val = 0
    for item in (payload.get("line_items") or []):
        sku = (item.get("sku") or "").strip()
        qty = float(item.get("quantity") or 1)
        rate = float(item.get("price") or 0)
        if sku and frappe.db.exists("Item", sku):
            so_items.append({
                "item_code": sku,
                "qty": qty,
                "rate": rate,
                "delivery_date": frappe.utils.add_days(frappe.utils.nowdate(), 2),
            })
            total_val = total_val + (qty * rate)

    so_name = None
    if so_items:
        so = frappe.new_doc("Sales Order")
        so.customer = cust_name
        so.company = company
        so.po_no = "SO-WOO-" + order_id
        so.transaction_date = frappe.utils.nowdate()
        so.delivery_date = frappe.utils.add_days(frappe.utils.nowdate(), 2)
        so.currency = "VND"
        for row in so_items:
            so.append("items", row)
        so.insert(ignore_permissions=True)
        so_name = so.name

    # 4. Tạo CRM Deal tự động trên Pipeline Điện Máy Xanh (luôn đủ organization, email, mobile_no, deal_owner)
    used_default = []
    deal_org = customer_name
    deal_email = email
    if not deal_email:
        deal_email = "chua-co-email@dienmayxanh.local"
        used_default.append("email")
    deal_phone = phone
    if not deal_phone:
        deal_phone = "0000000000"
        used_default.append("mobile_no")
    deal_owner = frappe.db.get_value("User", {"name": "manager.sales@dmx.vn", "enabled": 1}, "name") or "Administrator"
    if not frappe.db.exists("CRM Organization", deal_org):
        org_doc = frappe.new_doc("CRM Organization")
        org_doc.organization_name = deal_org
        org_doc.currency = "VND"
        org_doc.insert(ignore_permissions=True)
    if not frappe.db.exists("CRM Lead Source", "WooCommerce"):
        src_doc = frappe.new_doc("CRM Lead Source")
        src_doc.source_name = "WooCommerce"
        src_doc.insert(ignore_permissions=True)

    deal = frappe.new_doc("CRM Deal")
    deal.organization = deal_org
    deal.organization_name = deal_org
    deal.first_name = customer_name
    deal.lead_name = customer_name
    deal.email = deal_email
    deal.mobile_no = deal_phone
    deal.deal_owner = deal_owner
    deal.source = "WooCommerce"
    deal_amount = total_val or float(payload.get("total") or 0)
    deal.annual_revenue = deal_amount
    deal.expected_deal_value = deal_amount
    deal.expected_closure_date = frappe.utils.add_days(frappe.utils.nowdate(), 7)
    # CRM Deal lấy email/SĐT từ Contact chính -> phải gắn Contact đủ 2 trường
    deal_contact = None
    if email:
        deal_contact = frappe.db.get_value("Contact Email", {"email_id": email, "parenttype": "Contact"}, "parent")
    if not deal_contact:
        c_doc = frappe.new_doc("Contact")
        c_doc.first_name = customer_name
        c_doc.append("email_ids", {"email_id": deal_email, "is_primary": 1})
        c_doc.append("phone_nos", {"phone": deal_phone, "is_primary_mobile_no": 1})
        c_doc.insert(ignore_permissions=True)
        deal_contact = c_doc.name
    deal.append("contacts", {"contact": deal_contact, "is_primary": 1})
    deal.insert(ignore_permissions=True)
    deal_note = "Đơn hàng tự động từ WooCommerce: SO-WOO-" + order_id + (f" (Sales Order: {so_name})" if so_name else "")
    if used_default:
        deal_note = deal_note + " | Trường dùng giá trị mặc định: " + ", ".join(used_default)
    deal.add_comment("Comment", deal_note)

    frappe.response["message"] = {
        "status": "success",
        "woo_order_ref": "SO-WOO-" + order_id,
        "customer": cust_name,
        "address": addr.name,
        "sales_order": so_name,
        "crm_deal": deal.name,
    }
"""


def ensure_items():
    default_group = frappe.db.get_value("Item Group", {"is_group": 0}, "name") or "Products"
    price_list = "Standard Selling"
    for it in NEW_ITEMS:
        if not frappe.db.exists("Item", it["item_code"]):
            doc = frappe.new_doc("Item")
            doc.item_code = it["item_code"]
            doc.item_name = it["item_name"]
            doc.item_group = default_group
            doc.stock_uom = it["stock_uom"]
            doc.is_stock_item = 1
            doc.standard_rate = it["rate"]
            doc.description = it["description"]
            doc.insert(ignore_permissions=True)
            print(f"[OK] Đã tạo Item: {it['item_code']}")
        else:
            print(f"[SKIP] Item đã tồn tại: {it['item_code']}")

        if frappe.db.exists("Price List", price_list) and not frappe.db.exists(
            "Item Price", {"item_code": it["item_code"], "price_list": price_list}
        ):
            ip = frappe.new_doc("Item Price")
            ip.item_code = it["item_code"]
            ip.price_list = price_list
            ip.currency = "VND"
            ip.price_list_rate = it["rate"]
            ip.insert(ignore_permissions=True)
            print(f"[OK] Đã tạo Item Price: {it['item_code']} = {it['rate']} VND")


def upsert_server_script(name, api_method, script_code):
    if frappe.db.exists("Server Script", name):
        doc = frappe.get_doc("Server Script", name)
    else:
        doc = frappe.new_doc("Server Script")
        doc.name = name

    doc.script_type = "API"
    doc.api_method = api_method
    doc.allow_guest = 1
    doc.disabled = 0
    doc.script = script_code
    doc.save(ignore_permissions=True)
    print(f"[OK] Đã cài đặt Server Script API: /api/method/{api_method}")


def run_setup():
    ensure_items()
    upsert_server_script("DMX WordPress Lead Webhook", "dmx_wp_lead", WP_LEAD_SCRIPT)
    upsert_server_script("DMX WooCommerce Order Webhook", "dmx_woo_order", WOO_ORDER_SCRIPT)
    frappe.db.commit()
    print("=== HOÀN TẤT CẤU HÌNH A4.8 ===")
