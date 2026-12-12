"""
Backend API & Automation cho Tiêu chí A4.9.1 và A4.10 (Nhóm 12 – Điện Máy Xanh):
- A4.9.1: get_urgent_social_interactions (phục vụ Client Script cảnh báo đỏ trên CRM Deal)
- A4.10:
  + on_sales_invoice_submit (doc_events: tự sinh DMX Customer Appliance khi bán Máy lạnh 180d / Máy lọc nước 90d)
  + sync_existing_invoices_to_appliances (đồng bộ 10+ hóa đơn mẫu đã submit sang DMX Customer Appliance)
  + run_maintenance_reminder_job (scheduler daily: quét thiết bị đến hạn trong <= 7 ngày, tự tạo CRM Deal + gửi email kèm mã giảm giá)
  + dmx_check_warranty (API công khai tra cứu bảo hành & hạn bảo dưỡng theo SĐT khách hàng)
"""
import re

import frappe
from frappe.rate_limiter import rate_limit
from frappe.utils import add_days, add_months, cint, date_diff, escape_html, flt, getdate, now_datetime, nowdate


SALES_TEAM_OWNERS = [
	"24521756@gm.uit.edu.vn",
	"24521415@gm.uit.edu.vn",
	"24520449@gm.uit.edu.vn",
	"24521724@gm.uit.edu.vn",
	"sales01@dmx.vn",
	"sales02@dmx.vn",
	"sales03@dmx.vn",
	"sales04@dmx.vn",
]


def resolve_sales_person(user):
	if user:
		emp = frappe.db.get_value("Employee", {"user_id": user}, "name")
		if emp:
			sp = frappe.db.get_value("Sales Person", {"employee": emp, "enabled": 1}, "name")
			if sp:
				return sp
		full_name = frappe.db.get_value("User", user, "full_name")
		if full_name:
			sp = frappe.db.get_value("Sales Person", {"sales_person_name": full_name, "enabled": 1}, "name")
			if sp:
				return sp
	return frappe.db.get_value("Sales Person", {"is_group": 0, "enabled": 1}, "name")


def _normalize_phone(phone):
	digits = re.sub(r"\D+", "", (phone or "").strip())
	if digits.startswith("84") and len(digits) == 11:
		digits = "0" + digits[2:]
	return digits


def pick_deal_owner(index=0):
	"""Chia đều Deal mới cho 4 thành viên Sales của nhóm."""
	active = [
		u for u in SALES_TEAM_OWNERS
		if frappe.db.exists("User", {"name": u, "enabled": 1})
	]
	if not active:
		return "Administrator"
	return active[index % len(active)]


