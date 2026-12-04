import frappe
from frappe.utils import flt

GROUP_MAP = {
	"Nguồn kênh": ("source", "Nguồn kênh"),
	"Đội Kinh doanh": ("custom_sales_team", "Đội Kinh doanh"),
	"Lãnh thổ": ("territory", "Lãnh thổ"),
	"Nhân viên": ("deal_owner", "Nhân viên phụ trách"),
}


def execute(filters=None):
	filters = frappe._dict(filters or {})
	group_key = filters.get("group_by") or "Nguồn kênh"
	col_field, col_label = GROUP_MAP.get(group_key, ("source", "Nguồn kênh"))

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
		conds.append("DATE(creation) >= %(from_date)s")
		params["from_date"] = filters["from_date"]
	if filters.get("to_date"):
		conds.append("DATE(creation) <= %(to_date)s")
		params["to_date"] = filters["to_date"]
	if filters.get("sales_team"):
		conds.append("custom_sales_team = %(sales_team)s")
		params["sales_team"] = filters["sales_team"]
	if filters.get("deal_owner"):
		conds.append("deal_owner = %(deal_owner)s")
		params["deal_owner"] = filters["deal_owner"]
	if filters.get("source"):
		conds.append("source = %(source)s")
		params["source"] = filters["source"]
	if filters.get("territory"):
		conds.append("territory = %(territory)s")
		params["territory"] = filters["territory"]

	rows = frappe.db.sql(f"""
		SELECT
			COALESCE(NULLIF(`{col_field}`, ''), 'Chưa phân loại') AS group_name,
			COUNT(*) AS deal_count,
			SUM(CASE WHEN status = 'Hoàn tất' THEN 1 ELSE 0 END) AS won_count,
			SUM(CASE WHEN status = 'Hoàn tất'
				THEN COALESCE(NULLIF(deal_value, 0), NULLIF(expected_deal_value, 0), annual_revenue, 0) ELSE 0 END) AS revenue,
			SUM(COALESCE(custom_marketing_cost, 0)) AS mkt_cost,
			SUM(COALESCE(custom_sales_consult_cost, 0)) AS consult_cost,
			SUM(COALESCE(custom_install_warranty_cost, 0)) AS install_cost,
			SUM(COALESCE(custom_total_abc_cost, 0)) AS total_abc,
			SUM(CASE WHEN status != 'Thất bại' THEN COALESCE(custom_estimated_clv, 0) ELSE 0 END) AS est_clv,
			SUM(CASE WHEN status = 'Hoàn tất'
				THEN ROUND(COALESCE(NULLIF(deal_value, 0), NULLIF(expected_deal_value, 0), annual_revenue, 0) * 0.27)
					- COALESCE(custom_total_abc_cost, 0)
				ELSE -COALESCE(custom_total_abc_cost, 0) END) AS net_profit
		FROM `tabCRM Deal`
		WHERE {' AND '.join(conds)}
		GROUP BY 1
		ORDER BY revenue DESC, deal_count DESC
	""", params, as_dict=True)

	data = []
	for r in rows:
		dc = int(r.deal_count or 0)
		wc = int(r.won_count or 0)
		abc = flt(r.total_abc)
		np_val = flt(r.net_profit)
		r["win_rate"] = round((wc / dc) * 100.0, 1) if dc else 0.0
		r["roi"] = round((np_val / abc) * 100.0, 1) if abc > 0 else 0.0
		data.append(r)

	chart = {
		"data": {
			"labels": [d["group_name"] for d in data],
			"datasets": [
				{"name": "Doanh thu (VNĐ)", "values": [flt(d["revenue"]) for d in data]},
				{"name": "Tổng chi phí ABC (VNĐ)", "values": [flt(d["total_abc"]) for d in data]},
				{"name": "Lợi nhuận ròng (VNĐ)", "values": [flt(d["net_profit"]) for d in data]},
			],
		},
		"type": "bar",
		"colors": ["#0066b3", "#f59e0b", "#16a34a"],
	}
	return columns, data, None, chart
