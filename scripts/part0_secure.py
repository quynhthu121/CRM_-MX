"""
Phần 0 - Bảo mật: loại email cá nhân thật khỏi hệ thống và chặn mọi đường gửi mail ra ngoài.

Chạy trong container (idempotent):
    cd ~/frappe-bench/sites && ../env/bin/python /workspace/scripts/part0_secure.py dmx.localhost

Việc làm:
 1. Bật mute_emails (site_config) -> frappe.sendmail không gửi gì ra ngoài.
 2. Vô hiệu Email Account outgoing/incoming, trỏ máy chủ về localhost, xoá Email Domain gmail.com.
 3. Huỷ hàng đợi Email Queue chưa gửi, tắt Notification + email notification của mọi user.
 4. Tạo 4 user @dmx.vn thay 4 user Gmail, chuyển toàn bộ tham chiếu (owner, assign, ToDo...) rồi DISABLE user Gmail cũ.
 Administrator và tài khoản email sinh viên giữ nguyên.
"""
import os
import sys

import frappe

SITE = sys.argv[1] if len(sys.argv) > 1 else "dmx.localhost"
PASSWORD = os.environ.get("ADMIN_PASSWORD", "admin123")

# Địa chỉ cũ được ghép từ 2 nửa để chính file này không chứa email thật nguyên chuỗi
_G = "@" + "gmail.com"
OLD_TO_NEW = {
    "quynhthu3677" + _G: "admin.dmx@dmx.vn",
    "nnghan23" + _G: "manager.sales@dmx.vn",
    "nchphuong06" + _G: "cskh01@dmx.vn",
    "thachthanhthuy287" + _G: "marketing01@dmx.vn",
}

# Bảng không được thay chuỗi (khoá chính / tài khoản cũ cần giữ nguyên để còn disable)
SKIP_TABLES = {
    "tabUser", "tabSessions", "tabHas Role", "tabUser Email", "tabUser Social Login", "tabVersion",
    "tabNotification Settings", "tabError Log", "tabActivity Log", "tabAccess Log", "tabRoute History",
    "tabView Log", "tabDefaultValue",
}
# Cột email liên hệ: gmail còn sót -> example.com (tên miền dành riêng, không gửi được)
CONTACT_COLS = [
    ("tabContact Email", "email_id"), ("tabContact", "email_id"), ("tabCRM Lead", "email"),
    ("tabCRM Deal", "email"), ("tabQuotation", "contact_email"), ("tabSales Invoice", "contact_email"),
    ("tabSales Order", "contact_email"),
]


def log(msg):
    print(f"[P0] {msg}", flush=True)


def mute_emails():
    from frappe.installer import update_site_config
    update_site_config("mute_emails", 1)
    log("site_config.mute_emails = 1")


def neutralize_email_account():
    db = frappe.db
    for name in db.get_all("Email Account", pluck="name"):
        db.set_value("Email Account", name, {
            "email_id": "cskh@dmx.vn", "enable_outgoing": 0, "default_outgoing": 0,
            "enable_incoming": 0, "default_incoming": 0, "awaiting_password": 0,
            "smtp_server": "localhost", "email_server": "localhost", "domain": None,
        })
        log(f"Email Account '{name}': tắt outgoing/incoming, server=localhost")
    if db.exists("Email Domain", "dienmayxanh.com"):
        db.set_value("Email Domain", "dienmayxanh.com", {"smtp_server": "localhost", "email_server": "localhost"})
    if db.exists("Email Domain", "gmail.com"):
        frappe.delete_doc("Email Domain", "gmail.com", force=1, ignore_permissions=True)
        log("Đã xoá Email Domain gmail.com")
    db.sql("DELETE FROM `__Auth` WHERE doctype='Email Account' AND fieldname='password'")
    log("Đã xoá mật khẩu Email Account trong __Auth")


def cancel_queue_and_notifications():
    db = frappe.db
    n = db.sql("update `tabEmail Queue` set status='Expired' where status in ('Not Sent','Error','Sending')")
    log("Email Queue chưa gửi -> Expired")
    for name in db.get_all("Notification", pluck="name"):
        db.set_value("Notification", name, "enabled", 0)
    db.sql("update `tabNotification Settings` set enable_email_notifications=0, enable_email_mention=0, "
           "enable_email_assignment=0, enable_email_threads_on_assigned_document=0, enable_email_energy_point=0, "
           "enable_email_share=0, enable_email_event_reminders=0")
    db.sql("update `tabUser` set thread_notify=0, send_me_a_copy=0")
    log("Tắt Notification + email notification của mọi user")


def create_new_users():
    from frappe.utils.password import update_password
    for old, new in OLD_TO_NEW.items():
        if not frappe.db.exists("User", old) and not frappe.db.exists("User", new):
            continue
        if not frappe.db.exists("User", new):
            src = frappe.get_doc("User", old)
            u = frappe.new_doc("User")
            u.email = new
            u.first_name, u.last_name = src.first_name, src.last_name
            u.language, u.time_zone = "vi", "Asia/Ho_Chi_Minh"
            u.send_welcome_email = 0
            u.user_type = "System User"
            u.user_image = src.user_image
            u.insert(ignore_permissions=True)
            u.add_roles(*[r.role for r in src.roles if r.role not in ("Guest", "All", "Desk User")])
            update_password(new, PASSWORD)
            log(f"Tạo user {new} (từ {old})")


def migrate_references():
    db = frappe.db
    cols = db.sql("""select table_name, column_name from information_schema.columns
        where table_schema=database() and data_type in ('varchar','text','longtext','mediumtext')
        and table_name like 'tab%%'""")
    total = 0
    for t, c in cols:
        if t in SKIP_TABLES:
            continue
        for old, new in OLD_TO_NEW.items():
            if not frappe.db.exists("User", new):
                continue
            db.sql(f"update `{t}` set `{c}`=replace(`{c}`, %s, %s) where `{c}` like %s", (old, new, f"%{old}%"))
            total += db.sql("select row_count()")[0][0]
    for t, c in CONTACT_COLS:
        db.sql(f"update `{t}` set `{c}`=replace(`{c}`, '@gmail.com', '@example.com') where `{c}` like '%@gmail.com'")
    log(f"Đã chuyển tham chiếu sang @dmx.vn ({total} ô dữ liệu)")


def disable_old_users():
    for old, new in OLD_TO_NEW.items():
        if frappe.db.exists("User", old) and frappe.db.exists("User", new):
            frappe.db.set_value("User", old, {
                "enabled": 0,
                "send_welcome_email": 0,
                "thread_notify": 0,
                "birth_date": None,
                "phone": None,
                "mobile_no": None,
                "location": "",
                "user_image": "",
            })
            log(f"Disable & xoá thông tin cá nhân user cũ {old}")


def main():
    os.chdir("/home/frappe/frappe-bench/sites")
    frappe.init(site=SITE)
    frappe.connect()
    try:
        mute_emails()
        neutralize_email_account()
        create_new_users()
        migrate_references()
        disable_old_users()
        cancel_queue_and_notifications()
        frappe.db.commit()
        frappe.clear_cache()
    finally:
        frappe.destroy()


if __name__ == "__main__":
    main()
