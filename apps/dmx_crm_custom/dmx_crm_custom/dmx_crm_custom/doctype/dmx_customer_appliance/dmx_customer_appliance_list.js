frappe.listview_settings["DMX Customer Appliance"] = {
	get_indicator(doc) {
		const m = {
			"Chờ đến hạn": "orange", "Đã tạo Deal & Gửi mail": "blue",
			"Đã hoàn tất": "green", "Đã thu hồi / Đổi trả": "gray",
		};
		return [__(doc.reminder_status), m[doc.reminder_status] || "gray", "reminder_status,=," + doc.reminder_status];
	},
	onload(listview) {
		listview.page.add_inner_button(__("Đồng bộ từ Hóa đơn"), () => {
			frappe.call({
				method: "dmx_crm_custom.api_a49.sync_existing_invoices_to_appliances",
				freeze: true,
				callback(r) {
					if (r.message) {
						listview.refresh();
						frappe.show_alert({
							message: __("Đã đồng bộ {0} thiết bị từ Sales Invoice.", [r.message.synced_count]),
							indicator: "green",
						}, 6);
					}
				},
			});
		});

		listview.page.add_inner_button(__("Quét nhắc bảo dưỡng 90/180 ngày"), () => {
			frappe.call({
				method: "dmx_crm_custom.api_a49.run_maintenance_reminder_job",
				freeze: true,
				callback(r) {
					if (r.message) {
						listview.refresh();
						frappe.show_alert({
							message: __("Đã quét & tạo {0} CRM Deal + Email nhắc bảo dưỡng.", [r.message.processed_count]),
							indicator: "green",
						}, 8);
					}
				},
			});
		});
	},
};
