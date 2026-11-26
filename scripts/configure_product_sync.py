"""
Bật Bidirectional Product Sync giữa Frappe CRM (CRM Product) và ERPNext (Item).

Chạy bên trong bench (đứng ở thư mục frappe-bench/sites):
    ../env/bin/python /workspace/scripts/configure_product_sync.py dmx.localhost

Theo tài liệu Frappe CRM, đây là tuỳ chọn "Bidirectional Product Sync" trong Settings -> ERPNext
(cần bật tích hợp ERPNext + chọn Company, và CRM + ERPNext cùng một site).
Vì tên doctype/field có thể khác giữa các bản CRM, script tự dò các doctype Settings của CRM và
mọi field có chữ "bidirectional". Idempotent.

Mã thoát: 0 = đã bật; 3 = không tìm thấy field trên bản CRM này (in ra danh sách field để đối chiếu).
"""
import sys

import frappe

SITE = sys.argv[1] if len(sys.argv) > 1 else "dmx.localhost"
COMPANY = "Công ty CP Thế Giới Di Động - Điện Máy Xanh"
SETTINGS_DOCTYPES = ["ERPNext CRM Settings", "FCRM Settings"]


def log(msg):
    print(f"[product-sync] {msg}", flush=True)


def main():
    frappe.init(site=SITE, sites_path=".")
    frappe.connect()
    frappe.set_user("Administrator")
    found = False
    try:
        for dt in SETTINGS_DOCTYPES:
            if not frappe.db.exists("DocType", dt):
                log(f"Không có doctype '{dt}' – bỏ qua")
                continue
            meta = frappe.get_meta(dt)
            targets = [df for df in meta.fields
                       if "bidirectional" in (df.fieldname or "").lower() or "bidirectional" in (df.label or "").lower()]
            if not targets:
                checks = [f"{df.fieldname} ({df.label})" for df in meta.fields if df.fieldtype == "Check"]
                log(f"'{dt}' không có field 'bidirectional'. Các field Check hiện có: {', '.join(checks) or '(không có)'}")
                continue

            doc = frappe.get_doc(dt)
            changed = False
            # điều kiện tiên quyết: bật tích hợp ERPNext + chọn công ty
            if meta.has_field("enabled") and not doc.get("enabled"):
                doc.set("enabled", 1)
                changed = True
                log(f"{dt}.enabled = 1 (bắt buộc để đồng bộ sản phẩm)")
            if meta.has_field("erpnext_company") and not doc.get("erpnext_company") \
                    and frappe.db.exists("Company", COMPANY):
                doc.set("erpnext_company", COMPANY)
                changed = True
                log(f"{dt}.erpnext_company = {COMPANY}")
            for df in targets:
                if not doc.get(df.fieldname):
                    doc.set(df.fieldname, 1)
                    changed = True
                    log(f"{dt}.{df.fieldname} ({df.label}) = 1")
                else:
                    log(f"{dt}.{df.fieldname} ({df.label}) đã bật sẵn")
            if changed:
                doc.save(ignore_permissions=True)
                frappe.db.commit()
            # xác minh
            for df in targets:
                val = frappe.db.get_single_value(dt, df.fieldname)
                log(f"XÁC MINH {dt}.{df.fieldname} = {val}")
                found = found or bool(val)
    finally:
        frappe.destroy()
    if not found:
        log("CHƯA bật được Bidirectional Product Sync – hãy bật tay tại CRM -> Settings -> ERPNext và gửi lại log trên.")
        sys.exit(3)
    log("Hoàn tất.")


if __name__ == "__main__":
    main()
