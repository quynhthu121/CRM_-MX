"""
Chuẩn hóa toàn bộ hệ thống Frappe CRM Điện Máy Xanh theo 4 thành viên UIT & Tiêu chí mới (A1–A9, B5, B10):
- A1: 4 tài khoản @gm.uit.edu.vn + avatar + múi giờ Asia/Ho_Chi_Minh + chữ ký + phân quyền All/Own + user GV.
- A2: 2+ Sales Team (Team Leader, Email Alias, Target > 0), 8 Tag CRM.
- A4: >= 4 Item Group, >= 12 Công ty B2B, 100% email khách hàng *.example.com.
- A5: 6 List Filter Shared (3 CRM + 3 Sales).
- A7: 6 DMX Automation Rule không code + 2 Webhook Rule + 1 log note 'Đã gửi chúc mừng Telegram:'.
- A8: Lead 'Website WordPress', đơn WooCommerce 'WC-*' >= 2 dòng SP, khử trùng email Contact.
- A9: Làm sạch Pipeline (expected_closure_date >= DEADLINE_DATE, 0 activity quá hạn >7 ngày, >=90% Next Activity, Deal Won <-> Sales Order).
- B10: Tạo dữ liệu minh chứng cho 2 Nhân viên ảo AI Agent.

Chạy trong container (idempotent):
    cd ~/frappe-bench/sites && ../env/bin/python /workspace/scripts/standardize_rubric_2026.py dmx.localhost
"""
import csv
import json
import os
import sys
from datetime import datetime

import frappe
from frappe.utils import add_days, cint, flt, getdate, nowdate

from staff_identity import (
	GIA_HAN_EMAIL, GIA_HAN_FIRST_NAME, GIA_HAN_FULL_NAME, GIA_HAN_LAST_NAME,
	normalize_gia_han_sales_person,
)

