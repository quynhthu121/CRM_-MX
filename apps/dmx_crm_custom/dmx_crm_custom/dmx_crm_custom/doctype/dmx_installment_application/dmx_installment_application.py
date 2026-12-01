from frappe.model.document import Document
from frappe.utils import flt


class DMXInstallmentApplication(Document):
	def validate(self):
		self.loan_amount = max(flt(self.order_value) - flt(self.down_payment), 0)
		if self.term_months and self.term_months > 0 and not flt(self.monthly_payment):
			r = flt(self.interest_rate_monthly) / 100.0
			if r > 0:
				self.monthly_payment = round(self.loan_amount * (1 + r * self.term_months) / self.term_months, -3)
			else:
				self.monthly_payment = round(self.loan_amount / self.term_months, -3)
