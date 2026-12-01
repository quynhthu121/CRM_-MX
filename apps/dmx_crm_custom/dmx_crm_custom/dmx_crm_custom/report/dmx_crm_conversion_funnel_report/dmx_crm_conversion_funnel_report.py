import frappe
from frappe.utils import flt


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
		{"fieldname": "stage", "label": "Giai đoạn Phễu CRM", "fieldtype": "Data", "width": 230},
		{"fieldname": "record_count", "label": "Số lượng hồ sơ", "fieldtype": "Int", "width": 130},
		{"fieldname": "conversion_pct", "label": "Tỷ lệ so với đầu phễu (%)", "fieldtype": "Percent", "width": 170},
		{"fieldname": "total_value", "label": "Tổng giá trị (VNĐ)", "fieldtype": "Currency", "width": 180},
	]

	lw, lp = _where(filters, "lead_owner")
	dw, dp = _where(filters, "deal_owner")

	lead_rows = frappe.db.sql(f"""
		SELECT status, COUNT(*) AS cnt, SUM(COALESCE(annual_revenue, 0)) AS val
		FROM `tabCRM Lead` WHERE {lw} GROUP BY status
	""", lp, as_dict=True)
	lmap = {r.status: (int(r.cnt or 0), flt(r.val)) for r in lead_rows}

	deal_rows = frappe.db.sql(f"""
		SELECT status, COUNT(*) AS cnt, SUM(COALESCE(NULLIF(deal_value,0), annual_revenue, 0)) AS val
		FROM `tabCRM Deal` WHERE {dw} GROUP BY status
	""", dp, as_dict=True)
	dmap = {r.status: (int(r.cnt or 0), flt(r.val)) for r in deal_rows}

	total_leads = sum(v[0] for v in lmap.values())
	total_lead_val = sum(v[1] for v in lmap.values())
	contacted_cnt = sum(lmap.get(s, (0, 0))[0] for s in ("Đã liên hệ", "Đang chăm sóc", "Qualified"))
	contacted_val = sum(lmap.get(s, (0, 0))[1] for s in ("Đã liên hệ", "Đang chăm sóc", "Qualified"))
	nurturing_cnt = sum(lmap.get(s, (0, 0))[0] for s in ("Đang chăm sóc", "Qualified"))
	nurturing_val = sum(lmap.get(s, (0, 0))[1] for s in ("Đang chăm sóc", "Qualified"))
	qualified_cnt, qualified_val = lmap.get("Qualified", (0, 0))
	total_deals = sum(v[0] for v in dmap.values())
	total_deal_val = sum(v[1] for v in dmap.values())
	won_cnt = sum(dmap.get(s, (0, 0))[0] for s in ("Hoàn tất", "Chốt đơn & Giao lắp"))
	won_val = sum(dmap.get(s, (0, 0))[1] for s in ("Hoàn tất", "Chốt đơn & Giao lắp"))

	stages = [
		("1. Lead mới tiếp nhận (Tổng)", total_leads, total_lead_val),
		("2. Đã liên hệ", contacted_cnt, contacted_val),
		("3. Đang chăm sóc", nurturing_cnt, nurturing_val),
		("4. Đủ điều kiện (Qualified)", qualified_cnt, qualified_val),
		("5. Cơ hội (CRM Deal)", total_deals, total_deal_val),
		("6. Deal thành công (Chốt & Hoàn tất)", won_cnt, won_val),
	]

	base = total_leads or 1
	data = [
		{
			"stage": st,
			"record_count": cnt,
			"conversion_pct": round((cnt / base) * 100.0, 1),
			"total_value": val,
		}
		for st, cnt, val in stages
	]

	chart = {
		"data": {
			"labels": [d["stage"] for d in data],
			"datasets": [{"name": "Số lượng hồ sơ", "values": [d["record_count"] for d in data]}],
		},
		"type": "bar",
		"colors": ["#0066b3"],
	}
	return columns, data, None, chart
