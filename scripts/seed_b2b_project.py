"""
Seed dữ liệu demo Idempotent cho Quy trình Cá nhân #2 (24521756 - Thạch Thanh Thủy):
"Bán hàng Dự án B2B, Xét duyệt Công nợ Trả sau & Điều phối Giao lắp Đa đợt (CO/CQ)"

Chạy trong container Frappe:
    docker compose exec -w /home/frappe/frappe-bench/sites frappe ../env/bin/python /workspace/scripts/seed_b2b_project.py dmx.localhost
"""
import os
import sys

import frappe
from frappe.utils import add_days, add_to_date, get_datetime, nowdate

SITE = sys.argv[1] if len(sys.argv) > 1 else "dmx.localhost"
CUSTOMER_NAME = "Khách sạn Hoa Sen Quận 1"
TAX_ID = "0312456789"
PROJECT_NAME = "Dự án nâng cấp 10 Máy lạnh & 10 Tivi – Khách sạn Hoa Sen Quận 1"
DMX_COMPANY = "Công ty CP Thế Giới Di Động - Điện Máy Xanh"
TERRITORY = "Miền Nam"
CREDIT_LIMIT = 500_000_000

ABC_RATES = {
    "Tư vấn bán hàng": 80_000.0,
    "Khảo sát lắp đặt": 150_000.0,
    "Giao hàng & Lắp đặt Tận Tâm": 180_000.0,
}


def log(msg):
    print(f"[B2B-SEED] {msg}", flush=True)


def init_site(site):
    sites_path = "/home/frappe/frappe-bench/sites"
    if not os.path.isdir(sites_path):
        sites_path = os.getcwd()
    frappe.init(site=site, sites_path=sites_path)
    frappe.connect()
    frappe.set_user("Administrator")
    frappe.local.conf.mute_emails = 1


def ensure_b2b_customer():
    company = DMX_COMPANY if frappe.db.exists("Company", DMX_COMPANY) else frappe.defaults.get_global_default("company")
    if frappe.db.exists("Customer", CUSTOMER_NAME):
        cust = frappe.get_doc("Customer", CUSTOMER_NAME)
    else:
        cust = frappe.get_doc({
            "doctype": "Customer",
            "customer_name": CUSTOMER_NAME,
            "customer_type": "Company",
            "customer_group": "Doanh nghiệp B2B" if frappe.db.exists("Customer Group", "Doanh nghiệp B2B") else "Commercial",
            "territory": "TP. Hồ Chí Minh" if frappe.db.exists("Territory", "TP. Hồ Chí Minh") else "All Territories",
            "default_currency": "VND",
            "mobile_no": "0903222333",
            "email_id": "hoasen.hotel@b2b.example.com",
        })
        cust.insert(ignore_permissions=True)

    changed = False
    if (cust.tax_id or "").strip() != TAX_ID:
        cust.tax_id = TAX_ID
        changed = True
    # Hạn mức 500tr = dư nợ cũ của khách + dự án 257,4tr (vẫn giữ kiểm soát hạn mức thật của ERPNext, không bypass)
    row = next((r for r in (cust.credit_limits or []) if r.company == company), None) if company else None
    if company and row is None:
        cust.append("credit_limits", {"company": company, "credit_limit": CREDIT_LIMIT, "bypass_credit_limit_check": 0})
        changed = True
    elif row is not None and (float(row.credit_limit or 0) < CREDIT_LIMIT or row.bypass_credit_limit_check):
        row.credit_limit = CREDIT_LIMIT
        row.bypass_credit_limit_check = 0
        changed = True
    if changed:
        cust.save(ignore_permissions=True)
    return cust.name, company


