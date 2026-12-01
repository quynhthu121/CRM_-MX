"""
Module dùng chung cho bộ dataset mở rộng 4 quy trình Điện Máy Xanh (EXT-2026-12).
Cung cấp hằng số, marker idempotent, helper tạo bản ghi chuẩn (Lead, Deal, Quotation,
Sales Order, Delivery Note, Sales Invoice, Payment Entry, Stock Entry, Serial No,
Timesheet, Communication, ToDo, DMX Service Order qua API thật).
"""
import csv
import os
from datetime import datetime, timedelta

import frappe
from frappe.custom.doctype.custom_field.custom_field import create_custom_fields
from frappe.utils import add_days, flt, getdate

BATCH_ID = "EXT-2026-12"
COMPANY = "Công ty CP Thế Giới Di Động - Điện Máy Xanh"
ABBR = "DMX"
PRICE_LIST = "Standard Selling"
CURRENCY = "VND"
HOTLINE = "1800.1061"
REF_TODAY = "2026-12-01"

REPO_DIR = os.environ.get("REPO_DIR", "/workspace")
CSV_EXT_DIR = os.path.join(REPO_DIR, "data", "csv_ext")

WH_MAIN = f"Stores - {ABBR}"
WH_REFURB = f"Kho máy cũ - tân trang - {ABBR}"
WH_RECYCLE = f"Kho thu hồi - tái chế - {ABBR}"
WH_WARRANTY = f"Kho bảo hành - chờ hãng - {ABBR}"

SALES_USERS = ["sales01@dmx.vn", "sales02@dmx.vn", "sales03@dmx.vn", "sales04@dmx.vn"]
CSKH_USERS = ["cskh01@dmx.vn", "cskh02@dmx.vn"]
MANAGER_USER = "manager.sales@dmx.vn"
ADMIN_USER = "admin.dmx@dmx.vn"
MARKETING_USER = "marketing01@dmx.vn"
UIT_USER = "24521756@gm.uit.edu.vn"

OWNER_TEAM = {
    "sales01@dmx.vn": "Đội Kinh doanh Online",
    "sales02@dmx.vn": "Đội Kinh doanh Online",
    "sales03@dmx.vn": "Đội Kinh doanh Cửa hàng",
    "sales04@dmx.vn": "Đội Kinh doanh Cửa hàng",
    "manager.sales@dmx.vn": "Đội Kinh doanh Cửa hàng",
    "cskh01@dmx.vn": "Đội CSKH & Bảo hành",
    "cskh02@dmx.vn": "Đội CSKH & Bảo hành",
    "marketing01@dmx.vn": "Đội Marketing",
    "admin.dmx@dmx.vn": "Đội Kinh doanh Cửa hàng",
    "24521756@gm.uit.edu.vn": "Đội CSKH & Bảo hành",
}

MARKER_DOCTYPES = [
    "CRM Lead",
    "CRM Deal",
    "CRM Organization",
    "Customer",
    "Contact",
    "Item",
    "Quotation",
    "Sales Order",
    "Delivery Note",
    "Sales Invoice",
    "Payment Entry",
    "Stock Entry",
    "Serial No",
    "Issue",
    "Warranty Claim",
    "Timesheet",
    "Communication",
    "ToDo",
    "Note",
    "Supplier",
    "Product Bundle",
    "Pricing Rule",
    "Coupon Code",
    "DMX Service Order",
    "DMX Customer Appliance",
    "DMX Social Interaction",
    "Journal Entry",
]

DMX_NEW_DOCTYPES = [
    "DMX Installment Plan",
    "DMX Installment Application",
    "DMX Trade-in Price Table",
    "DMX Trade-in Appraisal",
    "DMX Return Request",
    "DMX Cross-sell Rule",
    "DMX Cross-sell Offer",
]


def log(prefix, msg):
    print(f"[{prefix}] {msg}", flush=True)


def init_frappe(site="dmx.localhost"):
    os.chdir("/home/frappe/frappe-bench/sites")
    frappe.init(site=site, sites_path=".")
    frappe.connect()
    frappe.set_user("Administrator")
    frappe.flags.mute_emails = True
    frappe.flags.ignore_permissions = True
    # Chặn hoàn toàn việc xếp hàng vào Email Queue khi seed dữ liệu kiểm thử
    frappe.sendmail = lambda *args, **kwargs: None


