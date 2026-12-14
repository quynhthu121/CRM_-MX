"""
Webhook & Integration API chính thức cho Điện Máy Xanh (Tiêu chí A4.7 & A4.8).
Thay thế 2 Server Script cũ (dmx_wp_lead, dmx_woo_order) bằng Whitelisted Python API trong custom app:
  - /api/method/dmx_crm_custom.api_webhook.wp_lead_webhook
  - /api/method/dmx_crm_custom.api_webhook.woo_order_webhook

Tự động:
  1. Ghi log vào Integration Request (dễ debug & chụp minh chứng).
  2. Chuẩn hóa tên, SĐT Việt Nam (10 số), chống trùng Lead / Contact / Customer / Organization.
  3. Ánh xạ sản phẩm theo SKU (tabItem) & tổng tiền VNĐ, gán cứng nguồn kênh chuẩn.
  4. Tạo CRM Lead + CRM Deal + FCRM Note chi tiết đơn hàng + kích hoạt Assignment Rule (Round Robin).
"""
import base64
import hashlib
import hmac
import json
import re

import frappe
from frappe.automation.doctype.assignment_rule.assignment_rule import apply as apply_assignment_rule
from frappe.utils import add_days, escape_html, flt, nowdate

from dmx_crm_custom.api_a49 import ensure_crm_org_and_contact, resolve_sales_person
from dmx_crm_custom.automation_engine import TELEGRAM_PREFIX

OWNER_TEAM = {
    "sales01@dmx.vn": "Đội Kinh doanh Online",
    "sales02@dmx.vn": "Đội Kinh doanh Online",
    "sales03@dmx.vn": "Đội Kinh doanh Cửa hàng",
    "sales04@dmx.vn": "Đội Kinh doanh Cửa hàng",
    "24521756@gm.uit.edu.vn": "Đội Kinh doanh Online",
    "24521415@gm.uit.edu.vn": "Đội Kinh doanh Online",
    "24521724@gm.uit.edu.vn": "Đội Kinh doanh Cửa hàng",
    "24520449@gm.uit.edu.vn": "Đội Kinh doanh Cửa hàng",
    "cskh02@dmx.vn": "Đội CSKH & Bảo hành",
}
ONLINE_SALES = ["sales01@dmx.vn", "sales02@dmx.vn"]
SOURCE_CAC = {
    "Website WooCommerce": 220_000,
    "Website WordPress": 180_000,
    "Website Điện Máy Xanh": 180_000,
    "Lead Form WordPress": 180_000,
}
SOURCE_ALIAS = {
    "Lead Form WordPress": "Website WordPress",
    "WooCommerce": "Website WooCommerce",
    "Hotline DMX": "Tổng đài 1800.1061",
    "Facebook": "Facebook Fanpage",
}


EMAIL_RE = re.compile(r"^[^@\s<>,;]+@[^@\s<>,;]+\.[^@\s<>,;]+$")


def _normalize_source(raw):
    s = str(raw or "").strip() or "Website WordPress"
    s = SOURCE_ALIAS.get(s, s)
    if not frappe.db.exists("CRM Lead Source", s):
        if s == "Website WordPress":
            frappe.get_doc({"doctype": "CRM Lead Source", "source_name": s}).insert(ignore_permissions=True)
            if not frappe.db.exists("Lead Source", s):
                frappe.get_doc({"doctype": "Lead Source", "source_name": s}).insert(ignore_permissions=True)
        elif frappe.db.exists("CRM Lead Source", "Website Điện Máy Xanh"):
            s = "Website Điện Máy Xanh"
        else:
            s = None
    return s


def _parse_payload():
    """Đọc JSON body hoặc form_dict một cách an toàn."""
    raw = None
    if getattr(frappe, "request", None) and frappe.request.data:
        try:
            raw = json.loads(frappe.request.data.decode("utf-8"))
        except Exception:
            raw = None
    if isinstance(raw, dict):
        return raw
    return {k: v for k, v in (frappe.form_dict or {}).items() if k not in ("cmd",)}


