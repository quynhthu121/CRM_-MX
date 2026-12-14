# Copyright (c) 2026, Nhom CRM DMX UIT and contributors
# For license information, please see license.txt
"""Engine thực thi quy tắc tự động hóa không code (DMX Automation Rule - Tiêu chí A7, B9, C7)."""

import json
import os
import urllib.request

import frappe
from frappe.utils import add_days, add_to_date, cint, escape_html, flt, get_datetime, now_datetime, nowdate, strip_html

TELEGRAM_PREFIX = "Đã gửi chúc mừng Telegram"


def _telegram_already_sent(deal_name):
	contents = frappe.get_all(
		"Comment",
		filters={"reference_doctype": "CRM Deal", "reference_name": deal_name, "content": ["like", f"%{TELEGRAM_PREFIX}%"]},
		pluck="content",
	)
	return any(strip_html(c or "").strip().startswith(TELEGRAM_PREFIX) for c in contents)


def _get_doc_field_value(doc, fieldname):
	"""Lấy giá trị trường an toàn; hỗ trợ tên ghép của CRM Lead / CRM Deal."""
	fn = (fieldname or "").strip()
	if fn in ("name_display", "title"):
		return doc.get("custom_deal_title") or doc.get("lead_name") or doc.get("organization_name") or doc.get("organization") or doc.get("name")
	if fn == "lead_name" and doc.doctype == "CRM Lead":
		combined = " ".join(x for x in [doc.get("lead_name"), doc.get("first_name"), doc.get("last_name")] if x).strip()
		return combined or doc.get("name")
	return doc.get(fn)


def _match_domain(doc, rule):
	"""Đánh giá điều kiện lọc (Domain) an toàn mà không dùng eval/exec."""
	fn = (rule.get("filter_field") or "").strip()
	if not fn:
		return True

	val = _get_doc_field_value(doc, fn)
	op = (rule.get("filter_operator") or "contains").strip()
	target = (rule.get("filter_value") or "").strip()

	if op == "is set":
		return bool(val not in (None, "", 0))
	if op == ">=":
		return flt(val) >= flt(target)
	if op == "<=":
		return flt(val) <= flt(target)

	val_str = str(val or "").strip()
	if op == "equals":
		return val_str.lower() == target.lower()
	if op == "not equals":
		return val_str.lower() != target.lower()
	if op == "in":
		parts = [p.strip().lower() for p in target.split(",") if p.strip()]
		return val_str.lower() in parts
	# Mặc định: contains
	return target.lower() in val_str.lower()


def _format_template(tpl, doc):
	owner_email = doc.get("deal_owner") or doc.get("lead_owner") or doc.get("owner") or frappe.session.user
	owner_name = frappe.db.get_value("User", owner_email, "full_name") or owner_email
	creator_email = doc.get("owner") or owner_email
	creator_name = frappe.db.get_value("User", creator_email, "full_name") or owner_name
	rev = cint(doc.get("deal_value") or doc.get("annual_revenue") or doc.get("expected_deal_value") or 0)
	mapping = {
		"name": str(doc.get("name") or ""),
		"deal_title": str(doc.get("custom_deal_title") or doc.get("organization") or doc.get("lead_name") or doc.get("name") or ""),
		"lead_name": str(doc.get("lead_name") or doc.get("first_name") or doc.get("organization") or doc.get("name") or ""),
		"organization": str(doc.get("organization") or doc.get("organization_name") or doc.get("lead_name") or ""),
		"deal_value": f"{rev:,}",
		"status": str(doc.get("status") or ""),
		"owner": str(owner_email),
		"salesperson_name": str(owner_name),
		"creator_name": str(creator_name),
		"source": str(doc.get("source") or ""),
	}
	text = str(tpl or "")
	for k, v in mapping.items():
		text = text.replace("{" + k + "}", v)
	return text


def _ensure_tag(tag_name):
	if tag_name and frappe.db.exists("DocType", "Tag") and not frappe.db.exists("Tag", tag_name):
		frappe.get_doc({"doctype": "Tag", "name": tag_name}).insert(ignore_permissions=True)


