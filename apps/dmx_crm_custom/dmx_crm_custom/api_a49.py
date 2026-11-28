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
from frappe.utils import add_days, add_months, date_diff, getdate, now_datetime, nowdate


SALES_TEAM_OWNERS = [
	"quynhthu3677@gmail.com",
	"nnghan23@gmail.com",
	"nchphuong06@gmail.com",
	"thachthanhthuy287@gmail.com",
	"24521756@gm.uit.edu.vn",
]


def _normalize_phone(phone):
	return re.sub(r"\D+", "", (phone or "").strip())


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

	# 2. Tìm hoặc tạo Contact có đủ phone & email
	contact_name = None
	if frappe.db.exists("Customer", cust_name):
		primary_c = frappe.db.get_value("Customer", cust_name, "customer_primary_contact")
		if primary_c and frappe.db.exists("Contact", primary_c):
			contact_name = primary_c
	if not contact_name:
		contact_name = (
			frappe.db.get_value("Contact", {"first_name": cust_name}, "name")
			or (email and frappe.db.get_value("Contact", {"email_id": email}, "name"))
			or (phone and frappe.db.get_value("Contact", {"mobile_no": phone}, "name"))
		)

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
def get_urgent_social_interactions(deal_name="", customer="", organization_name=""):
	conds = []
	params = {}
	if deal_name:
		conds.append("crm_deal = %(deal_name)s")
		params["deal_name"] = deal_name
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
	created = []
	cust_phone = frappe.db.get_value("Customer", doc.customer, "mobile_no") or ""
	cust_email = frappe.db.get_value("Customer", doc.customer, "email_id") or ""

	for item in doc.items or []:
		cycle_days, cycle_label = _detect_maintenance_cycle(item.item_code, item.item_name)
		if not cycle_days:
			continue

		exists = frappe.db.exists(
			"DMX Customer Appliance",
			{"sales_invoice": doc.name, "item_code": item.item_code},
		)
		if exists:
			continue

		purchase_date = getdate(doc.posting_date or nowdate())
		next_due = add_days(purchase_date, cycle_days)
		warranty_exp = add_months(purchase_date, 24)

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
			"notes": f"Tự động khởi tạo từ hóa đơn {doc.name}.",
		})
		app_doc.insert(ignore_permissions=True)
		created.append(app_doc.name)

	return created


