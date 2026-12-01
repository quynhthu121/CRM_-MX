from frappe.model.document import Document
from frappe.utils import date_diff, getdate


class DMXReturnRequest(Document):
	def validate(self):
		if self.purchase_date and self.request_date and not self.days_since_purchase:
			self.days_since_purchase = max(date_diff(getdate(self.request_date), getdate(self.purchase_date)), 0)
