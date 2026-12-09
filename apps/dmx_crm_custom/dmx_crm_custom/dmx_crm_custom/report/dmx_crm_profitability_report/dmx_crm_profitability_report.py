import re

import frappe
from frappe.utils import flt

# Đơn giá chuẩn theo Activity Type (ABC Costing A4.5)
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


def execute(filters=None):
	filters = frappe._dict(filters or {})
	columns = get_columns()
	data = get_data(filters)
	chart = get_chart(data)
	summary = get_summary(data)
	return columns, data, None, chart, summary


def get_columns():
	return [
		{
			"label": "Mã Deal / Khách hàng",
			"fieldname": "deal_or_customer",
			"fieldtype": "Data",
			"width": 270,
		},
		{
			"label": "Trạng thái Deal",
			"fieldname": "deal_status",
			"fieldtype": "Data",
			"width": 140,
		},
		{
			"label": "Sales phụ trách",
			"fieldname": "deal_owner",
			"fieldtype": "Data",
			"width": 170,
		},
		{
			"label": "Doanh thu (VNĐ)",
			"fieldname": "revenue",
			"fieldtype": "Currency",
			"width": 150,
		},
		{
			"label": "Giá vốn COGS (VNĐ)",
			"fieldname": "cogs",
			"fieldtype": "Currency",
			"width": 145,
		},
		{
			"label": "Tổng giờ công (h)",
			"fieldname": "total_hours",
			"fieldtype": "Float",
			"precision": 2,
			"width": 130,
		},
		{
			"label": "Chi phí ABC (VNĐ)",
			"fieldname": "abc_cost",
			"fieldtype": "Currency",
			"width": 150,
		},
		{
			"label": "Lợi nhuận thực sau ABC (VNĐ)",
			"fieldname": "net_profit",
			"fieldtype": "Currency",
			"width": 180,
		},
		{
			"label": "Biên lợi nhuận (%)",
			"fieldname": "profit_margin",
			"fieldtype": "Percent",
			"precision": 2,
			"width": 135,
		},
	]


