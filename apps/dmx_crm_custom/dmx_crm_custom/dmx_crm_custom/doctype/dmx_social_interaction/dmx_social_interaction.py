import frappe
from frappe.model.document import Document


class DMXSocialInteraction(Document):
	def validate(self):
		if not self.assigned_to:
			self.assigned_to = frappe.session.user
