"""
Chuẩn hóa phân quyền RBAC (Role-Based Access Control) cho toàn bộ tài khoản trên hệ thống DMX CRM.
- Giữ tài khoản sinh viên (OWNER_EMAIL trong .env, mặc định `24521756@gm.uit.edu.vn`) làm Admin chính.
- Gỡ các role thừa mặc định (Agriculture, Manufacturing, Fleet, Academics, Customer trên nhân viên...).
- Phân quyền chặt theo vai trò: Quản trị / Trưởng phòng / Nhân viên Sales / CSKH / Marketing.
- Sửa lại họ tên hiển thị (first_name/last_name) bị lặp chữ ở các nhân viên demo.

Chạy trong container (idempotent):
    cd ~/frappe-bench/sites && ../env/bin/python /workspace/scripts/setup_rbac_permissions.py dmx.localhost
"""
import os
import sys

import frappe
from frappe.permissions import add_permission, update_permission_property

from staff_identity import GIA_HAN_EMAIL, GIA_HAN_FIRST_NAME, GIA_HAN_LAST_NAME

SITE = sys.argv[1] if len(sys.argv) > 1 else "dmx.localhost"
COMPANY = "Công ty CP Thế Giới Di Động - Điện Máy Xanh"
ABBR = "DMX"
OWNER_EMAIL = (os.environ.get("OWNER_EMAIL") or "24521756@gm.uit.edu.vn").strip().lower()
OWNER_FULL_NAME = (os.environ.get("OWNER_FULL_NAME") or "Thạch Thanh Thủy").strip()

if OWNER_EMAIL == "24521756@gm.uit.edu.vn":
    _owner_first, _owner_last = "Thạch Thanh", "Thủy"
else:
    _parts = OWNER_FULL_NAME.split()
    _owner_first = " ".join(_parts[:-1]) if len(_parts) > 1 else OWNER_FULL_NAME
    _owner_last = _parts[-1] if len(_parts) > 1 else ""

# Ma trận phân quyền chuẩn cho toàn bộ tài khoản active (4 thành viên @gm.uit.edu.vn + nhân sự vận hành)
USER_RBAC = {
    "24521756@gm.uit.edu.vn": {
        "first_name": "Thạch Thanh", "last_name": "Thủy",
        "dept": "Phòng Marketing", "desig": "Quản trị CRM & Trưởng nhóm Kinh doanh Online",
        "roles": [
            "System Manager", "Sales Manager", "Sales Master Manager", "Sales User",
            "Accounts Manager", "Accounts User", "HR Manager", "Support Team",
            "Maintenance Manager", "Marketing User", "Report Manager",
            "Dashboard Manager", "Workspace Manager", "Script Manager", "Employee",
        ],
    },
    "24521724@gm.uit.edu.vn": {
        "first_name": "Đinh Thị Quỳnh", "last_name": "Thư",
        "dept": "Phòng Kinh doanh Cửa hàng", "desig": "Quản trị CRM & Trưởng nhóm Kinh doanh Cửa hàng",
        "roles": [
            "System Manager", "Sales Manager", "Sales Master Manager", "Sales User",
            "Accounts Manager", "Accounts User", "HR Manager", "Support Team",
            "Report Manager", "Dashboard Manager", "Employee",
        ],
    },
    GIA_HAN_EMAIL: {
        "first_name": GIA_HAN_FIRST_NAME, "last_name": GIA_HAN_LAST_NAME,
        "dept": "Phòng Kinh doanh Cửa hàng", "desig": "Chuyên viên Kinh doanh Cửa hàng",
        "roles": ["Sales User", "Accounts User", "Support Team", "Report Manager", "Employee"],
    },
    "24521415@gm.uit.edu.vn": {
        "first_name": "Nguyễn Châu Hoàng", "last_name": "Phương",
        "dept": "Phòng Chăm sóc Khách hàng & Bảo hành", "desig": "Chuyên viên Tư vấn Online & CSKH",
        "roles": ["Sales User", "Support Team", "Accounts User", "Maintenance User", "Report Manager", "Employee"],
    },
    "sales01@dmx.vn": {
        "first_name": "Nguyễn Minh", "last_name": "Khôi",
        "dept": "Phòng Kinh doanh Online", "desig": "Nhân viên Kinh doanh Online",
        "roles": ["Sales User", "Employee"],
    },
    "sales02@dmx.vn": {
        "first_name": "Trần Thị Bảo", "last_name": "Ngọc",
        "dept": "Phòng Kinh doanh Online", "desig": "Nhân viên Kinh doanh Online",
        "roles": ["Sales User", "Employee"],
    },
    "sales03@dmx.vn": {
        "first_name": "Lê Quốc", "last_name": "Huy",
        "dept": "Phòng Kinh doanh Cửa hàng", "desig": "Nhân viên Kinh doanh Cửa hàng",
        "roles": ["Sales User", "Employee"],
    },
    "sales04@dmx.vn": {
        "first_name": "Phạm Thu", "last_name": "Hà",
        "dept": "Phòng Kinh doanh Cửa hàng", "desig": "Nhân viên Kinh doanh Cửa hàng",
        "roles": ["Sales User", "Employee"],
    },
    "cskh02@dmx.vn": {
        "first_name": "Võ Thị Mỹ", "last_name": "Linh",
        "dept": "Phòng Chăm sóc Khách hàng & Bảo hành", "desig": "Nhân viên CSKH & Bảo hành",
        "roles": ["Sales User", "Support Team", "Employee"],
    },
}

