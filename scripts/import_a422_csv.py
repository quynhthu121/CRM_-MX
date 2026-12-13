"""
Import tự động trọn bộ 9 file CSV chuẩn A4.2.2 từ `data/csv_a422/` vào site Frappe/ERPNext/CRM
theo đúng thứ tự phụ thuộc khóa ngoại `01` -> `09`, sau đó in bảng kiểm chứng thực tế từ DB.

Chạy bên trong bench (đứng ở thư mục frappe-bench/sites):
    ../env/bin/python /workspace/scripts/import_a422_csv.py dmx.localhost

Idempotent: chạy lại nhiều lần không tạo bản ghi trùng lặp.
"""
import csv
import os
import sys
from datetime import datetime, timedelta

import frappe
from frappe.utils import flt

SITE = sys.argv[1] if len(sys.argv) > 1 else "dmx.localhost"
REPO = os.environ.get("REPO_DIR", os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
CSV_DIR = os.path.join(REPO, "data", "csv_a422")
COMPANY = "Công ty CP Thế Giới Di Động - Điện Máy Xanh"
ABBR = "DMX"


def log(msg):
    print(f"[import-a422] {msg}", flush=True)


def read_csv(filename):
    path = os.path.join(CSV_DIR, filename)
    with open(path, "r", encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def import_01_items():
    rows = read_csv("01_items.csv")
    created = skipped = 0
    root_ig = frappe.db.get_value("Item Group", {"is_group": 1, "parent_item_group": ("is", "not set")}, "name") or "All Item Groups"
    for g in (
        "Điện tử - Nghe nhìn",
        "Điện lạnh & Điều hòa",
        "Gia dụng & Lọc nước",
        "Điện thoại & Tablet",
        "Laptop & Thiết bị văn phòng",
        "Phụ kiện & Vật tư lắp đặt",
        "Dịch vụ & Bảo hành Tận Tâm",
    ):
        if not frappe.db.exists("Item Group", g):
            frappe.get_doc({
                "doctype": "Item Group",
                "item_group_name": g,
                "parent_item_group": root_ig,
            }).insert(ignore_permissions=True)

    for r in rows:
        code = r["item_code"].strip()
        rate = flt(r["standard_rate"])
        name = r["item_name"].strip()
        ig = r["item_group"].strip()
        desc = r["description"].strip()
        if not frappe.db.exists("Item", code):
            is_stock = int(r["is_stock_item"])
            frappe.get_doc({
                "doctype": "Item",
                "item_code": code,
                "item_name": name,
                "item_group": ig,
                "stock_uom": r["stock_uom"].strip() or "Nos",
                "is_stock_item": is_stock,
                "standard_rate": rate,
                "valuation_rate": round(rate * 0.75) if is_stock else 0,
                "description": desc,
            }).insert(ignore_permissions=True)
            created += 1
        else:
            frappe.db.set_value("Item", code, {
                "item_name": name,
                "item_group": ig,
                "standard_rate": rate,
                "description": desc,
            })
            skipped += 1

        if frappe.db.exists("Price List", "Standard Selling"):
            ip_name = frappe.db.get_value("Item Price", {"item_code": code, "price_list": "Standard Selling"}, "name")
            if not ip_name:
                frappe.get_doc({
                    "doctype": "Item Price",
                    "item_code": code,
                    "price_list": "Standard Selling",
                    "currency": "VND",
                    "price_list_rate": rate,
                }).insert(ignore_permissions=True)
            else:
                frappe.db.set_value("Item Price", ip_name, "price_list_rate", rate)

        if frappe.db.exists("DocType", "CRM Product") and not frappe.db.exists("CRM Product", code):
            try:
                frappe.get_doc({
                    "doctype": "CRM Product",
                    "product_code": code,
                    "product_name": r["item_name"].strip(),
                    "standard_rate": rate,
                }).insert(ignore_permissions=True)
            except Exception:
                pass

    frappe.db.commit()
    log(f"01_items.csv -> tạo mới {created}, bỏ qua {skipped}")


def import_02_customers():
    rows = read_csv("02_customers.csv")
    created = skipped = 0
    root_cg = frappe.db.get_value("Customer Group", {"is_group": 1, "parent_customer_group": ("is", "not set")}, "name") or "All Customer Groups"
    for cg in ("Khách lẻ", "Khách VIP", "Doanh nghiệp B2B", "Khách nhạy giá"):
        if not frappe.db.exists("Customer Group", cg):
            frappe.get_doc({
                "doctype": "Customer Group",
                "customer_group_name": cg,
                "parent_customer_group": root_cg,
            }).insert(ignore_permissions=True)

    for r in rows:
        cname = r["customer_name"].strip()
        if not frappe.db.exists("Customer", cname):
            frappe.get_doc({
                "doctype": "Customer",
                "customer_name": cname,
                "customer_type": r["customer_type"].strip(),
                "customer_group": r["customer_group"].strip(),
                "territory": r["territory"].strip(),
                "default_currency": "VND",
                "mobile_no": r["mobile_no"].strip(),
                "email_id": r["email_id"].strip(),
            }).insert(ignore_permissions=True)
            created += 1
        else:
            # Cập nhật customer_group nếu khách cũ chưa phân khúc rõ (VD: 3 khách cũ nâng lên Khách VIP)
            cur_cg = frappe.db.get_value("Customer", cname, "customer_group")
            if cur_cg != r["customer_group"].strip():
                frappe.db.set_value("Customer", cname, "customer_group", r["customer_group"].strip())
            skipped += 1

    frappe.db.commit()
    log(f"02_customers.csv -> tạo mới {created}, bỏ qua {skipped}")


def import_03_crm_leads():
    rows = read_csv("03_crm_leads.csv")
    meta = frappe.get_meta("CRM Lead")
    created = skipped = 0
    for r in rows:
        email = r["email"].strip()
        if frappe.db.exists("CRM Lead", {"email": email}):
            skipped += 1
            continue
        payload = {
            "doctype": "CRM Lead",
            "first_name": r["first_name"].strip(),
            "last_name": r["last_name"].strip(),
            "mobile_no": r["mobile_no"].strip(),
            "email": email,
            "source": r["source"].strip(),
            "status": r["status"].strip(),
            "territory": r["territory"].strip(),
            "industry": r["industry"].strip(),
            "lead_owner": r["lead_owner"].strip(),
            "organization": r["organization"].strip(),
            "annual_revenue": flt(r["annual_revenue"]),
            "lost_reason": r["lost_reason"].strip() or None,
        }
        for cf in ("custom_product_interest", "custom_payment_method", "custom_installation_survey", "custom_vip_tier"):
            if meta.has_field(cf):
                payload[cf] = r[cf].strip()
        frappe.get_doc(payload).insert(ignore_permissions=True)
        created += 1

    frappe.db.commit()
    log(f"03_crm_leads.csv -> tạo mới {created}, bỏ qua {skipped}")


def import_04_crm_deals():
    rows = read_csv("04_crm_deals.csv")
    meta = frappe.get_meta("CRM Deal")
    created = skipped = 0
    for r in rows:
        ref = r["deal_ref"].strip()
        org = r["organization"].strip()
        # Dùng organization + custom_product_interest + expected_deal_value hoặc comment ref để chống trùng
        if frappe.db.exists("Comment", {"reference_doctype": "CRM Deal", "content": ("like", f"%{ref}%")}):
            skipped += 1
            continue

        if not frappe.db.exists("CRM Organization", org):
            frappe.get_doc({
                "doctype": "CRM Organization",
                "organization_name": org,
                "industry": "Bán lẻ điện máy",
                "territory": r["territory"].strip(),
                "currency": "VND",
            }).insert(ignore_permissions=True)

        cname = r["customer_name"].strip()
        contact = frappe.db.get_value("Contact", {"first_name": cname})
        if not contact:
            c = frappe.get_doc({
                "doctype": "Contact",
                "first_name": cname,
                "phone_nos": [{"phone": r["mobile_no"].strip(), "is_primary_mobile_no": 1}],
                "email_ids": [{"email_id": r["email"].strip(), "is_primary": 1}],
            })
            c.insert(ignore_permissions=True)
            contact = c.name

        val = flt(r["expected_deal_value"])
        payload = {
            "doctype": "CRM Deal",
            "organization": org,
            "status": r["status"].strip(),
            "probability": flt(r["probability"]),
            "expected_deal_value": val,
            "deal_owner": r["deal_owner"].strip(),
            "first_name": cname,
            "lead_name": cname,
            "expected_closure_date": r["expected_closure_date"].strip(),
            "territory": r["territory"].strip(),
            "source": r["source"].strip(),
            "currency": "VND",
            "contacts": [{"contact": contact, "is_primary": 1}],
            "lost_reason": r["lost_reason"].strip() or None,
            "lost_notes": r["lost_notes"].strip() or None,
        }
        if meta.has_field("deal_value"):
            payload["deal_value"] = val
        if meta.has_field("annual_revenue"):
            payload["annual_revenue"] = val
        for cf in ("custom_product_interest", "custom_payment_method", "custom_installation_survey", "custom_vip_tier"):
            if meta.has_field(cf):
                payload[cf] = r[cf].strip()

        doc = frappe.get_doc(payload)
        doc.insert(ignore_permissions=True)
        # Cập nhật creation theo ngày mùa vụ 2026 để biểu đồ mùa vụ A4.6 chính xác
        cdate = r["creation_date"].strip() + " 09:30:00"
        frappe.db.sql("UPDATE `tabCRM Deal` SET creation=%s WHERE name=%s", (cdate, doc.name))
        doc.add_comment("Comment", f"Mã tham chiếu A4.2.2: {ref} | Khách hàng: {cname}")
        created += 1

    frappe.db.commit()
    log(f"04_crm_deals.csv -> tạo mới {created}, bỏ qua {skipped}")


def import_05_quotations():
    rows = read_csv("05_quotations.csv")
    created = skipped = 0
    for r in rows:
        ref = r["ref_code"].strip()
        if frappe.db.exists("Quotation", {"title": ("like", f"%{ref}%")}):
            skipped += 1
            continue
        if frappe.db.exists("Quotation", {"party_name": r["customer_name"].strip(), "transaction_date": r["transaction_date"].strip()}):
            skipped += 1
            continue
        q = frappe.get_doc({
            "doctype": "Quotation",
            "quotation_to": "Customer",
            "party_name": r["customer_name"].strip(),
            "company": COMPANY,
            "transaction_date": r["transaction_date"].strip(),
            "valid_till": r["valid_till"].strip(),
            "currency": "VND",
            "selling_price_list": "Standard Selling",
            "order_type": "Sales",
            "items": [{
                "item_code": r["item_code"].strip(),
                "qty": flt(r["qty"]),
                "rate": flt(r["rate"]),
            }],
            "terms": f"[{ref}] {r['terms'].strip()}",
        })
        q.insert(ignore_permissions=True)
        q.db_set("owner", r["owner_email"].strip())
        created += 1

    frappe.db.commit()
    log(f"05_quotations.csv -> tạo mới {created}, bỏ qua {skipped}")


def import_06_sales_orders():
    rows = read_csv("06_sales_orders.csv")
    created = skipped = 0
    for r in rows:
        po_no = r["po_no"].strip()
        if frappe.db.exists("Sales Order", {"po_no": po_no}):
            skipped += 1
            continue
        items = [{
            "item_code": r["item_code"].strip(),
            "qty": flt(r["qty"]),
            "rate": flt(r["rate"]),
            "delivery_date": r["delivery_date"].strip(),
        }]
        if int(r["add_install_service"]) == 1 and frappe.db.exists("Item", "DV-LAPDAT"):
            items.append({
                "item_code": "DV-LAPDAT",
                "qty": 1,
                "rate": 350000,
                "delivery_date": r["delivery_date"].strip(),
            })
        so = frappe.get_doc({
            "doctype": "Sales Order",
            "customer": r["customer_name"].strip(),
            "company": COMPANY,
            "po_no": po_no,
            "transaction_date": r["transaction_date"].strip(),
            "delivery_date": r["delivery_date"].strip(),
            "currency": "VND",
            "selling_price_list": "Standard Selling",
            "items": items,
        })
        so.insert(ignore_permissions=True)
        so.submit()
        created += 1

    frappe.db.commit()
    log(f"06_sales_orders.csv -> tạo mới & submit {created}, bỏ qua {skipped}")


def import_07_sales_invoices():
    rows = read_csv("07_sales_invoices.csv")
    created = skipped = 0
    for r in rows:
        po_no = r["po_no"].strip()
        if frappe.db.exists("Sales Invoice", {"po_no": po_no}):
            skipped += 1
            continue
        inv = frappe.get_doc({
            "doctype": "Sales Invoice",
            "customer": r["customer_name"].strip(),
            "company": COMPANY,
            "po_no": po_no,
            "set_posting_time": 1,
            "posting_date": r["posting_date"].strip(),
            "due_date": r["due_date"].strip(),
            "currency": "VND",
            "selling_price_list": "Standard Selling",
            "update_stock": 0,
            "items": [{
                "item_code": r["item_code"].strip(),
                "qty": flt(r["qty"]),
                "rate": flt(r["rate"]),
            }],
        })
        inv.insert(ignore_permissions=True)
        inv.submit()
        created += 1

    frappe.db.commit()
    log(f"07_sales_invoices.csv -> tạo mới & submit {created}, bỏ qua {skipped}")


def import_08_timesheets():
    rows = read_csv("08_timesheets.csv")
    created = skipped = 0
    emp_map = {
        e.user_id: e.name
        for e in frappe.get_all("Employee", fields=["name", "user_id"])
        if e.user_id
    }
    ts_meta = frappe.get_meta("Timesheet")
    td_meta = frappe.get_meta("Timesheet Detail")

    for r in rows:
        ts_ref = r["ts_ref"].strip()
        if frappe.db.exists("Timesheet", {"note": ("like", f"%{ts_ref}%")}):
            skipped += 1
            continue
        emp = emp_map.get(r["employee_email"].strip())
        if not emp:
            emp = next(iter(emp_map.values()))
        from_dt = datetime.strptime(r["from_date"].strip() + " 08:30:00", "%Y-%m-%d %H:%M:%S")
        hrs = flt(r["hours"])
        to_dt = from_dt + timedelta(hours=hrs)
        act = r["activity_type"].strip()
        cc = r["cost_center"].strip()
        rate = flt(r["costing_rate"])

        detail = {
            "activity_type": act,
            "from_time": from_dt.strftime("%Y-%m-%d %H:%M:%S"),
            "to_time": to_dt.strftime("%Y-%m-%d %H:%M:%S"),
            "hours": hrs,
            "costing_rate": rate,
            "costing_amount": hrs * rate,
            "completed": 1,
            "description": f"[{ts_ref}] {r['note'].strip()}",
        }
        if td_meta.has_field("is_billable"):
            detail["is_billable"] = 0

        payload = {
            "doctype": "Timesheet",
            "company": COMPANY,
            "employee": emp,
            "customer": r["customer_name"].strip(),
            "note": f"[{ts_ref}] {r['note'].strip()}",
            "time_logs": [detail],
        }
        if ts_meta.has_field("cost_center") and frappe.db.exists("Cost Center", cc):
            payload["cost_center"] = cc

        ts = frappe.get_doc(payload)
        ts.insert(ignore_permissions=True)
        ts.submit()
        created += 1

    frappe.db.commit()
    log(f"08_timesheets.csv -> tạo mới & submit {created}, bỏ qua {skipped}")


def import_09_crm_call_logs():
    if not frappe.db.exists("DocType", "CRM Call Log"):
        log("Bỏ qua 09_crm_call_logs.csv vì không tồn tại DocType CRM Call Log.")
        return
    rows = read_csv("09_crm_call_logs.csv")
    meta = frappe.get_meta("CRM Call Log")
    created = skipped = 0
    for r in rows:
        cid = r["call_id"].strip()
        if frappe.db.exists("CRM Call Log", cid) or frappe.db.exists("CRM Call Log", {"id": cid}):
            skipped += 1
            continue
        payload = {"doctype": "CRM Call Log"}
        if meta.has_field("id"):
            payload["id"] = cid
        if meta.has_field("type"):
            payload["type"] = r["type"].strip()
        if meta.has_field("status"):
            payload["status"] = r["status"].strip()
        if meta.has_field("from"):
            payload["from"] = r["from_number"].strip()
        if meta.has_field("to"):
            payload["to"] = r["to_number"].strip()
        if meta.has_field("duration"):
            payload["duration"] = int(r["duration"])
        if meta.has_field("start_time"):
            payload["start_time"] = r["start_time"].strip()
        if meta.has_field("note") and meta.get_field("note").fieldtype != "Link":
            payload["note"] = r["note"].strip()
        if meta.has_field("caller"):
            payload["caller"] = "admin.dmx@dmx.vn"
        if meta.has_field("receiver"):
            payload["receiver"] = "cskh01@dmx.vn"

        doc = frappe.get_doc(payload)
        doc.insert(ignore_permissions=True)
        if r["note"].strip() and (not meta.has_field("note") or meta.get_field("note").fieldtype == "Link"):
            doc.add_comment("Comment", r["note"].strip())
        created += 1

    frappe.db.commit()
    log(f"09_crm_call_logs.csv -> tạo mới {created}, bỏ qua {skipped}")


def verify_all():
    print("\n================ KIỂM CHỨNG DATABASE (A4.2.2) ================")
    print("1. Custom Fields trên CRM Lead & CRM Deal:")
    for dt in ("CRM Lead", "CRM Deal"):
        m = frappe.get_meta(dt)
        cfs = [f for f in ("custom_product_interest", "custom_payment_method", "custom_installation_survey", "custom_vip_tier") if m.has_field(f)]
        print(f"   - {dt}: {len(cfs)}/4 ({', '.join(cfs)})")

    print("\n2. Cost Center & 4 Activity Type (ABC Costing):")
    ccs = frappe.get_all("Cost Center", filters={"company": COMPANY, "is_group": 0}, pluck="name")
    print(f"   - Cost Centers ({len(ccs)}): {ccs}")
    acts = frappe.get_all("Activity Type", filters={"name": ["in", [
        "Tư vấn bán hàng", "Khảo sát lắp đặt", "Giao hàng & Lắp đặt Tận Tâm", "Bảo hành & Hỗ trợ kỹ thuật"
    ]]}, fields=["name", "costing_rate"])
    for a in acts:
        print(f"   - Activity Type: {a.name} = {flt(a.costing_rate):,.0f} VNĐ/giờ")

    print("\n3. Số lượng bản ghi thực tế trong DB:")
    for dt in ("Item", "Customer", "CRM Lead", "CRM Deal", "Quotation", "Sales Order", "Sales Invoice", "Timesheet", "CRM Call Log"):
        cnt = frappe.db.count(dt) if frappe.db.exists("DocType", dt) else -1
        print(f"   - {dt:<16}: {cnt}")

    print("\n4. Phân bố CRM Deal theo 6 giai đoạn:")
    stages = frappe.db.sql("SELECT status, COUNT(*) AS cnt, SUM(expected_deal_value) AS total_val FROM `tabCRM Deal` GROUP BY status ORDER BY cnt DESC", as_dict=True)
    for s in stages:
        print(f"   - {s.status:<24}: {s.cnt:>3} deals | Tổng giá trị: {flt(s.total_val):>15,.0f} VNĐ")

    print("\n5. Tổng chi phí ABC theo Activity Type (Timesheet docstatus=1):")
    ts_sum = frappe.db.sql("""
        SELECT td.activity_type, COUNT(*) AS logs, SUM(td.hours) AS total_hours, SUM(td.costing_amount) AS total_cost
        FROM `tabTimesheet Detail` td
        JOIN `tabTimesheet` t ON t.name = td.parent
        WHERE t.docstatus = 1
        GROUP BY td.activity_type
        ORDER BY total_cost DESC
    """, as_dict=True)
    grand_abc = 0
    for row in ts_sum:
        grand_abc += flt(row.total_cost)
        print(f"   - {row.activity_type:<30}: {row.logs:>2} lượt | {flt(row.total_hours):>5.1f}h | {flt(row.total_cost):>12,.0f} VNĐ")
    print(f"   => TỔNG CHI PHÍ ABC: {grand_abc:,.0f} VNĐ")

    print("\n6. Xác nhận 10 SKU WooCommerce trong bảng Item:")
    woo_skus = [
        "TV-SS-55QLED", "ML-DK-1HP", "ML-PN-15HP", "TL-PN-322L", "MG-LG-10KG",
        "MLN-KR-10LOI", "NCKD-PL-6L2", "NCD-SH-1L8", "LVS-SS-23L", "DV-LAPDAT",
    ]
    present = frappe.get_all("Item", filters={"name": ["in", woo_skus]}, pluck="name")
    print(f"   - Khớp WooCommerce: {len(present)}/10 -> {sorted(present)}")
    print("==============================================================\n")


def main():
    frappe.init(site=SITE, sites_path=".")
    frappe.connect()
    frappe.set_user("Administrator")
    try:
        import_01_items()
        import_02_customers()
        import_03_crm_leads()
        import_04_crm_deals()
        import_05_quotations()
        import_06_sales_orders()
        import_07_sales_invoices()
        import_08_timesheets()
        import_09_crm_call_logs()
        verify_all()
    finally:
        frappe.destroy()


if __name__ == "__main__":
    main()
