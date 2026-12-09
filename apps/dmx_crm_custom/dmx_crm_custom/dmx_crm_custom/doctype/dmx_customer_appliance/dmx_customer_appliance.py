import frappe
from frappe.model.document import Document
from frappe.utils import add_days, add_months, getdate, nowdate


class DMXCustomerAppliance(Document):
	def validate(self):
		self.cycle_days = 90 if "90" in (self.maintenance_cycle or "") else 180
		cycle_changed = self.has_value_changed("purchase_date") or self.has_value_changed("maintenance_cycle")
		if self.purchase_date and (not self.next_due_date or (self.reminder_status == "Chờ đến hạn" and cycle_changed)):
			self.next_due_date = add_days(self.purchase_date, self.cycle_days)
		if self.purchase_date and (not self.warranty_expiry_date or self.has_value_changed("purchase_date")):
			self.warranty_expiry_date = add_months(self.purchase_date, 24)

	@frappe.whitelist()
	def advance_next_cycle(self, completed_date=None):
		if self.reminder_status != "Đã hoàn tất":
			frappe.throw("Chỉ chuyển chu kỳ bảo dưỡng tiếp theo khi trạng thái là 'Đã hoàn tất'.")
		self.cycle_days = 90 if "90" in (self.maintenance_cycle or "") else 180
		base_date = getdate(completed_date or nowdate())
		self.next_due_date = add_days(base_date, self.cycle_days)
		self.reminder_status = "Chờ đến hạn"
		self.linked_deal = None
		self.coupon_code = None
		self.save(ignore_permissions=True)
		return self.next_due_date
