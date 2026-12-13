frappe.listview_settings["DMX Customer Appliance"] = {
	add_fields: ["reminder_status"],
	get_indicator(doc) {
		const m = {
			"Chờ đến hạn": "orange", "Đã tạo Deal & Gửi mail": "blue",
			"Đã hoàn tất": "green", "Đã thu hồi / Đổi trả": "gray",
		};
		return [__(doc.reminder_status), m[doc.reminder_status] || "gray", "reminder_status,=," + doc.reminder_status];
	},
	onload(listview) {
		if (!new URLSearchParams(window.location.search).get("raw")) {
			setTimeout(() => frappe.set_route("dmx-dispatch", "appliances"), 0);
			return;
		}
		listview.page.add_inner_button(__("Đồng bộ từ Hóa đơn"), () => {
			frappe.confirm(
				__("Đồng bộ danh sách thiết bị từ các Hóa đơn bán hàng (Sales Invoice) đã xác nhận?"),
				() => {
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
				}
			);
		});

		listview.page.add_inner_button(__("Quét nhắc bảo dưỡng 90/180 ngày"), () => {
			frappe.confirm(
				__("Chạy tác vụ quét các thiết bị sắp đến hạn (≤ 7 ngày), tự động tạo CRM Deal và gửi email nhắc bảo dưỡng?"),
				() => {
					frappe.call({
						method: "dmx_crm_custom.api_a49.run_maintenance_reminder_job",
						args: { send_real_email: 1 },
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
				}
			);
		});
	},
};
