"""
Giai đoạn 0 - Khảo sát hệ thống Frappe/ERPNext/CRM Điện Máy Xanh (CHỈ ĐỌC - READ ONLY).
Không ghi bất kỳ bản ghi nào vào DB.

Chạy trong container Frappe:
    docker compose exec -w /home/frappe/frappe-bench/sites frappe ../env/bin/python /workspace/scripts/seed_ext/00_survey.py dmx.localhost
Hoặc chạy thử (chỉ in kế hoạch):
    docker compose exec -w /home/frappe/frappe-bench/sites frappe ../env/bin/python /workspace/scripts/seed_ext/00_survey.py dmx.localhost --dry-run
"""
import argparse
import json
import os
import sys

import frappe


DOCTYPES_TO_COUNT = [
    "CRM Lead",
    "CRM Deal",
    "CRM Organization",
    "Contact",
    "Customer",
    "Item",
    "Item Price",
    "Quotation",
    "Sales Order",
    "Delivery Note",
    "Sales Invoice",
    "Payment Entry",
    "Mode of Payment",
    "Stock Entry",
    "Warehouse",
    "Serial No",
    "Issue",
    "Issue Type",
    "Warranty Claim",
    "Timesheet",
    "Communication",
    "ToDo",
    "Note",
    "FCRM Note",
    "CRM Task",
    "CRM Call Log",
    "Supplier",
    "Supplier Group",
    "Product Bundle",
    "Pricing Rule",
    "Coupon Code",
    "DMX Service Order",
    "DMX Service Resource",
    "DMX Service Survey",
    "DMX Customer Appliance",
    "DMX Social Interaction",
    "Service Level Agreement",
    "CRM Service Level Agreement",
    "Activity Type",
    "Item Group",
    "Customer Group",
    "Sales Person",
    "Territory",
    "CRM Territory",
    "Email Queue",
]

DOCTYPES_FOR_META = [
    "CRM Lead",
    "CRM Deal",
    "Quotation",
    "Sales Order",
    "Sales Invoice",
    "Payment Entry",
    "Issue",
    "Warranty Claim",
    "Serial No",
    "Stock Entry",
    "Timesheet",
    "DMX Service Order",
    "DMX Customer Appliance",
    "DMX Social Interaction",
]


def safe_count(doctype, filters=None):
    if not frappe.db.exists("DocType", doctype):
        return None
    return frappe.db.count(doctype, filters or {})


def safe_all(doctype, fields=None, filters=None, order_by=None, limit=500):
    if not frappe.db.exists("DocType", doctype):
        return None
    meta = frappe.get_meta(doctype)
    valid_fields = ["name"]
    for f in (fields or []):
        if f == "name" or meta.has_field(f) or f in ("creation", "modified", "owner", "docstatus"):
            if f not in valid_fields:
                valid_fields.append(f)
    return frappe.get_all(
        doctype,
        fields=valid_fields,
        filters=filters or {},
        order_by=order_by,
        limit_page_length=limit,
    )


def extract_meta(doctype):
    if not frappe.db.exists("DocType", doctype):
        return None
    meta = frappe.get_meta(doctype)
    fields = []
    for f in meta.fields:
        if f.fieldtype in ("Section Break", "Column Break", "Tab Break", "HTML", "Button"):
            continue
        fields.append({
            "fieldname": f.fieldname,
            "label": f.label or "",
            "fieldtype": f.fieldtype,
            "options": f.options or "",
            "reqd": int(f.reqd or 0),
            "is_custom": int(getattr(f, "is_custom_field", 0) or (f.fieldname or "").startswith("custom_")),
        })
    return {
        "doctype": doctype,
        "is_submittable": int(meta.is_submittable or 0),
        "autoname": meta.autoname or "",
        "field_count": len(fields),
        "fields": fields,
    }


