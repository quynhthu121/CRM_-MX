import frappe
from frappe.model.document import Document
from frappe.utils import date_diff, flt, get_datetime, getdate, now_datetime

KEY_POLICY_FIELDS = ("purchase_date", "request_date", "request_type", "root_cause")


class DMXReturnRequest(Document):
	def validate(self):
		if self.purchase_date and self.request_date:
			diff = date_diff(getdate(self.request_date), getdate(self.purchase_date))
			if diff < 0:
				frappe.throw("Ngày yêu cầu đổi trả/bảo hành không được nhỏ hơn Ngày mua.")
			if not self.days_since_purchase or self.has_value_changed("purchase_date") or self.has_value_changed("request_date"):
				self.days_since_purchase = diff

		# Dữ liệu seed có sẵn chính sách riêng; tự động gợi ý hoặc cập nhật khi trường chính thay đổi (trừ khi nhập tay applied_policy)
		if not self.get("dmx_seed_batch") and self.purchase_date:
			manual_override = self.has_value_changed("applied_policy") and bool((self.applied_policy or "").strip())
			key_changed = any(self.has_value_changed(f) for f in KEY_POLICY_FIELDS)
			if not self.applied_policy or (key_changed and not manual_override):
				self.suggest_policy()

		if self.sla_due_date and not self.get("dmx_seed_batch") and self.decision in (None, "", "Đang xử lý"):
			self.is_sla_breached = 1 if get_datetime(now_datetime()) > get_datetime(self.sla_due_date) else 0

	def suggest_policy(self):
		"""Chính sách ĐMX: bảo giá <=15d; bảo hành <=24 tháng; lỗi NSX/lắp đặt <=30 ngày đổi miễn phí; 31-365 ngày phí 10%/tháng; đổi ý 10%/20%."""
		d = self.days_since_purchase or 0
		if self.request_type == "Bảo giá" or self.root_cause == "Chênh lệch giá bán lẻ":
			if d <= 15:
				self.fee_percent, self.applied_policy = 0, "Chính sách Bảo giá ĐMX (trong 15 ngày): hoàn tiền chênh lệch 100%"
				if self.decision in (None, "", "Đang xử lý"):
					self.decision = "Hoàn tiền"
			else:
				self.fee_percent, self.applied_policy = 0, "Quá hạn Bảo giá 15 ngày: không áp dụng hoàn chênh lệch"
				self.decision = "Từ chối"
		elif self.request_type == "Đổi trả theo nhu cầu" or self.root_cause == "Đổi ý":
			if d <= 10:
				self.fee_percent, self.applied_policy = 10, "Đổi trả không lỗi 1-10 ngày: phí 10% + VAT"
			elif d <= 30:
				self.fee_percent, self.applied_policy = 20, "Đổi trả không lỗi 11-30 ngày: phí 20% + VAT"
			else:
				self.fee_percent, self.applied_policy = 0, "Quá 30 ngày: không áp dụng trả hàng không lỗi"
				self.decision = "Từ chối"
		elif self.request_type == "Bảo hành":
			if self.root_cause == "Lỗi người dùng":
				self.fee_percent = 0
				self.applied_policy = "Lỗi do người dùng: từ chối miễn phí, chuyển sửa chữa bảo hành tính phí"
				if self.decision in (None, "", "Đang xử lý"):
					self.decision = "Chuyển BH tính phí"
			elif d <= 730:
				self.fee_percent = 0
				self.applied_policy = "Bảo hành chính hãng (<= 24 tháng): tiếp nhận chuyển TTBH hãng miễn phí"
				if self.decision in (None, "", "Đang xử lý"):
					self.decision = "Chuyển BH hãng"
			else:
				self.fee_percent = 0
				self.applied_policy = "Hết hạn bảo hành 24 tháng: chuyển bảo hành tính phí"
				if self.decision in (None, "", "Đang xử lý"):
					self.decision = "Chuyển BH tính phí"
		elif self.root_cause in ("Lỗi NSX", "Lỗi lắp đặt", "Giao sai-hỏng"):
			if d <= 30:
				self.fee_percent, self.applied_policy = 0, "Hư gì đổi nấy 30 ngày: đổi mới miễn phí"
			elif d <= 365:
				self.fee_percent = min(100, ((d - 1) // 30) * 10)
				self.applied_policy = f"Đổi trả có phí tháng thứ {(d - 1) // 30 + 1}: {flt(self.fee_percent):g}% hóa đơn"
			else:
				self.fee_percent = 0
				self.applied_policy = "Hết hạn bảo hành 12 tháng: ngoài bảo hành"
		elif self.root_cause == "Lỗi người dùng":
			self.fee_percent = 0
			self.applied_policy = "Lỗi do người dùng: từ chối miễn phí, báo giá sửa chữa ngoài bảo hành"