def ensure_marker_fields():
    """Tạo cặp Custom Field marker dmx_case_id & dmx_seed_batch trên các DocType chuẩn (idempotent)."""
    cf_map = {}
    for dt in MARKER_DOCTYPES:
        if not frappe.db.exists("DocType", dt):
            continue
        meta = frappe.get_meta(dt)
        fields = []
        if not meta.has_field("dmx_case_id"):
            fields.append({
                "fieldname": "dmx_case_id",
                "label": "Mã case ĐMX",
                "fieldtype": "Data",
                "read_only": 1,
                "search_index": 1,
                "no_copy": 1,
            })
        if not meta.has_field("dmx_seed_batch"):
            fields.append({
                "fieldname": "dmx_seed_batch",
                "label": "Mã lô dữ liệu ĐMX",
                "fieldtype": "Data",
                "read_only": 1,
                "search_index": 1,
                "no_copy": 1,
            })
        if fields:
            cf_map[dt] = fields
    if cf_map:
        create_custom_fields(cf_map, update=False)
        frappe.db.commit()
    return len(cf_map)


def set_marker(doctype, name, case_id, batch_id=BATCH_ID):
    meta = frappe.get_meta(doctype)
    vals = {}
    if meta.has_field("dmx_case_id"):
        vals["dmx_case_id"] = case_id
    if meta.has_field("dmx_seed_batch"):
        vals["dmx_seed_batch"] = batch_id
    if vals:
        frappe.db.set_value(doctype, name, vals, update_modified=False)


def set_creation(doctype, name, dt_str):
    if dt_str:
        if len(str(dt_str)) == 10:
            dt_str = f"{dt_str} 09:30:00"
        frappe.db.set_value(doctype, name, "creation", dt_str, update_modified=False)


def find_existing(doctype, case_id, extra_filters=None):
    filters = {"dmx_seed_batch": BATCH_ID, "dmx_case_id": case_id}
    if extra_filters:
        filters.update(extra_filters)
    return frappe.db.get_value(doctype, filters, "name")


def pick_user(preferred, fallback="sales01@dmx.vn"):
    if preferred and frappe.db.exists("User", {"name": preferred, "enabled": 1}):
        return preferred
    if fallback and frappe.db.exists("User", {"name": fallback, "enabled": 1}):
        return fallback
    return "Administrator"


def get_item_rate(item_code):
    rate = frappe.db.get_value("Item Price", {"item_code": item_code, "price_list": PRICE_LIST}, "price_list_rate")
    if rate is None:
        rate = frappe.db.get_value("Item", item_code, "standard_rate") or 0
    return flt(rate)


