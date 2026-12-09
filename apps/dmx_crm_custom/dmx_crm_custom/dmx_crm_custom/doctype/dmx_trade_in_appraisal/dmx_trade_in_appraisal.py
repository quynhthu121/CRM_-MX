import frappe
from frappe.model.document import Document
from frappe.utils import flt

PRICE_FIELDS = ("base_price", "condition_factor", "refurbish_cost", "grade", "category")


class DMXTradeinAppraisal(Document):
	def validate(self):
		price_row = None
		if self.category and self.grade and self.grade != "Không thu":
			price_row = frappe.db.get_value(
				"DMX Trade-in Price Table",
				{"category": self.category, "grade": self.grade},
				["base_price", "condition_factor", "max_subsidy"],
				as_dict=True,
			)
			if price_row:
				if not flt(self.base_price) and flt(price_row.base_price) > 0:
					self.base_price = flt(price_row.base_price)
				if not flt(self.condition_factor) and flt(price_row.condition_factor) > 0:
					self.condition_factor = flt(price_row.condition_factor)
				if flt(price_row.max_subsidy) > 0 and flt(self.subsidy_amount) > flt(price_row.max_subsidy):
					frappe.throw(
						f"Mức trợ giá ({flt(self.subsidy_amount):,.0f} VNĐ) vượt quá trợ giá tối đa "
						f"({flt(price_row.max_subsidy):,.0f} VNĐ) theo bảng giá {self.category} - Hạng {self.grade}."
					)

		stale = not flt(self.trade_in_value) or any(self.has_value_changed(f) for f in PRICE_FIELDS)
		if self.grade == "Không thu":
			self.trade_in_value = 0
			self.adjusted_trade_in_value = 0
			self.subsidy_amount = 0
			self.voucher_amount = 0
		elif stale and flt(self.base_price) > 0:
			self.trade_in_value = max(flt(self.base_price) * flt(self.condition_factor or 1.0) - flt(self.refurbish_cost), 0)

		effective_trade_in = flt(self.adjusted_trade_in_value) if flt(self.adjusted_trade_in_value) > 0 else flt(self.trade_in_value)
		if flt(self.new_item_price) > 0:
			self.customer_pay_diff = max(
				flt(self.new_item_price) - effective_trade_in - flt(self.subsidy_amount) - flt(self.voucher_amount),
				0,
			)
		# Duyệt theo giá thu thực tế (kể cả giá điều chỉnh sau thu hồi), không chỉ giá sơ bộ
		if not (self.get("dmx_seed_batch") and int(self.requires_manager_approval or 0) == 1):
			self.requires_manager_approval = 1 if (effective_trade_in > 5_000_000 or flt(self.subsidy_amount) > 2_000_000) else 0

		if int(self.requires_manager_approval or 0) == 1 and self.status in ("Đã duyệt", "Hoàn tất"):
			if frappe.session.user != "Administrator" and not ({"System Manager", "Sales Manager"} & set(frappe.get_roles())):
				frappe.throw(
					"Phiếu thu cũ vượt ngưỡng (> 5 triệu thu cũ hoặc > 2 triệu trợ giá) cần Quản lý Kinh doanh (Sales Manager / System Manager) phê duyệt.",
					frappe.PermissionError,
				)