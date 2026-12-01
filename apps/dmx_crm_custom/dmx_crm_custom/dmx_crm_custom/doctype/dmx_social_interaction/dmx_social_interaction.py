import frappe
from frappe.model.document import Document

URGENT_KEYWORDS = ("khiếu nại", "hỏng", "lỗi", "chậm", "bảo hành", "đổi trả", "gấp", "hủy")


class DMXSocialInteraction(Document):
	def validate(self):
		if not (self.crm_lead or self.crm_deal or self.customer):
			frappe.throw("Vui lòng liên kết ít nhất một đối tượng: CRM Lead, CRM Deal hoặc Khách hàng.")
		if not self.assigned_to:
			self.assigned_to = frappe.session.user
		# Tự động đồng bộ 2 chiều từ Deal sang Lead/Customer
		if self.crm_deal and not self.crm_lead:
			self.crm_lead = frappe.db.get_value("CRM Deal", self.crm_deal, "lead")
		if self.crm_deal and not self.customer:
			self.customer = frappe.db.get_value("CRM Deal", self.crm_deal, "erpnext_customer")
		# Tự động nâng mức độ khẩn cấp nếu tin nhắn chứa từ khóa khiếu nại/bảo hành
		content_lower = (self.message_content or "").lower()
		if self.urgency != "Khẩn cấp" and any(k in content_lower for k in URGENT_KEYWORDS):
			self.urgency = "Khẩn cấp"
		if self.status == "Đã giải quyết" and not (self.resolution_note or "").strip():
			frappe.throw("Vui lòng nhập 'Ghi chú xử lý' trước khi chuyển trạng thái sang Đã giải quyết.")