def ensure_lead_and_deal(customer_name):
    owner = "24521756@gm.uit.edu.vn" if frappe.db.exists("User", "24521756@gm.uit.edu.vn") else "Administrator"
    lead_name = frappe.db.get_value("CRM Lead", {"first_name": CUSTOMER_NAME, "custom_product_interest": PROJECT_NAME}, "name")
    if not lead_name:
        lead = frappe.get_doc({
            "doctype": "CRM Lead",
            "first_name": CUSTOMER_NAME,
            "mobile_no": "0903222333",
            "email": "hoasen.hotel@b2b.vn",
            "source": "Hotline DMX" if frappe.db.exists("CRM Lead Source", "Hotline DMX") else None,
            "status": "Qualified" if frappe.db.exists("CRM Lead Status", "Qualified") else "Mới",
            "lead_owner": owner,
            "territory": TERRITORY,
            "custom_sales_team": "Đội Kinh doanh Cửa hàng",
            "annual_revenue": 257_416_000,
            "custom_product_interest": PROJECT_NAME,
            "custom_payment_method": "Công nợ B2B",
            "custom_installation_survey": "Cần khảo sát lắp đặt phức tạp",
            "custom_vip_tier": "Khách hàng Doanh nghiệp (B2B)",
        })
        lead.insert(ignore_permissions=True)
        lead_name = lead.name

    deal_name = frappe.db.get_value("CRM Deal", {"custom_product_interest": PROJECT_NAME}, "name")
    if not deal_name:
        org_name = frappe.db.get_value("CRM Organization", {"organization_name": CUSTOMER_NAME}, "name")
        if not org_name:
            org = frappe.get_doc({
                "doctype": "CRM Organization",
                "organization_name": CUSTOMER_NAME,
                "currency": "VND",
            })
            org.insert(ignore_permissions=True)
            org_name = org.name

        deal = frappe.get_doc({
            "doctype": "CRM Deal",
            "organization": org_name,
            "lead": lead_name,
            "mobile_no": "0903222333",
            "email": "hoasen.hotel@b2b.vn",
            "territory": TERRITORY,
            "custom_sales_team": "Đội Kinh doanh Cửa hàng",
            "erpnext_customer": customer_name,
            "status": "Hoàn tất" if frappe.db.exists("CRM Deal Status", "Hoàn tất") else "Chốt đơn & Giao lắp",
            "deal_owner": owner,
            "source": "Hotline DMX" if frappe.db.exists("CRM Lead Source", "Hotline DMX") else None,
            "expected_deal_value": 279_800_000,
            "deal_value": 257_416_000,
            "expected_closure_date": add_days(nowdate(), 7),
            "custom_product_interest": PROJECT_NAME,
            "custom_payment_method": "Công nợ B2B",
            "custom_installation_survey": "Cần khảo sát lắp đặt phức tạp",
            "custom_vip_tier": "Khách hàng Doanh nghiệp (B2B)",
            "custom_marketing_cost": 140_000,
            "custom_sales_consult_cost": 160_000,
            "custom_install_warranty_cost": 1_740_000,
            "custom_total_abc_cost": 2_040_000,
            "custom_estimated_clv": 463_350_000,
            "custom_net_profit": round(257_416_000 * 0.27 - 2_040_000),
        })
        deal.insert(ignore_permissions=True)
        deal_name = deal.name
    return lead_name, deal_name


def ensure_service_order_and_survey(customer_name, deal_name):
    so_name = frappe.db.get_value("DMX Service Order", {"customer_name": customer_name, "crm_deal": deal_name}, "name")
    today = nowdate()
    if not so_name:
        so = frappe.get_doc({
            "doctype": "DMX Service Order",
            "customer_name": customer_name,
            "phone": "0903222333",
            "email": "hoasen.hotel@b2b.vn",
            "store": "ĐMX Nguyễn Thị Minh Khai Q.1",
            "store_code": "DMX-HCM-01",
            "address": "120 Lê Thánh Tôn, Phường Bến Thành, Quận 1, TP. Hồ Chí Minh",
            "creator_name": "Thạch Thanh Thủy",
            "status": "Đang xử lý",
            "crm_deal": deal_name,
            "batches": [
                {
                    "batch_type": "Chỉ giao tận nơi",
                    "items_desc": "Đợt 1: Giao 10 Máy lạnh Daikin Inverter 1HP (ML-DK-1HP) + Khảo sát tầng 2-5",
                    "batch_status": "Hoàn tất",
                    "requested_at": f"{today} 09:00:00",
                    "confirmed_at": f"{today} 09:00:00",
                    "confirmed_end": f"{today} 11:00:00",
                    "department": "Giao nhận",
                    "assignee": "Đội xe tải B2B Q.1",
                    "result_note": "Đã giao đủ 10 bộ máy lạnh tại sảnh kỹ thuật khách sạn.",
                },
                {
                    "batch_type": "Giao kèm lắp",
                    "items_desc": "Đợt 2: Lắp đặt hoàn thiện 10 Máy lạnh + 10 Tivi Sony 55 inch & bàn giao CO/CQ",
                    "batch_status": "Đã phân công",
                    "requested_at": f"{add_days(today, 2)} 14:00:00",
                    "confirmed_at": f"{add_days(today, 2)} 14:00:00",
                    "confirmed_end": f"{add_days(today, 2)} 16:00:00",
                    "department": "Kỹ thuật giao lắp & dịch vụ",
                    "assignee": "Tổ Kỹ thuật Tận Tâm Dự án 01",
                },
            ],
        })
        so.insert(ignore_permissions=True)
        so_name = so.name

    sv_name = frappe.db.get_value("DMX Service Survey", {"order": so_name}, "name")
    if not sv_name:
        sv = frappe.get_doc({
            "doctype": "DMX Service Survey",
            "order": so_name,
            "batch_no": 1,
            "status": "Đã khảo sát",
            "technician": "Nguyễn Văn An (Tổ trưởng Tận Tâm)",
            "project": PROJECT_NAME,
            "building_type": "Văn phòng / Cửa hàng",
            "survey_reason": "Khảo sát đường ống đồng âm tường và quy định thi công Ban quản lý Khách sạn Hoa Sen",
            "indoor_pos": "10 phòng VIP tầng 2 đến tầng 5",
            "outdoor_pos": "Sân thượng kỹ thuật tầng 6 (giá đỡ kẽm)",
            "pipe_length": 45.0,
            "pipe_standard": 50.0,
            "building_rules": "Thi công 08:30–11:30 và 13:30–17:00, mang thẻ nhà thầu ĐMX",
            "height_method": "Thang chữ A chuyên dụng trong phòng",
            "tech_note": "Đủ điều kiện lắp đặt Đợt 2, không phát sinh giàn giáo.",
            "customer_signed": 1,
            "readiness": 100,
        })
        sv.insert(ignore_permissions=True)
        sv_name = sv.name
    return so_name, sv_name


