frappe.listview_settings["DMX AI Agent Log"] = {
	onload(listview) {
		listview.page.add_inner_button(__("Chạy AI Kiểm toán Pipeline & SLA"), () => {
			frappe.call({
				method: "dmx_crm_custom.api_ai_agent.run_pipeline_auditor",
				freeze: true,
				freeze_message: __("Nhân viên ảo DMX Pipeline Auditor đang quét chỉ số SLA & Pipeline..."),
				callback(r) {
					const d = r.message || {};
					if (!d.log_name) return;
					const dlg = new frappe.ui.Dialog({
						title: __("DMX Pipeline Auditor — Sức khỏe Pipeline: {0}% ({1})", [d.health_score || 0, d.provider || "DMX AI"]),
						size: "large",
						fields: [
							{
								fieldtype: "HTML",
								fieldname: "audit_html",
								options: `<div style="line-height:1.6">${d.analysis_html || ""}</div>`,
							},
							{
								fieldtype: "Small Text",
								fieldname: "actions_text",
								label: __("Hành động đề xuất cho Trưởng nhóm"),
								default: d.suggested_script || "",
								read_only: 1,
							},
						],
						primary_action_label: __("Mở Nhật ký AI"),
						primary_action() {
							dlg.hide();
							frappe.set_route("Form", "DMX AI Agent Log", d.log_name);
						},
					});
					dlg.show();
					listview.refresh();
				},
			});
		}).addClass("btn-primary");
	},
};
