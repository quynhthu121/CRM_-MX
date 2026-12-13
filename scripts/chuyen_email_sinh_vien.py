"""Chuyển tài khoản thành viên sang email sinh viên @gm.uit.edu.vn (yêu cầu giảng viên).

Mặc định CHỈ XEM (không ghi). Thêm --apply để thực hiện. Backup trước khi --apply.
    ../env/bin/python /workspace/scripts/chuyen_email_sinh_vien.py [--apply]
"""
import sys
import time

import frappe

SITE = "dmx.localhost"
THU, THUY = "24521724@gm.uit.edu.vn", "24521756@gm.uit.edu.vn"
HAN, PHUONG = "24520449@gm.uit.edu.vn", "24521415@gm.uit.edu.vn"
G = "@gmail.com"
# Thứ tự quan trọng: tài khoản @dmx.vn (đang dùng) đổi trước, Gmail cũ (đã tắt) gộp sau.
MAPPING = [
    ("admin.dmx@dmx.vn", THU),
    ("marketing01@dmx.vn", THUY),
    ("manager.sales@dmx.vn", HAN),
    ("cskh01@dmx.vn", PHUONG),
    ("quynhthu3677" + G, THU),
    ("thachthanhthuy287" + G, THUY),
    ("nnghan23" + G, HAN),
    ("nchphuong06" + G, PHUONG),
]
SKIP_TABLES = {"tabUser", "__Auth", "__global_search", "tabVersion", "tabDeleted Document",
               "tabError Log", "tabActivity Log", "tabAccess Log", "tabRoute History"}


def text_columns():
    rows = frappe.db.sql(
        """SELECT table_name, column_name FROM information_schema.columns
        WHERE table_schema=DATABASE()
        AND data_type IN ('char','varchar','text','mediumtext','longtext')"""
    )
    return [(t, c) for t, c in rows if t.startswith("tab") and t not in SKIP_TABLES]


def count_refs(old):
    total, where = 0, []
    for t, c in text_columns():
        n = frappe.db.sql(f"SELECT COUNT(*) FROM `{t}` WHERE INSTR(`{c}`, %s)", (old,))[0][0]
        if n:
            total += n
            where.append(f"{t[3:]}.{c}={n}")
    return total, where


def move_account(old, new):
    if not frappe.db.exists("User", old):
        return
    merge = bool(frappe.db.exists("User", new))
    if merge and frappe.db.exists("DocType", "CRM Sales Hierarchy"):
        h_old = frappe.db.get_value("CRM Sales Hierarchy", {"user": old}, "name")
        h_new = frappe.db.get_value("CRM Sales Hierarchy", {"user": new}, "name")
        if h_old and h_new:
            frappe.db.sql("UPDATE `tabCRM Sales Hierarchy` SET reports_to=%s WHERE reports_to=%s", (h_new, h_old))
            frappe.db.sql("DELETE FROM `tabCRM Sales Hierarchy` WHERE name=%s", (h_old,))
    frappe.rename_doc("User", old, new, merge=merge, force=True, show_alert=False)
    print(f"  {'gộp' if merge else 'đổi tên'}: {old} -> {new}")


def main():
    apply = "--apply" in sys.argv
    frappe.init(site=SITE, sites_path=".")
    frappe.connect()
    frappe.set_user("Administrator")

    print("== Hiện trạng ==")
    for old, new in MAPPING:
        total, where = count_refs(old)
        print(f"{old} -> {new}: user={'có' if frappe.db.exists('User', old) else 'không'}, tham chiếu={total}")
        for w in where:
            print("     ", w)
    if not apply:
        print("\nChỉ xem, chưa ghi gì. Chạy lại với --apply để thực hiện.")
        frappe.destroy()
        return

    print("\n== Chuyển tài khoản ==")
    for old, new in MAPPING:
        for lan in range(36):
            try:
                move_account(old, new)
                frappe.db.commit()
                break
            except frappe.ValidationError as e:
                # Frappe chặn khi job đổi tên trước đó còn đang chạy nền: chờ rồi thử lại
                frappe.db.rollback()
                if lan == 35:
                    raise
                print(f"  chờ 5s ({e})")
                time.sleep(5)
        if not frappe.db.exists("User", new):
            continue
        # Chỗ còn sót: _assign, _liked_by, ô Data/Text... (rename_doc chỉ sửa trường Link)
        for t, c in text_columns():
            frappe.db.sql(
                f"UPDATE IGNORE `{t}` SET `{c}`=REPLACE(`{c}`, %s, %s) WHERE INSTR(`{c}`, %s)",
                (old, new, old),
            )
        frappe.db.commit()

    print("\n== Tạo quy tắc tự động ==")
    path = "/workspace/scripts/standardize_rubric_2026.py"
    ns = {"__file__": path, "__name__": "rubric"}
    with open(path, encoding="utf-8") as f:
        exec(compile(f.read(), path, "exec"), ns)
    ns["step_a7_automation_rules_and_b10_ai"]()
    frappe.db.commit()
    frappe.clear_cache()

    print("\n== Kết quả ==")
    print("Số quy tắc tự động:", frappe.db.count("DMX Automation Rule"))
    for old, new in MAPPING:
        print(f"{old}: còn {count_refs(old)[0]} tham chiếu; {new}: {'có' if frappe.db.exists('User', new) else 'THIẾU'}")
    for e in (THU, THUY, HAN, PHUONG):
        n = frappe.db.count("Employee", {"user_id": e})
        if n > 1:
            print(f"LƯU Ý: {e} đang gắn {n} hồ sơ Employee")
    frappe.destroy()


if __name__ == "__main__":
    main()