def _normalize_phone(phone):
    digits = re.sub(r"\D+", "", str(phone or ""))
    if digits.startswith("84") and len(digits) == 11:
        digits = "0" + digits[2:]
    return digits


def _normalize_email(raw):
    """Trả (email đã strip/lower, hợp lệ?). Email rỗng được coi là hợp lệ (không bắt buộc)."""
    email = str(raw or "").strip().lower()
    return email, (not email or bool(EMAIL_RE.match(email)))


def _num(value, default):
    """Chỉ dùng default khi giá trị thiếu (None/chuỗi rỗng); số 0 được giữ nguyên."""
    if value is None or str(value).strip() == "":
        return default
    return flt(value)


def _normalize_payment(raw):
    """Quy mọi cách ghi phương thức thanh toán về đúng 5 lựa chọn của Select custom_payment_method (hoặc rỗng)."""
    t = str(raw or "").strip().lower()
    if not t:
        return ""
    if "trả góp" in t or "installment" in t:
        return "Trả góp 0% (Đối tác tài chính)"
    if "công nợ" in t or "b2b" in t:
        return "Công nợ B2B"
    if "thẻ tín dụng" in t and "chuyển khoản" not in t:
        return "Thẻ tín dụng"
    if "chuyển khoản" in t or "qr" in t or "bacs" in t or "thẻ" in t:
        return "Chuyển khoản / QR"
    if "cod" in t or "tiền mặt" in t or "nhận hàng" in t:
        return "Tiền mặt (COD)"
    return ""


def _verify_webhook_secret():
    """Hợp lệ nếu đã đăng nhập (user != Guest), hoặc request Guest có header X-DMX-Webhook-Token khớp,
    hoặc X-WC-Webhook-Signature là HMAC-SHA256 base64 của body.
    Chưa cấu hình dmx_webhook_secret trong site_config thì TỪ CHỐI mọi request Guest."""
    if frappe.session.user not in ("Guest", "", None):
        return True
    req = getattr(frappe, "request", None)
    if not req:  # gọi nội bộ (bench execute / job), không phải HTTP
        return True
    secret = frappe.conf.get("dmx_webhook_secret")
    if not secret:
        return False
    token = req.headers.get("X-DMX-Webhook-Token") or ""
    if token and hmac.compare_digest(token.encode(), str(secret).encode()):
        return True
    sig = req.headers.get("X-WC-Webhook-Signature") or ""
    if sig:
        digest = base64.b64encode(hmac.new(str(secret).encode(), req.data or b"", hashlib.sha256).digest()).decode()
        return hmac.compare_digest(sig.encode(), digest.encode())
    return False


def _reject_if_unsigned():
    if _verify_webhook_secret():
        return None
    frappe.local.response["http_status_code"] = 401
    return {"status": "error", "message": "Chữ ký webhook không hợp lệ"}


def _split_name(full_name):
    # Tên người Việt lưu nguyên 1 ô first_name ("Họ và tên"), không tách Họ/Tên (xem scripts/setup_lead_form.py)
    return " ".join(str(full_name or "").split()) or "Khách hàng DMX", ""


def _log_integration_request(service, payload, status="Queued", output=None, error=None, ref_dt=None, ref_name=None):
    try:
        doc = frappe.get_doc({
            "doctype": "Integration Request",
            "integration_request_service": service,
            "status": status,
            "data": json.dumps(payload, ensure_ascii=False, default=str)[:60000],
            "output": json.dumps(output, ensure_ascii=False, default=str)[:60000] if output else "",
            "error": str(error or "")[:10000],
            "reference_doctype": ref_dt,
            "reference_docname": ref_name,
        })
        doc.insert(ignore_permissions=True)
        return doc.name
    except Exception:
        return None


