import re

import frappe
from frappe.utils import flt


def _norm_phone9(phone):
	digits = re.sub(r"\D+", "", (phone or "").strip())
	return digits[-9:] if len(digits) >= 9 else digits


def _norm_email(email):
	return (email or "").strip().lower()


def _where(filters, owner_field):
	conds = ["1=1"]
	params = {}
	if filters.get("from_date"):
		conds.append("DATE(creation) >= %(from_date)s")
		params["from_date"] = filters["from_date"]
	if filters.get("to_date"):
		conds.append("DATE(creation) <= %(to_date)s")
		params["to_date"] = filters["to_date"]
	if filters.get("sales_team"):
		conds.append("custom_sales_team = %(sales_team)s")
		params["sales_team"] = filters["sales_team"]
	if filters.get("owner"):
		conds.append(f"`{owner_field}` = %(owner)s")
		params["owner"] = filters["owner"]
	if filters.get("source"):
		conds.append("source = %(source)s")
		params["source"] = filters["source"]
	if filters.get("territory"):
		conds.append("territory = %(territory)s")
		params["territory"] = filters["territory"]
	return " AND ".join(conds), params


def execute(filters=None):
	filters = frappe._dict(filters or {})
	columns = [
		{"fieldname": "stage", "label": "Giai đoạn Phễu CRM", "fieldtype": "Data", "width": 250},
		{"fieldname": "record_count", "label": "Số lượng hồ sơ", "fieldtype": "Int", "width": 130},
		{"fieldname": "step_rate", "label": "Tỷ lệ so với bước trước (%)", "fieldtype": "Percent", "width": 190},
		{"fieldname": "conversion_pct", "label": "Tỷ lệ so với đầu phễu (%)", "fieldtype": "Percent", "width": 180},
		{"fieldname": "total_value", "label": "Tổng giá trị (VNĐ)", "fieldtype": "Currency", "width": 180},
	]

	lw, lp = _where(filters, "lead_owner")
	dw, dp = _where(filters, "deal_owner")

	lead_rows = frappe.db.sql(
		f"""
		SELECT name, status, COALESCE(annual_revenue, 0) AS val, mobile_no, email
		FROM `tabCRM Lead`
		WHERE {lw}
		""",
		lp,
		as_dict=True,
	)
	lmap = {}
	lead_names = set()
	lead_phones = set()
	lead_emails = set()
	for r in lead_rows:
		cnt, val = lmap.get(r.status, (0, 0.0))
		lmap[r.status] = (cnt + 1, val + flt(r.val))
		lead_names.add(r.name)
		p9 = _norm_phone9(r.mobile_no)
		if p9:
			lead_phones.add(p9)
		em = _norm_email(r.email)
		if em:
			lead_emails.add(em)

	deal_rows = frappe.db.sql(
		f"""
		SELECT name, status, `lead`, mobile_no, email,
		       COALESCE(NULLIF(deal_value, 0), NULLIF(expected_deal_value, 0), annual_revenue, 0) AS val
		FROM `tabCRM Deal`
		WHERE {dw}
		""",
		dp,
		as_dict=True,
	)
	dmap = {}
	deal_phones = set()
	deal_emails = set()
	linked_lead_names = set()
	unl_cnt = 0
	unl_val = 0.0

	for d in deal_rows:
		d_val = flt(d.val)
		cnt, val = dmap.get(d.status, (0, 0.0))
		dmap[d.status] = (cnt + 1, val + d_val)

		p9 = _norm_phone9(d.mobile_no)
		em = _norm_email(d.email)
		if p9:
			deal_phones.add(p9)
		if em:
			deal_emails.add(em)

		if d.lead and d.lead in lead_names:
			linked_lead_names.add(d.lead)
		else:
			# Chỉ tính Deal độc lập nếu SĐT (9 số cuối) và Email chưa trùng với CRM Lead trong tập lọc
			matched_lead = (p9 and p9 in lead_phones) or (em and em in lead_emails)
			if not matched_lead:
				unl_cnt += 1
				unl_val += d_val

	total_leads = sum(v[0] for v in lmap.values())
	total_lead_val = sum(v[1] for v in lmap.values())
	total_deals = sum(v[0] for v in dmap.values())
	total_deal_val = sum(v[1] for v in dmap.values())

	advanced = ("Đã liên hệ", "Đang chăm sóc", "Qualified")
	contacted_cnt_leads = 0
	contacted_val_leads = 0.0
	for r in lead_rows:
		p9 = _norm_phone9(r.mobile_no)
		em = _norm_email(r.email)
		is_linked_to_deal = (
			r.name in linked_lead_names
			or (p9 and p9 in deal_phones)
			or (em and em in deal_emails)
		)
		if r.status in advanced or is_linked_to_deal:
			contacted_cnt_leads += 1
			contacted_val_leads += flt(r.val)

	# Lead đã sinh Deal chắc chắn đã được liên hệ (tránh phễu phình ngược cả số lượng lẫn giá trị)
	contacted_cnt = max(contacted_cnt_leads + unl_cnt, total_deals)
	stage2_val = max(contacted_val_leads + unl_val, total_deal_val)
	stage1_val = max(total_lead_val + unl_val, stage2_val)

	def dsum(*sts):
		return (sum(dmap.get(s, (0, 0))[0] for s in sts), sum(dmap.get(s, (0, 0))[1] for s in sts))

	quoted_cnt, quoted_val = dsum("Gửi báo giá", "Chốt đơn & Giao lắp", "Hoàn tất")
	closing_cnt, closing_val = dsum("Chốt đơn & Giao lắp", "Hoàn tất")
	won_cnt, won_val = dsum("Hoàn tất")

	stages = [
		("1. Tiếp nhận đầu phễu (Lead & Cơ hội)", max(total_leads + unl_cnt, contacted_cnt, total_deals), stage1_val),
		("2. Đã liên hệ & Tư vấn nhu cầu", contacted_cnt, stage2_val),
		("3. Đủ điều kiện chuyển đổi (CRM Deal)", total_deals, total_deal_val),
		("4. Đã gửi Báo giá & Thương thảo", quoted_cnt, quoted_val),
		("5. Chốt đơn & Điều phối giao lắp", closing_cnt, closing_val),
		("6. Hoàn tất thắng đơn (Won)", won_cnt, won_val),
	]

	base = stages[0][1] or 1
	data = []
	for i, (st, cnt, val) in enumerate(stages):
		prev_cnt = stages[i - 1][1] if i > 0 else cnt
		step_rate = round((cnt / prev_cnt) * 100.0, 1) if prev_cnt else 0.0
		data.append({
			"stage": st,
			"record_count": cnt,
			"step_rate": step_rate,
			"conversion_pct": round((cnt / base) * 100.0, 1),
			"total_value": val,
		})
	chart = {
		"data": {
			"labels": [d["stage"] for d in data],
			"datasets": [{"name": "Số lượng hồ sơ", "values": [d["record_count"] for d in data]}],
		},
		"type": "bar",
		"colors": ["#0066b3"],
	}
	report_summary = [
		{"label": "Đầu phễu (Lead & Cơ hội)", "value": stages[0][1], "datatype": "Int", "indicator": "Blue"},
		{"label": "Chuyển đổi thành Deal", "value": total_deals, "datatype": "Int", "indicator": "Cyan"},
		{"label": "Đơn thắng (Won)", "value": won_cnt, "datatype": "Int", "indicator": "Green"},
		{"label": "Tỷ lệ thắng toàn phễu (%)", "value": round((won_cnt / base) * 100.0, 1), "datatype": "Percent", "indicator": "Green"},
	]
	return columns, data, None, chart, report_summary