def _execute_action(doc, rule, act):
	atype = (act.get("action_type") or "").strip()
	owner = act.get("assign_to_user") or doc.get("deal_owner") or doc.get("lead_owner") or doc.get("owner") or frappe.session.user

	if atype == "Update Record":
		fn = (act.get("target_field") or "").strip()
		val = _format_template(act.get("target_value") or "", doc)
		if fn.lower() in ("tag", "_user_tags"):
			_ensure_tag(val)
			try:
				from frappe.desk.doctype.tag.tag import add_tag
				add_tag(val, doc.doctype, doc.name)
			except Exception:
				cur = str(doc.get("_user_tags") or "")
				if val and val not in cur:
					frappe.db.set_value(doc.doctype, doc.name, "_user_tags", f"{cur},{val}")
		elif fn and doc.meta.has_field(fn):
			frappe.db.set_value(doc.doctype, doc.name, fn, val)

	elif atype == "Create Activity":
		summary = _format_template(act.get("activity_summary") or f"Theo dõi {doc.name}", doc)
		due_dt = add_days(nowdate(), cint(act.get("due_in_days") or 1))
		if frappe.db.exists("DocType", "CRM Task") and not frappe.db.exists(
			"CRM Task", {"reference_doctype": doc.doctype, "reference_docname": doc.name, "title": summary}
		):
			frappe.get_doc({
				"doctype": "CRM Task",
				"title": summary[:140],
				"priority": "Medium",
				"status": "Todo",
				"assigned_to": owner,
				"due_date": f"{due_dt} 10:00:00",
				"reference_doctype": doc.doctype,
				"reference_docname": doc.name,
				"description": f"<p>Tự động tạo từ quy tắc <b>{escape_html(rule.rule_name)}</b>.</p>",
			}).insert(ignore_permissions=True)
		if not frappe.db.exists(
			"ToDo", {"reference_type": doc.doctype, "reference_name": doc.name, "description": ["like", f"%{summary[:60]}%"]}
		):
			frappe.get_doc({
				"doctype": "ToDo",
				"allocated_to": owner,
				"description": summary,
				"date": due_dt,
				"priority": "Medium",
				"status": "Open",
				"reference_type": doc.doctype,
				"reference_name": doc.name,
			}).insert(ignore_permissions=True)

	elif atype == "Send Message":
		msg = _format_template(act.get("message_template") or f"Cập nhật tự động cho {doc.name}", doc)
		frappe.get_doc({
			"doctype": "Comment",
			"comment_type": "Comment",
			"reference_doctype": doc.doctype,
			"reference_name": doc.name,
			"comment_email": frappe.session.user,
			"content": f"<p>[{escape_html(rule.rule_name)}] {escape_html(msg)}</p>",
		}).insert(ignore_permissions=True)

	elif atype == "Add Followers":
		user = (act.get("assign_to_user") or "").strip()
		if user and frappe.db.exists("User", user):
			try:
				frappe.share.add(doc.doctype, doc.name, user=user, read=1, write=1, share=1, notify=0)
			except Exception:
				pass

	elif atype == "Create Record":
		target_dt = (act.get("target_value") or "Issue").strip()
		msg = _format_template(act.get("message_template") or f"Tạo tự động từ {doc.name}", doc)
		if target_dt == "Issue" and frappe.db.exists("DocType", "Issue"):
			cust = doc.get("erpnext_customer")
			subj = f"[CSKH Sau bán] Bàn giao chăm sóc - {doc.name}"[:140]
			if not frappe.db.exists("Issue", {"subject": subj}):
				frappe.get_doc({
					"doctype": "Issue",
					"subject": subj,
					"customer": cust if (cust and frappe.db.exists("Customer", cust)) else None,
					"priority": "Medium",
					"status": "Open",
					"description": f"<p>{escape_html(msg)}</p>",
				}).insert(ignore_permissions=True)

	elif atype == "Send Webhook Notification":
		url = (act.get("webhook_url") or "").strip() or os.environ.get("N8N_WON_WEBHOOK_URL") or frappe.conf.get("n8n_won_webhook_url")
		if not url or not url.startswith(("http://", "https://")):
			return
		if doc.doctype == "CRM Deal" and _telegram_already_sent(doc.name):
			return
		owner_email = doc.get("deal_owner") or doc.get("lead_owner") or doc.get("owner") or frappe.session.user
		sp_name = frappe.db.get_value("User", owner_email, "full_name") or owner_email
		creator_email = doc.get("owner") or owner_email
		creator_name = (
			frappe.db.get_value("User", creator_email, "full_name")
			if creator_email not in ("Administrator", "Guest", "", None)
			else sp_name
		) or sp_name
		revenue = flt(doc.get("deal_value") or doc.get("expected_deal_value") or doc.get("annual_revenue") or 0)
		if doc.doctype == "CRM Deal":
			payload = {
				"deal_name": doc.name,
				"deal_title": doc.get("custom_deal_title") or doc.get("organization") or doc.name,
				"customer_name": doc.get("organization") or doc.get("lead_name") or doc.get("first_name") or doc.get("erpnext_customer") or doc.name,
				"salesperson_name": sp_name,
				"creator_name": creator_name,
				"revenue": revenue,
			}
		else:
			payload = {
				"name": doc.name,
				"doctype": doc.doctype,
				"customer_name": doc.get("organization") or doc.get("lead_name") or doc.get("first_name") or doc.name,
				"salesperson_name": sp_name,
				"revenue": revenue,
				"status": doc.get("status") or "",
				"rule_name": rule.rule_name,
			}
		try:
			req = urllib.request.Request(
				url,
				data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
				headers={"Content-Type": "application/json"},
				method="POST",
			)
			urllib.request.urlopen(req, timeout=4).read()
		except Exception:
			frappe.log_error(frappe.get_traceback(), f"DMX Automation Webhook ({rule.rule_name})")