if OWNER_EMAIL and OWNER_EMAIL not in USER_RBAC:
    USER_RBAC[OWNER_EMAIL] = {
        "first_name": _owner_first, "last_name": _owner_last,
        "dept": "Ban Quản trị CRM", "desig": "Quản trị hệ thống CRM",
        "roles": [
            "System Manager", "Sales Manager", "Sales Master Manager", "Sales User",
            "Accounts Manager", "Accounts User", "HR Manager", "Support Team",
            "Maintenance Manager", "Marketing User", "Report Manager",
            "Dashboard Manager", "Workspace Manager", "Script Manager", "Employee",
        ],
    }

STAFF_ROLES = ("Sales User", "Support Team", "Marketing User")
CORE_NO_DELETE = [
    "CRM Lead", "CRM Deal", "CRM Organization", "Contact", "Address",
    "Customer", "Item", "Quotation", "Sales Order", "Sales Invoice",
    "DMX Social Interaction", "DMX Service Order", "DMX Customer Appliance",
]
DMX_CUSTOM_DTS = [
    "DMX Social Interaction", "DMX Service Order", "DMX Service Batch",
    "DMX Customer Appliance", "DMX Shopee Order Importer",
    "DMX Automation Rule", "DMX AI Agent Log",
    "DMX Installment Application", "DMX Trade-in Appraisal",
    "DMX Return Request", "DMX B2B Credit Approval", "DMX Cross-sell Offer",
]


def log(msg):
    print(f"[RBAC] {msg}", flush=True)


