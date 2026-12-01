frappe.listview_settings["DMX Social Interaction"] = {
	add_fields: ["status", "urgency", "channel"],
	get_indicator: function (doc) {
		if (doc.urgency === "Khẩn cấp" && doc.status !== "Đã giải quyết") {
			return [__("Khẩn cấp - " + doc.status), "red", "urgency,=,Khẩn cấp"];
		}
		if (doc.status === "Đã giải quyết") {
			return [__("Đã giải quyết"), "green", "status,=,Đã giải quyết"];
		}
		if (doc.status === "Đang xử lý") {
			return [__("Đang xử lý"), "orange", "status,=,Đang xử lý"];
		}
		return [__("Mới"), "blue", "status,=,Mới"];
	},
};
