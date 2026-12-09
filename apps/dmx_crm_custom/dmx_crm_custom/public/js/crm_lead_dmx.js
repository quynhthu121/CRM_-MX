frappe.ui.form.on("CRM Lead", {
	refresh(frm) {
		if (!frm.is_new() && window.dmx_crm && window.dmx_crm.open_sales_copilot) {
			frm.add_custom_button(__("Trợ lý AI Tư vấn & Chấm điểm"), () => window.dmx_crm.open_sales_copilot(frm));
		}
	},
});