def ensure_b2b_approval(customer_name, deal_name, service_order_name, docs=None):
    docs = docs or {}
    existing = frappe.db.get_value("DMX B2B Credit Approval", {"project_name": PROJECT_NAME}, "name")
    if existing:
        frappe.db.set_value("DMX B2B Credit Approval", existing, "requested_credit_limit", CREDIT_LIMIT)
        for k, v in docs.items():
            if v and not frappe.db.get_value("DMX B2B Credit Approval", existing, k):
                frappe.db.set_value("DMX B2B Credit Approval", existing, k, v)
        return existing

    approver = "admin.dmx@dmx.vn" if frappe.db.exists("User", "admin.dmx@dmx.vn") else "Administrator"
    doc = frappe.get_doc({
        "doctype": "DMX B2B Credit Approval",
        "customer": customer_name,
        "crm_deal": deal_name,
        "tax_id": TAX_ID,
        "project_name": PROJECT_NAME,
        "building_type": "Khách sạn / Resort",
        "order_value": 279_800_000,
        "discount_pct": 8,
        "payment_term_days": "Công nợ 30 ngày",
        "requested_credit_limit": CREDIT_LIMIT,
        "approval_status": "Đã duyệt hạn mức",
        "approved_by": approver,
        "co_cq_required": 1,
        "co_cq_status": "Đã đủ CO/CQ",
        "dmx_service_order": service_order_name,
        "quotation": docs.get("quotation"),
        "sales_order": docs.get("sales_order"),
        "sales_invoice": docs.get("sales_invoice"),
        "notes": "Đã đối chiếu MST, Hợp đồng nguyên tắc 2026 và đủ bộ CO/CQ Daikin & Sony.",
    })
    doc.insert(ignore_permissions=True)
    return doc.name