def ensure_crm_org_and_contact(customer_name, phone="", email="", territory="TP. Hồ Chí Minh", org_name=None):
	"""Tạo hoặc ánh xạ CRM Organization và Contact chuẩn cho CRM Deal (gắn đủ email, mobile_no, contacts)."""
	cust_name = (customer_name or "").strip() or "Khách hàng Điện Máy Xanh"
	phone = (phone or "").strip()
	email = (email or "").strip()

	# Bổ sung thông tin từ Customer nếu thiếu
	if frappe.db.exists("Customer", cust_name):
		c_row = frappe.db.get_value(
			"Customer", cust_name, ["mobile_no", "email_id", "customer_primary_contact"], as_dict=True
		)
		if c_row:
			phone = phone or (c_row.mobile_no or "").strip()
			email = email or (c_row.email_id or "").strip()

	# 1. Tìm hoặc tạo CRM Organization
	resolved_org = None
	if org_name and frappe.db.exists("CRM Organization", org_name):
		resolved_org = org_name
	else:
		for cand in (
			org_name,
			cust_name,
			f"Gia đình {cust_name}",
			f"Gia đình anh {cust_name}",
			f"Gia đình chị {cust_name}",
			f"Khách lẻ {cust_name}",
		):
			if cand and frappe.db.exists("CRM Organization", cand):
				resolved_org = cand
				break

	if not resolved_org:
		target_org = (org_name or cust_name).strip()
		org_doc = frappe.get_doc({
			"doctype": "CRM Organization",
			"organization_name": target_org,
			"industry": "Bán lẻ điện máy" if frappe.db.exists("CRM Industry", "Bán lẻ điện máy") else None,
			"territory": territory if frappe.db.exists("CRM Territory", territory) else None,
			"currency": "VND",
		})
		org_doc.insert(ignore_permissions=True)
		resolved_org = org_doc.name

	# 2. Tìm hoặc tạo Contact (ưu tiên khớp theo email để tránh trùng email theo tiêu chí A8c)
	contact_name = None
	if email:
		contact_name = (
			frappe.db.get_value("Contact", {"email_id": email}, "name")
			or frappe.db.get_value("Contact Email", {"email_id": email, "parenttype": "Contact"}, "parent")
		)
	if not contact_name and frappe.db.exists("Customer", cust_name):
		primary_c = frappe.db.get_value("Customer", cust_name, "customer_primary_contact")
		if primary_c and frappe.db.exists("Contact", primary_c):
			contact_name = primary_c
	if not contact_name and phone:
		contact_name = frappe.db.get_value("Contact", {"mobile_no": phone}, "name")
	if not contact_name:
		# Trùng tên chỉ được gộp khi email/SĐT không mâu thuẫn
		for cand in frappe.get_all("Contact", filters={"first_name": cust_name}, fields=["name", "email_id", "mobile_no"]):
			cand_email = (cand.email_id or "").strip().lower()
			if cand_email.startswith("khach.") and cand_email.endswith("@example.com"):
				cand_email = ""
			if email and cand_email and cand_email != email.lower():
				continue
			if phone and cand.mobile_no and _normalize_phone(cand.mobile_no) != _normalize_phone(phone):
				continue
			contact_name = cand.name
			break

	if contact_name:
		c_doc = frappe.get_doc("Contact", contact_name)
		changed = False
		if email and not any((e.email_id or "").strip().lower() == email.lower() for e in (c_doc.email_ids or [])):
			c_doc.append("email_ids", {"email_id": email, "is_primary": 1 if not c_doc.email_ids else 0})
			changed = True
		if phone and not any((p.phone or "").strip() == phone for p in (c_doc.phone_nos or [])):
			c_doc.append("phone_nos", {"phone": phone, "is_primary_mobile_no": 1 if not c_doc.phone_nos else 0})
			changed = True
		if changed:
			c_doc.save(ignore_permissions=True)
		email = email or (c_doc.email_id or "").strip()
		phone = phone or (c_doc.mobile_no or c_doc.phone or "").strip()
	else:
		c_doc = frappe.get_doc({
			"doctype": "Contact",
			"first_name": cust_name,
			"email_ids": [{"email_id": email, "is_primary": 1}] if email else [],
			"phone_nos": [{"phone": phone, "is_primary_mobile_no": 1}] if phone else [],
		})
		if frappe.db.exists("Customer", cust_name):
			c_doc.append("links", {"link_doctype": "Customer", "link_name": cust_name})
		c_doc.insert(ignore_permissions=True)
		contact_name = c_doc.name

	return resolved_org, contact_name, email, phone


def _detect_maintenance_cycle(item_code, item_name):
	code = (item_code or "").upper()
	name = (item_name or "").lower()
	if code.startswith("DV-") or "dịch vụ" in name:
		return None, None
	if code.startswith("MLN-") or "máy lọc nước" in name or "lọc nước" in name:
		return 90, "90 ngày - Thay lõi lọc nước"
	if code.startswith("ML-") or "máy lạnh" in name or "điều hòa" in name:
		return 180, "180 ngày - Vệ sinh máy lạnh"
	return None, None


