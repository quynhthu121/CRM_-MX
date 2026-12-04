from frappe.model.document import Document
from frappe.utils import flt

CALC_FIELDS = ("order_value", "down_payment", "term_months", "interest_rate_monthly")


class DMXInstallmentApplication(Document):
	def validate(self):
		self.loan_amount = max(flt(self.order_value) - flt(self.down_payment), 0)
		# Tính lại khi chưa có tiền góp hoặc khi sửa bất kỳ đầu vào nào của khoản vay
		stale = not flt(self.monthly_payment) or any(self.has_value_changed(f) for f in CALC_FIELDS)
		if self.term_months and self.term_months > 0 and stale:
			r = flt(self.interest_rate_monthly) / 100.0
			if r > 0:
				self.monthly_payment = round(self.loan_amount * (1 + r * self.term_months) / self.term_months, -3)
			else:
				self.monthly_payment = round(self.loan_amount / self.term_months, -3)