def _assign_lead_owner(lead_doc):
    """Kích hoạt Assignment Rule chuẩn của Frappe; đồng bộ user được phân vào lead_owner."""
    owner = None
    try:
        apply_assignment_rule(lead_doc)
        lead_doc.reload()
        assigned = json.loads(lead_doc.get("_assign") or "[]")
        if assigned:
            owner = assigned[0]
    except Exception:
        pass
    if not owner:
        # Fallback vòng tròn nếu Assignment Rule chưa khớp điều kiện
        cnt = frappe.db.count("CRM Lead")
        owner = ONLINE_SALES[cnt % len(ONLINE_SALES)]
    if lead_doc.lead_owner != owner or not lead_doc.get("custom_sales_team"):
        frappe.db.set_value("CRM Lead", lead_doc.name, {
            "lead_owner": owner,
            "custom_sales_team": OWNER_TEAM.get(owner, "Đội Kinh doanh Online"),
        })
    return owner


def _find_or_create_lead(full_name, phone, email, source, product_interest="", payment_method="", revenue=None, territory="Miền Nam", note_text=""):
    source = _normalize_source(source)
    first_name, last_name = _split_name(full_name)
    existing = None
    if email:
        existing = frappe.db.get_value("CRM Lead", {"email": email}, "name")
    if not existing and phone:
        existing = frappe.db.get_value("CRM Lead", {"mobile_no": phone}, "name")

    norm_pay = _normalize_payment(payment_method)
    cac = SOURCE_CAC.get(source, 180_000)
    consult = 80_000
    total_abc = cac + consult
    rev = _num(revenue, 10_490_000)  # chỉ ước tính khi không có dữ liệu doanh thu

    if existing:
        doc = frappe.get_doc("CRM Lead", existing)
        if product_interest:
            doc.custom_product_interest = product_interest[:140]
        if revenue is not None and flt(revenue) > flt(doc.annual_revenue):
            doc.annual_revenue = flt(revenue)
        if norm_pay:
            doc.custom_payment_method = norm_pay
        if note_text and doc.meta.has_field("custom_customer_note"):
            doc.custom_customer_note = note_text[:500]
        doc.save(ignore_permissions=True)
        owner = doc.lead_owner or _assign_lead_owner(doc)
        doc.reload()
        return doc, owner, False

    doc = frappe.get_doc({
        "doctype": "CRM Lead",
        "first_name": first_name,
        "last_name": last_name,
        "mobile_no": phone,
        "email": email or (f"khach.{phone}@example.com" if phone else None),
        "source": source,
        "status": "Mới",
        "territory": territory,
        "industry": "Bán lẻ điện máy",
        "annual_revenue": rev,
        "custom_product_interest": product_interest[:140],
        "custom_payment_method": norm_pay,
        "custom_marketing_cost": cac,
        "custom_sales_consult_cost": consult,
        "custom_total_abc_cost": total_abc,
        "custom_estimated_clv": round(rev * 1.35),
        "custom_net_profit": round(rev * 0.26 - total_abc),
        "sla": "SLA Phản hồi Lead đầu tiên - DMX (30 phút)",
        "sla_status": "First Response Due",
    })
    if note_text and doc.meta.has_field("custom_customer_note"):
        doc.custom_customer_note = note_text[:500]
    doc.insert(ignore_permissions=True)
    owner = _assign_lead_owner(doc)
    doc.reload()
    return doc, owner, True


def _conflicts(rec_email, rec_phone, email, phone):
    """True nếu bản ghi có email (thật) hoặc SĐT khác với khách đang xử lý -> coi là người khác."""
    rec_email = (rec_email or "").strip().lower()
    is_placeholder = rec_email.startswith("khach.") and rec_email.endswith("@example.com")
    if email and rec_email and not is_placeholder and rec_email != email:
        return True
    rec_phone = _normalize_phone(rec_phone)
    return bool(phone and rec_phone and rec_phone != phone)


