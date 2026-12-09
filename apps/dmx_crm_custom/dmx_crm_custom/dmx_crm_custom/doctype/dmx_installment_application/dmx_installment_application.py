import frappe
from frappe.model.document import Document
from frappe.utils import flt

CALC_FIELDS = ("order_value", "down_payment", "term_months", "interest_rate_monthly", "installment_plan")


class DMXInstallmentApplication(Document):
	def validate(self):
		order_val = flt(self.order_value)
		down_pay = flt(self.down_payment)
		if order_val <= 0:
			frappe.throw("Giá trị đơn hàng phải lớn hơn 0 VNĐ.")
		if down_pay < 0 or down_pay > order_val:
			frappe.throw("Tiền trả trước phải từ 0 đến không vượt quá Giá trị đơn hàng.")

		collection_fee = 0.0
		if self.installment_plan and frappe.db.exists("DMX Installment Plan", self.installment_plan):
			plan = frappe.db.get_value(
				"DMX Installment Plan",
				self.installment_plan,
				[
					"is_active",
					"min_order_value",
					"min_down_payment_pct",
					"collection_fee_monthly",
					"term_months",
					"interest_rate_monthly",
					"partner",
					"installment_type",
				],
				as_dict=True,
			)
			if plan:
				if not int(plan.is_active or 0):
					frappe.throw(f"Gói trả góp '{self.installment_plan}' hiện đã ngừng áp dụng.")
				if flt(plan.min_order_value) > 0 and order_val < flt(plan.min_order_value):
					frappe.throw(
						f"Giá trị đơn hàng ({order_val:,.0f} VNĐ) thấp hơn mức tối thiểu "
						f"({flt(plan.min_order_value):,.0f} VNĐ) của gói {self.installment_plan}."
					)
				min_dp_pct = flt(plan.min_down_payment_pct)
				if min_dp_pct > 0:
					min_dp = order_val * min_dp_pct / 100.0
					if down_pay + 1 < min_dp:
						frappe.throw(
							f"Tiền trả trước tối thiểu là {min_dp_pct:g}% ({min_dp:,.0f} VNĐ) cho gói {self.installment_plan}."
						)
				if not self.partner and plan.partner:
					self.partner = plan.partner
				if not self.installment_type and plan.installment_type:
					self.installment_type = plan.installment_type
				if not self.term_months and plan.term_months:
					self.term_months = plan.term_months
				if self.interest_rate_monthly is None and plan.interest_rate_monthly is not None:
					self.interest_rate_monthly = plan.interest_rate_monthly
				collection_fee = flt(plan.collection_fee_monthly)

		self.loan_amount = max(order_val - down_pay, 0)
		# Tính lại khi chưa có tiền góp hoặc khi sửa bất kỳ đầu vào nào của khoản vay
		stale = not flt(self.monthly_payment) or any(self.has_value_changed(f) for f in CALC_FIELDS)
		if self.term_months and self.term_months > 0 and stale:
			r = flt(self.interest_rate_monthly) / 100.0
			if r > 0:
				base_monthly = self.loan_amount * (1 + r * self.term_months) / self.term_months
			else:
				base_monthly = self.loan_amount / self.term_months
			self.monthly_payment = round(base_monthly + collection_fee, -3)