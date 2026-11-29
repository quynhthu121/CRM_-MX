"""G1 - Giai đoạn 6: kiểm tra cuối (chỉ đọc), in bảng trước/sau.
Chạy:  bench --site dmx.localhost execute dmx_crm_custom.setup.g1_final_check.run
"""
import frappe


def _n(sql):
	return int(frappe.db.sql(sql)[0][0] or 0)


def run():
	rows = [
		("Communication Gmail cá nhân (Received)", "0", _n("SELECT COUNT(*) FROM `tabCommunication` WHERE sent_or_received='Received'"), 0),
		("Lead rác (từ mail / email @gmail.com)", "0", _n(
			"SELECT COUNT(*) FROM `tabCRM Lead` WHERE email LIKE '%%@gmail.com' OR name IN "
			"(SELECT reference_name FROM `tabCommunication` WHERE reference_doctype='CRM Lead')"), 0),
		("Email Account enable_incoming=1", "1", _n("SELECT COUNT(*) FROM `tabEmail Account` WHERE enable_incoming=1"), 0),
		("Deal thiếu organization/email/SĐT/owner", "0", _n(
			"SELECT COUNT(*) FROM `tabCRM Deal` WHERE IFNULL(organization,'')='' OR IFNULL(email,'')='' "
			"OR IFNULL(mobile_no,'')='' OR IFNULL(deal_owner,'')=''"), 0),
		("Unhandled Email", "0", _n("SELECT COUNT(*) FROM `tabUnhandled Email`"), 0),
		("File đính kèm Communication", "0", _n("SELECT COUNT(*) FROM `tabFile` WHERE attached_to_doctype='Communication'"), 0),
	]
	print("%-45s %-8s %-6s %s" % ("Hạng mục", "Trước", "Sau", "Đích"))
	ok = True
	for name, before, after, target in rows:
		flag = "OK" if after == target else "LỆCH"
		ok = ok and after == target
		print("%-45s %-8s %-6s %s  %s" % (name, before, after, target, flag))
	print("CRM Deal tổng:", frappe.db.count("CRM Deal"), "(53 trước khi thử)")
	print("Server Script A4.8:", frappe.db.get_all("Server Script", pluck="name"))
	print("KẾT LUẬN:", "ĐẠT" if ok else "CÓ MỤC LỆCH")
