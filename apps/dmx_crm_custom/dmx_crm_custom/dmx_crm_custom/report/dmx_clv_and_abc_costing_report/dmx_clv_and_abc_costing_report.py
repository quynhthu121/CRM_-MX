import re

import frappe
from frappe.utils import flt

GROUP_MAP = {
	"Nguồn kênh": ("d.source", "Nguồn kênh"),
	"Đội Kinh doanh": ("d.custom_sales_team", "Đội Kinh doanh"),
	"Lãnh thổ": ("d.territory", "Lãnh thổ"),
	"Nhân viên": ("d.deal_owner", "Nhân viên phụ trách"),
	"Tháng": ("DATE_FORMAT(d.creation, '%Y-%m')", "Tháng"),
}

ABC_RATES = {
	"Tư vấn bán hàng": 80000.0,
	"Khảo sát lắp đặt": 150000.0,
	"Giao hàng & Lắp đặt Tận Tâm": 180000.0,
	"Bảo hành & Hỗ trợ kỹ thuật": 160000.0,
}


def _normalize_customer_key(name):
	if not name:
		return ""
	s = re.sub(r"\[Bảo dưỡng[^\]]*\]\s*", "", name.strip(), flags=re.IGNORECASE)
	s = re.sub(
		r"^(Gia đình\s+(?:(?:anh|chị|ông|bà)\s+)?|Khách lẻ\s+)",
		"",
		s.strip(),
		flags=re.IGNORECASE,
	)
	return re.sub(r"\s+", " ", s.strip()).lower()


def _load_timesheet_abc():
	has_parent_deal = frappe.db.has_column("Timesheet", "parent_deal")
	has_custom_deal = frappe.db.has_column("Timesheet", "custom_deal")
	deal_cols = [
		"ts.parent_deal" if has_parent_deal else "NULL AS parent_deal",
		"ts.custom_deal" if has_custom_deal else "NULL AS custom_deal",
	]
	group_cols = ["ts.customer"]
	if has_parent_deal:
		group_cols.append("ts.parent_deal")
	if has_custom_deal:
		group_cols.append("ts.custom_deal")
	group_cols.append("tsd.activity_type")
	ts_rows = frappe.db.sql(
		f"""
		SELECT
			ts.customer,
			{', '.join(deal_cols)},
			tsd.activity_type,
			SUM(tsd.hours) AS hours,
			SUM(COALESCE(NULLIF(tsd.costing_amount, 0), tsd.hours * tsd.costing_rate)) AS cost
		FROM `tabTimesheet` ts
		INNER JOIN `tabTimesheet Detail` tsd ON tsd.parent = ts.name
		WHERE ts.docstatus = 1
		GROUP BY {', '.join(group_cols)}
		""",
		as_dict=True,
	)
	ts_by_deal = {}
	ts_by_cust = {}
	for r in ts_rows:
		cost = flt(r.cost)
		if cost <= 0 and r.activity_type in ABC_RATES:
			cost = flt(r.hours) * ABC_RATES[r.activity_type]
		if cost <= 0:
			continue
		is_consult = r.activity_type == "Tư vấn bán hàng"
		deal_ref = r.parent_deal or r.custom_deal
		if deal_ref:
			entry = ts_by_deal.setdefault(deal_ref, {"consult": 0.0, "install": 0.0})
			entry["consult" if is_consult else "install"] += cost
		elif r.customer:
			ckey = _normalize_customer_key(r.customer)
			if ckey:
				entry = ts_by_cust.setdefault(ckey, {"consult": 0.0, "install": 0.0})
				entry["consult" if is_consult else "install"] += cost
	return ts_by_deal, ts_by_cust