@frappe.whitelist()
def sync_existing_invoices_to_appliances():
	"""Quét toàn bộ Sales Invoice đã submit (gồm 10 hóa đơn mốc 90/180 ngày) để tạo DMX Customer Appliance."""
	invoices = frappe.get_all(
		"Sales Invoice",
		filters={"docstatus": 1},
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
def run_maintenance_reminder_job(reference_date=None, send_real_email=True):
	"""
	Quét các DMX Customer Appliance ở trạng thái 'Chờ đến hạn' có next_due_date <= reference_date + 7 ngày:
	- Tự động tạo CRM Deal chăm sóc / bảo dưỡng định kỳ
	- Gửi email nhắc lịch kèm mã ưu đãi (frappe.sendmail)
	- Cập nhật trạng thái thành 'Đã tạo Deal & Gửi mail'
	"""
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

	results = []
	for idx, row in enumerate(due_list):
		is_water = row.cycle_days == 90
		service_label = "Thay lõi lọc nước định kỳ (90 ngày)" if is_water else "Vệ sinh & bảo dưỡng máy lạnh định kỳ (180 ngày)"
		coupon = f"DMX{'LOI90' if is_water else 'VS180'}-{row.name[-4:]}"
		expected_val = 450000 if is_water else 250000

		org_name, contact_name, c_email, c_phone = ensure_crm_org_and_contact(
			row.customer, phone=row.customer_phone or "", email=row.customer_email or ""
		)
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
		if frappe.db.exists("CRM Territory", "TP. Hồ Chí Minh"):
			deal.territory = "TP. Hồ Chí Minh"
		deal.annual_revenue = expected_val
		deal.expected_deal_value = expected_val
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
			f"<b>[A4.10 Tự động nhắc bảo dưỡng]</b> Thiết bị <b>{row.item_name}</b> ({row.item_code}) "
			f"từ hóa đơn <b>{row.sales_invoice}</b> đến hạn ngày <b>{row.next_due_date}</b>. "
			f"Mã ưu đãi gửi khách: <b>{coupon}</b> (Giảm 15% phí dịch vụ Tận Tâm).",
		)

		# 2. Gửi / đưa vào hàng đợi Email nhắc lịch kèm mã giảm giá
		recipient = row.customer_email
		if not recipient or recipient.endswith("@example.com"):
			recipient = fallback_email

		email_status = "skipped"
		if send_real_email and recipient:
			subject = f"[Điện Máy Xanh] Nhắc lịch {service_label} – Tặng mã ưu đãi {coupon}"
			message = (
				f"<p>Kính chào Quý khách <b>{row.customer}</b>,</p>"
				f"<p>Thiết bị <b>{row.item_name}</b> (Hóa đơn: <b>{row.sales_invoice}</b>, ngày mua {row.purchase_date}) "
				f"đã đến kỳ <b>{service_label}</b> vào ngày <b>{row.next_due_date}</b>.</p>"
				f"<p>Điện Máy Xanh Tận Tâm gửi tặng Quý khách mã ưu đãi giảm 15%: "
				f"<b style='color:#0066b3;font-size:15px;'>{coupon}</b>.</p>"
				f"<p>Vui lòng phản hồi email này hoặc gọi tổng đài <b>1800.1061</b> để đặt lịch kỹ thuật viên tận nhà.</p>"
			)
			try:
				frappe.sendmail(
					recipients=[recipient],
					subject=subject,
					message=message,
					reference_doctype="DMX Customer Appliance",
					reference_name=row.name,
					delayed=True,
				)
				email_status = f"queued:{recipient}"
			except Exception as exc:
				email_status = f"error:{exc}"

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
def dmx_check_warranty(phone=None):
	"""
	Endpoint: /api/method/dmx_crm_custom.api_a49.dmx_check_warranty?phone=0909123456
	(và được gắn thêm qua Server Script /api/method/dmx_check_warranty).
	"""
	phone = phone or frappe.form_dict.get("phone") or ""
	norm = _normalize_phone(phone)
	if not norm:
		return {"status": "error", "message": "Vui lòng cung cấp tham số số điện thoại (phone)."}

	all_apps = frappe.get_all(
		"DMX Customer Appliance",
		fields=[
			"name", "customer", "customer_phone", "item_code", "item_name",
			"sales_invoice", "purchase_date", "maintenance_cycle",
			"next_due_date", "warranty_expiry_date", "reminder_status", "coupon_code",
		],
		order_by="next_due_date asc",
	)
	matched = []
	today = getdate(nowdate())
	for a in all_apps:
		if _normalize_phone(a.customer_phone) == norm or norm in _normalize_phone(a.customer_phone):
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
	deals = frappe.get_all(
		"CRM Deal",
		fields=["name", "organization_name", "erpnext_customer", "deal_owner"],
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
			"assigned_to": "nchphuong06@gmail.com",
			"message_content": "Khách báo máy lạnh mới lắp hôm qua bị chảy nước dàn lạnh, yêu cầu kỹ thuật Tận Tâm qua kiểm tra gấp trong chiều nay!",
			"resolution_note": "Đã tiếp nhận ưu tiên mức Khẩn cấp, chờ điều phối kỹ thuật viên Quận 3.",
		},
		{
			"channel": "Facebook Fanpage",
			"status": "Đang xử lý",
			"urgency": "Khẩn cấp",
			"deal_idx": 1,
			"cust_idx": 1,
			"assigned_to": "quynhthu3677@gmail.com",
			"message_content": "Khách nhắn tin Fanpage phản ánh đơn hàng TV 55 inch trễ hẹn giao 2 tiếng, cần gọi xác nhận ngay trước khi khách hủy đơn.",
			"resolution_note": "Đang liên hệ kho giao nhận để ưu tiên chuyến xe gần nhất.",
		},
		{
			"channel": "Zalo OA",
			"status": "Đang xử lý",
			"urgency": "Bình thường",
			"deal_idx": 2,
			"cust_idx": 2,
			"assigned_to": "nnghan23@gmail.com",
			"message_content": "Khách hỏi thêm về chính sách trả góp 0% qua thẻ tín dụng cho combo tủ lạnh + máy giặt.",
			"resolution_note": "Đã gửi bảng tính trả góp 6 tháng và 12 tháng qua Zalo OA.",
		},
		{
			"channel": "TikTok",
			"status": "Mới",
			"urgency": "Bình thường",
			"deal_idx": 3,
			"cust_idx": 3,
			"assigned_to": "thachthanhthuy287@gmail.com",
			"message_content": "Bình luận hỏi giá khuyến mãi nồi chiên không dầu Philips 6.2L trong livestream tối qua.",
			"resolution_note": "",
		},
		{
			"channel": "Instagram",
			"status": "Đã giải quyết",
			"urgency": "Bình thường",
			"deal_idx": 4,
			"cust_idx": 4,
			"assigned_to": "thachthanhthuy287@gmail.com",
			"message_content": "Khách inbox hỏi thời gian bảo hành chính hãng của máy lọc nước RO Karofi 10 lõi.",
			"resolution_note": "Đã tư vấn bảo hành 24 tháng + nhắc thay lõi định kỳ 90 ngày.",
		},
		{
			"channel": "Facebook Fanpage",
			"status": "Đã giải quyết",
			"urgency": "Bình thường",
			"deal_idx": 5,
			"cust_idx": 5,
			"assigned_to": "nchphuong06@gmail.com",
			"message_content": "Khách xác nhận đã nhận đủ hóa đơn VAT điện tử cho đơn hàng B2B.",
			"resolution_note": "Đóng ticket thành công.",
		},
	]

	created_social = []
	for idx, s in enumerate(samples):
		if frappe.db.exists("DMX Social Interaction", {"message_content": s["message_content"]}):
			continue
		deal = deals[s["deal_idx"]] if s["deal_idx"] < len(deals) else None
		lead = leads[idx] if idx < len(leads) else None
		cust = customers[s["cust_idx"]] if s["cust_idx"] < len(customers) else None
		doc = frappe.get_doc({
			"doctype": "DMX Social Interaction",
			"channel": s["channel"],
			"status": s["status"],
			"urgency": s["urgency"],
			"crm_deal": deal.name if deal else None,
			"crm_lead": lead,
			"customer": (deal.erpnext_customer if deal and deal.erpnext_customer else cust),
			"assigned_to": s["assigned_to"] if frappe.db.exists("User", s["assigned_to"]) else "Administrator",
			"message_content": s["message_content"],
			"resolution_note": s["resolution_note"],
		})
		doc.insert(ignore_permissions=True)
		created_social.append({"name": doc.name, "deal": doc.crm_deal, "urgency": doc.urgency})

	# Tạo Server Script API `/api/method/dmx_check_warranty` (gọi cùng logic tra cứu thiết bị)
	ss_name = "DMX Check Warranty API"
	ss_code = """# Server Script API: dmx_check_warranty (A4.10)
phone = (frappe.form_dict.get("phone") or "").strip()
digits = "".join(ch for ch in phone if ch.isdigit())
if not digits:
    frappe.response["message"] = {"status": "error", "message": "Vui lòng truyền tham số phone."}
else:
    rows = frappe.get_all(
        "DMX Customer Appliance",
        fields=[
            "name", "customer", "customer_phone", "item_code", "item_name",
            "sales_invoice", "purchase_date", "maintenance_cycle",
            "next_due_date", "warranty_expiry_date", "reminder_status", "coupon_code"
        ],
        order_by="next_due_date asc",
    )
    today = frappe.utils.getdate(frappe.utils.nowdate())
    matched = []
    for a in rows:
        p = "".join(ch for ch in (a.customer_phone or "") if ch.isdigit())
        if p and (p == digits or digits in p):
            days_left = frappe.utils.date_diff(frappe.utils.getdate(a.next_due_date), today) if a.next_due_date else None
            w_ok = bool(a.warranty_expiry_date and frappe.utils.getdate(a.warranty_expiry_date) >= today)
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
                "warranty_status": "Còn bảo hành" if w_ok else "Hết bảo hành",
                "reminder_status": a.reminder_status,
                "coupon_code": a.coupon_code or "",
            })
    frappe.response["message"] = {
        "status": "success",
        "phone": phone,
        "total_appliances": len(matched),
        "appliances": matched,
    }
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

	frappe.db.commit()
	return {"created_social": created_social, "server_script": ss.name}
