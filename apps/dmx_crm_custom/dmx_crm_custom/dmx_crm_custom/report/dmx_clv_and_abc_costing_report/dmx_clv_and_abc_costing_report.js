frappe.query_reports["DMX CLV and ABC Costing Report"] = {
	filters: [
		{fieldname: "from_date", label: __("Từ ngày"), fieldtype: "Date", default: "2026-01-01"},
		{fieldname: "to_date", label: __("Đến ngày"), fieldtype: "Date", default: "2026-12-31"},
		{
			fieldname: "group_by",
			label: __("Nhóm theo"),
			fieldtype: "Select",
			options: "Nguồn kênh\nĐội Kinh doanh\nLãnh thổ\nNhân viên\nTháng",
			default: "Nguồn kênh",
		},
		{
			fieldname: "sales_team",
			label: __("Đội Kinh doanh"),
			fieldtype: "Select",
			options: "\nĐội Kinh doanh Online\nĐội Kinh doanh Cửa hàng\nĐội CSKH & Bảo hành\nĐội Marketing",
		},
		{fieldname: "deal_owner", label: __("Nhân viên"), fieldtype: "Link", options: "User"},
		{fieldname: "source", label: __("Nguồn kênh"), fieldtype: "Link", options: "CRM Lead Source"},
		{fieldname: "territory", label: __("Lãnh thổ"), fieldtype: "Link", options: "CRM Territory"},
	],
	formatter(value, row, column, data, default_formatter) {
		let html = default_formatter(value, row, column, data);
		if (data && (column.fieldname === "net_profit" || column.fieldname === "roi") && flt(data[column.fieldname]) < 0) {
			return `<span style="color:#dc2626;font-weight:600;">${html}</span>`;
		}
		return html;
	},
};
