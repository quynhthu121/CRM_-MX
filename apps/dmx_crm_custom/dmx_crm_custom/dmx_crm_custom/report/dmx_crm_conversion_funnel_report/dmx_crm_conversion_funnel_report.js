frappe.query_reports["DMX CRM Conversion Funnel Report"] = {
	filters: [
		{fieldname: "from_date", label: __("Từ ngày"), fieldtype: "Date", default: "2026-01-01"},
		{fieldname: "to_date", label: __("Đến ngày"), fieldtype: "Date", default: "2026-12-31"},
		{
			fieldname: "sales_team",
			label: __("Đội Kinh doanh"),
			fieldtype: "Select",
			options: "\nĐội Kinh doanh Online\nĐội Kinh doanh Cửa hàng\nĐội CSKH & Bảo hành\nĐội Marketing",
		},
		{fieldname: "owner", label: __("Nhân viên"), fieldtype: "Link", options: "User"},
		{fieldname: "source", label: __("Nguồn kênh"), fieldtype: "Link", options: "CRM Lead Source"},
		{fieldname: "territory", label: __("Lãnh thổ"), fieldtype: "Link", options: "CRM Territory"},
	],
};