def apply_user_roles():
    for email, cfg in USER_RBAC.items():
        if not frappe.db.exists("User", email):
            log(f"Bỏ qua {email} (chưa tồn tại)")
            continue
        user = frappe.get_doc("User", email)
        user.first_name = cfg["first_name"]
        user.middle_name = ""
        user.last_name = cfg["last_name"]
        user.enabled = 1
        user.language = "vi"
        user.time_zone = "Asia/Ho_Chi_Minh"
        user.send_welcome_email = 0
        user.set("roles", [{"role": r} for r in cfg["roles"]])
        user.save(ignore_permissions=True)

        # Đảm bảo Department & Designation tồn tại
        dept_full = f"{cfg['dept']} - {ABBR}"
        if not frappe.db.exists("Department", dept_full):
            parent_dept = frappe.db.get_value("Department", {"company": COMPANY, "is_group": 1}, "name") or "All Departments"
            frappe.get_doc({
                "doctype": "Department",
                "department_name": cfg["dept"],
                "company": COMPANY,
                "parent_department": parent_dept,
            }).insert(ignore_permissions=True)
        if not frappe.db.exists("Designation", cfg["desig"]):
            frappe.get_doc({"doctype": "Designation", "designation_name": cfg["desig"]}).insert(ignore_permissions=True)

        # Đảm bảo mỗi tài khoản (kể cả admin sinh viên) có Employee gắn đúng phòng ban
        emp_name = frappe.db.get_value("Employee", {"user_id": email}, "name")
        if emp_name:
            frappe.db.set_value("Employee", emp_name, {
                "first_name": cfg["first_name"],
                "middle_name": "",
                "last_name": cfg["last_name"],
                "employee_name": f"{cfg['first_name']} {cfg['last_name']}".strip(),
                "department": dept_full,
                "designation": cfg["desig"],
            })
        else:
            frappe.get_doc({
                "doctype": "Employee",
                "first_name": cfg["first_name"],
                "last_name": cfg["last_name"],
                "company": COMPANY,
                "department": dept_full,
                "designation": cfg["desig"],
                "user_id": email,
                "prefered_email": email,
                "gender": "Prefer not to say",
                "date_of_birth": "2004-01-01",
                "date_of_joining": "2026-01-05",
                "status": "Active",
                "create_user_permission": 0,
            }).insert(ignore_permissions=True)
        log(f"{email} -> {cfg['first_name']} {cfg['last_name']} | {cfg['dept']} | {len(cfg['roles'])} roles")

    # Đảm bảo tài khoản Giảng viên (LECTURER_EMAIL hoặc tài khoản dự phòng gv.vanducsonha@dmx.vn) có đầy đủ quyền
    lecturer_email = (os.environ.get("LECTURER_EMAIL") or "gv.vanducsonha@dmx.vn").strip().lower()
    lecturer_name = (os.environ.get("LECTURER_FULL_NAME") or "Văn Đức Sơn Hà").strip()
    if lecturer_email:
        if frappe.db.exists("User", lecturer_email):
            lec = frappe.get_doc("User", lecturer_email)
        else:
            lec = frappe.new_doc("User")
            lec.email = lecturer_email
            lec.send_welcome_email = 0
        lec.first_name = lecturer_name
        lec.middle_name = ""
        lec.last_name = ""
        lec.enabled = 1
        lec.user_type = "System User"
        lec.language = "vi"
        lec.time_zone = "Asia/Ho_Chi_Minh"
        lec.save(ignore_permissions=True)
        lec.add_roles("System Manager", "Sales Manager", "Sales Master Manager", "Accounts Manager", "Report Manager", "Dashboard Manager")
        from frappe.utils.password import update_password
        update_password(lecturer_email, os.environ.get("ADMIN_PASSWORD", "admin123"))
        log(f"Giảng viên chấm bài: {lecturer_email} ({lecturer_name})")

    # Gỡ role 'Customer' khỏi mọi nhân viên (System User) nếu bị gắn nhầm
    frappe.db.sql(
        "DELETE FROM `tabHas Role` WHERE parenttype='User' AND role='Customer' "
        "AND parent IN (SELECT name FROM tabUser WHERE user_type='System User')"
    )


