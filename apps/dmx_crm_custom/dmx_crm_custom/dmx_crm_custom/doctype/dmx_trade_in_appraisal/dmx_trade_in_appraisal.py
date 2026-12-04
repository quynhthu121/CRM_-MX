from frappe.model.document import Document
from frappe.utils import flt

PRICE_FIELDS = ("base_price", "condition_factor", "refurbish_cost", "grade")


class DMXTradeinAppraisal(Document):
	def validate(self):
		stale = not flt(self.trade_in_value) or any(self.has_value_changed(f) for f in PRICE_FIELDS)
		if self.grade == "Không thu":
			self.trade_in_value = 0
		elif stale and flt(self.base_price) > 0:
			self.trade_in_value = max(flt(self.base_price) * flt(self.condition_factor or 1.0) - flt(self.refurbish_cost), 0)

		effective_trade_in = flt(self.adjusted_trade_in_value) if flt(self.adjusted_trade_in_value) > 0 else flt(self.trade_in_value)
		if flt(self.new_item_price) > 0:
			self.customer_pay_diff = max(
				flt(self.new_item_price) - effective_trade_in - flt(self.subsidy_amount) - flt(self.voucher_amount),
				0,
			)
		# Duyệt theo giá thu thực tế (kể cả giá điều chỉnh sau thu hồi), không chỉ giá sơ bộ
		if not (self.get("dmx_seed_batch") and int(self.requires_manager_approval or 0) == 1):
			self.requires_manager_approval = 1 if (effective_trade_in > 5_000_000 or flt(self.subsidy_amount) > 2_000_000) else 0