def get_data(filters):
	from_date = filters.get("from_date") or "2026-01-01"
	to_date = filters.get("to_date") or "2026-12-31"

	# 1. Tổng hợp doanh thu từ Sales Invoice (docstatus=1) theo khách hàng
	si_rows = frappe.db.sql(
		"""
		SELECT customer, SUM(grand_total) AS revenue
		FROM `tabSales Invoice`
		WHERE docstatus = 1
		  AND posting_date BETWEEN %(from_date)s AND %(to_date)s
		GROUP BY customer
		""",
		{"from_date": from_date, "to_date": to_date},
		as_dict=True,
	)
	rev_by_cust = {}
	for r in si_rows:
		k = _normalize_customer_key(r.customer)
		if not k:
			continue
		if k in rev_by_cust:
			prev_name, prev_rev = rev_by_cust[k]
			rev_by_cust[k] = (prev_name, prev_rev + flt(r.revenue))
		else:
			rev_by_cust[k] = (r.customer, flt(r.revenue))

	# 1b. Giá vốn COGS theo khách hàng (hóa đơn trả hàng có hoàn kho tự trừ ngược giá vốn; giảm giá bảo vệ giá không hoàn kho -> COGS = 0)
	cogs_rows = frappe.db.sql(
		"""
		SELECT si.customer,
		       SUM(
		           CASE
		               WHEN si.is_return = 1
		                AND si.update_stock = 0
		                AND COALESCE(it.valuation_rate, 0) > 0
		                AND ABS(sii.rate) < it.valuation_rate * 0.5
		               THEN 0
		               ELSE sii.qty * COALESCE(NULLIF(sii.incoming_rate, 0), NULLIF(it.valuation_rate, 0), sii.rate * 0.73)
		           END
		       ) AS cogs
		FROM `tabSales Invoice Item` sii
		INNER JOIN `tabSales Invoice` si ON si.name = sii.parent
		LEFT JOIN `tabItem` it ON it.name = sii.item_code
		WHERE si.docstatus = 1
		  AND si.posting_date BETWEEN %(from_date)s AND %(to_date)s
		GROUP BY si.customer
		""",
		{"from_date": from_date, "to_date": to_date},
		as_dict=True,
	)
	cogs_by_cust = {}
	for r in cogs_rows:
		k = _normalize_customer_key(r.customer)
		cogs_by_cust[k] = cogs_by_cust.get(k, 0.0) + flt(r.cogs)

	# 2. Tổng hợp giờ công & Chi phí ABC từ Timesheet + Timesheet Detail (docstatus=1) theo khách hàng
	ts_rows = frappe.db.sql(
		"""
		SELECT
			ts.customer,
			tsd.activity_type,
			SUM(tsd.hours) AS hours,
			SUM(COALESCE(NULLIF(tsd.costing_amount, 0), tsd.hours * tsd.costing_rate)) AS cost
		FROM `tabTimesheet` ts
		INNER JOIN `tabTimesheet Detail` tsd ON tsd.parent = ts.name
		WHERE ts.docstatus = 1
		  AND COALESCE(ts.start_date, DATE(ts.creation)) BETWEEN %(from_date)s AND %(to_date)s
		GROUP BY ts.customer, tsd.activity_type
		""",
		{"from_date": from_date, "to_date": to_date},
		as_dict=True,
	)
	abc_by_cust = {}
	for r in ts_rows:
		key = _normalize_customer_key(r.customer)
		if not key:
			continue
		hrs = flt(r.hours)
		cost = flt(r.cost)
		if cost <= 0 and r.activity_type in ABC_RATES:
			cost = hrs * ABC_RATES[r.activity_type]
		entry = abc_by_cust.setdefault(key, {"customer": r.customer, "hours": 0.0, "cost": 0.0})
		entry["hours"] += hrs
		entry["cost"] += cost

	# 3. Lấy CRM Deal (có áp dụng bộ lọc sales_team, deal_owner, deal_status)
	deal_conds = ["DATE(creation) BETWEEN %(from_date)s AND %(to_date)s"]
	params = {"from_date": from_date, "to_date": to_date}
	if filters.get("sales_team"):
		deal_conds.append("IFNULL(custom_sales_team, '') = %(sales_team)s")
		params["sales_team"] = filters.get("sales_team")
	if filters.get("deal_owner"):
		deal_conds.append("deal_owner = %(deal_owner)s")
		params["deal_owner"] = filters.get("deal_owner")
	if filters.get("deal_status"):
		deal_conds.append("status = %(deal_status)s")
		params["deal_status"] = filters.get("deal_status")

	deals = frappe.db.sql(
		f"""
		SELECT name, organization_name, erpnext_customer, status, deal_owner,
		       COALESCE(NULLIF(deal_value, 0), NULLIF(expected_deal_value, 0), annual_revenue, 0) AS deal_value,
		       COALESCE(custom_total_abc_cost, 0) AS deal_abc_cost
		FROM `tabCRM Deal`
		WHERE {' AND '.join(deal_conds)}
		ORDER BY modified DESC
		""",
		params,
		as_dict=True,
	)

	# Ánh xạ tên hiển thị Sales Owner
	user_names = {
		u.name: u.full_name or u.name
		for u in frappe.get_all("User", fields=["name", "full_name"])
	}

	# Gom nhóm theo khách hàng chuẩn hóa để tránh nhân đôi Doanh thu/Timesheet nếu 1 khách có nhiều Deal
	# Ưu tiên Deal 'Hoàn tất' xử lý trước các Deal đang mở để nhận doanh thu Sales Invoice chính xác
	deals.sort(key=lambda d: 0 if d.status == "Hoàn tất" else 1)
	rows = []
	matched_cust_keys = set()

	for d in deals:
		raw_cust = d.erpnext_customer or d.organization_name or d.name
		ckey = _normalize_customer_key(raw_cust)

		# Doanh thu thực từ Sales Invoice (ưu tiên nếu khách chưa được cộng), fallback sang giá trị Deal nếu Hoàn tất
		revenue = 0.0
		cogs = 0.0
		hours = 0.0
		abc_cost = 0.0
		already_had_si = ckey in rev_by_cust
		if already_had_si and ckey not in matched_cust_keys:
			revenue = rev_by_cust[ckey][1]
			cogs = cogs_by_cust.get(ckey, 0.0)
		if ckey in abc_by_cust and ckey not in matched_cust_keys:
			hours = abc_by_cust[ckey]["hours"]
			abc_cost = abc_by_cust[ckey]["cost"]

		if already_had_si or ckey in abc_by_cust:
			matched_cust_keys.add(ckey)

		# Chỉ đưa vào báo cáo các dòng có doanh thu hoặc chi phí ABC (hoặc Deal đã Hoàn tất)
		if revenue <= 0 and abc_cost <= 0 and d.status != "Hoàn tất":
			continue
		if not already_had_si and revenue <= 0 and d.status == "Hoàn tất":
			revenue = flt(d.deal_value)
			cogs = round(revenue * 0.73)
		if abc_cost <= 0 and d.status == "Hoàn tất":
			abc_cost = flt(d.deal_abc_cost)
		if cogs <= 0 and revenue > 0:
			cogs = round(revenue * 0.73)

		net_profit = revenue - cogs - abc_cost
		margin = (net_profit / revenue * 100.0) if revenue > 0 else (-100.0 if (cogs + abc_cost) > 0 else 0.0)

		rows.append({
			"deal_or_customer": f"{d.name} – {d.organization_name or raw_cust}",
			"deal_status": d.status or "",
			"deal_owner": user_names.get(d.deal_owner, d.deal_owner or "Chưa phân công"),
			"revenue": revenue,
			"cogs": cogs,
			"total_hours": round(hours, 2),
			"abc_cost": abc_cost,
			"net_profit": net_profit,
			"profit_margin": round(margin, 2),
		})

	# 4. Bổ sung các khách hàng có Sales Invoice / Timesheet nhưng chưa lọc ra từ CRM Deal (khi không lọc team/owner/status)
	if not filters.get("sales_team") and not filters.get("deal_owner") and not filters.get("deal_status"):
		all_cust_keys = sorted(set(rev_by_cust.keys()) | set(abc_by_cust.keys()))
		for ckey in all_cust_keys:
			if ckey in matched_cust_keys:
				continue
			cust_label = rev_by_cust[ckey][0] if ckey in rev_by_cust else abc_by_cust[ckey]["customer"]
			revenue = rev_by_cust[ckey][1] if ckey in rev_by_cust else 0.0
			cogs = cogs_by_cust.get(ckey, 0.0) if ckey in rev_by_cust else 0.0
			if cogs <= 0 and revenue > 0:
				cogs = round(revenue * 0.73)
			hours = abc_by_cust[ckey]["hours"] if ckey in abc_by_cust else 0.0
			abc_cost = abc_by_cust[ckey]["cost"] if ckey in abc_by_cust else 0.0
			net_profit = revenue - cogs - abc_cost
			margin = (net_profit / revenue * 100.0) if revenue > 0 else (-100.0 if (cogs + abc_cost) > 0 else 0.0)
			rows.append({
				"deal_or_customer": f"[Hóa đơn / KH] {cust_label}",
				"deal_status": "Hoàn tất" if revenue > 0 else "Chăm sóc / ABC",
				"deal_owner": "Đội Bán Hàng ĐMX",
				"revenue": revenue,
				"cogs": cogs,
				"total_hours": round(hours, 2),
				"abc_cost": abc_cost,
				"net_profit": net_profit,
				"profit_margin": round(margin, 2),
			})

	# Sắp xếp theo doanh thu giảm dần
	rows.sort(key=lambda x: (x["revenue"], x["net_profit"]), reverse=True)
	return rows


