frappe.ui.form.on("DMX Shopee Order Importer", {
	refresh(frm) {
		if (!frm.is_new()) {
			frm.add_custom_button(__("Đồng bộ đơn Shopee ngay"), () => {
				frappe.call({
					method: "run_import",
					doc: frm.doc,
					freeze: true,
					freeze_message: __("Đang kiểm tra trùng mã đơn và đồng bộ Customer / Sales Order / CRM Deal..."),
					callback(r) {
						if (r.message) {
							frm.reload_doc();
							frappe.show_alert({
								message: __(
									"Hoàn tất: Tạo mới {0} đơn, bỏ qua trùng {1} đơn.",
									[r.message.created_count, r.message.skipped_duplicates]
								),
								indicator: r.message.status === "Lỗi" ? "red" : "green",
							}, 8);
						}
					},
				});
			}).addClass("btn-primary");
		}
	},
});