def _find_customer(full_name, phone, email):
    """Khớp theo email (Customer -> Contact -> Lead/Deal) trước, rồi SĐT, cuối cùng mới tới tên."""
    if email:
        cust = frappe.db.get_value("Customer", {"email_id": email}, "name")
        if cust:
            return cust
        for contact in frappe.get_all("Contact Email", filters={"email_id": email, "parenttype": "Contact"}, pluck="parent"):
            cust = frappe.db.get_value(
                "Dynamic Link", {"parent": contact, "parenttype": "Contact", "link_doctype": "Customer"}, "link_name"
            )
            if cust:
                return cust
        cust = frappe.db.get_value("CRM Deal", {"email": email, "erpnext_customer": ["is", "set"]}, "erpnext_customer")
        if cust and frappe.db.exists("Customer", cust):
            return cust
    if phone:
        cust = frappe.db.get_value("Customer", {"mobile_no": phone}, "name")
        if cust:
            return cust
    # Trùng tên chỉ được gộp khi không mâu thuẫn email/SĐT
    for c in frappe.get_all(
        "Customer", filters={"customer_name": full_name}, fields=["name", "email_id", "mobile_no"], order_by="creation asc"
    ):
        if not _conflicts(c.email_id, c.mobile_no, email, phone):
            return c.name
    return None


def _find_or_create_customer(full_name, phone, email, territory="Miền Nam"):
    cust_name = _find_customer(full_name, phone, email)
    if not cust_name:
        cust = frappe.get_doc({
            "doctype": "Customer",
            "customer_name": full_name,
            "customer_type": "Individual",
            "customer_group": "Khách lẻ",
            "territory": territory,
            "default_currency": "VND",
            "mobile_no": phone,
            "email_id": email or (f"khach.{phone}@example.com" if phone else None),
        })
        cust.insert(ignore_permissions=True)
        cust_name = cust.name  # ERPNext tự thêm hậu tố nếu trùng tên
    return cust_name


def _find_or_create_woo_sales_order(order_id, cust_name, mapped_lines, woo_status, owner=None):
    """Tạo Sales Order thật trong ERPNext cho đơn WooCommerce (chuẩn WC-<số đơn>, chống trùng theo WC-/WOO-)."""
    po_no = f"WC-{order_id}"
    existing = frappe.db.get_value("Sales Order", {"po_no": ["in", [po_no, f"WOO-{order_id}"]]}, "name")
    if existing:
        return existing
    company = frappe.defaults.get_global_default("company") or frappe.db.get_value("Company", {}, "name")
    warehouse = frappe.db.get_value("Warehouse", {"company": company, "is_group": 0}, "name")
    rows = []
    for ln in mapped_lines:
        if not frappe.db.exists("Item", ln["sku"]):
            frappe.throw(f"SKU không khớp Item.item_code: {ln['sku']}")
        rows.append({"item_code": ln["sku"], "qty": ln["qty"], "rate": flt(ln["total"]) / ln["qty"],
                     "delivery_date": add_days(nowdate(), 2), **({"warehouse": warehouse} if warehouse else {})})
    # Webhook chạy với user Guest: ERPNext cần quyền đọc Item/Customer khi dựng Sales Order nên tạm chạy bằng Administrator
    prev_user = frappe.session.user
    frappe.set_user("Administrator")
    try:
        so_dict = {
            "doctype": "Sales Order", "customer": cust_name, "company": company, "po_no": po_no,
            "transaction_date": nowdate(), "delivery_date": add_days(nowdate(), 2),
            "currency": "VND", "items": rows,
        }
        sp = resolve_sales_person(owner)
        if sp:
            so_dict["sales_team"] = [{"sales_person": sp, "allocated_percentage": 100}]
        so = frappe.get_doc(so_dict)
        so.insert(ignore_permissions=True)
        if woo_status in ("processing", "completed"):
            try:
                so.submit()
            except Exception:
                frappe.log_error(frappe.get_traceback(), "DMX Woo Sales Order submit")  # giữ bản Draft hợp lệ
        return so.name
    finally:
        frappe.set_user(prev_user)


def _reject_payload(service, payload, message, http_status, **extra):
    """Từ chối dữ liệu sai: không tạo chứng từ nào, ghi Integration Request = Failed để truy vết."""
    frappe.db.rollback()
    ir = _log_integration_request(service, payload, "Failed", error=message)
    frappe.db.commit()
    frappe.local.response["http_status_code"] = http_status
    return {"status": "error", "message": message, "integration_request": ir, **extra}