def collect_survey(site):
    os.chdir("/home/frappe/frappe-bench/sites")
    frappe.init(site=site, sites_path=".")
    frappe.connect()
    frappe.set_user("Administrator")

    try:
        db = frappe.db
        result = {"site": site}

        # 1. Đếm bản ghi theo DocType
        counts = {}
        for dt in DOCTYPES_TO_COUNT:
            counts[dt] = safe_count(dt)
        result["counts"] = counts

        # Breakdown Sales Invoice theo docstatus & is_return
        si_breakdown = {}
        if db.exists("DocType", "Sales Invoice"):
            rows = db.sql(
                """
                SELECT docstatus, is_return, COUNT(*) AS cnt
                FROM `tabSales Invoice`
                GROUP BY docstatus, is_return
                ORDER BY docstatus, is_return
                """,
                as_dict=True,
            )
            si_breakdown = [dict(r) for r in rows]
        result["sales_invoice_breakdown"] = si_breakdown

        # 2. Danh mục chuẩn & người dùng
        masters = {
            "crm_lost_reasons": safe_all("CRM Lost Reason", ["name", "lost_reason"]),
            "crm_lead_statuses": safe_all("CRM Lead Status", ["name", "lead_status", "type", "position"], order_by="position asc"),
            "crm_deal_statuses": safe_all("CRM Deal Status", ["name", "deal_status", "type", "position"], order_by="position asc"),
            "crm_lead_sources": safe_all("CRM Lead Source", ["name", "source_name"]),
            "sales_persons": safe_all("Sales Person", ["name", "sales_person_name", "is_group", "enabled"]),
            "warehouses": safe_all("Warehouse", ["name", "warehouse_name", "is_group", "warehouse_type", "company"]),
            "item_groups": safe_all("Item Group", ["name", "is_group", "parent_item_group"]),
            "customer_groups": safe_all("Customer Group", ["name", "is_group", "parent_customer_group"]),
            "issue_types": safe_all("Issue Type", ["name", "description"]),
            "supplier_groups": safe_all("Supplier Group", ["name", "is_group", "parent_supplier_group"]),
            "suppliers": safe_all("Supplier", ["name", "supplier_name", "supplier_group"]),
            "activity_types": safe_all("Activity Type", ["name", "billing_rate", "costing_rate"]),
            "territories": safe_all("Territory", ["name", "is_group", "parent_territory"]),
            "crm_territories": safe_all("CRM Territory", ["name", "territory_name"]),
            "service_level_agreements": safe_all("Service Level Agreement", ["name", "document_type", "enabled", "default_sla"]),
            "crm_slas": safe_all("CRM Service Level Agreement", ["name", "apply_on", "enabled", "default"]),
            "companies": safe_all("Company", ["name", "abbr", "default_currency", "default_receivable_account", "default_income_account"]),
            "price_lists": safe_all("Price List", ["name", "currency", "selling", "buying", "enabled"]),
        }

        # Mode of Payment kèm accounts
        mops = []
        if db.exists("DocType", "Mode of Payment"):
            for m in frappe.get_all("Mode of Payment", fields=["name", "type", "enabled"]):
                accts = frappe.get_all(
                    "Mode of Payment Account",
                    filters={"parent": m.name},
                    fields=["company", "default_account"],
                )
                mops.append({**dict(m), "accounts": [dict(a) for a in accts]})
        masters["modes_of_payment"] = mops

        # Users (enabled = 1) và roles
        users = []
        for u in frappe.get_all(
            "User",
            filters={"enabled": 1},
            fields=["name", "full_name", "user_type", "email"],
            order_by="name asc",
        ):
            roles = frappe.get_all(
                "Has Role",
                filters={"parent": u.name, "parenttype": "User"},
                pluck="role",
            )
            users.append({**dict(u), "roles": sorted(roles)})
        masters["enabled_users"] = users

        # Kiểm tra trùng SĐT trong dải 0900000001 - 0900000199
        fake_phone_collisions = {
            "Customer": db.sql(
                "SELECT name, mobile_no FROM tabCustomer WHERE mobile_no BETWEEN '0900000001' AND '0900000199'",
                as_dict=True,
            ),
            "CRM Lead": db.sql(
                "SELECT name, mobile_no FROM `tabCRM Lead` WHERE mobile_no BETWEEN '0900000001' AND '0900000199'",
                as_dict=True,
            ),
            "Contact": db.sql(
                "SELECT name, mobile_no FROM tabContact WHERE mobile_no BETWEEN '0900000001' AND '0900000199'",
                as_dict=True,
            ),
        }
        masters["fake_phone_collisions"] = {k: [dict(x) for x in v] for k, v in fake_phone_collisions.items()}

        # Danh sách Item hiện có (mã + nhóm + stock + giá)
        masters["existing_items"] = safe_all(
            "Item",
            ["item_code", "item_name", "item_group", "is_stock_item", "has_serial_no", "warranty_period", "standard_rate", "disabled"],
            order_by="item_code asc",
            limit=500,
        )
        result["masters"] = masters

        # 3. Metadata thật
        metas = {}
        for dt in DOCTYPES_FOR_META:
            metas[dt] = extract_meta(dt)
        # Lấy thêm child table contacts của CRM Deal nếu có
        if metas.get("CRM Deal"):
            for f in metas["CRM Deal"]["fields"]:
                if f["fieldname"] == "contacts" and f["options"]:
                    metas[f["options"]] = extract_meta(f["options"])
        result["metadata"] = metas

        # 4. An toàn Email & Scheduler
        site_cfg = frappe.get_site_config() or {}
        try:
            from frappe.utils.scheduler import is_scheduler_inactive
            sched_inactive = bool(is_scheduler_inactive())
        except Exception as exc:
            sched_inactive = f"error:{exc}"

        email_accounts = safe_all(
            "Email Account",
            ["name", "email_id", "enable_incoming", "enable_outgoing", "default_outgoing", "default_incoming"],
        )
        eq_by_status = db.sql(
            "SELECT status, COUNT(*) AS cnt FROM `tabEmail Queue` GROUP BY status",
            as_dict=True,
        )
        result["email_safety"] = {
            "mute_emails": site_cfg.get("mute_emails"),
            "pause_scheduler": site_cfg.get("pause_scheduler"),
            "scheduler_inactive": sched_inactive,
            "email_accounts": email_accounts,
            "email_queue_total": safe_count("Email Queue"),
            "email_queue_by_status": [dict(r) for r in eq_by_status],
        }

        # 5. Selling Settings, Stock Settings & Print Formats
        selling_settings = {}
        if db.exists("DocType", "Selling Settings"):
            ss = frappe.get_single("Selling Settings")
            for fn in (
                "allow_negative_rates_for_items",
                "selling_price_list",
                "so_required",
                "dn_required",
                "maintain_same_sales_rate",
                "allow_multiple_items",
                "validate_selling_price",
            ):
                if ss.meta.has_field(fn):
                    selling_settings[fn] = ss.get(fn)

        stock_settings = {}
        if db.exists("DocType", "Stock Settings"):
            st = frappe.get_single("Stock Settings")
            for fn in ("allow_negative_stock", "default_warehouse", "stock_uom", "valuation_method"):
                if st.meta.has_field(fn):
                    stock_settings[fn] = st.get(fn)

        print_formats = {}
        for pf_name in ("Báo giá Điện Máy Xanh", "Hóa đơn Điện Máy Xanh"):
            if db.exists("Print Format", pf_name):
                pf = frappe.get_doc("Print Format", pf_name)
                html = pf.html or ""
                print_formats[pf_name] = {
                    "exists": True,
                    "doc_type": pf.doc_type,
                    "disabled": int(pf.disabled or 0),
                    "custom_format": int(pf.custom_format or 0),
                    "uses_row_rate": "row.rate" in html,
                    "uses_row_amount": "row.amount" in html,
                    "uses_discount_amount": "discount_amount" in html,
                }
            else:
                print_formats[pf_name] = {"exists": False}

        result["settings_and_print"] = {
            "selling_settings": selling_settings,
            "stock_settings": stock_settings,
            "print_formats": print_formats,
        }

        return result
    finally:
        frappe.destroy()


