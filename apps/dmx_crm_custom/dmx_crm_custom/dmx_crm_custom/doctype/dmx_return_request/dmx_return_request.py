from frappe.model.document import Document
from frappe.utils import date_diff, flt, getdate


class DMXReturnRequest(Document):
	def validate(self):
		if self.purchase_date and self.request_date:
			if not self.days_since_purchase or self.has_value_changed("purchase_date") or self.has_value_changed("request_date"):
				self.days_since_purchase = max(date_diff(getdate(self.request_date), getdate(self.purchase_date)), 0)
		# Dữ liệu seed có sẵn chính sách riêng; chỉ gợi ý tự động cho hồ sơ nhập tay
		if not self.get("dmx_seed_batch") and not self.applied_policy and self.purchase_date:
			self.suggest_policy()

	def suggest_policy(self):
		"""Chính sách ĐMX: lỗi NSX/lắp đặt <=30 ngày đổi miễn phí; 31-365 ngày phí 10%/tháng; đổi ý 10%/20% theo mốc 10/30 ngày."""
		d = self.days_since_purchase or 0
		if self.request_type == "Đổi trả theo nhu cầu" or self.root_cause == "Đổi ý":
			if d <= 10:
				self.fee_percent, self.applied_policy = 10, "Đổi trả không lỗi 1-10 ngày: phí 10% + VAT"
			elif d <= 30:
				self.fee_percent, self.applied_policy = 20, "Đổi trả không lỗi 11-30 ngày: phí 20% + VAT"
			else:
				self.fee_percent, self.applied_policy = 0, "Quá 30 ngày: không áp dụng trả hàng không lỗi"
				self.decision = "Từ chối"
		elif self.root_cause in ("Lỗi NSX", "Lỗi lắp đặt", "Giao sai-hỏng"):
			if d <= 30:
				self.fee_percent, self.applied_policy = 0, "Hư gì đổi nấy 30 ngày: đổi mới miễn phí"
			elif d <= 365:
				self.fee_percent = min(100, ((d - 1) // 30) * 10)
				self.applied_policy = f"Đổi trả có phí tháng thứ {(d - 1) // 30 + 1}: {flt(self.fee_percent):g}% hóa đơn"
			else:
				self.applied_policy = "Hết hạn bảo hành 12 tháng: ngoài bảo hành"
		elif self.root_cause == "Lỗi người dùng":
			self.applied_policy = "Lỗi do người dùng: từ chối miễn phí, báo giá sửa chữa ngoài bảo hành"