def _short_label(raw):
	s = raw.split("–")[-1].strip() if "–" in raw else raw.strip()
	return s[:22] + "…" if len(s) > 22 else s


def get_chart(data):
	top = data[:12]
	labels = [_short_label(r["deal_or_customer"]) for r in top]
	return {
		"data": {
			"labels": labels,
			"datasets": [
				{
					"name": "Doanh thu (VNĐ)",
					"values": [flt(r["revenue"]) for r in top],
				},
				{
					"name": "Lợi nhuận thực sau ABC (VNĐ)",
					"values": [flt(r["net_profit"]) for r in top],
				},
			],
		},
		"type": "bar",
		"colors": ["#0066b3", "#10b981"],
		"barOptions": {"stacked": 0},
	}


def get_summary(data):
	total_rev = sum(flt(r["revenue"]) for r in data)
	total_cogs = sum(flt(r["cogs"]) for r in data)
	total_abc = sum(flt(r["abc_cost"]) for r in data)
	total_net = total_rev - total_cogs - total_abc
	avg_margin = (total_net / total_rev * 100.0) if total_rev > 0 else 0.0
	return [
		{"label": "Tổng Doanh thu", "value": total_rev, "datatype": "Currency", "indicator": "Blue"},
		{"label": "Tổng Giá vốn COGS", "value": total_cogs, "datatype": "Currency", "indicator": "Red"},
		{"label": "Tổng Chi phí ABC", "value": total_abc, "datatype": "Currency", "indicator": "Orange"},
		{"label": "Lợi nhuận thực sau COGS & ABC", "value": total_net, "datatype": "Currency", "indicator": "Green" if total_net >= 0 else "Red"},
		{"label": "Biên lợi nhuận ròng (%)", "value": round(avg_margin, 2), "datatype": "Percent", "indicator": "Green" if avg_margin >= 0 else "Red"},
	]
