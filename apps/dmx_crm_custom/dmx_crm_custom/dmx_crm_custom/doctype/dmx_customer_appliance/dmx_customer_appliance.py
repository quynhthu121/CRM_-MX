import frappe
from frappe.model.document import Document
from frappe.utils import add_days, add_months


class DMXCustomerAppliance(Document):
	def validate(self):
		self.cycle_days = 90 if "90" in (self.maintenance_cycle or "") else 180
		if self.purchase_date and not self.next_due_date:
			self.next_due_date = add_days(self.purchase_date, self.cycle_days)
		if self.purchase_date and not self.warranty_expiry_date:
			self.warranty_expiry_date = add_months(self.purchase_date, 24)
