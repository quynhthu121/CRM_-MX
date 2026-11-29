"""G1 - Giai đoạn 2: tắt nhận mail (enable_incoming = 0) cho Email Account đang bật.
Không xoá dữ liệu. Không in mật khẩu.
Chạy:  bench --site dmx.localhost execute dmx_crm_custom.setup.g1_phase2.run
"""
import frappe


def run():
    cols = "name, email_id, enable_incoming, enable_outgoing, default_incoming"
    print("TRƯỚC:")
    before = frappe.db.sql(f"SELECT {cols} FROM `tabEmail Account`", as_dict=True)
    for r in before:
        print("  ", dict(r))

    targets = [r.name for r in before if int(r.enable_incoming or 0) == 1]
    for name in targets:
        frappe.db.set_value("Email Account", name, "enable_incoming", 0, update_modified=True)
    frappe.db.commit()
    frappe.clear_cache()

    print("SAU:")
    after = frappe.db.sql(f"SELECT {cols} FROM `tabEmail Account`", as_dict=True)
    for r in after:
        print("  ", dict(r))
    n_on = frappe.db.count("Email Account", {"enable_incoming": 1})
    print("Số Email Account còn enable_incoming=1:", n_on, "(đích 0)")

    # Chỉ đọc: Email Queue đang chờ gửi (thư GỬI ĐI, không phải thư kéo về) theo tên miền người nhận
    rows = frappe.db.sql(
        "SELECT SUBSTRING_INDEX(recipient,'@',-1) dom, COUNT(*) n FROM `tabEmail Queue Recipient` "
        "WHERE status='Not Sent' GROUP BY dom ORDER BY n DESC LIMIT 10", as_dict=True)
    print("Email Queue 'Not Sent' theo tên miền người nhận:", [dict(r) for r in rows])
    print("enable_scheduler:", frappe.db.get_single_value("System Settings", "enable_scheduler"),
          "(0 = tác vụ pull mail không chạy)")