@frappe.whitelist(allow_guest=True)
def wp_lead_webhook():
    """Nhận dữ liệu Lead từ Form WordPress ([dmx_lead_form]) -> CRM Lead + FCRM Note + Assignment Rule."""
    rejected = _reject_if_unsigned()
    if rejected:
        return rejected
    payload = _parse_payload()
    try:
        full_name = (payload.get("full_name") or payload.get("name") or "").strip()
        phone = _normalize_phone(payload.get("phone") or payload.get("mobile_no"))
        email, email_ok = _normalize_email(payload.get("email"))
        product = (payload.get("product_interest") or payload.get("product") or "").strip()
        payment = (payload.get("payment_method") or "").strip()
        note_text = (payload.get("note") or "").strip()

        if not full_name or not phone:
            frappe.local.response["http_status_code"] = 400
            return {"status": "error", "message": "Thiếu họ tên hoặc số điện thoại"}
        if not email_ok:
            return _reject_payload("WordPress Lead Form DMX", payload, "Email không đúng định dạng", 400)

        source = "Website WordPress"  # cố định phía server, không tin giá trị "source" từ client
        lead_doc, owner, created = _find_or_create_lead(
            full_name=full_name,
            phone=phone,
            email=email,
            source=source,
            product_interest=product,
            payment_method=payment,
            note_text=note_text,
        )

        if note_text or product:
            frappe.get_doc({
                "doctype": "FCRM Note",
                "title": f"[WP Lead Form] Yêu cầu tư vấn - {product or full_name}"[:140],
                "content": f"<p><b>Nguồn:</b> {escape_html(lead_doc.source or source)}<br><b>Sản phẩm quan tâm:</b> {escape_html(product)}<br>"
                           f"<b>Thanh toán:</b> {escape_html(payment)}<br><b>Ghi chú:</b> {escape_html(note_text)}</p>",
                "reference_doctype": "CRM Lead",
                "reference_docname": lead_doc.name,
            }).insert(ignore_permissions=True)

        res = {
            "status": "ok",
            "created": created,
            "lead": lead_doc.name,
            "lead_name": lead_doc.name,
            "lead_owner": owner,
            "source": lead_doc.source,
            "phone": phone,
        }
        res["integration_request"] = _log_integration_request(
            "WordPress Lead Form DMX", payload, "Completed", res, ref_dt="CRM Lead", ref_name=lead_doc.name
        )
        try:
            from dmx_crm_custom.automation_engine import run_webhook_rules

            run_webhook_rules(lead_doc)
        except Exception:
            frappe.log_error(frappe.get_traceback(), "DMX WP Lead On Webhook Rule")
        frappe.db.commit()
        return res
    except Exception as e:
        frappe.db.rollback()
        _log_integration_request("WordPress Lead Form DMX", payload, "Failed", error=frappe.get_traceback())
        frappe.db.commit()
        frappe.local.response["http_status_code"] = 500
        return {"status": "error", "message": str(e)}


