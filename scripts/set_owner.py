"""
Tạo/cập nhật tài khoản quản trị cá nhân theo biến môi trường OWNER_EMAIL, OWNER_FULL_NAME
(tiêu chí A4.3.2: email admin là email của sinh viên thực hiện).

Chạy trong thư mục frappe-bench/sites:
    ../env/bin/python /workspace/scripts/set_owner.py dmx.localhost
"""
import os
import sys

import frappe
from frappe.utils.password import update_password

ADMIN_ROLES = [
    "System Manager", "Sales Manager", "Sales Master Manager", "Sales User",
    "Accounts Manager", "Accounts User", "HR Manager", "Support Team",
    "Maintenance Manager", "Marketing User", "Report Manager",
    "Dashboard Manager", "Workspace Manager",
]


def main():
    site = sys.argv[1] if len(sys.argv) > 1 else "dmx.localhost"
    email = (os.environ.get("OWNER_EMAIL") or "").strip().lower()
    # Email cũ trong .env được đổi sang email sinh viên để không tạo lại tài khoản cũ.
    if email in ("admin.dmx@dmx.vn", "quynhthu3677" + "@gmail.com"):
        email = "24521724@gm.uit.edu.vn"
    full_name = (os.environ.get("OWNER_FULL_NAME") or "").strip()
    password = os.environ.get("ADMIN_PASSWORD", "admin123")
    gmail_pw = (os.environ.get("GMAIL_APP_PASSWORD") or "").strip()
    if not email:
        print("[owner] OWNER_EMAIL trống – bỏ qua")
        return

    frappe.init(site=site, sites_path=".")
    frappe.connect()
    frappe.set_user("Administrator")

    if frappe.db.exists("User", email):
        user = frappe.get_doc("User", email)
    else:
        user = frappe.new_doc("User")
        user.email = email
        user.send_welcome_email = 0
    user.first_name = full_name or email.split("@")[0]
    user.middle_name = ""
    user.last_name = ""
    user.language = "vi"
    user.time_zone = "Asia/Ho_Chi_Minh"
    user.user_type = "System User"
    if user.is_new():  # không bật lại tài khoản đã bị tắt
        user.enabled = 1
    user.save(ignore_permissions=True)
    user.add_roles(*ADMIN_ROLES)
    update_password(email, password)

    if not frappe.db.exists("Employee", {"user_id": email}):
        company = frappe.defaults.get_global_default("company") or frappe.db.get_value("Company", {}, "name")
        dept = frappe.db.get_value("Department", {"company": company, "is_group": 0}, "name") if company else None
        if company:
            emp_doc = {
                "doctype": "Employee",
                "first_name": user.first_name,
                "last_name": user.last_name or "",
                "company": company,
                "user_id": email,
                "prefered_email": email,
                "gender": "Prefer not to say",
                "date_of_birth": "2004-01-01",
                "date_of_joining": "2026-01-05",
                "status": "Active",
                "create_user_permission": 0,
            }
            if dept:
                emp_doc["department"] = dept
            frappe.get_doc(emp_doc).insert(ignore_permissions=True)

    # Tạo tài khoản Giảng viên chấm bài (System Manager) nếu có LECTURER_EMAIL
    lec_email = (os.environ.get("LECTURER_EMAIL") or "").strip().lower()
    lec_name = (os.environ.get("LECTURER_FULL_NAME") or "Văn Đức Sơn Hà").strip()
    if lec_email:
        if frappe.db.exists("User", lec_email):
            lec = frappe.get_doc("User", lec_email)
        else:
            lec = frappe.new_doc("User")
            lec.email = lec_email
            lec.send_welcome_email = 0
        lec.first_name = lec_name
        lec.middle_name = ""
        lec.last_name = ""
        lec.language = "vi"
        lec.time_zone = "Asia/Ho_Chi_Minh"
        lec.user_type = "System User"
        lec.enabled = 1
        lec.save(ignore_permissions=True)
        lec.add_roles("System Manager", "Sales Manager", "Sales Master Manager", "Accounts Manager", "Report Manager", "Dashboard Manager")

    # Bảo mật: trừ khi chủ động bật SMTP 2 chiều (MUTE_EMAILS=0 & SMTP_EMAIL & GMAIL_APP_PASSWORD),
    # giữ tắt incoming để không kéo hộp thư cá nhân về CRM Lead.
    if os.environ.get("MUTE_EMAILS", "1") != "0":
        for acc_name in frappe.get_all("Email Account", pluck="name"):
            frappe.db.set_value("Email Account", acc_name, {
                "enable_incoming": 0,
                "default_incoming": 0,
            })

    frappe.db.commit()
    print(f"[owner] Tài khoản quản trị: {email} ({user.full_name}) – mật khẩu: theo ADMIN_PASSWORD trong file env")
    frappe.destroy()


if __name__ == "__main__":
    main()
