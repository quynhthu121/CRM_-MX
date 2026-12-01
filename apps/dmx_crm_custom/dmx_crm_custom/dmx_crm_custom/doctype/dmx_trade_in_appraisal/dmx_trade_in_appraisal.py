from frappe.model.document import Document
from frappe.utils import flt


class DMXTradeinAppraisal(Document):
	def validate(self):
		if self.grade == "Không thu":
			self.trade_in_value = 0
		elif not flt(self.trade_in_value) and flt(self.base_price) > 0:
			self.trade_in_value = max(flt(self.base_price) * flt(self.condition_factor or 1.0) - flt(self.refurbish_cost), 0)

		effective_trade_in = flt(self.adjusted_trade_in_value) if flt(self.adjusted_trade_in_value) > 0 else flt(self.trade_in_value)
		if flt(self.new_item_price) > 0:
			self.customer_pay_diff = max(
				flt(self.new_item_price) - effective_trade_in - flt(self.subsidy_amount) - flt(self.voucher_amount),
				0,
			)
		if flt(self.trade_in_value) > 5_000_000 or flt(self.subsidy_amount) > 2_000_000:
			self.requires_manager_approval = 1