def main():
    parser = argparse.ArgumentParser(description="Khảo sát Giai đoạn 0 (CHỈ ĐỌC) cho dataset mở rộng ĐMX.")
    parser.add_argument("site", nargs="?", default="dmx.localhost", help="Tên site Frappe (mặc định: dmx.localhost)")
    parser.add_argument("--dry-run", action="store_true", help="Chỉ in kế hoạch khảo sát, không kết nối/ghi file")
    parser.add_argument(
        "--out",
        default="/workspace/docs/dataset_ext/00_survey_raw.json",
        help="Đường dẫn lưu JSON kết quả khảo sát",
    )
    args = parser.parse_args()

    if args.dry_run:
        print(f"[DRY-RUN] Sẽ khảo sát CHỈ ĐỌC site '{args.site}':")
        print(f"  - Đếm bản ghi {len(DOCTYPES_TO_COUNT)} DocType")
        print(f"  - Đọc metadata {len(DOCTYPES_FOR_META)} DocType")
        print(f"  - Kiểm tra Email Safety, Email Queue, Selling/Stock Settings, Print Format")
        print(f"  - Ghi JSON kết quả ra: {args.out}")
        return

    data = collect_survey(args.site)

    os.makedirs(os.path.dirname(args.out), exist_ok=True)
    with open(args.out, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2, default=str)

    # Tóm tắt nhanh ra stdout
    print(f"=== KHẢO SÁT GIAI ĐOẠN 0: {args.site} ===")
    print("1) Số bản ghi chính:")
    for k in (
        "CRM Lead", "CRM Deal", "CRM Organization", "Customer", "Contact",
        "Item", "Quotation", "Sales Order", "Delivery Note", "Sales Invoice",
        "Payment Entry", "Issue", "Warranty Claim", "Timesheet",
        "DMX Service Order", "DMX Customer Appliance", "DMX Social Interaction",
    ):
        print(f"   - {k}: {data['counts'].get(k)}")
    es = data["email_safety"]
    print(f"2) Email Safety: mute_emails={es['mute_emails']}, pause_scheduler={es['pause_scheduler']}, "
          f"scheduler_inactive={es['scheduler_inactive']}, Email Queue={es['email_queue_total']}")
    ss = data["settings_and_print"]["selling_settings"]
    print(f"3) Selling Settings: allow_negative_rates_for_items={ss.get('allow_negative_rates_for_items')}")
    print(f"4) Đã lưu JSON đầy đủ tại: {args.out}")


if __name__ == "__main__":
    main()