def ensure_b2b_erp_docs(customer_name, company):
    """Báo giá -> Đơn hàng -> Hóa đơn cho dự án (10 máy lạnh + 10 tivi, chiết khấu 8% => 257.416.000đ). Idempotent theo tag."""
    tag = "B2B-HOASEN-Q1"
    tv = "TV-SN-55BRV" if frappe.db.exists("Item", "TV-SN-55BRV") else "TV-SS-55QLED"
    lines = [("ML-DK-1HP", 10, 10_490_000), (tv, 10, 17_490_000)]
    discount = 279_800_000 * 0.08
    wh = frappe.db.get_value("Warehouse", {"company": company, "is_group": 0}, "name")
    wh_extra = {"warehouse": wh} if wh else {}

    def rows(extra):
        return [{"item_code": i, "qty": q, "rate": r, **extra} for i, q, r in lines]

    out = {}
    qn = frappe.db.get_value("Quotation", {"party_name": customer_name, "terms": ["like", f"%{tag}%"]}, "name")
    if not qn:
        q = frappe.get_doc({
            "doctype": "Quotation", "quotation_to": "Customer", "party_name": customer_name, "company": company,
            "transaction_date": nowdate(), "valid_till": add_days(nowdate(), 14), "currency": "VND",
            "order_type": "Sales", "apply_discount_on": "Grand Total", "discount_amount": discount,
            "terms": f"[{tag}] Dự án B2B: chiết khấu bậc thang 8%, công nợ 30 ngày, kèm CO/CQ.",
            "items": rows({}),
        })
        q.insert(ignore_permissions=True)
        q.submit()
        qn = q.name
    out["quotation"] = qn

    son = frappe.db.get_value("Sales Order", {"po_no": tag}, "name")
    if not son:
        so = frappe.get_doc({
            "doctype": "Sales Order", "customer": customer_name, "company": company, "po_no": tag,
            "transaction_date": nowdate(), "delivery_date": add_days(nowdate(), 7), "currency": "VND",
            "apply_discount_on": "Grand Total", "discount_amount": discount,
            "items": rows({"delivery_date": add_days(nowdate(), 7), **wh_extra}),
        })
        so.insert(ignore_permissions=True)
        so.submit()
        son = so.name
    out["sales_order"] = son

    # Hóa đơn gắn vào dòng Sales Order để ERPNext trừ dư nợ đơn hàng khi kiểm tra hạn mức công nợ
    so_items = {r.item_code: r.name for r in frappe.get_all("Sales Order Item", filters={"parent": son}, fields=["name", "item_code"], order_by="idx")}
    sin = frappe.db.get_value("Sales Invoice", {"po_no": tag}, "name")
    if not sin:
        si = frappe.get_doc({
            "doctype": "Sales Invoice", "customer": customer_name, "company": company, "po_no": tag,
            "posting_date": nowdate(), "set_posting_time": 1, "due_date": add_days(nowdate(), 30), "currency": "VND",
            "update_stock": 0, "apply_discount_on": "Grand Total", "discount_amount": discount,
            "items": [
                {**row, "sales_order": son, "so_detail": so_items.get(row["item_code"])}
                for row in rows(wh_extra)
            ],
        })
        si.insert(ignore_permissions=True)
        si.submit()
        sin = si.name
    out["sales_invoice"] = sin
    return out


def ensure_abc_timesheet(customer_name, company):
    note_marker = "ABC Dự án B2B Hoa Sen Q1 (24521756)"
    if frappe.db.exists("Timesheet", {"note": note_marker}):
        return frappe.db.get_value("Timesheet", {"note": note_marker}, "name")

    emp = frappe.db.get_value("Employee", {"status": "Active"}, "name")
    if not emp:
        return None

    logs = []
    cursor = get_datetime(f"{add_days(nowdate(), -1)} 08:00:00")
    for act, hrs in (("Tư vấn bán hàng", 2.0), ("Khảo sát lắp đặt", 2.0), ("Giao hàng & Lắp đặt Tận Tâm", 8.0)):
        if frappe.db.exists("Activity Type", act):
            rate = ABC_RATES[act]
            logs.append({
                "activity_type": act,
                "from_time": cursor,
                "to_time": add_to_date(cursor, hours=hrs),
                "hours": hrs,
                "costing_rate": rate,
                "costing_amount": hrs * rate,
                "completed": 1,
            })
            cursor = add_to_date(cursor, hours=hrs)
    if not logs:
        return None

    ts = frappe.get_doc({
        "doctype": "Timesheet",
        "company": company,
        "employee": emp,
        "customer": customer_name,
        "note": note_marker,
        "time_logs": logs,
    })
    ts.insert(ignore_permissions=True)
    ts.submit()
    return ts.name


def main():
    init_site(SITE)
    try:
        cust, company = ensure_b2b_customer()
        lead, deal = ensure_lead_and_deal(cust)
        so, sv = ensure_service_order_and_survey(cust, deal)
        docs = ensure_b2b_erp_docs(cust, company)
        b2b = ensure_b2b_approval(cust, deal, so, docs)
        ts = ensure_abc_timesheet(cust, company)
        frappe.db.commit()
        log(f"Hoàn tất seed B2B: Customer={cust}, Lead={lead}, Deal={deal}, Approval={b2b}, Docs={docs}, Dispatch={so}, Survey={sv}, Timesheet={ts}")
    finally:
        frappe.destroy()


if __name__ == "__main__":
    main()