def _run_rule(rule, doc):
	frappe.flags.in_dmx_automation = True
	prev_user = frappe.session.user
	if prev_user in ("Guest", "", None):
		frappe.set_user("Administrator")
	try:
		for act in rule.actions or []:
			_execute_action(doc, rule, act)
		frappe.db.set_value(
			"DMX Automation Rule",
			rule.name,
			{
				"last_triggered_at": now_datetime(),
				"trigger_count": cint(frappe.db.get_value("DMX Automation Rule", rule.name, "trigger_count")) + 1,
			},
			update_modified=False,
		)
	finally:
		if frappe.session.user != prev_user:
			frappe.set_user(prev_user)
		frappe.flags.in_dmx_automation = False


def _evaluate_doc(doc, event_kind):
	if getattr(frappe.flags, "in_dmx_automation", False) or getattr(frappe.flags, "in_import", False):
		return
	if not frappe.db.exists("DocType", "DMX Automation Rule"):
		return

	rules = frappe.get_all(
		"DMX Automation Rule",
		filters={"enabled": 1, "target_doctype": doc.doctype},
		pluck="name",
	)
	prev_doc = doc.get_doc_before_save() if hasattr(doc, "get_doc_before_save") else None
	prev_status = prev_doc.get("status") if prev_doc else None

	for rname in rules:
		rule = frappe.get_doc("DMX Automation Rule", rname)
		trig = rule.trigger_type
		matched_trigger = False

		if event_kind == "create" and trig in ("On create", "On create and edit"):
			matched_trigger = True
		elif event_kind == "update" and trig == "On create and edit":
			matched_trigger = True
		elif trig == "Stage is set to":
			target_stage = (rule.target_stage or "").strip()
			if doc.get("status") == target_stage and (event_kind == "create" or prev_status != target_stage):
				matched_trigger = True

		if matched_trigger and _match_domain(doc, rule):
			_run_rule(rule, doc)


def on_doc_create(doc, method=None):
	_evaluate_doc(doc, "create")


def on_doc_update(doc, method=None):
	_evaluate_doc(doc, "update")


