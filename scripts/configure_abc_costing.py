"""
Cấu hình Activity-Based Costing (tiêu chí A4.5): cây Cost Center + 4 Activity Type kèm Costing Rate.

Chạy bên trong bench (đứng ở thư mục frappe-bench/sites):
    ../env/bin/python /workspace/scripts/configure_abc_costing.py dmx.localhost

Idempotent: chạy lại nhiều lần không tạo trùng, chỉ cập nhật khi giá trị khác.
Thoát mã 1 nếu dữ liệu sau khi lưu không khớp mong đợi.
"""
import sys

import frappe
from frappe.utils import flt

SITE = sys.argv[1] if len(sys.argv) > 1 else "dmx.localhost"

COMPANY = "Công ty CP Thế Giới Di Động - Điện Máy Xanh"
ABBR = "DMX"
ROOT = f"{COMPANY} - {ABBR}"

# cost_center_name (ERPNext tự thêm hậu tố " - DMX" vào tên document)
COST_CENTERS = [
    "Trung tâm Chi phí Kinh doanh & Tư vấn",
    "Trung tâm Chi phí Giao lắp Tận Tâm",
    "Trung tâm Chi phí Chăm sóc Khách hàng & Bảo hành",
    "Trung tâm Chi phí Marketing",
]

# (Activity Type, Costing Rate VNĐ/giờ)
ACTIVITY_TYPES = [
    ("Tư vấn bán hàng", 80000),
    ("Khảo sát lắp đặt", 150000),
    ("Giao hàng & Lắp đặt Tận Tâm", 180000),
    ("Bảo hành & Hỗ trợ kỹ thuật", 160000),
]


def log(msg):
    print(f"[ABC] {msg}", flush=True)


def ensure_root():
    if not frappe.db.exists("Company", COMPANY):
        raise SystemExit(f"[ABC] LỖI: chưa có Company '{COMPANY}' (chạy configure_a421.py trước)")
    if frappe.db.exists("Cost Center", ROOT):
        root = ROOT
    else:
        roots = frappe.get_all("Cost Center", filters={"company": COMPANY, "parent_cost_center": ("is", "not set")},
                               pluck="name")
        if not roots:
            raise SystemExit(f"[ABC] LỖI: không tìm thấy Cost Center gốc của {COMPANY}")
        root = roots[0]
        log(f"Cost Center gốc thực tế: {root} (khác tên mong đợi '{ROOT}')")
    if not frappe.db.get_value("Cost Center", root, "is_group"):
        frappe.db.set_value("Cost Center", root, "is_group", 1)
    return root


def setup_cost_centers(root):
    for name in COST_CENTERS:
        full = f"{name} - {ABBR}"
        if frappe.db.exists("Cost Center", full):
            doc = frappe.get_doc("Cost Center", full)
            if doc.parent_cost_center != root:
                doc.parent_cost_center = root
                doc.save(ignore_permissions=True)
                log(f"Đã chuyển {full} về dưới {root}")
            else:
                log(f"Cost Center đã có: {full}")
            continue
        frappe.get_doc({
            "doctype": "Cost Center",
            "cost_center_name": name,
            "company": COMPANY,
            "parent_cost_center": root,
            "is_group": 0,
        }).insert(ignore_permissions=True)
        log(f"Đã tạo Cost Center: {full}")


def setup_activity_types():
    for name, rate in ACTIVITY_TYPES:
        if frappe.db.exists("Activity Type", name):
            doc = frappe.get_doc("Activity Type", name)
            if flt(doc.costing_rate) != flt(rate) or doc.disabled:
                doc.costing_rate = rate
                doc.disabled = 0
                doc.save(ignore_permissions=True)
                log(f"Đã cập nhật Activity Type: {name} = {rate:,.0f}")
            else:
                log(f"Activity Type đã đúng: {name} = {rate:,.0f}")
            continue
        frappe.get_doc({
            "doctype": "Activity Type",
            "activity_type": name,
            "costing_rate": rate,
        }).insert(ignore_permissions=True)
        log(f"Đã tạo Activity Type: {name} = {rate:,.0f}")


def verify(root):
    ok = True
    print("\n[ABC] ===== XÁC MINH TRONG DATABASE =====")
    print(f"Cost Center gốc: {root} (is_group={frappe.db.get_value('Cost Center', root, 'is_group')})")
    for name in COST_CENTERS:
        full = f"{name} - {ABBR}"
        row = frappe.db.get_value("Cost Center", full, ["parent_cost_center", "is_group", "company"], as_dict=True)
        good = bool(row) and row.parent_cost_center == root and row.company == COMPANY
        ok &= good
        print(f"  [{'OK' if good else 'SAI'}] {full}  <- cha: {row.parent_cost_center if row else None}")
    for name, rate in ACTIVITY_TYPES:
        got = frappe.db.get_value("Activity Type", name, "costing_rate")
        good = got is not None and flt(got) == flt(rate)
        ok &= good
        print(f"  [{'OK' if good else 'SAI'}] {name}: costing_rate = {flt(got):,.0f} (mong đợi {rate:,.0f})")
    return ok


def main():
    frappe.init(site=SITE, sites_path=".")
    frappe.connect()
    frappe.set_user("Administrator")
    try:
        root = ensure_root()
        setup_cost_centers(root)
        setup_activity_types()
        frappe.db.commit()
        ok = verify(root)
    finally:
        frappe.destroy()
    if not ok:
        sys.exit(1)
    print("[ABC] Hoàn tất – dữ liệu khớp.")


if __name__ == "__main__":
    main()