def apply_doctype_permissions():
    log("Áp dụng Role Permission Manager cho DocType lõi & DMX Custom")
    for dt in DMX_CUSTOM_DTS:
        if not frappe.db.exists("DocType", dt):
            continue
        for role in ("Sales Manager", "Sales User", "Support Team", "Marketing User"):
            add_permission(dt, role, 0)
            for p in ("read", "write", "create", "report", "export"):
                update_permission_property(dt, role, 0, p, 1)
            update_permission_property(dt, role, 0, "delete", 1 if role == "Sales Manager" else 0)

    # Cấm nhân viên xóa dữ liệu lõi
    for dt in CORE_NO_DELETE:
        if not frappe.db.exists("DocType", dt):
            continue
        for role in STAFF_ROLES:
            has = frappe.db.exists("DocPerm", {"parent": dt, "role": role}) or \
                  frappe.db.exists("Custom DocPerm", {"parent": dt, "role": role})
            if has:
                update_permission_property(dt, role, 0, "delete", 0)

    # Đảm bảo OWNER_EMAIL có mặt ở cấp cao nhất trong CRM Sales Hierarchy
    if frappe.db.exists("DocType", "CRM Sales Hierarchy"):
        if not frappe.db.exists("CRM Sales Hierarchy", {"user": OWNER_EMAIL}):
            frappe.get_doc({
                "doctype": "CRM Sales Hierarchy",
                "user": OWNER_EMAIL,
                "full_name": f"{_owner_first} {_owner_last}".strip(),
                "is_group": 1,
            }).insert(ignore_permissions=True)

    # Giữ Sales Person 'Thạch Thanh Thủy' thuộc 'Đội Marketing'
    if frappe.db.exists("Sales Person", "Thạch Thanh Thủy"):
        if not frappe.db.exists("Sales Person", "Đội Marketing"):
            root_sp = frappe.db.get_value(
                "Sales Person", {"is_group": 1, "parent_sales_person": ["in", ["", None]]}, "name"
            ) or "Sales Team"
            if frappe.db.exists("Sales Person", root_sp):
                frappe.get_doc({
                    "doctype": "Sales Person",
                    "sales_person_name": "Đội Marketing",
                    "parent_sales_person": root_sp,
                    "is_group": 1,
                }).insert(ignore_permissions=True)
        if frappe.db.exists("Sales Person", "Đội Marketing"):
            sp = frappe.get_doc("Sales Person", "Thạch Thanh Thủy")
            if sp.parent_sales_person != "Đội Marketing":
                sp.parent_sales_person = "Đội Marketing"
                sp.save(ignore_permissions=True)

    # Cấp quyền quản lý Khiếu nại, Bảo hành & Đổi trả cho Support Team + Maintenance Manager
    for dt in ("Issue", "Warranty Claim", "Service Level Agreement"):
        if not frappe.db.exists("DocType", dt):
            continue
        for role in ("Support Team", "Maintenance Manager"):
            add_permission(dt, role, 0)
            for p in ("read", "write", "create", "report", "export"):
                update_permission_property(dt, role, 0, p, 1)

    # Đảm bảo 2 thành viên Own Documents Only có đủ quyền thao tác bài cá nhân C1–C8
    for dt in ("CRM Organization", "Contact", "Address", "Customer", "Event", "ToDo", "CRM Task", "Issue"):
        if not frappe.db.exists("DocType", dt):
            continue
        for role in ("Sales User", "Support Team"):
            add_permission(dt, role, 0)
            for p in ("read", "write", "create", "report"):
                update_permission_property(dt, role, 0, p, 1)

    for dt in ("Quotation", "Sales Order", "Sales Invoice", "Payment Entry"):
        if not frappe.db.exists("DocType", dt):
            continue
        for role in ("Accounts User", "Sales User"):
            add_permission(dt, role, 0)
            for p in ("read", "write", "create", "submit", "report", "export"):
                update_permission_property(dt, role, 0, p, 1)

    # Cho phép mọi nhân viên xem & lưu List Filter (Favorite)
    if frappe.db.exists("DocType", "List Filter"):
        for role in ("Sales User", "Support Team", "Marketing User"):
            add_permission("List Filter", role, 0)
            for p in ("read", "write", "create", "delete"):
                update_permission_property("List Filter", role, 0, p, 1)


def verify_rbac():
    print("\n--- KIỂM TRA PHÂN QUYỀN THỰC TẾ ---", flush=True)
    tests = [
        ("24521756@gm.uit.edu.vn", True, True, True),
        ("24521724@gm.uit.edu.vn", True, True, True),
        ("24520449@gm.uit.edu.vn", False, False, False),
        ("24521415@gm.uit.edu.vn", False, False, False),
        ("sales01@dmx.vn", False, False, False),
    ]
    for u, exp_sys, exp_del_lead, _ in tests:
        frappe.set_user(u)
        can_sys = frappe.has_permission("System Settings", "read")
        can_del = frappe.has_permission("CRM Lead", "delete")
        can_read_soc = frappe.has_permission("DMX Social Interaction", "read")
        leads = len(frappe.get_list("CRM Lead", limit_page_length=0))
        deals = len(frappe.get_list("CRM Deal", limit_page_length=0))
        ok = (can_sys == exp_sys) and (can_del == exp_del_lead) and can_read_soc
        print(f"[{'PASS' if ok else 'WARN'}] {u:26s} | SysSettings={str(can_sys):5s} | DelLead={str(can_del):5s} | ReadDMX={str(can_read_soc):5s} | Leads={leads:3d} | Deals={deals:2d}", flush=True)
    frappe.set_user("Administrator")


def main():
    os.chdir("/home/frappe/frappe-bench/sites")
    frappe.init(site=SITE)
    frappe.connect()
    frappe.set_user("Administrator")
    try:
        apply_user_roles()
        apply_doctype_permissions()
        frappe.db.commit()
        frappe.clear_cache()
        verify_rbac()
    finally:
        frappe.destroy()


if __name__ == "__main__":
    main()
