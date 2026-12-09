import frappe
from frappe.model.document import Document

URGENT_KEYWORDS = ("khiếu nại", "hư", "hỏng", "cháy", "bức xúc", "gấp", "lừa", "quá tệ")


class DMXSocialInteraction(Document):
	def validate(self):
		if not (self.crm_lead or self.crm_deal or self.customer):
			frappe.throw("Vui lòng liên kết ít nhất một đối tượng: CRM Lead, CRM Deal hoặc Khách hàng.")
		if not self.assigned_to:
			self.assigned_to = frappe.session.user
		# Tự động đồng bộ 2 chiều giữa Deal <-> Lead và Customer
		if self.crm_deal and not self.crm_lead:
			self.crm_lead = frappe.db.get_value("CRM Deal", self.crm_deal, "lead")
		if self.crm_lead and not self.crm_deal:
			self.crm_deal = frappe.db.get_value("CRM Deal", {"lead": self.crm_lead}, "name")
		if self.crm_deal and not self.customer:
			self.customer = frappe.db.get_value("CRM Deal", self.crm_deal, "erpnext_customer")
		# Tự động nâng mức độ khẩn cấp khi tạo mới và tin nhắn chứa từ khóa khiếu nại thực sự
		content_lower = (self.message_content or "").lower()
		if self.is_new() and self.urgency != "Khẩn cấp" and any(k in content_lower for k in URGENT_KEYWORDS):
			self.urgency = "Khẩn cấp"
		if self.status == "Đã giải quyết" and not (self.resolution_note or "").strip():
			frappe.throw("Vui lòng nhập 'Ghi chú xử lý' trước khi chuyển trạng thái sang Đã giải quyết.")