@frappe.whitelist(allow_guest=True)
def woo_order_webhook():
    """Nhận Webhook Order Created / Order Updated từ WooCommerce -> CRM Lead + CRM Deal + Sales Order + FCRM Note."""
    rejected = _reject_if_unsigned()
    if rejected:
        return rejected
    payload = _parse_payload()
    # WooCommerce ping khi bấm Save Webhook
    if payload.get("webhook_id") and not payload.get("line_items"):
        res = {"status": "ping_ok", "webhook_id": payload.get("webhook_id")}
        _log_integration_request("WooCommerce DMX", payload, "Completed", res)
        frappe.db.commit()
        return res

    try:
        raw_order_id = payload.get("id") or payload.get("number")
        if raw_order_id is None or str(raw_order_id).strip() == "":
            frappe.local.response["http_status_code"] = 400
            return {"status": "error", "message": "Thiếu mã đơn hàng WooCommerce (id/number)"}
        order_id = str(raw_order_id).strip()
        billing = payload.get("billing") or {}
        full_name = f"{billing.get('first_name', '')} {billing.get('last_name', '')}".strip() or "Khách hàng WooCommerce"
        phone = _normalize_phone(billing.get("phone"))
        email, email_ok = _normalize_email(billing.get("email"))
        if not email_ok:
            return _reject_payload("WooCommerce DMX", payload, "Email billing không đúng định dạng", 422)
        city = (billing.get("city") or "").lower()
        territory = "Miền Bắc" if "hà nội" in city or "ha noi" in city else ("Miền Trung" if "đà nẵng" in city else "Miền Nam")

        # Ánh xạ SKU -> Item & tính tổng tiền VNĐ
        line_items = payload.get("line_items") or []
        if not line_items:
            return _reject_payload("WooCommerce DMX", payload, "Đơn hàng không có line_items", 422)
        mapped_lines = []
        unknown_skus, bad_qty = [], []
        calc_total = 0.0
        for li in line_items:
            sku = str(li.get("sku") or "").strip()
            item = frappe.db.get_value("Item", {"item_code": sku}, ["item_code", "item_name", "standard_rate"], as_dict=True) if sku else None
            if not item:
                unknown_skus.append(sku or f"(thiếu SKU: {li.get('name') or '?'})")
                continue
            qty = _num(li.get("quantity"), 1.0)
            if qty <= 0:
                bad_qty.append(item.item_code)
                continue
            rate = _num(li.get("price"), flt(item.standard_rate))
            line_total = _num(li.get("total"), rate * qty)
            calc_total += line_total
            mapped_lines.append({"sku": item.item_code, "name": item.item_name, "qty": qty, "total": line_total})

        if unknown_skus:
            return _reject_payload(
                "WooCommerce DMX", payload, f"SKU không khớp Item.item_code: {', '.join(unknown_skus)}", 422,
                unknown_skus=unknown_skus,
            )
        if bad_qty:
            return _reject_payload("WooCommerce DMX", payload, f"Số lượng phải lớn hơn 0: {', '.join(bad_qty)}", 422)

        grand_total = _num(payload.get("total"), calc_total)
        product_summary = ", ".join(f"{x['sku']} x{int(x['qty'])}" for x in mapped_lines)[:140]

        lead_doc, owner, lead_created = _find_or_create_lead(
            full_name=full_name,
            phone=phone,
            email=email,
            source="Website WooCommerce",
            product_interest=product_summary,
            revenue=grand_total,
            territory=territory,
        )
        if frappe.db.exists("CRM Lead Status", "Qualified") and lead_doc.status != "Qualified":
            lead_doc.status = "Qualified"
            lead_doc.save(ignore_permissions=True)

        cust_name = _find_or_create_customer(full_name, phone, email, territory)
        org_name, contact_name, c_email, c_phone = ensure_crm_org_and_contact(
            cust_name, phone=phone, email=email, territory=territory
        )
        addr_line = (billing.get("address_1") or "").strip() or "TP. Hồ Chí Minh"
        city_name = (billing.get("city") or "").strip() or territory
        addr_title = f"{full_name} - {cust_name}"[:140]
        addr_name = frappe.db.get_value("Address", {"address_title": addr_title}, "name")
        if not addr_name:
            addr_doc = frappe.get_doc({
                "doctype": "Address",
                "address_title": addr_title,
                "address_type": "Billing",
                "address_line1": addr_line,
                "city": city_name,
                "country": "Vietnam" if frappe.db.exists("Country", "Vietnam") else frappe.db.get_value("Country", {}, "name"),
                "phone": c_phone or phone,
                "email_id": c_email or email or lead_doc.email,
                "links": [{"link_doctype": "Customer", "link_name": cust_name}],
            })
            addr_doc.insert(ignore_permissions=True)
            addr_name = addr_doc.name

        woo_status = (payload.get("status") or "processing").lower()
        so_name = _find_or_create_woo_sales_order(order_id, cust_name, mapped_lines, woo_status, owner=owner)
        # Chống trùng Deal theo mã đơn WooCommerce (WC-{id} hoặc WOO-{id})
        tag = f"WC-{order_id}"
        deal_name = (
            frappe.db.get_value("CRM Deal", {"next_step": ["like", f"%{tag}%"]}, "name")
            or frappe.db.get_value("CRM Deal", {"next_step": ["like", f"%WOO-{order_id}%"]}, "name")
        )
        deal_status = "Hoàn tất" if woo_status == "completed" else ("Thất bại" if woo_status in ("cancelled", "refunded", "failed") else "Chốt đơn & Giao lắp")
        lost_reason = None
        if deal_status == "Thất bại":
            lost_reason = "Khách đổi ý" if frappe.db.exists("CRM Lost Reason", "Khách đổi ý") else frappe.db.get_value("CRM Lost Reason", {}, "name")

        cac = SOURCE_CAC["Website WooCommerce"]
        consult = 80_000
        install = 180_000
        total_abc = cac + consult + install
        est_clv = 0 if deal_status == "Thất bại" else round((grand_total * 0.27 * 1.8) - total_abc)
        net_profit = -total_abc if deal_status == "Thất bại" else round((grand_total * 0.27) - total_abc)

        if deal_name:
            deal_doc = frappe.get_doc("CRM Deal", deal_name)
            deal_doc.status = deal_status
            deal_doc.deal_value = grand_total
            deal_doc.annual_revenue = grand_total
            if lost_reason:
                deal_doc.lost_reason = lost_reason
            if deal_doc.meta.has_field("custom_estimated_clv"):
                deal_doc.custom_estimated_clv = est_clv
            if deal_doc.meta.has_field("custom_net_profit"):
                deal_doc.custom_net_profit = net_profit
            if not deal_doc.get("contacts") and contact_name:
                deal_doc.append("contacts", {
                    "contact": contact_name,
                    "full_name": full_name,
                    "email": c_email or email or lead_doc.email,
                    "mobile_no": c_phone or phone,
                    "is_primary": 1,
                })
            deal_doc.save(ignore_permissions=True)
            deal_created = False
        else:
            deal_payload = {
                "doctype": "CRM Deal",
                "organization": org_name,
                "lead": lead_doc.name,
                "lead_name": full_name,
                "erpnext_customer": cust_name,
                "source": "Website WooCommerce",
                "territory": territory,
                "status": deal_status,
                "deal_owner": owner,
                "custom_sales_team": OWNER_TEAM.get(owner, "Đội Kinh doanh Online"),
                "currency": "VND",
                "exchange_rate": 1,
                "annual_revenue": grand_total,
                "deal_value": grand_total,
                "expected_deal_value": grand_total,
                "expected_closure_date": add_days(nowdate(), 3),
                "mobile_no": c_phone or phone,
                "email": c_email or email or lead_doc.email,
                "next_step": f"Xử lý đơn [WC-{order_id} / WOO-{order_id}] ({product_summary})"[:140],
                "custom_product_interest": product_summary,
                "custom_payment_method": _normalize_payment(payload.get("payment_method_title") or payload.get("payment_method") or "Tiền mặt (COD)"),
                "custom_marketing_cost": cac,
                "custom_sales_consult_cost": consult,
                "custom_install_warranty_cost": install,
                "custom_total_abc_cost": total_abc,
                "custom_estimated_clv": est_clv,
                "custom_net_profit": net_profit,
                "sla": "SLA Phản hồi Deal đầu tiên - DMX (2 giờ)",
                "sla_status": "Fulfilled",
                "contacts": [{
                    "contact": contact_name,
                    "full_name": full_name,
                    "email": c_email or email or lead_doc.email,
                    "mobile_no": c_phone or phone,
                    "is_primary": 1,
                }] if contact_name else [],
            }
            if lost_reason:
                deal_payload["lost_reason"] = lost_reason
            deal_doc = frappe.get_doc(deal_payload)
            if deal_doc.meta.has_field("address") and addr_name:
                deal_doc.address = addr_name
            deal_doc.insert(ignore_permissions=True)
            deal_created = True

        # Ghi chú chi tiết đơn hàng vào Deal (escape HTML chống Stored XSS)
        lines_html = "".join(
            f"<li><b>{escape_html(x['sku'])}</b> — {escape_html(x['name'])} (SL: {int(x['qty'])}) — {int(x['total']):,} ₫</li>"
            for x in mapped_lines
        )
        note_title = f"[WooCommerce] Đơn #{order_id} - {full_name}"[:140]
        if not frappe.db.exists("FCRM Note", {"title": note_title}):
            frappe.get_doc({
                "doctype": "FCRM Note",
                "title": note_title,
                "content": f"<p><b>Đơn hàng WooCommerce #{escape_html(order_id)}</b> (Trạng thái: {escape_html(woo_status)})<br>"
                           f"<b>Khách hàng:</b> {escape_html(full_name)} — SĐT: {escape_html(phone)}<br>"
                           f"<b>Địa chỉ:</b> {escape_html(billing.get('address_1', ''))} {escape_html(billing.get('city', ''))}<br>"
                           f"<b>Tổng tiền:</b> {int(grand_total):,} VNĐ<br><b>Sales Order:</b> {escape_html(so_name)}</p><ul>{lines_html}</ul>",
                "reference_doctype": "CRM Deal",
                "reference_docname": deal_doc.name,
            }).insert(ignore_permissions=True)

        res = {
            "status": "ok",
            "order_id": order_id,
            "lead": lead_doc.name,
            "lead_created": lead_created,
            "deal": deal_doc.name,
            "deal_created": deal_created,
            "customer": cust_name,
            "sales_order": so_name,
            "owner": owner,
            "grand_total_vnd": grand_total,
            "mapped_items": mapped_lines,
        }
        if so_name and frappe.db.exists("Sales Order", so_name):
            if frappe.get_meta("Sales Order").has_field("custom_crm_deal"):
                frappe.db.set_value("Sales Order", so_name, "custom_crm_deal", deal_doc.name)
            if frappe.get_meta("CRM Deal").has_field("custom_sales_order"):
                frappe.db.set_value("CRM Deal", deal_doc.name, "custom_sales_order", so_name)
        res["integration_request"] = _log_integration_request(
            "WooCommerce DMX", payload, "Completed", res, ref_dt="CRM Deal", ref_name=deal_doc.name
        )
        frappe.db.commit()
        return res
    except Exception as e:
        frappe.db.rollback()
        _log_integration_request("WooCommerce DMX", payload, "Failed", error=frappe.get_traceback())
        frappe.db.commit()
        frappe.local.response["http_status_code"] = 500
        return {"status": "error", "message": str(e)}