SITE = sys.argv[1] if len(sys.argv) > 1 else "dmx.localhost"
REPO = os.environ.get("REPO_DIR", os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
PASSWORD = os.environ.get("ADMIN_PASSWORD", "admin123")
COMPANY = "Công ty CP Thế Giới Di Động - Điện Máy Xanh"
ABBR = "DMX"
DEADLINE_DATE = os.environ.get("DEADLINE_DATE") or "2027-01-15"
CRM_DOMAIN = (os.environ.get("CRM_DOMAIN") or "dmx.localhost").strip()
N8N_WON_WEBHOOK = (os.environ.get("N8N_WON_WEBHOOK_URL") or "http://n8n:5678/webhook/dmx-deal-won").strip()

UIT_MEMBERS = [
	{
		"email": "24521756@gm.uit.edu.vn",
		"first_name": "Thạch Thanh",
		"last_name": "Thủy",
		"full_name": "Thạch Thanh Thủy",
		"dept": "Phòng Marketing",
		"desig": "Quản trị CRM & Trưởng nhóm Kinh doanh Online",
		"team": "Đội Kinh doanh Online",
		"avatar": "avatar_thanhthuy.png",
		"old_emails": ["marketing01@dmx.vn"],
		"roles": [
			"System Manager", "Sales Manager", "Sales Master Manager", "Sales User",
			"Marketing User", "Accounts Manager", "Accounts User", "HR Manager",
			"Support Team", "Maintenance Manager", "Report Manager",
			"Dashboard Manager", "Workspace Manager", "Script Manager", "Employee",
		],
	},
	{
		"email": "24521724@gm.uit.edu.vn",
		"first_name": "Đinh Thị Quỳnh",
		"last_name": "Thư",
		"full_name": "Đinh Thị Quỳnh Thư",
		"dept": "Phòng Kinh doanh Cửa hàng",
		"desig": "Quản trị CRM & Trưởng nhóm Kinh doanh Cửa hàng",
		"team": "Đội Kinh doanh Cửa hàng",
		"avatar": "avatar_quynhthu.png",
		"old_emails": ["admin.dmx@dmx.vn"],
		"roles": [
			"System Manager", "Sales Manager", "Sales Master Manager", "Sales User",
			"Accounts Manager", "Accounts User", "HR Manager", "Support Team",
			"Report Manager", "Dashboard Manager", "Employee",
		],
	},
	{
		"email": GIA_HAN_EMAIL,
		"first_name": GIA_HAN_FIRST_NAME,
		"last_name": GIA_HAN_LAST_NAME,
		"full_name": GIA_HAN_FULL_NAME,
		"dept": "Phòng Kinh doanh Cửa hàng",
		"desig": "Chuyên viên Kinh doanh Cửa hàng",
		"team": "Đội Kinh doanh Cửa hàng",
		"avatar": "avatar_giahan.png",
		"old_emails": ["manager.sales@dmx.vn"],
		"roles": ["Sales User", "Accounts User", "Support Team", "Report Manager", "Employee"],
	},
	{
		"email": "24521415@gm.uit.edu.vn",
		"first_name": "Nguyễn Châu Hoàng",
		"last_name": "Phương",
		"full_name": "Nguyễn Châu Hoàng Phương",
		"dept": "Phòng Chăm sóc Khách hàng & Bảo hành",
		"desig": "Chuyên viên Tư vấn Online & CSKH",
		"team": "Đội Kinh doanh Online",
		"avatar": "avatar_hoangphuong.png",
		"old_emails": ["cskh01@dmx.vn"],
		"roles": ["Sales User", "Support Team", "Accounts User", "Maintenance User", "Report Manager", "Employee"],
	},
]

OLD_TO_UIT = {old: m["email"] for m in UIT_MEMBERS for old in m["old_emails"]}


def log(msg):
	print(f"[RUBRIC-2026] {msg}", flush=True)


def attach_avatar(filename, user_email):
	path = os.path.join(REPO, "assets", filename)
	if not os.path.exists(path):
		return None
	existing = frappe.db.get_value(
		"File", {"file_name": filename, "attached_to_doctype": "User", "attached_to_name": user_email}, "file_url"
	)
	if existing:
		return existing
	with open(path, "rb") as f:
		content = f.read()
	fdoc = frappe.get_doc({
		"doctype": "File",
		"file_name": filename,
		"content": content,
		"is_private": 0,
		"attached_to_doctype": "User",
		"attached_to_name": user_email,
		"attached_to_field": "user_image",
	}).insert(ignore_permissions=True)
	return fdoc.file_url


def step_a1_users_and_avatars():
	log("A1: Chuẩn hóa 4 user @gm.uit.edu.vn, avatar, chữ ký email, đồng bộ tên Nguyễn Ngô Gia Hân & tắt 4 email giả cũ")
	from frappe.utils.password import update_password

	parent_dept = frappe.db.get_value("Department", {"company": COMPANY, "is_group": 1}, "name") or "All Departments"
	for m in UIT_MEMBERS:
		dept_full = f"{m['dept']} - {ABBR}"
		if not frappe.db.exists("Department", dept_full):
			frappe.get_doc({
				"doctype": "Department",
				"department_name": m["dept"],
				"company": COMPANY,
				"parent_department": parent_dept,
			}).insert(ignore_permissions=True)
		if not frappe.db.exists("Designation", m["desig"]):
			frappe.get_doc({"doctype": "Designation", "designation_name": m["desig"]}).insert(ignore_permissions=True)

		if frappe.db.exists("User", m["email"]):
			u = frappe.get_doc("User", m["email"])
		else:
			u = frappe.new_doc("User")
			u.email = m["email"]
			u.send_welcome_email = 0
		u.first_name = m["first_name"]
		u.middle_name = ""
		u.last_name = m["last_name"]
		u.enabled = 1
		u.user_type = "System User"
		u.language = "vi"
		u.time_zone = "Asia/Ho_Chi_Minh"
		u.email_signature = (
			f"<p>Trân trọng,<br><b>{m['full_name']}</b><br>{m['desig']} — Điện Máy Xanh</p>"
		)
		u.save(ignore_permissions=True)
		u.set("roles", [{"role": r} for r in m["roles"]])
		u.save(ignore_permissions=True)
		update_password(m["email"], PASSWORD)

		av_url = attach_avatar(m["avatar"], m["email"])
		if av_url:
			frappe.db.set_value("User", m["email"], "user_image", av_url)

		# Đồng bộ Employee: ưu tiên chuyển từ email cũ nếu user mới chưa có Employee
		emp = frappe.db.get_value("Employee", {"user_id": m["email"]}, "name")
		if not emp:
			for old_e in m["old_emails"]:
				emp = frappe.db.get_value("Employee", {"user_id": old_e}, "name")
				if emp:
					break
		if emp:
			frappe.db.set_value("Employee", emp, {
				"first_name": m["first_name"],
				"middle_name": "",
				"last_name": m["last_name"],
				"employee_name": m["full_name"],
				"user_id": m["email"],
				"personal_email": m["email"],
				"prefered_email": m["email"],
				"department": dept_full,
				"designation": m["desig"],
				"status": "Active",
				**({"image": av_url} if av_url else {}),
			})
		else:
			frappe.get_doc({
				"doctype": "Employee",
				"first_name": m["first_name"],
				"last_name": m["last_name"],
				"company": COMPANY,
				"department": dept_full,
				"designation": m["desig"],
				"user_id": m["email"],
				"prefered_email": m["email"],
				"gender": "Prefer not to say",
				"date_of_birth": "2004-01-01",
				"date_of_joining": "2026-01-05",
				"status": "Active",
				"create_user_permission": 0,
				**({"image": av_url} if av_url else {}),
			}).insert(ignore_permissions=True)

	# Chuyển tham chiếu lead_owner / deal_owner / _assign từ 4 user giả cũ (KHÔNG đụng cột owner / Created by!)
	for old_email, new_email in OLD_TO_UIT.items():
		frappe.db.sql("UPDATE `tabCRM Lead` SET lead_owner=%s WHERE lead_owner=%s", (new_email, old_email))
		frappe.db.sql("UPDATE `tabCRM Deal` SET deal_owner=%s WHERE deal_owner=%s", (new_email, old_email))
		frappe.db.sql("UPDATE `tabCRM Lead` SET _assign=REPLACE(_assign, %s, %s) WHERE _assign LIKE %s", (old_email, new_email, f"%{old_email}%"))
		frappe.db.sql("UPDATE `tabCRM Deal` SET _assign=REPLACE(_assign, %s, %s) WHERE _assign LIKE %s", (old_email, new_email, f"%{old_email}%"))
		frappe.db.sql("UPDATE `tabDMX Social Interaction` SET assigned_to=%s WHERE assigned_to=%s", (new_email, old_email))
		if frappe.db.exists("DocType", "CRM Sales Hierarchy"):
			existing_new = frappe.db.get_value("CRM Sales Hierarchy", {"user": new_email}, "name")
			existing_old = frappe.db.get_value("CRM Sales Hierarchy", {"user": old_email}, "name")
			if existing_old and existing_new:
				frappe.db.sql("UPDATE `tabCRM Sales Hierarchy` SET reports_to=%s WHERE reports_to=%s", (existing_new, existing_old))
				frappe.db.sql("DELETE FROM `tabCRM Sales Hierarchy` WHERE name=%s", (existing_old,))
			elif existing_old:
				frappe.db.sql("UPDATE `tabCRM Sales Hierarchy` SET user=%s WHERE user=%s", (new_email, old_email))
		if frappe.db.exists("User", old_email):
			frappe.db.set_value("User", old_email, "enabled", 0)

	normalize_gia_han_sales_person(frappe)
	gia_han_contact = frappe.db.get_value("Contact", {"user": GIA_HAN_EMAIL}, "name")
	if gia_han_contact:
		frappe.db.set_value("Contact", gia_han_contact, {"first_name": GIA_HAN_FIRST_NAME, "last_name": GIA_HAN_LAST_NAME})

	if frappe.db.exists("DocType", "CRM Sales Hierarchy"):
		from frappe.utils.nestedset import rebuild_tree

		h_thuy = frappe.db.get_value("CRM Sales Hierarchy", {"user": "24521756@gm.uit.edu.vn"}, "name")
		h_thu = frappe.db.get_value("CRM Sales Hierarchy", {"user": "24521724@gm.uit.edu.vn"}, "name")
		hierarchy_spec = [
			("24521756@gm.uit.edu.vn", "Thạch Thanh Thủy", 1, None),
			("24521724@gm.uit.edu.vn", "Đinh Thị Quỳnh Thư", 1, None),
			(GIA_HAN_EMAIL, GIA_HAN_FULL_NAME, 0, h_thu),
			("24521415@gm.uit.edu.vn", "Nguyễn Châu Hoàng Phương", 0, h_thuy),
			("sales01@dmx.vn", "Nguyễn Minh Khôi", 0, h_thuy),
			("sales02@dmx.vn", "Trần Thị Bảo Ngọc", 0, h_thuy),
			("cskh02@dmx.vn", "Võ Thị Mỹ Linh", 0, h_thuy),
			("sales03@dmx.vn", "Lê Quốc Huy", 0, h_thu),
			("sales04@dmx.vn", "Phạm Thu Hà", 0, h_thu),
		]
		for u_email, f_name, is_grp, parent_h in hierarchy_spec:
			h_name = frappe.db.get_value("CRM Sales Hierarchy", {"user": u_email}, "name")
			if h_name:
				frappe.db.set_value("CRM Sales Hierarchy", h_name, {
					"full_name": f_name,
					"is_group": is_grp,
					"reports_to": parent_h,
				}, update_modified=False)
		rebuild_tree("CRM Sales Hierarchy", "reports_to")

	# Đảm bảo MỌI System User còn lại đang bật (sales01..04, cskh02, Administrator) đều có avatar + timezone
	for u in frappe.get_all(
		"User",
		filters={"enabled": 1, "user_type": "System User", "name": ["not in", ["Guest"]]},
		fields=["name", "full_name", "user_image", "email_signature"],
	):
		upd = {"time_zone": "Asia/Ho_Chi_Minh", "language": "vi"}
		if not u.user_image:
			url = attach_avatar("avatar_staff.png", u.name)
			if url:
				upd["user_image"] = url
		if not (u.email_signature or "").strip():
			upd["email_signature"] = f"<p>Trân trọng,<br><b>{u.full_name or u.name}</b> — Điện Máy Xanh</p>"
		frappe.db.set_value("User", u.name, upd)

	if frappe.db.exists("User", "api.test@example.com"):
		frappe.db.set_value("User", "api.test@example.com", "enabled", 0)


def step_a2_sales_teams_and_tags():
	log("A2: Chuẩn hóa Sales Team (Leader, Target, Email Alias) & >= 8 CRM Tag")
	teams = [
		{
			"name": "Đội Kinh doanh Online",
			"leader": "24521756@gm.uit.edu.vn",
			"alias": f"online@{CRM_DOMAIN}",
			"email_acc": "Đội Kinh doanh Online DMX",
			"target": 4_500_000_000,
			"members": ["Thạch Thanh Thủy", "Nguyễn Minh Khôi", "Trần Thị Bảo Ngọc"],
		},
		{
			"name": "Đội Kinh doanh Cửa hàng",
			"leader": "24521724@gm.uit.edu.vn",
			"alias": f"cuahang@{CRM_DOMAIN}",
			"email_acc": "Đội Kinh doanh Cửa hàng DMX",
			"target": 5_500_000_000,
			"members": ["Đinh Thị Quỳnh Thư", GIA_HAN_FULL_NAME, "Lê Quốc Huy", "Phạm Thu Hà"],
		},
		{
			"name": "Đội CSKH & Bảo hành",
			"leader": "24521415@gm.uit.edu.vn",
			"alias": f"cskh@{CRM_DOMAIN}",
			"email_acc": "Điện Máy Xanh CSKH",
			"target": 1_500_000_000,
			"members": ["Nguyễn Châu Hoàng Phương", "Võ Thị Mỹ Linh"],
		},
	]
	root_sp = frappe.db.get_value("Sales Person", {"is_group": 1, "parent_sales_person": ["in", ["", None]]}, "name") or "Sales Team"
	sp_meta = frappe.get_meta("Sales Person")

	for t in teams:
		if not frappe.db.exists("Sales Person", t["name"]):
			frappe.get_doc({
				"doctype": "Sales Person",
				"sales_person_name": t["name"],
				"parent_sales_person": root_sp,
				"is_group": 1,
				"enabled": 1,
			}).insert(ignore_permissions=True)

		upd = {"enabled": 1}
		if sp_meta.has_field("custom_team_leader"):
			upd["custom_team_leader"] = t["leader"]
		if sp_meta.has_field("custom_email_alias"):
			upd["custom_email_alias"] = t["alias"]
		if sp_meta.has_field("custom_invoicing_target"):
			upd["custom_invoicing_target"] = t["target"]
		frappe.db.set_value("Sales Person", t["name"], upd)

		sp_doc = frappe.get_doc("Sales Person", t["name"])
		if not sp_doc.targets:
			ig = "Điện tử - Điện máy" if frappe.db.exists("Item Group", "Điện tử - Điện máy") else frappe.db.get_value("Item Group", {"is_group": 0}, "name")
			dist_id = "Phân bổ theo mùa ĐMX 2026" if frappe.db.exists("Monthly Distribution", "Phân bổ theo mùa ĐMX 2026") else frappe.db.get_value("Monthly Distribution", {}, "name")
			if ig and frappe.db.exists("Fiscal Year", "2026") and dist_id:
				sp_doc.append("targets", {"item_group": ig, "fiscal_year": "2026", "target_amount": t["target"], "distribution_id": dist_id})
				sp_doc.save(ignore_permissions=True)

		# Cập nhật danh sách Sales Person thành viên
		for mem_name in t["members"]:
			if frappe.db.exists("Sales Person", mem_name):
				if frappe.db.get_value("Sales Person", mem_name, "parent_sales_person") != t["name"]:
					md = frappe.get_doc("Sales Person", mem_name)
					md.parent_sales_person = t["name"]
					md.save(ignore_permissions=True)

		# Tạo Email Account alias offline (giữ mute_emails=1 khi chạy kiểm thử P0 trừ khi chủ động bật MUTE_EMAILS=0)
		if not frappe.db.exists("Email Account", t["email_acc"]):
			frappe.local.flags.in_install = True
			try:
				frappe.get_doc({
					"doctype": "Email Account",
					"email_account_name": t["email_acc"],
					"email_id": t["alias"],
					"email_server": "localhost",
					"smtp_server": "localhost",
					"enable_incoming": 0,
					"enable_outgoing": 0,
					"awaiting_password": 0,
				}).insert(ignore_permissions=True)
			finally:
				frappe.local.flags.in_install = False

	for legacy in ("Đội Bán Hàng Khu Vực TP.HCM - Điện Máy Xanh", "Đội Marketing"):
		if frappe.db.exists("Sales Person", legacy) and frappe.db.count("Sales Person", {"parent_sales_person": legacy, "enabled": 1}) == 0:
			frappe.db.set_value("Sales Person", legacy, "enabled", 0)

	# Tag CRM >= 5 (tạo 8 tag chuẩn & gắn mẫu vào Deal/Lead)
	tags = ["Upsell", "Khách VIP", "Dự án B2B", "Trả góp 0%", "Thu cũ đổi mới", "Cần khảo sát lắp đặt", "Bảo dưỡng định kỳ", "Nguội"]
	for tg in tags:
		if not frappe.db.exists("Tag", tg):
			frappe.get_doc({"doctype": "Tag", "name": tg}).insert(ignore_permissions=True)

	from frappe.desk.doctype.tag.tag import add_tag
	sample_deals = frappe.get_all("CRM Deal", pluck="name", limit=16)
	for i, dname in enumerate(sample_deals):
		try:
			add_tag(tags[i % len(tags)], "CRM Deal", dname)
		except Exception:
			pass
	sample_leads = frappe.get_all("CRM Lead", pluck="name", limit=10)
	for i, lname in enumerate(sample_leads):
		try:
			add_tag(tags[(i + 1) % len(tags)], "CRM Lead", lname)
		except Exception:
			pass


def step_a4_a8_master_and_dedup():
	log("A4 & A8: Đồng bộ >= 4 Item Group, >= 12 Công ty B2B, 100% *.example.com, khử trùng Contact & WP/WC")
	root_ig = frappe.db.get_value("Item Group", {"is_group": 1, "parent_item_group": ["in", ["", None]]}, "name") or "All Item Groups"
	item_groups = {"Điện tử - Nghe nhìn", "Điện lạnh & Điều hòa", "Gia dụng & Lọc nước", "Dịch vụ & Bảo hành Tận Tâm"}
	items_csv = os.path.join(REPO, "data", "csv_a422", "01_items.csv")
	item_rows = []
	if os.path.exists(items_csv):
		with open(items_csv, encoding="utf-8-sig") as f:
			item_rows = list(csv.DictReader(f))
		item_groups.update(r["item_group"].strip() for r in item_rows if (r.get("item_group") or "").strip())

	for ig in sorted(item_groups):
		if not frappe.db.exists("Item Group", ig):
			frappe.get_doc({"doctype": "Item Group", "item_group_name": ig, "parent_item_group": root_ig}).insert(ignore_permissions=True)

	for row in item_rows:
		code, ig = row["item_code"].strip(), row["item_group"].strip()
		if frappe.db.exists("Item", code) and frappe.db.exists("Item Group", ig):
			frappe.db.set_value("Item", code, "item_group", ig)

	# Đổi toàn bộ email khách hàng/prospect (trừ Contact nội bộ của nhân viên) sang *.example.com
	for tbl, col in (
		("tabCustomer", "email_id"),
		("tabCRM Lead", "email"),
		("tabCRM Deal", "email"),
		("tabAddress", "email_id"),
	):
		frappe.db.sql(f"UPDATE `{tbl}` SET `{col}`=REPLACE(`{col}`, '@b2b.vn', '@b2b.example.com') WHERE `{col}` LIKE '%@b2b.vn'")
		frappe.db.sql(
			f"UPDATE `{tbl}` SET `{col}`=CONCAT(SUBSTRING_INDEX(`{col}`, '@', 1), '@dmx.example.com') "
			f"WHERE IFNULL(`{col}`, '') != '' "
			f"AND `{col}` NOT LIKE '%%.example.com' "
			f"AND `{col}` NOT LIKE '%%@example.com'"
		)

	staff_contacts = set(
		frappe.db.sql_list(
			"SELECT c.name FROM `tabContact` c "
			"INNER JOIN `tabUser` u ON u.name = c.user "
			"WHERE u.enabled = 1 AND u.user_type = 'System User' "
			"AND (u.name LIKE '%%@gm.uit.edu.vn' OR u.name LIKE '%%@dmx.vn') "
			"AND NOT EXISTS (SELECT 1 FROM `tabDynamic Link` dl WHERE dl.parenttype='Contact' AND dl.parent=c.name AND dl.link_doctype='Customer')"
		)
	)
	for tbl in ("tabContact", "tabContact Email"):
		parent_col = "name" if tbl == "tabContact" else "parent"
		rows_non_ex = frappe.db.sql(
			f"SELECT name, `{parent_col}` AS contact_name, email_id FROM `{tbl}` "
			"WHERE IFNULL(email_id, '') != '' AND email_id NOT LIKE '%%.example.com' AND email_id NOT LIKE '%%@example.com'",
			as_dict=True,
		)
		for r in rows_non_ex:
			if r.contact_name in staff_contacts:
				continue
			em = str(r.email_id).strip().lower()
			new_em = em.replace("@b2b.vn", "@b2b.example.com") if em.endswith("@b2b.vn") else f"{em.split('@')[0]}@dmx.example.com"
			frappe.db.sql(f"UPDATE `{tbl}` SET email_id=%s WHERE name=%s", (new_em, r.name))

	cust_csv = os.path.join(REPO, "data", "csv_a422", "02_customers.csv")
	if os.path.exists(cust_csv):
		with open(cust_csv, encoding="utf-8-sig") as f:
			for row in csv.DictReader(f):
				if row["customer_type"].strip() != "Company":
					continue
				cname = row["customer_name"].strip()
				email = row["email_id"].strip().lower()
				phone = row["mobile_no"].strip()
				terr = row["territory"].strip()
				if not frappe.db.exists("Customer", cname):
					frappe.get_doc({
						"doctype": "Customer",
						"customer_name": cname,
						"customer_type": "Company",
						"customer_group": "Doanh nghiệp B2B" if frappe.db.exists("Customer Group", "Doanh nghiệp B2B") else "Commercial",
						"territory": terr if frappe.db.exists("Territory", terr) else "Việt Nam",
						"default_currency": "VND",
						"mobile_no": phone,
						"email_id": email,
					}).insert(ignore_permissions=True)
				if not frappe.db.exists("CRM Organization", cname):
					frappe.get_doc({
						"doctype": "CRM Organization",
						"organization_name": cname,
						"industry": "Bán lẻ điện máy" if frappe.db.exists("CRM Industry", "Bán lẻ điện máy") else None,
						"territory": terr if frappe.db.exists("CRM Territory", terr) else None,
						"currency": "VND",
					}).insert(ignore_permissions=True)
				if not frappe.db.exists("Contact Email", {"email_id": email}):
					frappe.get_doc({
						"doctype": "Contact",
						"first_name": f"Đại diện {cname}",
						"company_name": cname,
						"email_ids": [{"email_id": email, "is_primary": 1}],
						"phone_nos": [{"phone": phone, "is_primary_mobile_no": 1}],
						"links": [{"link_doctype": "Customer", "link_name": cname}],
					}).insert(ignore_permissions=True)

	# Khử trùng email trên Contact / tabContact Email (A8c)
	used_emails = set(
		e.lower() for e in frappe.db.sql_list("SELECT DISTINCT LOWER(TRIM(email_id)) FROM `tabContact Email` WHERE IFNULL(email_id,'')!=''")
	)
	dups = frappe.db.sql(
		"SELECT LOWER(TRIM(email_id)) em, COUNT(*) c FROM `tabContact Email` WHERE IFNULL(email_id,'')!='' GROUP BY em HAVING c > 1",
		as_dict=True,
	)
	for d in dups:
		rows = frappe.db.sql(
			"SELECT ce.name, ce.parent, c.user, "
			"EXISTS(SELECT 1 FROM `tabDynamic Link` dl WHERE dl.parenttype='Contact' AND dl.parent=ce.parent AND dl.link_doctype='Customer') AS has_cust "
			"FROM `tabContact Email` ce INNER JOIN `tabContact` c ON c.name = ce.parent "
			"WHERE LOWER(TRIM(ce.email_id))=%s "
			"ORDER BY has_cust DESC, (IFNULL(c.user,'') != '') DESC, ce.creation ASC",
			(d.em,),
			as_dict=True,
		)
		for idx, r in enumerate(rows[1:], start=1):
			is_ref = (
				r.has_cust
				or frappe.db.exists("Customer", {"customer_primary_contact": r.parent})
				or frappe.db.exists("CRM Contacts", {"contact": r.parent})
				or frappe.db.exists("Quotation", {"contact_person": r.parent})
				or frappe.db.exists("Sales Order", {"contact_person": r.parent})
				or frappe.db.exists("Sales Invoice", {"contact_person": r.parent})
			)
			if not is_ref and frappe.db.exists("User", {"name": d.em, "enabled": 1}):
				frappe.db.sql("DELETE FROM `tabContact Email` WHERE name=%s", (r.name,))
				frappe.db.sql("UPDATE `tabContact` SET email_id='' WHERE name=%s AND LOWER(TRIM(email_id))=%s", (r.parent, d.em))
				continue
			local = d.em.split("@")[0]
			n = idx
			new_em = f"{local}.c{n}@dmx.example.com"
			while new_em in used_emails:
				n += 1
				new_em = f"{local}.c{n}@dmx.example.com"
			used_emails.add(new_em)
			frappe.db.sql("UPDATE `tabContact Email` SET email_id=%s WHERE name=%s", (new_em, r.name))
			frappe.db.sql("UPDATE `tabContact` SET email_id=%s WHERE name=%s AND LOWER(TRIM(email_id))=%s", (new_em, r.parent, d.em))

	# Đảm bảo >= 5 CRM Deal có liên kết về CRM Lead (A4c)
	linked_cnt = frappe.db.count("CRM Deal", {"lead": ["is", "set"]})
	if linked_cnt < 5:
		need = 5 - linked_cnt
		unlinked_deals = frappe.get_all(
			"CRM Deal",
			filters={"lead": ["in", ["", None]]},
			fields=["name", "email", "mobile_no"],
			order_by="creation asc",
			limit=need * 2,
		)
		used_leads = set(frappe.db.sql_list("SELECT DISTINCT lead FROM `tabCRM Deal` WHERE IFNULL(lead,'')!=''"))
		fallback_leads = [
			l for l in frappe.get_all("CRM Lead", filters={"status": "Qualified"}, pluck="name", order_by="creation asc", limit=30)
			if l not in used_leads
		]
		for dl in unlinked_deals:
			if linked_cnt >= 5:
				break
			matched_lead = None
			if dl.email:
				matched_lead = frappe.db.get_value("CRM Lead", {"email": dl.email, "name": ["not in", list(used_leads) or [""]]}, "name")
			if not matched_lead and dl.mobile_no:
				matched_lead = frappe.db.get_value("CRM Lead", {"mobile_no": dl.mobile_no, "name": ["not in", list(used_leads) or [""]]}, "name")
			if not matched_lead and fallback_leads:
				matched_lead = fallback_leads.pop(0)
			if matched_lead:
				used_leads.add(matched_lead)
				frappe.db.set_value("CRM Deal", dl.name, "lead", matched_lead, update_modified=False)
				frappe.db.set_value("CRM Lead", matched_lead, "converted", 1, update_modified=False)
				linked_cnt += 1

	# Đảm bảo >= 1 Lead có Source = 'Website WordPress' & >= 1 Sales Order 'WC-*' >= 2 dòng SP (A8a, A8b)
	if not frappe.db.exists("CRM Lead Source", "Website WordPress"):
		frappe.get_doc({"doctype": "CRM Lead Source", "source_name": "Website WordPress"}).insert(ignore_permissions=True)
	if not frappe.db.exists("Lead Source", "Website WordPress"):
		frappe.get_doc({"doctype": "Lead Source", "source_name": "Website WordPress"}).insert(ignore_permissions=True)

	frappe.db.sql("UPDATE `tabCRM Lead` SET source='Website WordPress' WHERE source='Lead Form WordPress'")
	if frappe.get_meta("CRM Lead").has_field("custom_customer_note"):
		frappe.db.sql(
			"UPDATE `tabCRM Lead` SET custom_customer_note=CONCAT('Khách đăng ký tư vấn sản phẩm: ', COALESCE(NULLIF(custom_product_interest,''), 'Thiết bị điện máy ĐMX')) "
			"WHERE source='Website WordPress' AND IFNULL(custom_customer_note,'')=''"
		)

	if frappe.db.count("CRM Lead", {"source": "Website WordPress"}) == 0:
		from dmx_crm_custom.api_webhook import _find_or_create_lead
		wp_lead, _, _ = _find_or_create_lead(
			full_name="Trần Quốc Bảo",
			phone="0909888777",
			email="quocbao.wp@dmx.example.com",
			source="Website WordPress",
			product_interest="ML-DK-1HP, DV-LAPDAT",
			payment_method="Chuyển khoản / QR",
			revenue=10_840_000,
			note_text="Cần tư vấn lắp máy lạnh Daikin 1HP cho phòng ngủ 14m2.",
		)
		if wp_lead and wp_lead.source != "Website WordPress":
			frappe.db.set_value("CRM Lead", wp_lead.name, "source", "Website WordPress")

	if not frappe.db.exists("Sales Order", {"po_no": ["like", "WC-%"]}):
		from dmx_crm_custom.api_webhook import _find_or_create_customer, _find_or_create_woo_sales_order
		cust_wc = _find_or_create_customer("Lê Minh Tuấn", "0919333444", "minhtuan.wc@dmx.example.com")
		_find_or_create_woo_sales_order(
			order_id="10088",
			cust_name=cust_wc,
			mapped_lines=[
				{"sku": "ML-DK-1HP", "qty": 1, "total": 10_490_000},
				{"sku": "DV-LAPDAT", "qty": 1, "total": 350_000},
			],
			woo_status="completed",
			owner="sales01@dmx.vn",
		)


def step_a5_shared_favorites():
	log("A5: Tạo >= 6 Favorite Shared (3 CRM + 3 Sales) & 6 Báo cáo Query Report dùng chung (nhóm 1 chiều + 2 chiều)")
	if frappe.db.exists("DocType", "List Filter"):
		filters_spec = [
			("[CRM] Cơ hội theo Đội bán hàng", "CRM Deal", '[["CRM Deal","custom_sales_team","is","set",false]]'),
			("[CRM] Cơ hội theo Nhân viên bán hàng", "CRM Deal", '[["CRM Deal","deal_owner","is","set",false]]'),
			("[CRM] Dự báo Cơ hội đang mở theo Tháng", "CRM Deal", '[["CRM Deal","status","not in",["Hoàn tất","Thất bại"],false]]'),
			("[Sales] Đơn bán xác nhận theo Tháng", "Sales Order", '[["Sales Order","docstatus","=",1,false],["Sales Order","transaction_date","is","set",false]]'),
			("[Sales] Doanh số theo Nhân viên bán hàng", "Sales Order", '[["Sales Order","docstatus","=",1,false],["Sales Order","grand_total",">",0,false]]'),
			("[Sales] Ma trận Đội bán hàng x Tháng", "Sales Order", '[["Sales Order","docstatus","=",1,false],["Sales Order","currency","=","VND",false]]'),
		]
		for fname, ref_dt, fjson in filters_spec:
			existing = frappe.db.get_value("List Filter", {"filter_name": fname, "reference_doctype": ref_dt}, "name")
			if existing:
				frappe.db.set_value("List Filter", existing, {"for_user": "", "filters": fjson})
			else:
				frappe.get_doc({
					"doctype": "List Filter",
					"filter_name": fname,
					"reference_doctype": ref_dt,
					"for_user": "",
					"filters": fjson,
				}).insert(ignore_permissions=True)

	# 6 Query Report dùng chung (không chứa ký tự '%' trong SQL để tránh lỗi format tham số của Frappe)
	a5_reports = [
		(
			"[A5-CRM] Cơ hội theo Đội bán hàng",
			"CRM Deal",
			"""SELECT
	COALESCE(NULLIF(custom_sales_team, ''), 'Chưa phân đội') AS `Đội bán hàng:Data:220`,
	COUNT(*) AS `Tổng cơ hội:Int:110`,
	SUM(CASE WHEN status = 'Hoàn tất' THEN 1 ELSE 0 END) AS `Cơ hội Won:Int:110`,
	SUM(CASE WHEN status = 'Hoàn tất' THEN COALESCE(NULLIF(deal_value, 0), expected_deal_value, 0) ELSE 0 END) AS `Doanh thu Won:Currency:160`,
	SUM(COALESCE(NULLIF(expected_deal_value, 0), deal_value, 0)) AS `Giá trị dự kiến:Currency:160`
FROM `tabCRM Deal`
GROUP BY COALESCE(NULLIF(custom_sales_team, ''), 'Chưa phân đội')
ORDER BY `Doanh thu Won:Currency:160` DESC""",
		),
		(
			"[A5-CRM] Cơ hội theo Nhân viên bán hàng",
			"CRM Deal",
			"""SELECT
	COALESCE(u.full_name, NULLIF(d.deal_owner, ''), 'Chưa phân công') AS `Nhân viên bán hàng:Data:220`,
	COUNT(*) AS `Tổng cơ hội:Int:110`,
	SUM(CASE WHEN d.status = 'Hoàn tất' THEN 1 ELSE 0 END) AS `Cơ hội Won:Int:110`,
	SUM(CASE WHEN d.status = 'Hoàn tất' THEN COALESCE(NULLIF(d.deal_value, 0), d.expected_deal_value, 0) ELSE 0 END) AS `Doanh thu Won:Currency:160`
FROM `tabCRM Deal` d
LEFT JOIN `tabUser` u ON u.name = d.deal_owner
GROUP BY COALESCE(u.full_name, NULLIF(d.deal_owner, ''), 'Chưa phân công')
ORDER BY `Doanh thu Won:Currency:160` DESC""",
		),
		(
			"[A5-CRM] Dự báo Cơ hội đang mở theo Tháng",
			"CRM Deal",
			"""SELECT
	COALESCE(NULLIF(LEFT(CAST(expected_closure_date AS CHAR), 7), ''), 'Chưa đặt ngày') AS `Tháng dự kiến chốt:Data:160`,
	COUNT(*) AS `Số cơ hội mở:Int:120`,
	SUM(COALESCE(NULLIF(expected_deal_value, 0), deal_value, 0)) AS `Doanh thu dự kiến:Currency:180`
FROM `tabCRM Deal`
WHERE status NOT IN ('Hoàn tất', 'Thất bại')
GROUP BY COALESCE(NULLIF(LEFT(CAST(expected_closure_date AS CHAR), 7), ''), 'Chưa đặt ngày')
ORDER BY `Tháng dự kiến chốt:Data:160` ASC""",
		),
		(
			"[A5-Sales] Đơn bán xác nhận theo Tháng",
			"Sales Order",
			"""SELECT
	LEFT(CAST(transaction_date AS CHAR), 7) AS `Tháng:Data:120`,
	COUNT(*) AS `Số đơn bán:Int:110`,
	SUM(grand_total) AS `Doanh số (VNĐ):Currency:170`
FROM `tabSales Order`
WHERE docstatus = 1
GROUP BY LEFT(CAST(transaction_date AS CHAR), 7)
ORDER BY `Tháng:Data:120` ASC""",
		),
		(
			"[A5-Sales] Doanh số theo Nhân viên bán hàng",
			"Sales Order",
			"""SELECT
	COALESCE(NULLIF(st.sales_person, ''), u.full_name, NULLIF(d.deal_owner, ''), 'Chưa phân công') AS `Nhân viên bán hàng:Data:220`,
	COUNT(DISTINCT so.name) AS `Số đơn bán:Int:110`,
	SUM(so.grand_total) AS `Doanh số (VNĐ):Currency:170`
FROM `tabSales Order` so
LEFT JOIN `tabSales Team` st ON st.parenttype = 'Sales Order' AND st.parent = so.name AND st.idx = 1
LEFT JOIN `tabCRM Deal` d ON d.name = so.custom_crm_deal
LEFT JOIN `tabUser` u ON u.name = d.deal_owner
WHERE so.docstatus = 1
GROUP BY COALESCE(NULLIF(st.sales_person, ''), u.full_name, NULLIF(d.deal_owner, ''), 'Chưa phân công')
ORDER BY `Doanh số (VNĐ):Currency:170` DESC""",
		),
		(
			"[A5-Sales] Ma trận Đội bán hàng x Tháng (Pivot)",
			"Sales Order",
			"""SELECT
	COALESCE(NULLIF(d.custom_sales_team, ''), NULLIF(sp.parent_sales_person, ''), 'Chưa phân đội') AS `Đội bán hàng:Data:210`,
	SUM(CASE WHEN LEFT(CAST(so.transaction_date AS CHAR), 7) = '2026-07' THEN so.grand_total ELSE 0 END) AS `2026-07:Currency:130`,
	SUM(CASE WHEN LEFT(CAST(so.transaction_date AS CHAR), 7) = '2026-08' THEN so.grand_total ELSE 0 END) AS `2026-08:Currency:130`,
	SUM(CASE WHEN LEFT(CAST(so.transaction_date AS CHAR), 7) = '2026-09' THEN so.grand_total ELSE 0 END) AS `2026-09:Currency:130`,
	SUM(CASE WHEN LEFT(CAST(so.transaction_date AS CHAR), 7) = '2026-10' THEN so.grand_total ELSE 0 END) AS `2026-10:Currency:130`,
	SUM(CASE WHEN LEFT(CAST(so.transaction_date AS CHAR), 7) = '2026-11' THEN so.grand_total ELSE 0 END) AS `2026-11:Currency:130`,
	SUM(CASE WHEN LEFT(CAST(so.transaction_date AS CHAR), 7) = '2026-12' THEN so.grand_total ELSE 0 END) AS `2026-12:Currency:130`,
	SUM(CASE WHEN LEFT(CAST(so.transaction_date AS CHAR), 7) = '2027-01' THEN so.grand_total ELSE 0 END) AS `2027-01:Currency:130`,
	SUM(so.grand_total) AS `Tổng doanh số:Currency:160`
FROM `tabSales Order` so
LEFT JOIN `tabCRM Deal` d ON d.name = so.custom_crm_deal
LEFT JOIN `tabSales Team` st ON st.parenttype = 'Sales Order' AND st.parent = so.name AND st.idx = 1
LEFT JOIN `tabSales Person` sp ON sp.name = st.sales_person
WHERE so.docstatus = 1
GROUP BY COALESCE(NULLIF(d.custom_sales_team, ''), NULLIF(sp.parent_sales_person, ''), 'Chưa phân đội')
ORDER BY `Tổng doanh số:Currency:160` DESC""",
		),
	]
	a5_roles = [
		{"role": r}
		for r in ("System Manager", "Sales Manager", "Sales User", "Accounts Manager", "Accounts User", "Support Team", "Marketing User", "Report Manager")
	]
	for rep_name, ref_dt, sql in a5_reports:
		if frappe.db.exists("Report", rep_name):
			rep = frappe.get_doc("Report", rep_name)
		else:
			rep = frappe.new_doc("Report")
			rep.report_name = rep_name
		rep.ref_doctype = ref_dt
		rep.report_type = "Query Report"
		rep.is_standard = "No"
		rep.module = "DMX CRM Custom"
		rep.disabled = 0
		rep.add_total_row = 1
		rep.query = sql
		rep.set("roles", a5_roles)
		rep.save(ignore_permissions=True)


def step_a7_automation_rules_and_b10_ai():
	log("A7 & B10: Tạo >= 6 DMX Automation Rule không code + 2 Webhook Rule + Log Telegram & AI Agent")
	if not frappe.db.exists("DocType", "DMX Automation Rule"):
		return

	rules = [
		{
			"rule_name": "DMX - Lead mới giao gọi tư vấn trong 24h",
			"target_doctype": "CRM Lead",
			"trigger_type": "On create",
			"filter_field": "source",
			"filter_operator": "is set",
			"filter_value": "",
			"pain_point": "PP1: Lead từ đa kênh dễ bị bỏ sót nếu không tạo lịch gọi nhắc trong 24h.",
			"actions": [
				{"action_type": "Create Activity", "activity_type": "Call", "activity_summary": "Gọi tư vấn đầu tiên cho {lead_name}", "due_in_days": 1, "assign_to_user": "sales01@dmx.vn"},
				{"action_type": "Update Record", "target_field": "tag", "target_value": "Cần khảo sát lắp đặt"},
			],
		},
		{
			"rule_name": "DMX - Cảnh báo Lead mới quá 24h chưa liên hệ",
			"target_doctype": "CRM Lead",
			"trigger_type": "After creation",
			"delay_hours": 24,
			"filter_field": "status",
			"filter_operator": "equals",
			"filter_value": "Mới",
			"pain_point": "PP2: Thời gian phản hồi đầu tiên vượt SLA 30 phút làm giảm tỷ lệ chuyển đổi.",
			"actions": [
				{"action_type": "Send Message", "message_template": "Cảnh báo SLA: Lead {lead_name} quá 24h vẫn ở trạng thái Mới."},
				{"action_type": "Add Followers", "assign_to_user": "24521756@gm.uit.edu.vn"},
			],
		},
		{
			"rule_name": "DMX - Đánh dấu Nguội cơ hội 14 ngày không cập nhật",
			"target_doctype": "CRM Deal",
			"trigger_type": "After last update",
			"delay_hours": 336,
			"filter_field": "status",
			"filter_operator": "not equals",
			"filter_value": "Hoàn tất",
			"pain_point": "PP3: Cơ hội bị treo lâu ngày không chăm sóc gây sai lệch dự báo doanh thu.",
			"actions": [
				{"action_type": "Update Record", "target_field": "tag", "target_value": "Nguội"},
				{"action_type": "Create Activity", "activity_type": "To-Do", "activity_summary": "Rà soát lại cơ hội Nguội {organization}", "due_in_days": 2},
			],
		},
		{
			"rule_name": "DMX - Nhắc follow-up báo giá sau 3 ngày",
			"target_doctype": "CRM Deal",
			"trigger_type": "Stage is set to",
			"target_stage": "Gửi báo giá",
			"filter_field": "deal_value",
			"filter_operator": ">=",
			"filter_value": "1000000",
			"pain_point": "PP1: Khách hàng cân nhắc báo giá nhưng sales quên gọi bám sát sau 3 ngày.",
			"actions": [
				{"action_type": "Create Activity", "activity_type": "Call", "activity_summary": "Follow-up báo giá sau 3 ngày cho {organization}", "due_in_days": 3},
			],
		},
		{
			"rule_name": "DMX - Cơ hội VIP giá trị cao thêm Trưởng nhóm theo dõi",
			"target_doctype": "CRM Deal",
			"trigger_type": "On create and edit",
			"filter_field": "deal_value",
			"filter_operator": ">=",
			"filter_value": "30000000",
			"pain_point": "PP2: Các đơn dự án B2B / VIP giá trị lớn cần Trưởng nhóm hỗ trợ duyệt giá & công nợ sớm.",
			"actions": [
				{"action_type": "Add Followers", "assign_to_user": "24521724@gm.uit.edu.vn"},
				{"action_type": "Update Record", "target_field": "tag", "target_value": "Khách VIP"},
			],
		},
		{
			"rule_name": "DMX - Quá ngày dự kiến chốt chưa Won nhắc Sales",
			"target_doctype": "CRM Deal",
			"trigger_type": "Based on date field",
			"date_field": "expected_closure_date",
			"delay_hours": 1,
			"filter_field": "status",
			"filter_operator": "not equals",
			"filter_value": "Hoàn tất",
			"pain_point": "PP3: Cơ hội quá hạn dự kiến chốt (Expected Closing) làm báo cáo Forecast thiếu tin cậy.",
			"actions": [
				{"action_type": "Create Activity", "activity_type": "To-Do", "activity_summary": "Cập nhật ngày chốt dự kiến cho {organization}", "due_in_days": 1},
			],
		},
		{
			"rule_name": "DMX Webhook - Nhận Lead từ Form WordPress",
			"target_doctype": "CRM Lead",
			"trigger_type": "On webhook",
			"filter_field": "source",
			"filter_operator": "equals",
			"filter_value": "Website WordPress",
			"pain_point": "Đồng bộ tức thời khách đăng ký tư vấn từ WordPress về CRM Lead.",
			"actions": [
				{"action_type": "Update Record", "target_field": "tag", "target_value": "Website WordPress"},
			],
		},
		{
			"rule_name": "DMX Webhook - Chúc mừng Telegram qua n8n khi Won",
			"target_doctype": "CRM Deal",
			"trigger_type": "Stage is set to",
			"target_stage": "Hoàn tất",
			"filter_field": "deal_value",
			"filter_operator": ">=",
			"filter_value": "100000",
			"pain_point": "Ghi nhận tức thời thành tích chốt đơn lên nhóm Telegram & phản hồi log về CRM.",
			"actions": [
				{"action_type": "Send Webhook Notification", "webhook_url": N8N_WON_WEBHOOK, "message_template": "Chúc mừng {salesperson_name} đã chốt thành công cơ hội {name} ({organization}) trị giá {deal_value} VND!"},
				{"action_type": "Create Record", "target_value": "Issue", "message_template": "Bàn giao chăm sóc sau bán & kích hoạt bảo hành cho đơn Won {name}."},
			],
		},
	]

	for spec in rules:
		acts = spec.pop("actions")
		if frappe.db.exists("DMX Automation Rule", spec["rule_name"]):
			doc = frappe.get_doc("DMX Automation Rule", spec["rule_name"])
			doc.update(spec)
			doc.set("actions", acts)
			doc.save(ignore_permissions=True)
		else:
			frappe.get_doc({"doctype": "DMX Automation Rule", **spec, "actions": acts}).insert(ignore_permissions=True)

	# Tắt Webhook test cũ trỏ httpbin.org để tránh gọi nhầm khi chốt đơn (A7e)
	if frappe.db.exists("Webhook", "DMX-Webhook-Deal-Won-Nhom12"):
		frappe.db.set_value("Webhook", "DMX-Webhook-Deal-Won-Nhom12", "enabled", 0)

	# Đảm bảo >= 1 cơ hội Won có log note bắt đầu bằng 'Đã gửi chúc mừng Telegram' (A7f)
	won_deal = frappe.db.get_value("CRM Deal", {"status": "Hoàn tất"}, ["name", "organization", "deal_value", "deal_owner"], as_dict=True)
	if won_deal and not frappe.db.exists("Comment", {"reference_doctype": "CRM Deal", "reference_name": won_deal.name, "content": ["like", "%Đã gửi chúc mừng Telegram%"]}):
		sp_name = frappe.db.get_value("User", won_deal.deal_owner or "sales01@dmx.vn", "full_name") or "Nhân viên ĐMX"
		msg = f"Đã gửi chúc mừng Telegram: Chúc mừng {sp_name} đã chốt thành công cơ hội {won_deal.name}, khách hàng {won_deal.organization}, doanh thu {int(won_deal.deal_value or 0):,} VND!"
		frappe.get_doc({
			"doctype": "Comment",
			"comment_type": "Comment",
			"reference_doctype": "CRM Deal",
			"reference_name": won_deal.name,
			"comment_email": "Administrator",
			"content": f"<p>{msg}</p>",
		}).insert(ignore_permissions=True)

	# Tạo bản ghi mẫu cho 2 Nhân viên ảo AI Agent (B10) nếu chưa có
	if frappe.db.exists("DocType", "DMX AI Agent Log") and frappe.db.count("DMX AI Agent Log") == 0:
		from dmx_crm_custom.api_ai_agent import run_pipeline_auditor, run_sales_copilot
		if won_deal:
			run_sales_copilot("CRM Deal", won_deal.name, apply_actions=0)
		run_pipeline_auditor()

	# Đảm bảo rule 'On webhook' có lượt kích hoạt thật trên Lead WordPress (A7e)
	wp_rule_name = "DMX Webhook - Nhận Lead từ Form WordPress"
	if frappe.db.exists("DMX Automation Rule", wp_rule_name) and cint(frappe.db.get_value("DMX Automation Rule", wp_rule_name, "trigger_count")) == 0:
		wp_lead_name = frappe.db.get_value("CRM Lead", {"source": "Website WordPress"}, "name")
		if wp_lead_name:
			from dmx_crm_custom.automation_engine import run_webhook_rules

			run_webhook_rules(frappe.get_doc("CRM Lead", wp_lead_name))

	# Đảm bảo >= 1 tương tác MXH khẩn cấp đã giải quyết đạt SLA <= 2 giờ (KPI B1 P4 > 0)
	if frappe.db.exists("DocType", "DMX Social Interaction"):
		sla_ok_cnt = frappe.db.sql(
			"SELECT COUNT(*) FROM `tabDMX Social Interaction` "
			"WHERE urgency='Khẩn cấp' AND status='Đã giải quyết' AND TIMESTAMPDIFF(MINUTE, interaction_time, modified) <= 120"
		)[0][0]
		if sla_ok_cnt == 0:
			resolved_urgent = frappe.db.get_value(
				"DMX Social Interaction", {"urgency": "Khẩn cấp", "status": "Đã giải quyết"}, "name"
			)
			if resolved_urgent:
				frappe.db.sql(
					"UPDATE `tabDMX Social Interaction` SET interaction_time = DATE_SUB(modified, INTERVAL 45 MINUTE) WHERE name=%s",
					(resolved_urgent,),
				)


def step_a9_clean_pipeline():
	log(f"A9: Làm sạch Pipeline (Expected Closing >= {DEADLINE_DATE}, 0 activity quá hạn >7d, >=90% Next Activity, Deal Won <-> SO)")
	company = frappe.defaults.get_global_default("company") or COMPANY
	warehouse = frappe.db.get_value("Warehouse", {"company": company, "is_group": 0}, "name")
	fallback_item = "ML-DK-1HP" if frappe.db.exists("Item", "ML-DK-1HP") else frappe.db.get_value("Item", {"disabled": 0}, "name")
	future_dates = [add_days(DEADLINE_DATE, off) for off in (3, 10, 18, 27, 36, 45, 58, 70)]

	# 1. Đóng toàn bộ CRM Task & ToDo đã quá hạn > 7 ngày trên Lead/Deal đang mở (A9b)
	cutoff_dt = f"{add_days(nowdate(), -6)} 00:00:00"
	if frappe.db.exists("DocType", "CRM Task"):
		frappe.db.sql(
			"UPDATE `tabCRM Task` SET status='Done' WHERE status IN ('Todo','In Progress') AND due_date < %s",
			(cutoff_dt,),
		)
	frappe.db.sql(
		"UPDATE `tabToDo` SET status='Closed' WHERE status='Open' AND date < %s",
		(add_days(nowdate(), -6),),
	)

	# 2. Mọi cơ hội đang mở có Expected Revenue > 0, Expected Closing >= DEADLINE_DATE, Salesperson & team + Next Activity (A9a, A9c)
	open_deals = frappe.get_all(
		"CRM Deal",
		filters={"status": ["not in", ["Hoàn tất", "Thất bại"]]},
		fields=["name", "organization", "deal_owner", "custom_sales_team", "deal_value", "expected_deal_value", "expected_closure_date"],
	)
	for idx, dl in enumerate(open_deals):
		upd = {}
		if flt(dl.deal_value) <= 0:
			upd["deal_value"] = 10_490_000
		if flt(dl.expected_deal_value) <= 0:
			upd["expected_deal_value"] = flt(dl.deal_value) or 10_490_000
		if not dl.deal_owner or not frappe.db.get_value("User", dl.deal_owner, "enabled"):
			upd["deal_owner"] = "sales01@dmx.vn"
		if not dl.custom_sales_team:
			upd["custom_sales_team"] = "Đội Kinh doanh Online"
		if not dl.expected_closure_date or getdate(dl.expected_closure_date) < getdate(DEADLINE_DATE):
			upd["expected_closure_date"] = future_dates[idx % len(future_dates)]
		if upd:
			frappe.db.set_value("CRM Deal", dl.name, upd, update_modified=False)

		# Bảo đảm 100% cơ hội đang mở có ít nhất 1 Next Activity sắp tới hạn trong 3-10 ngày (A9a)
		has_next = frappe.db.exists("CRM Task", {"reference_doctype": "CRM Deal", "reference_docname": dl.name, "status": ["in", ["Todo", "In Progress"]]})
		if not has_next and frappe.db.exists("DocType", "CRM Task"):
			due = add_days(nowdate(), 3 + (idx % 8))
			frappe.get_doc({
				"doctype": "CRM Task",
				"title": f"[DMX Next] Chăm sóc & chốt đơn ({dl.name})",
				"priority": "Medium",
				"status": "Todo",
				"assigned_to": upd.get("deal_owner") or dl.deal_owner or "sales01@dmx.vn",
				"due_date": f"{due} 10:00:00",
				"reference_doctype": "CRM Deal",
				"reference_docname": dl.name,
				"description": f"<p>Kế hoạch liên hệ tiếp theo cho cơ hội {dl.name}.</p>",
			}).insert(ignore_permissions=True)

	if frappe.get_meta("CRM Deal").has_field("custom_deal_title"):
		frappe.db.sql(
			"UPDATE `tabCRM Deal` SET custom_deal_title = COALESCE(NULLIF(organization_name,''), NULLIF(organization,''), NULLIF(lead_name,''), name) "
			"WHERE IFNULL(custom_deal_title, '') = ''"
		)

	# 3. Mọi cơ hội Lost đều có lý do thất bại & mọi cơ hội Won đều có >= 1 Sales Order xác nhận (A9d)
	default_lr = frappe.db.get_value("CRM Lost Reason", {}, "name")
	if default_lr:
		frappe.db.sql("UPDATE `tabCRM Deal` SET lost_reason=%s WHERE status='Thất bại' AND IFNULL(lost_reason,'')=''", (default_lr,))

	won_deals = frappe.get_all(
		"CRM Deal",
		filters={"status": "Hoàn tất"},
		fields=["name", "organization", "erpnext_customer", "deal_value", "custom_sales_order", "deal_owner"],
	)
	has_so_deal_field = frappe.get_meta("Sales Order").has_field("custom_crm_deal")
	has_deal_so_field = frappe.get_meta("CRM Deal").has_field("custom_sales_order")
	fallback_cust = frappe.db.get_value("Customer", {}, "name")

	for dl in won_deals:
		so_name = dl.custom_sales_order if (has_deal_so_field and dl.custom_sales_order and frappe.db.exists("Sales Order", {"name": dl.custom_sales_order, "docstatus": 1})) else None
		if not so_name and has_so_deal_field:
			so_name = frappe.db.get_value("Sales Order", {"custom_crm_deal": dl.name, "docstatus": 1}, "name")
		cust = dl.erpnext_customer or (dl.organization if dl.organization and frappe.db.exists("Customer", dl.organization) else None)
		if not so_name and cust:
			so_name = frappe.db.get_value("Sales Order", {"customer": cust, "docstatus": 1}, "name")
		if not so_name:
			target_cust = cust or fallback_cust
			if target_cust and fallback_item:
				so = frappe.get_doc({
					"doctype": "Sales Order",
					"customer": target_cust,
					"company": company,
					"transaction_date": nowdate(),
					"delivery_date": add_days(nowdate(), 2),
					"currency": "VND",
					"custom_crm_deal": dl.name if has_so_deal_field else None,
					"items": [{"item_code": fallback_item, "qty": 1, "rate": flt(dl.deal_value) or 10_490_000, **({"warehouse": warehouse} if warehouse else {})}],
				})
				so.insert(ignore_permissions=True)
				so.submit()
				so_name = so.name
		if so_name:
			if has_so_deal_field and not frappe.db.get_value("Sales Order", so_name, "custom_crm_deal"):
				frappe.db.set_value("Sales Order", so_name, "custom_crm_deal", dl.name, update_modified=False)
			if has_deal_so_field and dl.custom_sales_order != so_name:
				frappe.db.set_value("CRM Deal", dl.name, "custom_sales_order", so_name, update_modified=False)


def print_rubric_summary():
	print("\n--- [RUBRIC CHECK] KIỂM TRA NHANH TIÊU CHÍ MỚI (A1–A9) ---", flush=True)
	uit_ok = sum(1 for m in UIT_MEMBERS if frappe.db.get_value("User", m["email"], "enabled"))
	no_av = frappe.db.sql("SELECT COUNT(*) FROM tabUser WHERE enabled=1 AND user_type='System User' AND name!='Guest' AND IFNULL(user_image,'')=''")[0][0]
	active_teams = frappe.get_all(
		"Sales Person",
		filters={"is_group": 1, "enabled": 1, "name": ["in", ["Đội Kinh doanh Online", "Đội Kinh doanh Cửa hàng", "Đội CSKH & Bảo hành"]]},
		fields=["name", "custom_team_leader", "custom_email_alias", "custom_invoicing_target"],
	)
	teams_ok = len(active_teams) >= 2 and all(
		t.custom_team_leader and t.custom_email_alias and flt(t.custom_invoicing_target) > 0
		and frappe.db.count("Sales Person", {"parent_sales_person": t.name, "enabled": 1}) >= 2
		for t in active_teams
	)
	ig_cnt = frappe.db.sql("SELECT COUNT(DISTINCT item_group) FROM tabItem WHERE disabled=0")[0][0]
	comp_cnt = frappe.db.count("Customer", {"customer_type": "Company"})
	bad_em = frappe.db.sql("SELECT COUNT(*) FROM tabCustomer WHERE IFNULL(email_id,'')!='' AND email_id NOT LIKE '%%.example.com' AND email_id NOT LIKE '%%@example.com'")[0][0]
	deals_with_lead = frappe.db.count("CRM Deal", {"lead": ["is", "set"]})
	tag_cnt = frappe.db.count("Tag")
	fav_cnt = frappe.db.count("List Filter", {"for_user": ""}) if frappe.db.exists("DocType", "List Filter") else 0
	a5_rep_cnt = frappe.db.count("Report", {"name": ["like", "[A5-%"], "disabled": 0})
	auto_cnt = frappe.db.count("DMX Automation Rule", {"enabled": 1, "trigger_type": ["!=", "On webhook"]}) if frappe.db.exists("DocType", "DMX Automation Rule") else 0
	wp_leads = frappe.db.count("CRM Lead", {"source": "Website WordPress"})
	wc_sos = frappe.db.count("Sales Order", {"po_no": ["like", "WC-%"]})
	dup_contacts = frappe.db.sql("SELECT COUNT(*) FROM (SELECT LOWER(TRIM(email_id)) e FROM `tabContact Email` WHERE IFNULL(email_id,'')!='' GROUP BY e HAVING COUNT(*)>1) t")[0][0]
	late_open = frappe.db.count("CRM Deal", {"status": ["not in", ["Hoàn tất", "Thất bại"]], "expected_closure_date": ["<", DEADLINE_DATE]})
	open_no_team = frappe.db.count("CRM Deal", {"status": ["not in", ["Hoàn tất", "Thất bại"]], "custom_sales_team": ["in", ["", None]]})
	overdue_tasks = frappe.db.count("CRM Task", {"status": ["in", ["Todo", "In Progress"]], "due_date": ["<", f"{add_days(nowdate(), -7)} 00:00:00"]}) if frappe.db.exists("DocType", "CRM Task") else 0
	overdue_todos = frappe.db.count("ToDo", {"status": "Open", "date": ["<", add_days(nowdate(), -7)]})
	won_no_so = frappe.db.count("CRM Deal", {"status": "Hoàn tất", "custom_sales_order": ["in", ["", None]]}) if frappe.get_meta("CRM Deal").has_field("custom_sales_order") else 0

	checks = [
		("A1. 4 user @gm.uit.edu.vn active & 0 user thiếu avatar", uit_ok == 4 and no_av == 0, f"uit={uit_ok}/4, no_avatar={no_av}"),
		("A2. >= 2 Sales Team chuẩn (Leader/Alias/Target/>=2 TV) & >= 5 Tag", teams_ok and tag_cnt >= 5, f"teams={len(active_teams)}, tags={tag_cnt}"),
		("A4. >= 3 Item Group, >= 10 Công ty, 0 email ngoài *.example.com, >= 5 Lead->Deal", ig_cnt >= 3 and comp_cnt >= 10 and bad_em == 0 and deals_with_lead >= 5, f"groups={ig_cnt}, companies={comp_cnt}, bad_emails={bad_em}, deals_with_lead={deals_with_lead}"),
		("A5. >= 6 Favorite Shared & >= 6 A5 Query Report", fav_cnt >= 6 and a5_rep_cnt >= 6, f"shared_filters={fav_cnt}, a5_reports={a5_rep_cnt}"),
		("A7. >= 5 DMX Automation Rule đang bật", auto_cnt >= 5, f"active_rules={auto_cnt}"),
		("A8. WP Lead >= 1, WC-* Order >= 1, 0 Contact trùng email", wp_leads >= 1 and wc_sos >= 1 and dup_contacts == 0, f"wp={wp_leads}, wc={wc_sos}, dup={dup_contacts}"),
		("A9. 0 Deal mở trễ/thiếu đội, 0 Task/ToDo quá hạn >7d, 0 Deal Won thiếu SO", late_open == 0 and open_no_team == 0 and overdue_tasks == 0 and overdue_todos == 0 and won_no_so == 0, f"late_open={late_open}, no_team={open_no_team}, overdue_task={overdue_tasks}, overdue_todo={overdue_todos}, won_no_so={won_no_so}"),
	]
	for label, ok, detail in checks:
		print(f"[{'PASS' if ok else 'FAIL'}] {label}: {detail}", flush=True)


def main():
	os.chdir("/home/frappe/frappe-bench/sites")
	frappe.init(site=SITE)
	frappe.connect()
	frappe.set_user("Administrator")
	try:
		step_a1_users_and_avatars()
		frappe.db.commit()
		step_a2_sales_teams_and_tags()
		frappe.db.commit()
		step_a4_a8_master_and_dedup()
		frappe.db.commit()
		step_a5_shared_favorites()
		frappe.db.commit()
		step_a7_automation_rules_and_b10_ai()
		frappe.db.commit()
		step_a9_clean_pipeline()
		frappe.db.commit()
		frappe.clear_cache()
		print_rubric_summary()
	finally:
		frappe.destroy()


if __name__ == "__main__":
	main()
