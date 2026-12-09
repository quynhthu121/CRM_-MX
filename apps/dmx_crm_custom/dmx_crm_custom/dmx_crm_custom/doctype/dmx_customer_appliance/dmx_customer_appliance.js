frappe.ui.form.on("DMX Customer Appliance", {
	refresh(frm) {
		if (!frm.is_new() && frm.doc.reminder_status !== "Đã thu hồi / Đổi trả") {
			frm.add_custom_button(__("Chuyển chu kỳ bảo dưỡng tiếp theo"), () => {
				frappe.confirm(
					__("Xác nhận đã bảo dưỡng xong kỳ này và chuyển hạn nhắc sang chu kỳ tiếp theo?"),
					() => {
						frappe.call({
							method: "advance_next_cycle",
							doc: frm.doc,
							freeze: true,
							freeze_message: __("Đang cập nhật chu kỳ bảo dưỡng..."),
							callback(r) {
								if (r.message) {
									frm.reload_doc();
									frappe.show_alert({
										message: __("Đã cập nhật hạn bảo dưỡng tiếp theo: {0}", [r.message.next_due_date]),
										indicator: "green",
									}, 6);
								}
							},
						});
					}
				);
			}).addClass("btn-primary");
		}
	},
});
