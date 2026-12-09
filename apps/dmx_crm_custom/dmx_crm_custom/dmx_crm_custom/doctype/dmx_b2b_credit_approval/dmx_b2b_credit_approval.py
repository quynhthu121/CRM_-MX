import re

import frappe
from frappe.model.document import Document
from frappe.utils import flt

DMX_COMPANY = "Công ty CP Thế Giới Di Động - Điện Máy Xanh"
TAX_ID_PATTERN = re.compile(r"^\d{10}(-\d{3})?$")


def compute_b2b_discount_pct(order_value):
	"""Tính chiết khấu bậc thang B2B Điện Máy Xanh theo giá trị dự án."""
	val = flt(order_value)
	if val >= 500_000_000:
		return 12.0
	if val >= 250_000_000:
		return 8.0
	if val >= 100_000_000:
		return 5.0
	return 3.0


class DMXB2BCreditApproval(Document):
	def validate(self):
		tax = (self.tax_id or "").strip()
		if not TAX_ID_PATTERN.match(tax):
			frappe.throw(
				"Mã số thuế (MST) không đúng định dạng Việt Nam (10 chữ số hoặc 10 chữ số + '-xxx', ví dụ: 0312456789)."
			)
		self.tax_id = tax

		order_val = flt(self.order_value)
		if order_val <= 0:
			frappe.throw("Tổng giá trị dự án trước chiết khấu phải lớn hơn 0 VNĐ.")

		if flt(self.discount_pct) < 0 or flt(self.discount_pct) > 100:
			frappe.throw("Tỷ lệ chiết khấu bậc thang B2B phải nằm trong khoảng 0% đến 100%.")

		if flt(self.discount_pct) <= 0:
			self.discount_pct = compute_b2b_discount_pct(order_val)

		self.net_project_value = round(order_val * (1.0 - flt(self.discount_pct) / 100.0))

		req_limit = flt(self.requested_credit_limit)
		if self.approval_status == "Đã duyệt hạn mức":
			approver_roles = {"System Manager", "Sales Manager", "Accounts Manager"}
			if frappe.session.user != "Administrator" and not (approver_roles & set(frappe.get_roles())):
				frappe.throw(
					"Chỉ System Manager, Sales Manager hoặc Accounts Manager mới có quyền duyệt hạn mức công nợ B2B.",
					frappe.PermissionError,
				)
			if req_limit <= 0:
				frappe.throw("Vui lòng nhập Hạn mức công nợ đề nghị (> 0 VNĐ) trước khi duyệt hạn mức.")
			if self.net_project_value > req_limit:
				frappe.throw(
					f"Giá trị dự án sau chiết khấu ({self.net_project_value:,.0f} VNĐ) vượt quá hạn mức công nợ đề nghị "
					f"({req_limit:,.0f} VNĐ). Vui lòng tăng hạn mức hoặc chuyển sang 'Yêu cầu đặt cọc 50%'."
				)

		if self.approval_status == "Yêu cầu đặt cọc 50%":
			self.deposit_required_amount = round(self.net_project_value * 0.5)
		else:
			self.deposit_required_amount = 0

		if (
			self.co_cq_required
			and self.sales_invoice
			and self.co_cq_status != "Đã đủ CO/CQ"
			and not getattr(frappe.flags, "in_import", False)
		):
			frappe.msgprint(
				"Lưu ý: Dự án yêu cầu bộ chứng từ CO/CQ & VAT nhưng trạng thái CO/CQ chưa đạt 'Đã đủ CO/CQ'. "
				"Vui lòng hoàn tất hồ sơ CO/CQ trước khi bàn giao nghiệm thu.",
				indicator="orange",
				title="Nhắc nhở chứng từ CO/CQ",
			)

	def on_update(self):
		if (
			self.approval_status != "Đã duyệt hạn mức"
			or flt(self.requested_credit_limit) <= 0
			or not self.customer
			or not frappe.db.exists("Customer", self.customer)
		):
			return

		cust = frappe.get_doc("Customer", self.customer)
		changed = False
		if (cust.tax_id or "").strip() != self.tax_id:
			cust.tax_id = self.tax_id
			changed = True

		company = DMX_COMPANY if frappe.db.exists("Company", DMX_COMPANY) else frappe.defaults.get_global_default("company")
		if company:
			target_limit = flt(self.requested_credit_limit)
			matched = None
			for row in cust.get("credit_limits") or []:
				if row.company == company:
					matched = row
					break
			if matched:
				if flt(matched.credit_limit) != target_limit:
					matched.credit_limit = target_limit
					changed = True
			else:
				cust.append(
					"credit_limits",
					{
						"company": company,
						"credit_limit": target_limit,
						"bypass_credit_limit_check": 0,
					},
				)
				changed = True

		if changed:
			cust.save(ignore_permissions=True)