# ------------------------------------------------------------------
# A4.9.1: Truy vấn tương tác MXH KHẨN CẤP chưa giải quyết cho CRM Deal
# ------------------------------------------------------------------
@frappe.whitelist()
def get_urgent_social_interactions(deal_name="", customer="", organization_name="", lead_name=""):
	if not frappe.has_permission("DMX Social Interaction", "read"):
		return []
	conds = []
	params = {}
	if deal_name:
		conds.append("crm_deal = %(deal_name)s")
		params["deal_name"] = deal_name
		if not lead_name:
			lead_name = frappe.db.get_value("CRM Deal", deal_name, "lead") or ""
	if lead_name:
		conds.append("crm_lead = %(lead_name)s")
		params["lead_name"] = lead_name
	if customer:
		conds.append("customer = %(customer)s")
		params["customer"] = customer
	if organization_name:
		clean_org = re.sub(
			r"^(Gia đình\s+(anh|chị|ông|bà)\s+|Gia đình\s+)",
			"",
			organization_name.strip(),
			flags=re.IGNORECASE,
		).strip()
		if clean_org:
			conds.append("customer = %(clean_org)s")
			params["clean_org"] = clean_org

	if not conds:
		return []

	return frappe.db.sql(
		f"""
		SELECT name, channel, interaction_time, status, urgency, message_content, assigned_to
		FROM `tabDMX Social Interaction`
		WHERE urgency = 'Khẩn cấp'
		  AND status != 'Đã giải quyết'
		  AND ({' OR '.join(conds)})
		ORDER BY interaction_time DESC
		""",
		params,
		as_dict=True,
	)


# ------------------------------------------------------------------
# A4.10: doc_events Sales Invoice on_submit -> tạo DMX Customer Appliance
# ------------------------------------------------------------------
def on_sales_invoice_submit(doc, method=None):
	# Hóa đơn trả hàng: thu hồi thiết bị của hóa đơn gốc, KHÔNG sinh bảo hành mới
	if int(doc.get("is_return") or 0) == 1:
		if doc.get("return_against"):
			for item in doc.items or []:
				qty = flt(item.qty)
				if not qty or not item.item_code:
					continue
				revoke_limit = max(1, abs(int(qty)))
				targets = frappe.get_all(
					"DMX Customer Appliance",
					filters={
						"sales_invoice": doc.return_against,
						"item_code": item.item_code,
						"reminder_status": ["!=", "Đã thu hồi / Đổi trả"],
					},
					pluck="name",
					order_by="creation desc, name desc",
					limit=revoke_limit,
				)
				for name in targets:
					frappe.db.set_value("DMX Customer Appliance", name, {
						"reminder_status": "Đã thu hồi / Đổi trả",
						"notes": f"Thu hồi theo hóa đơn trả hàng {doc.name}.",
					})
		return []

	created = []
	cust_phone = frappe.db.get_value("Customer", doc.customer, "mobile_no") or ""
	cust_email = frappe.db.get_value("Customer", doc.customer, "email_id") or ""

	for item in doc.items or []:
		if flt(item.qty) <= 0:
			continue
		cycle_days, cycle_label = _detect_maintenance_cycle(item.item_code, item.item_name)
		if not cycle_days:
			continue

		target_count = int(max(1, min(flt(item.qty), 20)))
		existing_count = frappe.db.count(
			"DMX Customer Appliance",
			{"sales_invoice": doc.name, "item_code": item.item_code},
		)
		if existing_count >= target_count:
			continue

		purchase_date = getdate(doc.posting_date or nowdate())
		next_due = add_days(purchase_date, cycle_days)
		warranty_exp = add_months(purchase_date, 24)

		for unit_idx in range(existing_count + 1, target_count + 1):
			note = (
				f"Tự động khởi tạo từ hóa đơn {doc.name} (Đơn vị {unit_idx}/{target_count})."
				if target_count > 1
				else f"Tự động khởi tạo từ hóa đơn {doc.name}."
			)
			app_doc = frappe.get_doc({
				"doctype": "DMX Customer Appliance",
				"customer": doc.customer,
				"customer_phone": cust_phone,
				"customer_email": cust_email,
				"item_code": item.item_code,
				"item_name": item.item_name,
				"sales_invoice": doc.name,
				"purchase_date": purchase_date,
				"maintenance_cycle": cycle_label,
				"cycle_days": cycle_days,
				"next_due_date": next_due,
				"warranty_expiry_date": warranty_exp,
				"reminder_status": "Chờ đến hạn",
				"notes": note,
			})
			app_doc.insert(ignore_permissions=True)
			created.append(app_doc.name)

	return created


def on_sales_invoice_cancel(doc, method=None):
	apps = frappe.get_all(
		"DMX Customer Appliance",
		filters={"sales_invoice": doc.name, "reminder_status": ["!=", "Đã thu hồi / Đổi trả"]},
		pluck="name",
	)
	for name in apps:
		frappe.db.set_value("DMX Customer Appliance", name, {
			"reminder_status": "Đã thu hồi / Đổi trả",
			"notes": f"Thu hồi do hủy hóa đơn {doc.name}.",
		})
	return apps


