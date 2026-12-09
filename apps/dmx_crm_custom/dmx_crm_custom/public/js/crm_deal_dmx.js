// Client Script A4.9.1: Cảnh báo đỏ trên CRM Deal khi có tương tác mạng xã hội khẩn cấp chưa giải quyết
frappe.ui.form.on("CRM Deal", {
	refresh(frm) {
		if (!frm.is_new() && window.dmx_crm && window.dmx_crm.open_sales_copilot) {
			frm.add_custom_button(__("Trợ lý AI Tư vấn & Chấm điểm"), () => window.dmx_crm.open_sales_copilot(frm));
		}
		if (frm.is_new()) {
			frm.set_intro(null);
			return;
		}

		frappe.call({
			method: "dmx_crm_custom.api_a49.get_urgent_social_interactions",
			args: {
				deal_name: frm.doc.name,
				customer: frm.doc.erpnext_customer || "",
				organization_name: frm.doc.organization_name || "",
				lead_name: frm.doc.lead || "",
			},
			callback(r) {
				frm.set_intro(null);
				const rows = r.message || [];
				if (!rows.length) return;

				const cut = (txt, maxLen = 120) => {
					const s = String(txt || "").trim();
					return s.length > maxLen ? s.slice(0, maxLen).trim() + "…" : s;
				};
				const first = rows[0];
				const summary = `${rows.length} tương tác khẩn cấp chưa xử lý (${frappe.utils.escape_html(first.channel)}): "${frappe.utils.escape_html(cut(first.message_content, 90))}"`;

				// 1. Chỉ hiện toast cảnh báo 1 lần cho mỗi Deal để tránh làm phiền khi lưu/cập nhật
				if (frm._dmx_alerted_deal !== frm.doc.name) {
					frm._dmx_alerted_deal = frm.doc.name;
					frappe.show_alert(
						{
							message: __("Cảnh báo khẩn cấp: {0}", [summary]),
							indicator: "red",
						},
						8
					);
				}

				// 2. Hiện banner cảnh báo gọn ngay đầu Form CRM Deal
				const links = rows
					.map((x) => {
						const link = frappe.utils.get_form_link("DMX Social Interaction", x.name, true, x.name);
						return (
							`<li><b>[${frappe.utils.escape_html(x.channel)}]</b> ${link} ` +
							`(${frappe.utils.escape_html(x.status)}): ${frappe.utils.escape_html(cut(x.message_content, 120))}</li>`
						);
					})
					.join("");

				frm.set_intro(
					`<div style="font-weight:600;margin-bottom:4px;">Khách hàng có tương tác / khiếu nại khẩn cấp chưa xử lý (${rows.length}):</div>` +
						`<ul style="margin:0 0 0 18px;padding:0;">${links}</ul>`,
					"red"
				);
			},
		});
	},
});
