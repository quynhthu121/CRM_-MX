// Client Script A4.9.1: Cảnh báo đỏ trên CRM Deal khi có tương tác mạng xã hội KHẨN CẤP chưa giải quyết
frappe.ui.form.on("CRM Deal", {
	refresh(frm) {
		if (frm.is_new()) return;

		frappe.call({
			method: "dmx_crm_custom.api_a49.get_urgent_social_interactions",
			args: {
				deal_name: frm.doc.name,
				customer: frm.doc.erpnext_customer || "",
				organization_name: frm.doc.organization_name || "",
			},
			callback(r) {
				const rows = r.message || [];
				if (!rows.length) return;

				const first = rows[0];
				const summary = `${rows.length} tương tác KHẨN CẤP chưa giải quyết (${first.channel}): "${first.message_content}"`;

				// 1. Hiện thông báo nổi màu đỏ góc dưới
				frappe.show_alert(
					{
						message: __("⚠️ CẢNH BÁO KHẨN CẤP: {0}", [summary]),
						indicator: "red",
					},
					10
				);

				// 2. Hiện banner cảnh báo đỏ ngay đầu Form CRM Deal
				const links = rows
					.map(
						(x) =>
							`<li><b>[${frappe.utils.escape_html(x.channel)}]</b> ` +
							`<a href="/app/dmx-social-interaction/${encodeURIComponent(x.name)}">${frappe.utils.escape_html(x.name)}</a> ` +
							`(${frappe.utils.escape_html(x.status)}): ${frappe.utils.escape_html(x.message_content)}</li>`
					)
					.join("");

				frm.set_intro(
					`<div style="font-weight:600;margin-bottom:4px;">🚨 KHÁCH HÀNG CÓ KHIẾU NẠI / TƯƠNG TÁC MXH KHẨN CẤP CHƯA GIẢI QUYẾT (${rows.length}):</div>` +
						`<ul style="margin:0 0 0 18px;padding:0;">${links}</ul>`,
					"red"
				);
			},
		});
	},
});