def load_customers_csv():
    path = os.path.join(CSV_EXT_DIR, "customers_ext.csv")
    with open(path, "r", encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def get_customer_by_code(code):
    rows = load_customers_csv()
    for r in rows:
        if r["cust_code"] == code:
            return r
    raise KeyError(f"Không tìm thấy khách {code} trong customers_ext.csv")


def get_mop_account(mode_of_payment):
    acct = frappe.db.get_value(
        "Mode of Payment Account",
        {"parent": mode_of_payment, "company": COMPANY},
        "default_account",
    )
    if acct:
        return acct
    if "Tiền mặt" in mode_of_payment or mode_of_payment == "Cash":
        return f"Cash - {ABBR}"
    bank = frappe.db.get_value("Account", {"company": COMPANY, "account_type": "Bank", "is_group": 0}, "name")
    return bank or f"Cash - {ABBR}"


def ensure_org_and_contact(cust_info):
    from dmx_crm_custom.api_a49 import ensure_crm_org_and_contact

    cname = cust_info["customer_name"]
    org_name = cust_info.get("org_name") or f"Gia đình {cname}"
    phone = cust_info["mobile_no"]
    email = cust_info["email_id"]
    territory = cust_info.get("territory") or "TP. Hồ Chí Minh"
    resolved_org, contact_name, email, phone = ensure_crm_org_and_contact(
        cname, phone=phone, email=email, territory=territory, org_name=org_name
    )
    return resolved_org, contact_name, email, phone


def create_lead(
    case_id,
    cust_info,
    source="Cửa hàng trực tiếp",
    status="Qualified",
    owner="sales01@dmx.vn",
    dt_str="2026-10-15 09:00:00",
    annual_revenue=15000000,
    product_interest="Tư vấn sản phẩm Điện Máy Xanh",
    payment_method="Tiền mặt (COD)",
    lost_reason=None,
    tag="",
):
    marker_id = f"{case_id}:{tag}" if tag else case_id
    existing = find_existing("CRM Lead", marker_id)
    if existing:
        return existing, False

    owner = pick_user(owner)
    cname = cust_info["customer_name"]
    parts = cname.strip().split()
    first_name = parts[-1] if parts else cname
    last_name = " ".join(parts[:-1]) if len(parts) > 1 else ""
    org_name = cust_info.get("org_name") or f"Gia đình {cname}"
    territory = cust_info.get("territory") or "TP. Hồ Chí Minh"
    if not frappe.db.exists("CRM Territory", territory):
        territory = "TP. Hồ Chí Minh"
    if not frappe.db.exists("CRM Lead Source", source):
        source = "Cửa hàng trực tiếp"

    meta = frappe.get_meta("CRM Lead")
    payload = {
        "doctype": "CRM Lead",
        "first_name": first_name,
        "last_name": last_name,
        "mobile_no": cust_info["mobile_no"],
        "email": cust_info["email_id"],
        "organization": org_name,
        "source": source,
        "status": status,
        "territory": territory,
        "lead_owner": owner,
        "annual_revenue": max(flt(annual_revenue), 500000),
        "currency": CURRENCY,
        "dmx_case_id": marker_id,
        "dmx_seed_batch": BATCH_ID,
    }
    if frappe.db.exists("CRM Industry", "Bán lẻ điện máy"):
        payload["industry"] = "Bán lẻ điện máy"
    if lost_reason and frappe.db.exists("CRM Lost Reason", lost_reason):
        payload["lost_reason"] = lost_reason
    if meta.has_field("custom_sales_team"):
        payload["custom_sales_team"] = OWNER_TEAM.get(owner, "Đội Kinh doanh Cửa hàng")
    if meta.has_field("custom_product_interest"):
        payload["custom_product_interest"] = f"[EXT-{case_id}] {product_interest}"
    if meta.has_field("custom_payment_method"):
        payload["custom_payment_method"] = payment_method
    if meta.has_field("custom_installation_survey"):
        payload["custom_installation_survey"] = "Cần lắp đặt cơ bản"
    if meta.has_field("custom_vip_tier"):
        payload["custom_vip_tier"] = cust_info.get("vip_tier") or "Khách mới"

    doc = frappe.get_doc(payload)
    doc.insert(ignore_permissions=True)
    set_creation("CRM Lead", doc.name, dt_str)
    return doc.name, True


def create_deal(
    case_id,
    cust_info,
    status="Hoàn tất",
    owner="sales01@dmx.vn",
    dt_str="2026-10-15 10:00:00",
    deal_value=15000000,
    source="Cửa hàng trực tiếp",
    product_interest="Đơn hàng Điện Máy Xanh",
    payment_method="Tiền mặt (COD)",
    lost_reason=None,
    closure_date=None,
    tag="",
):
    marker_id = f"{case_id}:{tag}" if tag else case_id
    existing = find_existing("CRM Deal", marker_id)
    if existing:
        return existing, False

    owner = pick_user(owner)
    org_name, contact_name, email, phone = ensure_org_and_contact(cust_info)
    territory = cust_info.get("territory") or "TP. Hồ Chí Minh"
    if not frappe.db.exists("CRM Territory", territory):
        territory = "TP. Hồ Chí Minh"
    if not frappe.db.exists("CRM Lead Source", source):
        source = "Cửa hàng trực tiếp"

    val = max(flt(deal_value), 500000)
    base_date = getdate(dt_str[:10])
    close_dt = closure_date or str(add_days(base_date, 3))

    prob_map = {
        "Tiếp nhận nhu cầu": 20,
        "Tư vấn sản phẩm": 40,
        "Gửi báo giá": 60,
        "Chốt đơn & Giao lắp": 85,
        "Hoàn tất": 100,
        "Thất bại": 0,
    }
    meta = frappe.get_meta("CRM Deal")
    doc = frappe.new_doc("CRM Deal")
    doc.organization = org_name
    doc.organization_name = org_name
    doc.erpnext_customer = cust_info["customer_name"]
    doc.status = status
    doc.probability = prob_map.get(status, 50)
    doc.currency = CURRENCY
    doc.source = source
    doc.territory = territory
    doc.deal_owner = owner
    doc.expected_deal_value = val
    if meta.has_field("deal_value"):
        doc.deal_value = val
    doc.annual_revenue = val
    doc.expected_closure_date = close_dt
    if status == "Hoàn tất" and meta.has_field("closed_date"):
        doc.closed_date = close_dt
    doc.email = email
    doc.mobile_no = phone
    doc.append("contacts", {
        "contact": contact_name,
        "full_name": cust_info["customer_name"],
        "email": email,
        "mobile_no": phone,
        "is_primary": 1,
    })
    if status == "Thất bại":
        lr = lost_reason or "Khách thay đổi nhu cầu"
        if not frappe.db.exists("CRM Lost Reason", lr):
            lr = "Khách thay đổi nhu cầu"
        doc.lost_reason = lr
    if meta.has_field("custom_sales_team"):
        doc.custom_sales_team = OWNER_TEAM.get(owner, "Đội Kinh doanh Cửa hàng")
    if meta.has_field("custom_product_interest"):
        doc.custom_product_interest = f"[EXT-{case_id}] {product_interest}"
    if meta.has_field("custom_payment_method"):
        doc.custom_payment_method = payment_method
    if meta.has_field("custom_installation_survey"):
        doc.custom_installation_survey = "Cần lắp đặt cơ bản"
    if meta.has_field("custom_vip_tier"):
        doc.custom_vip_tier = cust_info.get("vip_tier") or "Khách mới"
    doc.dmx_case_id = marker_id
    doc.dmx_seed_batch = BATCH_ID
    doc.insert(ignore_permissions=True)
    set_creation("CRM Deal", doc.name, dt_str)
    return doc.name, True


def create_quotation(
    case_id,
    customer,
    items,
    tx_date,
    crm_deal=None,
    submit=True,
    cancel=False,
    discount_amount=0,
    coupon_code=None,
    remarks="",
    tag="",
):
    marker_id = f"{case_id}:{tag}" if tag else case_id
    existing = find_existing("Quotation", marker_id)
    if existing:
        return existing, False

    q = frappe.new_doc("Quotation")
    q.quotation_to = "Customer"
    q.party_name = customer
    q.company = COMPANY
    q.transaction_date = tx_date
    q.valid_till = str(add_days(getdate(tx_date), 14))
    q.currency = CURRENCY
    q.selling_price_list = PRICE_LIST
    q.order_type = "Sales"
    if crm_deal and q.meta.has_field("crm_deal"):
        q.crm_deal = crm_deal
    if discount_amount:
        q.apply_discount_on = "Grand Total"
        q.discount_amount = flt(discount_amount)
    if coupon_code and frappe.db.exists("Coupon Code", coupon_code):
        q.coupon_code = coupon_code
    if remarks:
        q.terms = f"[EXT-{case_id}] {remarks}"
    for it in items:
        row = {
            "item_code": it["item_code"],
            "qty": flt(it.get("qty", 1)),
            "rate": flt(it["rate"]) if "rate" in it else get_item_rate(it["item_code"]),
        }
        if it.get("description"):
            row["description"] = it["description"]
        q.append("items", row)
    q.dmx_case_id = marker_id
    q.dmx_seed_batch = BATCH_ID
    q.insert(ignore_permissions=True)
    if submit or cancel:
        q.submit()
    if cancel:
        q.cancel()
    set_creation("Quotation", q.name, f"{tx_date} 10:30:00")
    return q.name, True


def create_sales_order(
    case_id,
    customer,
    items,
    tx_date,
    delivery_date=None,
    quotation=None,
    submit=True,
    cancel=False,
    discount_amount=0,
    po_no=None,
    tag="",
):
    marker_id = f"{case_id}:{tag}" if tag else case_id
    existing = find_existing("Sales Order", marker_id)
    if existing:
        return existing, False

    so = frappe.new_doc("Sales Order")
    so.customer = customer
    so.company = COMPANY
    so.transaction_date = tx_date
    so.delivery_date = delivery_date or str(add_days(getdate(tx_date), 2))
    so.currency = CURRENCY
    so.selling_price_list = PRICE_LIST
    so.order_type = "Sales"
    so.po_no = po_no or f"EXT-{case_id}"
    so.po_date = tx_date
    if discount_amount:
        so.apply_discount_on = "Grand Total"
        so.discount_amount = flt(discount_amount)
    for it in items:
        row = {
            "item_code": it["item_code"],
            "qty": flt(it.get("qty", 1)),
            "rate": flt(it["rate"]) if "rate" in it else get_item_rate(it["item_code"]),
            "delivery_date": so.delivery_date,
            "warehouse": it.get("warehouse", WH_MAIN),
        }
        if quotation:
            row["prevdoc_docname"] = quotation
        so.append("items", row)
    so.dmx_case_id = marker_id
    so.dmx_seed_batch = BATCH_ID
    so.insert(ignore_permissions=True)
    if submit or cancel:
        so.submit()
    if cancel:
        so.cancel()
    set_creation("Sales Order", so.name, f"{tx_date} 11:00:00")
    return so.name, True


def create_delivery_note(case_id, customer, items, posting_date, sales_order=None, submit=True, tag=""):
    marker_id = f"{case_id}:{tag}" if tag else case_id
    existing = find_existing("Delivery Note", marker_id)
    if existing:
        return existing, False

    dn = frappe.new_doc("Delivery Note")
    dn.customer = customer
    dn.company = COMPANY
    dn.set_posting_time = 1
    dn.posting_date = posting_date
    dn.posting_time = "14:00:00"
    dn.currency = CURRENCY
    dn.selling_price_list = PRICE_LIST
    so_items_map = {}
    if sales_order:
        for soi in frappe.get_all("Sales Order Item", filters={"parent": sales_order}, fields=["name", "item_code"], order_by="idx asc"):
            so_items_map.setdefault(soi.item_code, []).append(soi.name)

    for it in items:
        row = {
            "item_code": it["item_code"],
            "qty": flt(it.get("qty", 1)),
            "rate": flt(it["rate"]) if "rate" in it else get_item_rate(it["item_code"]),
            "warehouse": it.get("warehouse", WH_MAIN),
        }
        if sales_order and so_items_map.get(it["item_code"]):
            row["against_sales_order"] = sales_order
            row["so_detail"] = so_items_map[it["item_code"]].pop(0)
        dn.append("items", row)
    dn.dmx_case_id = marker_id
    dn.dmx_seed_batch = BATCH_ID
    dn.insert(ignore_permissions=True)
    if submit:
        dn.submit()
    set_creation("Delivery Note", dn.name, f"{posting_date} 14:00:00")
    return dn.name, True


def create_sales_invoice(
    case_id,
    customer,
    items,
    posting_date,
    sales_order=None,
    submit=True,
    cancel=False,
    is_return=0,
    return_against=None,
    discount_amount=0,
    po_no=None,
    update_stock=0,
    tag="",
):
    marker_id = f"{case_id}:{tag}" if tag else case_id
    existing = find_existing("Sales Invoice", marker_id)
    if existing:
        return existing, False

    si = frappe.new_doc("Sales Invoice")
    si.customer = customer
    si.company = COMPANY
    si.set_posting_time = 1
    si.posting_date = posting_date
    si.posting_time = "15:00:00"
    si.due_date = str(add_days(getdate(posting_date), 7))
    si.currency = CURRENCY
    si.selling_price_list = PRICE_LIST
    si.po_no = po_no or f"EXT-{case_id}"
    si.update_stock = int(update_stock)
    si.is_return = int(is_return)
    if is_return and return_against:
        si.return_against = return_against
    if discount_amount:
        si.apply_discount_on = "Grand Total"
        si.discount_amount = flt(discount_amount)
    so_items_map = {}
    if sales_order and not is_return:
        for soi in frappe.get_all("Sales Order Item", filters={"parent": sales_order}, fields=["name", "item_code"], order_by="idx asc"):
            so_items_map.setdefault(soi.item_code, []).append(soi.name)

    for it in items:
        qty = flt(it.get("qty", 1))
        if is_return and qty > 0:
            qty = -qty
        row = {
            "item_code": it["item_code"],
            "qty": qty,
            "rate": flt(it["rate"]) if "rate" in it else get_item_rate(it["item_code"]),
            "warehouse": it.get("warehouse", WH_MAIN),
        }
        if sales_order and not is_return and so_items_map.get(it["item_code"]):
            row["sales_order"] = sales_order
            row["so_detail"] = so_items_map[it["item_code"]].pop(0)
        si.append("items", row)
    si.dmx_case_id = marker_id
    si.dmx_seed_batch = BATCH_ID
    si.insert(ignore_permissions=True)
    if submit or cancel:
        si.submit()
    if cancel:
        si.cancel()
    set_creation("Sales Invoice", si.name, f"{posting_date} 15:00:00")

    # Gắn marker cho các DMX Customer Appliance do hook on_sales_invoice_submit vừa sinh
    if submit and not cancel and not is_return:
        apps = frappe.get_all("DMX Customer Appliance", filters={"sales_invoice": si.name}, pluck="name")
        for app_name in apps:
            set_marker("DMX Customer Appliance", app_name, marker_id)
    return si.name, True


def create_payment_entry(
    case_id,
    customer,
    amount,
    posting_date,
    mode_of_payment="Tiền mặt (DMX)",
    sales_invoice=None,
    payment_type="Receive",
    reference_no=None,
    remarks="",
    tag="",
):
    marker_id = f"{case_id}:{tag}" if tag else case_id
    existing = find_existing("Payment Entry", marker_id)
    if existing:
        return existing, False

    amt = abs(flt(amount))
    if amt <= 0:
        return None, False

    debtor_acct = frappe.db.get_value("Company", COMPANY, "default_receivable_account") or f"Debtors - {ABBR}"
    mop_acct = get_mop_account(mode_of_payment)

    pe = frappe.new_doc("Payment Entry")
    pe.payment_type = payment_type
    pe.company = COMPANY
    pe.posting_date = posting_date
    pe.mode_of_payment = mode_of_payment if frappe.db.exists("Mode of Payment", mode_of_payment) else "Cash"
    pe.party_type = "Customer"
    pe.party = customer
    if payment_type == "Receive":
        pe.paid_from = debtor_acct
        pe.paid_to = mop_acct
    else:
        pe.paid_from = mop_acct
        pe.paid_to = debtor_acct
    pe.paid_amount = amt
    pe.received_amount = amt
    pe.reference_no = reference_no or f"REF-{case_id}-{tag or '1'}"
    pe.reference_date = posting_date
    pe.remarks = f"[EXT-{case_id}] {remarks or mode_of_payment}"

    if sales_invoice:
        outstanding = flt(frappe.db.get_value("Sales Invoice", sales_invoice, "outstanding_amount"))
        alloc = min(amt, abs(outstanding)) if outstanding else 0
        if alloc > 0:
            pe.append("references", {
                "reference_doctype": "Sales Invoice",
                "reference_name": sales_invoice,
                "allocated_amount": alloc if payment_type == "Receive" else -alloc,
            })

    pe.dmx_case_id = marker_id
    pe.dmx_seed_batch = BATCH_ID
    pe.insert(ignore_permissions=True)
    pe.submit()
    set_creation("Payment Entry", pe.name, f"{posting_date} 16:00:00")
    return pe.name, True


def create_stock_entry(case_id, purpose, items, posting_date, remarks="", tag=""):
    marker_id = f"{case_id}:{tag}" if tag else case_id
    existing = find_existing("Stock Entry", marker_id)
    if existing:
        return existing, False

    se = frappe.new_doc("Stock Entry")
    se.stock_entry_type = purpose
    se.company = COMPANY
    se.set_posting_time = 1
    se.posting_date = posting_date
    se.posting_time = "13:00:00"
    se.remarks = f"[EXT-{case_id}] {remarks}"
    for it in items:
        row = {
            "item_code": it["item_code"],
            "qty": flt(it.get("qty", 1)),
            "basic_rate": flt(it.get("basic_rate") or max(get_item_rate(it["item_code"]) * 0.6, 100000)),
        }
        if it.get("s_warehouse"):
            row["s_warehouse"] = it["s_warehouse"]
        if it.get("t_warehouse"):
            row["t_warehouse"] = it["t_warehouse"]
        se.append("items", row)
    se.dmx_case_id = marker_id
    se.dmx_seed_batch = BATCH_ID
    se.insert(ignore_permissions=True)
    se.submit()
    set_creation("Stock Entry", se.name, f"{posting_date} 13:00:00")
    return se.name, True


def create_serial_no(case_id, serial_no, item_code, purchase_date, warranty_days=730, customer=None, warehouse=None):
    if frappe.db.exists("Serial No", serial_no):
        return serial_no, False
    sn = frappe.new_doc("Serial No")
    sn.serial_no = serial_no
    sn.item_code = item_code
    sn.company = COMPANY
    sn.warranty_period = int(warranty_days)
    sn.warranty_expiry_date = str(add_days(getdate(purchase_date), int(warranty_days)))
    if customer and sn.meta.has_field("customer"):
        sn.customer = customer
    if warehouse and sn.meta.has_field("warehouse"):
        sn.warehouse = warehouse
    sn.dmx_case_id = case_id
    sn.dmx_seed_batch = BATCH_ID
    sn.insert(ignore_permissions=True)
    set_creation("Serial No", sn.name, f"{purchase_date} 15:10:00")
    return sn.name, True


def create_timesheet(case_id, customer, activity_type, hours, start_dt, note="", tag=""):
    marker_id = f"{case_id}:{tag}" if tag else case_id
    existing = find_existing("Timesheet", marker_id)
    if existing:
        return existing, False

    if not frappe.db.exists("Activity Type", activity_type):
        activity_type = "Tư vấn bán hàng"
    dt_obj = datetime.strptime(start_dt, "%Y-%m-%d %H:%M:%S")
    # Tránh OverlapError của ERPNext Timesheet khi 2 case cùng ngày/giờ
    for _ in range(48):
        end_obj = dt_obj + timedelta(hours=flt(hours))
        overlap = frappe.db.sql(
            """
            SELECT td.name FROM `tabTimesheet Detail` td
            JOIN `tabTimesheet` t ON t.name = td.parent
            WHERE t.docstatus < 2
              AND td.from_time < %s AND td.to_time > %s
            LIMIT 1
            """,
            (end_obj.strftime("%Y-%m-%d %H:%M:%S"), dt_obj.strftime("%Y-%m-%d %H:%M:%S")),
        )
        if not overlap:
            break
        dt_obj = dt_obj + timedelta(hours=2)
    end_obj = dt_obj + timedelta(hours=flt(hours))
    cost_rate = flt(frappe.db.get_value("Activity Type", activity_type, "costing_rate") or 120000)

    ts = frappe.new_doc("Timesheet")
    ts.company = COMPANY
    ts.customer = customer
    ts.note = f"[EXT-{case_id}] {note or activity_type}"
    ts.append("time_logs", {
        "activity_type": activity_type,
        "from_time": dt_obj.strftime("%Y-%m-%d %H:%M:%S"),
        "to_time": end_obj.strftime("%Y-%m-%d %H:%M:%S"),
        "hours": flt(hours),
        "costing_rate": cost_rate,
        "costing_amount": flt(hours) * cost_rate,
        "is_billable": 0,
    })
    ts.dmx_case_id = marker_id
    ts.dmx_seed_batch = BATCH_ID
    ts.insert(ignore_permissions=True)
    ts.submit()
    set_creation("Timesheet", ts.name, start_dt)
    return ts.name, True


def create_communication(
    case_id,
    ref_doctype,
    ref_name,
    subject,
    content,
    sent_or_received="Sent",
    comm_medium="Phone",
    dt_str="2026-10-15 10:00:00",
    sender="cskh01@dmx.vn",
    tag="",
):
    marker_id = f"{case_id}:{tag}" if tag else case_id
    existing = find_existing("Communication", marker_id)
    if existing:
        return existing, False

    comm = frappe.new_doc("Communication")
    comm.communication_type = "Communication"
    comm.communication_medium = comm_medium
    comm.sent_or_received = sent_or_received
    comm.subject = f"[EXT-{case_id}] {subject}"
    comm.content = f"<p>{content}</p>"
    comm.reference_doctype = ref_doctype
    comm.reference_name = ref_name
    comm.sender = sender
    comm.communication_date = dt_str
    comm.status = "Linked"
    comm.dmx_case_id = marker_id
    comm.dmx_seed_batch = BATCH_ID
    comm.insert(ignore_permissions=True)
    set_creation("Communication", comm.name, dt_str)
    return comm.name, True


def create_todo(case_id, ref_doctype, ref_name, allocated_to, description, due_date, status="Open", priority="Medium", tag=""):
    marker_id = f"{case_id}:{tag}" if tag else case_id
    existing = find_existing("ToDo", marker_id)
    if existing:
        return existing, False

    todo = frappe.new_doc("ToDo")
    todo.allocated_to = pick_user(allocated_to)
    todo.reference_type = ref_doctype
    todo.reference_name = ref_name
    todo.description = f"[EXT-{case_id}] {description}"
    todo.date = due_date
    todo.status = status
    todo.priority = priority
    todo.dmx_case_id = marker_id
    todo.dmx_seed_batch = BATCH_ID
    todo.insert(ignore_permissions=True)
    set_creation("ToDo", todo.name, f"{due_date} 09:00:00")
    return todo.name, True


def create_service_order_via_api(
    case_id,
    cust_info,
    batch_type,
    items_desc,
    scheduled_date,
    complete=True,
    store="ĐMX Điện Biên Phủ - Bình Thạnh",
    note="",
    tag="",
):
    """Tạo và chạy luồng DMX Service Order qua API thật (dmx_crm_custom.api)."""
    marker_id = f"{case_id}:{tag}" if tag else case_id
    existing = find_existing("DMX Service Order", marker_id)
    if existing:
        return existing, False

    from dmx_crm_custom import api as dmx_api

    start_dt = f"{scheduled_date} 09:00:00"
    end_dt = f"{scheduled_date} 11:00:00"
    res = dmx_api.create_order(
        customer_name=cust_info["customer_name"],
        phone=cust_info["mobile_no"],
        store=store,
        items_desc=f"[EXT-{case_id}] {items_desc}",
        batch_type=batch_type,
        requested_at=start_dt,
        address=cust_info.get("address", "TP. Hồ Chí Minh"),
        email=cust_info.get("email_id", ""),
        store_code="DMX-HCM-01",
    )
    name = res["name"]
    set_marker("DMX Service Order", name, marker_id)

    if batch_type != "Nhận tại cửa hàng":
        dmx_api.propose_schedule(name, 1, start_dt, end_dt, message=f"Đề xuất lịch {scheduled_date} (09:00-11:00)")
        dmx_api.respond_schedule(name, 1, "agree")

    # Lấy nguồn lực thật theo phòng ban
    res_groups = dmx_api.get_resources()
    store_res = (res_groups.get("Vận hành cửa hàng / Kho") or [{}])[0].get("name") or "Kho ĐMX Điện Biên Phủ"
    trans_res = (res_groups.get("Giao nhận") or [{}])[0].get("name") or "Đội giao nhận Bình Thạnh"
    tech_res = (res_groups.get("Kỹ thuật giao lắp & dịch vụ") or [{}])[0].get("name") or "Tổ kỹ thuật Tận Tâm 01"

    if batch_type != "Nhận tại cửa hàng":
        dmx_api.save_assignment(
            name, 1,
            assign_store=store_res if batch_type in ("Chỉ giao tận nơi", "Giao kèm lắp") else None,
            assign_transport=trans_res if batch_type in ("Chỉ giao tận nơi", "Giao kèm lắp") else None,
            assign_tech=tech_res if batch_type in ("Giao kèm lắp", "Chỉ dịch vụ tại nhà") else None,
        )
    else:
        dmx_api.confirm_ready(name, 1)

    if complete:
        dmx_api.save_handover(name, 1, handover_at=f"{scheduled_date} 10:45:00", note=note or f"Hoàn tất {case_id}")
        dmx_api.complete_order(name, note=note or f"Đối soát hoàn tất {case_id}")

    set_creation("DMX Service Order", name, f"{scheduled_date} 08:30:00")
    return name, True
