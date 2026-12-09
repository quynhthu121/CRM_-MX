frappe.query_reports["DMX CRM Profitability Report"] = {
	filters: [
		{
			fieldname: "from_date",
			label: __("Từ ngày"),
			fieldtype: "Date",
			default: "2026-01-01",
		},
		{
			fieldname: "to_date",
			label: __("Đến ngày"),
			fieldtype: "Date",
			default: "2026-12-31",
		},
		{
			fieldname: "sales_team",
			label: __("Đội Kinh doanh"),
			fieldtype: "Select",
			options: "\nĐội Kinh doanh Online\nĐội Kinh doanh Cửa hàng\nĐội CSKH & Bảo hành\nĐội Marketing",
		},
		{
			fieldname: "deal_owner",
			label: __("Sales phụ trách"),
			fieldtype: "Link",
			options: "User",
		},
		{
			fieldname: "deal_status",
			label: __("Trạng thái Deal"),
			fieldtype: "Link",
			options: "CRM Deal Status",
		},
	],
	formatter(value, row, column, data, default_formatter) {
		let html = default_formatter(value, row, column, data);
		if (!data) return html;
		if ((column.fieldname === "net_profit" || column.fieldname === "profit_margin") && flt(data[column.fieldname]) < 0) {
			html = `<span style="color:#dc2626;font-weight:600;">${html}</span>`;
		} else if (column.fieldname === "deal_or_customer" && typeof value === "string" && value.startsWith("CRM-DEAL-")) {
			const dealId = value.split("–")[0].trim();
			const rest = value.includes("–") ? " – " + frappe.utils.escape_html(value.split("–").slice(1).join("–").trim()) : "";
			html = `<a href="/app/crm-deal/${encodeURIComponent(dealId)}" style="font-weight:600;color:#0066b3;">${frappe.utils.escape_html(dealId)}</a>${rest}`;
		}
		return html;
	},
};