@frappe.whitelist()
def sync_existing_invoices_to_appliances():
	"""Quét toàn bộ Sales Invoice đã submit (gồm 10 hóa đơn mốc 90/180 ngày) để tạo DMX Customer Appliance."""
	invoices = frappe.get_all(
		"Sales Invoice",
		filters={"docstatus": 1, "is_return": 0},
		pluck="name",
		order_by="posting_date asc",
	)
	created_all = []
	for inv_name in invoices:
		doc = frappe.get_doc("Sales Invoice", inv_name)
		created_all.extend(on_sales_invoice_submit(doc))
	frappe.db.commit()
	return {"synced_count": len(created_all), "appliances": created_all}


# ------------------------------------------------------------------
# A4.10: Scheduler daily quét thiết bị đến hạn bảo dưỡng <= 7 ngày
# ------------------------------------------------------------------
@frappe.whitelist()
def run_maintenance_reminder_job(reference_date=None, send_real_email=1):
	"""
	Quét các DMX Customer Appliance ở trạng thái 'Chờ đến hạn' có next_due_date <= reference_date + 7 ngày:
	- Tự động tạo CRM Deal chăm sóc / bảo dưỡng định kỳ
	- Ghi nhận Communication Email nhắc lịch kèm mã ưu đãi (+ gửi frappe.sendmail nếu bật)
	- Cập nhật trạng thái thành 'Đã tạo Deal & Gửi mail'
	"""
	if frappe.session.user != "Administrator":
		frappe.only_for(["System Manager", "Sales Manager", "Sales User", "Support Team", "Maintenance Manager"])

	send_real_email = cint(send_real_email)
	ref_date = getdate(reference_date or nowdate())
	cutoff_date = add_days(ref_date, 7)

	due_list = frappe.get_all(
		"DMX Customer Appliance",
		filters={
			"reminder_status": "Chờ đến hạn",
			"next_due_date": ["<=", cutoff_date],
		},
		fields=[
			"name", "customer", "customer_phone", "customer_email",
			"item_code", "item_name", "sales_invoice", "purchase_date",
			"maintenance_cycle", "cycle_days", "next_due_date",
		],
		order_by="next_due_date asc",
	)

	# Lấy email chủ hệ thống làm fallback nếu email khách hàng là @example.com để demo nhận mail thật
	fallback_email = frappe.db.get_value(
		"Email Account", {"default_outgoing": 1}, "email_id"
	)
	has_outgoing_email = bool(frappe.db.exists("Email Account", {"enable_outgoing": 1}))
	default_territory = (
		"Miền Nam"
		if frappe.db.exists("CRM Territory", "Miền Nam")
		else frappe.db.get_value("CRM Territory", {}, "name")
	)

	results = []
	for idx, row in enumerate(due_list):
		is_water = row.cycle_days == 90
		service_label = "Thay lõi lọc nước định kỳ (90 ngày)" if is_water else "Vệ sinh & bảo dưỡng máy lạnh định kỳ (180 ngày)"
		coupon = f"DMX{'LOI90' if is_water else 'VS180'}-{row.name[-4:]}"
		expected_val = 450000 if is_water else 250000
		total_abc = 240000
		est_clv = round((expected_val * 0.50 * 2.0) - total_abc)
		net_profit = round((expected_val * 0.50) - total_abc)

		org_name, contact_name, c_email, c_phone = ensure_crm_org_and_contact(
			row.customer, phone=row.customer_phone or "", email=row.customer_email or ""
		)
		c_phone = (c_phone or "").strip() or "0909000111"
		c_email = (c_email or "").strip() or "khachhang.baoduong@example.com"
		deal_owner = pick_deal_owner(idx)

		# 1. Tạo CRM Deal bảo dưỡng định kỳ (đủ organization, contacts, email, mobile_no, deal_owner)
		deal = frappe.new_doc("CRM Deal")
		deal.organization = org_name
		deal.organization_name = f"[Bảo dưỡng {row.cycle_days}d] {row.customer}"
		deal.erpnext_customer = row.customer
		deal.first_name = row.customer
		deal.lead_name = row.customer
		deal.deal_owner = deal_owner
		deal.status = "Tiếp nhận nhu cầu" if frappe.db.exists("CRM Deal Status", "Tiếp nhận nhu cầu") else "Qualification"
		deal.currency = "VND"
		deal.source = "Hotline DMX" if frappe.db.exists("CRM Lead Source", "Hotline DMX") else "Tổng đài 1800.1061"
		if default_territory:
			deal.territory = default_territory
		deal.annual_revenue = expected_val
		deal.deal_value = expected_val
		deal.expected_deal_value = expected_val
		for fn, val in (
			("custom_sales_team", "Đội CSKH & Bảo hành"), ("custom_marketing_cost", 0),
			("custom_sales_consult_cost", 80000), ("custom_install_warranty_cost", 160000),
			("custom_total_abc_cost", total_abc), ("custom_estimated_clv", est_clv),
			("custom_net_profit", net_profit),
		):
			if deal.meta.has_field(fn):
				deal.set(fn, val)
		deal.expected_closure_date = add_days(ref_date, 7)
		deal.append("contacts", {
			"contact": contact_name,
			"full_name": row.customer,
			"email": c_email,
			"mobile_no": c_phone,
			"is_primary": 1,
		})
		deal.email = c_email
		deal.mobile_no = c_phone
		if deal.meta.has_field("custom_product_interest"):
			deal.custom_product_interest = f"{service_label} – {row.item_code} ({row.item_name})"
		if deal.meta.has_field("custom_payment_method"):
			deal.custom_payment_method = "Tiền mặt (COD)"
		if deal.meta.has_field("custom_installation_survey"):
			deal.custom_installation_survey = "Cần lắp đặt cơ bản"
		if deal.meta.has_field("custom_vip_tier"):
			deal.custom_vip_tier = "Thành viên Vàng"
		deal.insert(ignore_permissions=True)
		deal.add_comment(
			"Comment",
			f"<b>[A4.10 Tự động nhắc bảo dưỡng]</b> Thiết bị <b>{escape_html(row.item_name or row.item_code)}</b> ({escape_html(row.item_code)}) "
			f"từ hóa đơn <b>{escape_html(row.sales_invoice or '')}</b> đến hạn ngày <b>{row.next_due_date}</b>. "
			f"Mã ưu đãi gửi khách: <b>{coupon}</b> (Giảm 15% phí dịch vụ Tận Tâm).",
		)

		# 2. Luôn tạo Communication Email minh chứng trên CRM Deal + Timeline Comment trên Appliance
		recipient = row.customer_email
		if not recipient or recipient.endswith("@example.com"):
			recipient = fallback_email
		comm_recipient = recipient or c_email or "khachhang@example.com"

		subject = f"[Điện Máy Xanh] Nhắc lịch {service_label} – Tặng mã ưu đãi {coupon}"
		html_body = (
			f"<p>Kính chào Quý khách <b>{escape_html(row.customer)}</b>,</p>"
			f"<p>Thiết bị <b>{escape_html(row.item_name or row.item_code)}</b> (Hóa đơn: <b>{escape_html(row.sales_invoice or '')}</b>, ngày mua {row.purchase_date}) "
			f"đã đến kỳ <b>{service_label}</b> vào ngày <b>{row.next_due_date}</b>.</p>"
			f"<p>Điện Máy Xanh Tận Tâm gửi tặng Quý khách mã ưu đãi giảm 15%: "
			f"<b style='color:#0066b3;font-size:15px;'>{coupon}</b>.</p>"
			f"<p>Vui lòng phản hồi email này hoặc gọi tổng đài <b>1800.1061</b> để đặt lịch kỹ thuật viên tận nhà.</p>"
		)
		comm = frappe.get_doc({
			"doctype": "Communication",
			"communication_type": "Communication",
			"communication_medium": "Email",
			"sent_or_received": "Sent",
			"subject": subject,
			"sender": "cskh@dmx.vn",
			"recipients": comm_recipient,
			"content": html_body,
			"reference_doctype": "CRM Deal",
			"reference_name": deal.name,
			"status": "Linked",
		})
		comm.insert(ignore_permissions=True)

		frappe.get_doc("DMX Customer Appliance", row.name).add_comment(
			"Comment",
			f"Đã tạo CRM Deal <b>{deal.name}</b> &amp; ghi nhận Email nhắc bảo dưỡng (Mã ưu đãi: <b>{coupon}</b>, người nhận: {escape_html(comm_recipient)}).",
		)

		email_status = f"logged:{comm.name}"
		if send_real_email and recipient and not frappe.conf.get("mute_emails") and has_outgoing_email:
			try:
				frappe.sendmail(
					recipients=[recipient],
					subject=subject,
					message=html_body,
					reference_doctype="DMX Customer Appliance",
					reference_name=row.name,
					delayed=True,
				)
				email_status = f"queued:{recipient}"
			except Exception as exc:
				email_status = f"logged:{comm.name}|error:{exc}"

		# 3. Cập nhật DMX Customer Appliance
		frappe.db.set_value(
			"DMX Customer Appliance",
			row.name,
			{
				"reminder_status": "Đã tạo Deal & Gửi mail",
				"linked_deal": deal.name,
				"coupon_code": coupon,
				"last_reminder_sent_on": now_datetime(),
			},
		)

		results.append({
			"appliance": row.name,
			"customer": row.customer,
			"item_code": row.item_code,
			"next_due_date": str(row.next_due_date),
			"crm_deal": deal.name,
			"coupon_code": coupon,
			"email_status": email_status,
		})

	frappe.db.commit()
	return {
		"reference_date": str(ref_date),
		"cutoff_date": str(cutoff_date),
		"processed_count": len(results),
		"details": results,
	}


