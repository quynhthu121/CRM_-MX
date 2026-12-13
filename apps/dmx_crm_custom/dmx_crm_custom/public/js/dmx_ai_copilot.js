window.dmx_crm = window.dmx_crm || {};

window.dmx_crm.open_sales_copilot = function (frm) {
	if (frm.is_new()) {
		frappe.msgprint(__("Vui lòng lưu hồ sơ trước khi gọi Trợ lý AI."));
		return;
	}
	frappe.call({
		method: "dmx_crm_custom.api_ai_agent.run_sales_copilot",
		args: { doctype: frm.doctype, docname: frm.doc.name, apply_actions: 0 },
		freeze: true,
		freeze_message: __("Nhân viên ảo DMX Sales Copilot đang phân tích & chấm điểm..."),
		callback(r) {
			const d = r.message || {};
			if (!d.log_name) return;
			const dlg = new frappe.ui.Dialog({
				title: __("DMX Sales Copilot — Điểm AI: {0}/100 ({1})", [d.score || 0, d.tier || ""]),
				size: "large",
				fields: [
					{
						fieldtype: "HTML",
						fieldname: "ai_html",
						options: `<div style="line-height:1.6">${d.analysis_html || ""}</div>`
							+ (String(d.provider || "").startsWith("Google Gemini") ? "" : `<div class="text-muted small" style="margin-top:6px">${frappe.utils.escape_html(d.provider || "")}</div>`),
					},
					{
						fieldtype: "Small Text",
						fieldname: "script",
						label: __("Kịch bản tư vấn đề xuất (Skill B)"),
						default: d.suggested_script || "",
					},
				],
				primary_action_label: __("Lưu Kịch bản & Tạo Lịch gọi"),
				primary_action() {
					// Lưu đúng kết quả AI đang hiển thị (không gọi AI lại); gửi kèm kịch bản người dùng đã sửa.
					frappe.call({
						method: "dmx_crm_custom.api_ai_agent.run_sales_copilot",
						args: {
							doctype: frm.doctype,
							docname: frm.doc.name,
							apply_actions: 1,
							log_name: d.log_name,
							script: dlg.get_value("script") || "",
						},
						freeze: true,
						callback() {
							dlg.hide();
							frappe.show_alert({
								message: __("Đã lưu ghi chú tư vấn và tạo lịch gọi cho {0}", [frm.doc.name]),
								indicator: "green",
							});
							frm.reload_doc();
						},
					});
				},
			});
			dlg.show();
		},
	});
};