@frappe.whitelist(methods=["POST"])
def post_deal_log_note(deal_name, body=""):
    """Callback từ n8n ghi log note xác nhận Telegram lên CRM Deal (A7f & B5.4)."""
    if not deal_name or not frappe.db.exists("CRM Deal", deal_name):
        frappe.throw(f"Không tìm thấy cơ hội {deal_name}", frappe.DoesNotExistError)
    frappe.get_doc("CRM Deal", deal_name).check_permission("write")

    msg = str(body or "").strip()
    prefix = TELEGRAM_PREFIX
    if not msg.startswith(prefix):
        msg = f"{prefix}: {msg}" if msg else f"{prefix} cho cơ hội {deal_name}"

    comment = frappe.get_doc({
        "doctype": "Comment",
        "comment_type": "Comment",
        "reference_doctype": "CRM Deal",
        "reference_name": deal_name,
        "comment_email": frappe.session.user,
        "content": f"<p>{escape_html(msg)}</p>",
    }).insert(ignore_permissions=True)

    frappe.get_doc({
        "doctype": "FCRM Note",
        "title": msg[:140],
        "content": f"<p>{escape_html(msg)}</p>",
        "reference_doctype": "CRM Deal",
        "reference_docname": deal_name,
    }).insert(ignore_permissions=True)

    frappe.db.commit()
    return {"status": "ok", "deal": deal_name, "comment": comment.name, "body": msg}