# ------------------------------------------------------------------
# A4.10: API tra cứu bảo hành & hạn bảo dưỡng theo SĐT khách hàng
# ------------------------------------------------------------------
@frappe.whitelist(allow_guest=True)
@rate_limit(limit=30, seconds=60)
def dmx_check_warranty(phone=None):
	"""
	Endpoint: /api/method/dmx_crm_custom.api_a49.dmx_check_warranty?phone=0909123456
	(và được gắn thêm qua Server Script /api/method/dmx_check_warranty).
	"""
	phone = phone or frappe.form_dict.get("phone") or ""
	norm = _normalize_phone(phone)
	if len(norm) != 10 or not norm.startswith("0"):
		return {"status": "error", "message": "Vui lòng nhập số điện thoại hợp lệ gồm 10 chữ số (bắt đầu bằng 0)."}

	# So khớp chính xác theo 10 số (bỏ ký tự phân cách, chấp nhận dạng +84) ngay trong SQL, không tải cả bảng
	all_apps = frappe.db.sql(
		"""
		SELECT name, customer, customer_phone, item_code, item_name, sales_invoice, purchase_date,
		       maintenance_cycle, next_due_date, warranty_expiry_date, reminder_status, coupon_code
		FROM `tabDMX Customer Appliance`
		WHERE REGEXP_REPLACE(IFNULL(customer_phone, ''), '[^0-9]', '') IN (%(n0)s, %(n84)s)
		ORDER BY next_due_date ASC
		""",
		{"n0": norm, "n84": "84" + norm[1:]},
		as_dict=True,
	)
	matched = []
	today = getdate(nowdate())
	for a in all_apps:
		if _normalize_phone(a.customer_phone) == norm:
			days_left = date_diff(getdate(a.next_due_date), today) if a.next_due_date else None
			warranty_ok = bool(a.warranty_expiry_date and getdate(a.warranty_expiry_date) >= today)
			matched.append({
				"appliance_id": a.name,
				"customer": a.customer,
				"phone": a.customer_phone,
				"item_code": a.item_code,
				"item_name": a.item_name,
				"sales_invoice": a.sales_invoice,
				"purchase_date": str(a.purchase_date),
				"maintenance_cycle": a.maintenance_cycle,
				"next_due_date": str(a.next_due_date),
				"days_until_maintenance": days_left,
				"warranty_expiry_date": str(a.warranty_expiry_date),
				"warranty_status": "Còn bảo hành" if warranty_ok else "Hết bảo hành",
				"reminder_status": a.reminder_status,
				"coupon_code": a.coupon_code or "",
			})

	return {
		"status": "success",
		"phone": phone,
		"total_appliances": len(matched),
		"appliances": matched,
	}


