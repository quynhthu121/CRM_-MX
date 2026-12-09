import frappe
from frappe.model.document import Document


class DMXAutomationRule(Document):
	def validate(self):
		if self.trigger_type == "Stage is set to" and not (self.target_stage or "").strip():
			frappe.throw("Vui lòng nhập 'Giai đoạn kích hoạt' khi chọn trigger Stage is set to.")
		if not self.actions:
			frappe.throw("Vui lòng cấu hình ít nhất 1 hành động cho quy tắc tự động hóa.")