def execute(filters=None):
	filters = frappe._dict(filters or {})
	group_key = filters.get("group_by") or "Nguồn kênh"
	group_expr, col_label = GROUP_MAP.get(group_key, ("d.source", "Nguồn kênh"))

	columns = [
		{"fieldname": "group_name", "label": col_label, "fieldtype": "Data", "width": 200},
		{"fieldname": "deal_count", "label": "Số Deal", "fieldtype": "Int", "width": 85},
		{"fieldname": "won_count", "label": "Deal thắng", "fieldtype": "Int", "width": 95},
		{"fieldname": "win_rate", "label": "Tỷ lệ chốt (%)", "fieldtype": "Percent", "width": 115},
		{"fieldname": "revenue", "label": "Doanh thu (VNĐ)", "fieldtype": "Currency", "width": 150},
		{"fieldname": "mkt_cost", "label": "Chi phí MKT/CAC", "fieldtype": "Currency", "width": 140},
		{"fieldname": "consult_cost", "label": "Chi phí Tư vấn", "fieldtype": "Currency", "width": 135},
		{"fieldname": "install_cost", "label": "Chi phí Giao lắp/BH", "fieldtype": "Currency", "width": 150},
		{"fieldname": "total_abc", "label": "Tổng chi phí ABC", "fieldtype": "Currency", "width": 145},
		{"fieldname": "est_clv", "label": "CLV ước tính (VNĐ)", "fieldtype": "Currency", "width": 155},
		{"fieldname": "net_profit", "label": "Lợi nhuận ròng (VNĐ)", "fieldtype": "Currency", "width": 155},
		{"fieldname": "roi", "label": "ROI ABC (%)", "fieldtype": "Percent", "width": 110},
	]

	conds = ["1=1"]
	params = {}
	if filters.get("from_date"):
		conds.append("DATE(d.creation) >= %(from_date)s")
		params["from_date"] = filters["from_date"]
	if filters.get("to_date"):
		conds.append("DATE(d.creation) <= %(to_date)s")
		params["to_date"] = filters["to_date"]
	if filters.get("sales_team"):
		conds.append("d.custom_sales_team = %(sales_team)s")
		params["sales_team"] = filters["sales_team"]
	if filters.get("deal_owner"):
		conds.append("d.deal_owner = %(deal_owner)s")
		params["deal_owner"] = filters["deal_owner"]
	if filters.get("source"):
		conds.append("d.source = %(source)s")
		params["source"] = filters["source"]
	if filters.get("territory"):
		conds.append("d.territory = %(territory)s")
		params["territory"] = filters["territory"]

	safe_group_expr = group_expr.replace("%", "%%")
	pi_col = "d.custom_product_interest" if frappe.db.has_column("CRM Deal", "custom_product_interest") else "'' AS custom_product_interest"

	deals = frappe.db.sql(
		f"""
		SELECT
			d.name,
			COALESCE(NULLIF({safe_group_expr}, ''), 'Chưa phân loại') AS group_name,
			d.status,
			d.erpnext_customer,
			d.organization,
			d.organization_name,
			{pi_col},
			COALESCE(NULLIF(d.erpnext_customer, ''), NULLIF(d.organization, ''), d.name) AS customer_key,
			COALESCE(NULLIF(d.deal_value, 0), NULLIF(d.expected_deal_value, 0), d.annual_revenue, 0) AS expected_val,
			COALESCE(d.custom_marketing_cost, 0) AS mkt_cost,
			COALESCE(d.custom_sales_consult_cost, 0) AS consult_cost,
			COALESCE(d.custom_install_warranty_cost, 0) AS install_cost,
			COALESCE(d.custom_total_abc_cost, 0) AS total_abc_cost
		FROM `tabCRM Deal` d
		WHERE {' AND '.join(conds)}
		ORDER BY (d.status = 'Hoàn tất') DESC, d.modified DESC
		""",
		params or {"_ok": 1},
		as_dict=True,
	)

	ts_by_deal, ts_by_cust = _load_timesheet_abc()
	user_names = (
		{u.name: (u.full_name or u.name) for u in frappe.get_all("User", fields=["name", "full_name"])}
		if group_key == "Nhân viên"
		else {}
	)
	groups = {}
	deals_by_cust = {}

	for d in deals:
		gname = d.group_name or "Chưa phân loại"
		if group_key == "Nhân viên":
			gname = user_names.get(gname, gname)
		g = groups.setdefault(
			gname,
			{
				"group_name": gname,
				"deal_count": 0,
				"won_count": 0,
				"revenue": 0.0,
				"mkt_cost": 0.0,
				"consult_cost": 0.0,
				"install_cost": 0.0,
				"total_abc": 0.0,
				"est_clv": 0.0,
				"net_profit": 0.0,
			},
		)

		expected_val = flt(d.expected_val)
		mkt = flt(d.mkt_cost)
		consult = flt(d.consult_cost)
		install = flt(d.install_cost)
		total_abc = flt(d.total_abc_cost)

		if total_abc <= 0:
			ts_entry = ts_by_deal.get(d.name)
			if not ts_entry:
				for cand in (d.erpnext_customer, d.organization, d.organization_name):
					ck = _normalize_customer_key(cand)
					if ck and ck in ts_by_cust:
						ts_entry = ts_by_cust.pop(ck)
						break
			if ts_entry:
				consult = consult or ts_entry["consult"]
				install = install or ts_entry["install"]
			total_abc = mkt + consult + install

		haystack = " ".join(
			str(v or "") for v in (d.name, d.organization_name, d.custom_product_interest)
		).lower()
		margin_rate = 0.50 if ("dv-" in haystack or "bảo dưỡng" in haystack) else 0.27

		is_won = d.status == "Hoàn tất"
		is_lost = d.status == "Thất bại"
		revenue = expected_val if is_won else 0.0
		net_profit = (round(expected_val * margin_rate) - total_abc) if is_won else -total_abc

		g["deal_count"] += 1
		if is_won:
			g["won_count"] += 1
		g["revenue"] += revenue
		g["mkt_cost"] += mkt
		g["consult_cost"] += consult
		g["install_cost"] += install
		g["total_abc"] += total_abc
		g["net_profit"] += net_profit

		ckey = _normalize_customer_key(d.customer_key) or d.customer_key
		deals_by_cust.setdefault(ckey, []).append(
			{
				"group_name": gname,
				"is_won": is_won,
				"is_lost": is_lost,
				"expected_val": expected_val,
				"margin_rate": margin_rate,
				"total_abc": total_abc,
			}
		)

	# Deduplicate CLV per distinct customer: AOV * APF * ACL * margin_rate - total_abc_cost
	for cdeals in deals_by_cust.values():
		primary = max(
			cdeals,
			key=lambda x: (2 if x["is_won"] else (1 if not x["is_lost"] else 0), x["expected_val"]),
		)
		cust_abc = sum(x["total_abc"] for x in cdeals)
		won_deals = [x for x in cdeals if x["is_won"]]
		open_deals = [x for x in cdeals if not x["is_won"] and not x["is_lost"]]

		if won_deals:
			tot_val = sum(x["expected_val"] for x in won_deals)
			aov = tot_val / len(won_deals)
			avg_margin = (
				sum(x["expected_val"] * x["margin_rate"] for x in won_deals) / tot_val
				if tot_val > 0
				else sum(x["margin_rate"] for x in won_deals) / len(won_deals)
			)
			cust_clv = round(aov * max(1.8, float(len(won_deals))) * avg_margin - cust_abc)
		elif open_deals:
			tot_val = sum(x["expected_val"] for x in open_deals)
			aov = tot_val / len(open_deals)
			avg_margin = (
				sum(x["expected_val"] * x["margin_rate"] for x in open_deals) / tot_val
				if tot_val > 0
				else sum(x["margin_rate"] for x in open_deals) / len(open_deals)
			)
			cust_clv = round(aov * 1.8 * avg_margin * 0.5 - cust_abc)
		else:
			cust_clv = 0.0

		groups[primary["group_name"]]["est_clv"] += cust_clv

	data = []
	for r in groups.values():
		dc = r["deal_count"]
		wc = r["won_count"]
		abc = flt(r["total_abc"])
		np_val = flt(r["net_profit"])
		r["win_rate"] = round((wc / dc) * 100.0, 1) if dc else 0.0
		r["roi"] = round((np_val / abc) * 100.0, 1) if abc > 0 else 0.0
		data.append(r)

	if group_key == "Tháng":
		data.sort(key=lambda r: (1 if r["group_name"] == "Chưa phân loại" else 0, r["group_name"]))
	else:
		data.sort(key=lambda r: (r["revenue"], r["deal_count"]), reverse=True)

	chart = {
		"data": {
			"labels": [d["group_name"] for d in data],
			"datasets": [
				{"name": "Doanh thu (VNĐ)", "values": [flt(d["revenue"]) for d in data]},
				{"name": "Tổng chi phí ABC (VNĐ)", "values": [flt(d["total_abc"]) for d in data]},
				{"name": "Lợi nhuận ròng (VNĐ)", "values": [flt(d["net_profit"]) for d in data]},
			],
		},
		"type": "line" if group_key == "Tháng" else "bar",
		"colors": ["#0066b3", "#f59e0b", "#16a34a"],
	}

	report_summary = []
	if data:
		total_deals = sum(r["deal_count"] for r in data)
		total_won = sum(r["won_count"] for r in data)
		total_rev = sum(flt(r["revenue"]) for r in data)
		total_abc = sum(flt(r["total_abc"]) for r in data)
		total_clv = sum(flt(r["est_clv"]) for r in data)
		total_net = sum(flt(r["net_profit"]) for r in data)
		win_pct = round((total_won / total_deals) * 100.0, 1) if total_deals else 0.0
		report_summary = [
			{"label": "Tổng Doanh thu", "value": total_rev, "datatype": "Currency", "indicator": "Blue"},
			{"label": "Tổng Chi phí ABC", "value": total_abc, "datatype": "Currency", "indicator": "Orange"},
			{"label": "CLV ước tính", "value": total_clv, "datatype": "Currency", "indicator": "Cyan"},
			{"label": "Lợi nhuận ròng", "value": total_net, "datatype": "Currency", "indicator": "Green" if total_net >= 0 else "Red"},
			{"label": "Tỷ lệ chốt (%)", "value": win_pct, "datatype": "Percent", "indicator": "Green"},
		]

	return columns, data, None, chart, report_summary