# ------------------------------------------------------------------
# Helper seed dữ liệu mẫu cho A4.9.1 (DMX Social Interaction) & Server Script dmx_check_warranty
# ------------------------------------------------------------------
@frappe.whitelist()
def seed_a49_a410_demo_data():
	if frappe.session.user != "Administrator":
		frappe.only_for(["System Manager"])

	deals = frappe.get_all(
		"CRM Deal",
		fields=["name", "organization", "organization_name", "erpnext_customer", "deal_owner", "lead"],
		order_by="modified desc",
		limit=8,
	)
	leads = frappe.get_all("CRM Lead", pluck="name", limit=6)
	customers = frappe.get_all("Customer", pluck="name", limit=8)

	samples = [
		{
			"channel": "Zalo OA",
			"status": "Mới",
			"urgency": "Khẩn cấp",
			"deal_idx": 0,
			"cust_idx": 0,
			"assigned_to": "24521415@gm.uit.edu.vn",
			"message_content": "Khách báo máy lạnh mới lắp hôm qua bị chảy nước dàn lạnh, yêu cầu kỹ thuật Tận Tâm qua kiểm tra gấp trong chiều nay!",
			"resolution_note": "Đã tiếp nhận ưu tiên mức Khẩn cấp, chờ điều phối kỹ thuật viên Quận 3.",
		},
		{
			"channel": "Facebook Fanpage",
			"status": "Đang xử lý",
			"urgency": "Khẩn cấp",
			"deal_idx": 1,
			"cust_idx": 1,
			"assigned_to": "24521724@gm.uit.edu.vn",
			"message_content": "Khách nhắn tin Fanpage phản ánh đơn hàng TV 55 inch trễ hẹn giao 2 tiếng, cần gọi xác nhận ngay trước khi khách hủy đơn.",
			"resolution_note": "Đang liên hệ kho giao nhận để ưu tiên chuyến xe gần nhất.",
		},
		{
			"channel": "Zalo OA",
			"status": "Đang xử lý",
			"urgency": "Bình thường",
			"deal_idx": 2,
			"cust_idx": 2,
			"assigned_to": "24520449@gm.uit.edu.vn",
			"message_content": "Khách hỏi thêm về chính sách trả góp 0% qua thẻ tín dụng cho combo tủ lạnh + máy giặt.",
			"resolution_note": "Đã gửi bảng tính trả góp 6 tháng và 12 tháng qua Zalo OA.",
		},
		{
			"channel": "TikTok",
			"status": "Mới",
			"urgency": "Bình thường",
			"deal_idx": 3,
			"cust_idx": 3,
			"assigned_to": "24521756@gm.uit.edu.vn",
			"message_content": "Bình luận hỏi giá khuyến mãi nồi chiên không dầu Philips 6.2L trong livestream tối qua.",
			"resolution_note": "",
		},
		{
			"channel": "Instagram",
			"status": "Đã giải quyết",
			"urgency": "Bình thường",
			"deal_idx": 4,
			"cust_idx": 4,
			"assigned_to": "24521756@gm.uit.edu.vn",
			"message_content": "Khách inbox hỏi thời gian bảo hành chính hãng của máy lọc nước RO Karofi 10 lõi.",
			"resolution_note": "Đã tư vấn bảo hành 24 tháng + nhắc thay lõi định kỳ 90 ngày.",
		},
		{
			"channel": "Facebook Fanpage",
			"status": "Đã giải quyết",
			"urgency": "Bình thường",
			"deal_idx": 5,
			"cust_idx": 5,
			"assigned_to": "24521415@gm.uit.edu.vn",
			"message_content": "Khách xác nhận đã nhận đủ hóa đơn VAT điện tử cho đơn hàng B2B.",
			"resolution_note": "Đóng ticket thành công.",
		},
	]

	created_social = []
	for idx, s in enumerate(samples):
		if frappe.db.exists("DMX Social Interaction", {"message_content": s["message_content"]}):
			continue
		deal = deals[s["deal_idx"]] if s["deal_idx"] < len(deals) else None
		lead = (deal.lead if deal and deal.lead else None) or (leads[idx] if idx < len(leads) else None)
		cust = customers[s["cust_idx"]] if s["cust_idx"] < len(customers) else None
		derived_cust = None
		if deal:
			derived_cust = deal.erpnext_customer
			if not derived_cust and (deal.organization or deal.organization_name):
				org_raw = (deal.organization or deal.organization_name or "").strip()
				org_clean = re.sub(
					r"^(Gia đình\s+(anh|chị|ông|bà)\s+|Gia đình\s+)",
					"",
					org_raw,
					flags=re.IGNORECASE,
				).strip()
				for cand in (org_raw, org_clean):
					if cand and frappe.db.exists("Customer", cand):
						derived_cust = cand
						break
		doc = frappe.get_doc({
			"doctype": "DMX Social Interaction",
			"channel": s["channel"],
			"status": s["status"],
			"urgency": s["urgency"],
			"crm_deal": deal.name if deal else None,
			"crm_lead": lead,
			"customer": derived_cust or cust,
			"assigned_to": s["assigned_to"] if frappe.db.exists("User", s["assigned_to"]) else "Administrator",
			"message_content": s["message_content"],
			"resolution_note": s["resolution_note"],
		})
		doc.insert(ignore_permissions=True)
		created_social.append({"name": doc.name, "deal": doc.crm_deal, "urgency": doc.urgency})

	# Tạo Server Script API `/api/method/dmx_check_warranty` (gọi cùng logic tra cứu thiết bị)
	ss_name = "DMX Check Warranty API"
	ss_code = """# Server Script API: dmx_check_warranty (A4.10) - dùng chung logic đã siết bảo mật với api_a49.dmx_check_warranty
frappe.response["message"] = frappe.call("dmx_crm_custom.api_a49.dmx_check_warranty", phone=frappe.form_dict.get("phone"))
"""
	if frappe.db.exists("Server Script", ss_name):
		ss = frappe.get_doc("Server Script", ss_name)
	else:
		ss = frappe.new_doc("Server Script")
		ss.name = ss_name
	ss.script_type = "API"
	ss.api_method = "dmx_check_warranty"
	ss.allow_guest = 1
	ss.disabled = 0
	ss.script = ss_code
	ss.save(ignore_permissions=True)

	# Upsert CRM Form Script cho Frappe CRM /crm Vue SPA (A4.9.1 cảnh báo đỏ trên CRM Deal)
	form_script_name = None
	if frappe.db.exists("DocType", "CRM Form Script"):
		fs_name = "DMX Urgent Social Alert"
		fs_code = """function setupForm({ doc, call, toast }) {
	if (doc && doc.name) {
		call("dmx_crm_custom.api_a49.get_urgent_social_interactions", {
			deal_name: doc.name,
			customer: doc.erpnext_customer || "",
			organization_name: doc.organization_name || doc.organization || "",
			lead_name: doc.lead || "",
		}).then((rows) => {
			if (!rows || !rows.length) return;
			const first = rows[0];
			const msg = `⚠️ ${rows.length} tương tác KHẨN CẤP chưa giải quyết (${first.channel}): ${first.message_content}`;
			if (toast && typeof toast.error === "function") {
				toast.error(msg);
			} else if (typeof toast === "function") {
				toast({ title: "Cảnh báo MXH khẩn cấp", text: msg, icon: "alert-triangle", iconClasses: "text-red-500" });
			}
			const existing = document.getElementById("dmx-urgent-social-banner");
			if (existing) existing.remove();
			const banner = document.createElement("div");
			banner.id = "dmx-urgent-social-banner";
			banner.style.cssText = "background:#fef2f2;border:1px solid #ef4444;color:#991b1b;padding:10px 14px;border-radius:8px;margin:8px 16px;font-size:13px;font-weight:600;";
			banner.textContent = msg;
			const mainEl = document.querySelector("main") || document.body;
			if (mainEl) mainEl.prepend(banner);
		}).catch(() => {});
	}
	return {};
}
"""
		if frappe.db.exists("CRM Form Script", fs_name):
			fs_doc = frappe.get_doc("CRM Form Script", fs_name)
		else:
			fs_doc = frappe.new_doc("CRM Form Script")
			fs_doc.name = fs_name
		fs_doc.dt = "CRM Deal"
		fs_doc.view = "Form"
		fs_doc.enabled = 1
		fs_doc.script = fs_code
		fs_doc.save(ignore_permissions=True)
		form_script_name = fs_doc.name

	frappe.db.commit()
	return {"created_social": created_social, "server_script": ss.name, "form_script": form_script_name}