def run_timed_automation_rules():
	"""Chạy định kỳ cho 3 loại trigger thời gian (After creation, After last update, Based on date field)."""
	if not frappe.db.exists("DocType", "DMX Automation Rule"):
		return
	now = now_datetime()
	rules = frappe.get_all(
		"DMX Automation Rule",
		filters={"enabled": 1, "trigger_type": ["in", ["After creation", "After last update", "Based on date field"]]},
		pluck="name",
	)
	for rname in rules:
		rule = frappe.get_doc("DMX Automation Rule", rname)
		dt = rule.target_doctype
		date_col = rule.date_field or ("creation" if rule.trigger_type == "After creation" else "modified")
		if rule.trigger_type == "After creation":
			date_col = "creation"
		elif rule.trigger_type == "After last update":
			date_col = "modified"
		if not frappe.get_meta(dt).has_field(date_col) and date_col not in ("creation", "modified"):
			continue

		open_statuses = ["not in", ["Hoàn tất", "Thất bại", "Qualified", "Không tiềm năng"]]
		# Lấy trọn danh sách ID trước khi chạy action (action làm đổi modified/status, phân trang theo offset sẽ sót)
		names = frappe.get_all(
			dt, filters={"status": open_statuses}, pluck="name", order_by="creation asc, name asc", limit_page_length=0
		)
		for dname in names:
			try:
				_run_timed_rule_on(rule, dt, dname, date_col, now)
				frappe.db.commit()  # mỗi bản ghi một transaction, đồng thời nhả khóa
			except Exception:
				frappe.db.rollback()
				frappe.log_error(title=f"DMX Timed Automation ({rname}) {dname}"[:140], message=frappe.get_traceback())


def _run_timed_rule_on(rule, dt, dname, date_col, now):
	# Khóa bản ghi trước khi kiểm tra marker để 2 job chạy chồng nhau không cùng thực thi
	if not frappe.db.get_value(dt, dname, "name", for_update=True):
		return
	marker = f"[AUTO-TIMED:{rule.name}]"
	if frappe.db.exists("Comment", {"reference_doctype": dt, "reference_name": dname, "content": ["like", f"%{marker}%"]}):
		return
	doc = frappe.get_doc(dt, dname)
	ref_val = doc.get(date_col)
	if not ref_val or now < add_to_date(get_datetime(ref_val), hours=cint(rule.delay_hours)):
		return
	if not _match_domain(doc, rule):
		return
	# Ghi marker TRƯỚC khi chạy action; nếu action lỗi, rollback sẽ gỡ cả marker để lần sau chạy lại
	frappe.get_doc({
		"doctype": "Comment",
		"comment_type": "Info",
		"reference_doctype": dt,
		"reference_name": dname,
		"content": f"{marker} Đã chạy quy tắc theo thời gian.",
	}).insert(ignore_permissions=True)
	_run_rule(rule, doc)


def run_webhook_rules(doc):
	"""Chạy các DMX Automation Rule có trigger_type='On webhook' khớp điều kiện trên bản ghi vừa nhận."""
	if getattr(frappe.flags, "in_dmx_webhook_rule", False) or not doc or not frappe.db.exists("DocType", "DMX Automation Rule"):
		return 0
	frappe.flags.in_dmx_webhook_rule = True
	fired = 0
	try:
		rules = frappe.get_all(
			"DMX Automation Rule",
			filters={"enabled": 1, "trigger_type": "On webhook", "target_doctype": doc.doctype},
			pluck="name",
		)
		for rname in rules:
			rule = frappe.get_doc("DMX Automation Rule", rname)
			if _match_domain(doc, rule):
				_run_rule(rule, doc)
				fired += 1
	finally:
		frappe.flags.in_dmx_webhook_rule = False
	return fired


@frappe.whitelist(allow_guest=True)
def trigger_webhook_rule():
	"""Endpoint trigger quy tắc 'On webhook' (A7e) — tạo Lead từ dữ liệu ngoài và ghi nhận lượt chạy."""
	from dmx_crm_custom.api_webhook import wp_lead_webhook

	return wp_lead_webhook()
