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
			default: frappe.datetime.get_today(),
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
};
