import frappe
from frappe.model.document import Document
from frappe.utils import add_days, getdate


class DMXCrosssellOffer(Document):
	def validate(self):
		if self.rule and frappe.db.exists("DMX Cross-sell Rule", self.rule):
			rule_row = frappe.db.get_value(
				"DMX Cross-sell Rule",
				self.rule,
				["is_active", "offer_window_days"],
				as_dict=True,
			)
			if rule_row:
				if not int(rule_row.is_active or 0):
					frappe.throw(f"Quy tắc bán chéo '{self.rule}' hiện đã ngừng áp dụng.")
				if self.offered_at and not self.window_expiry_date and int(rule_row.offer_window_days or 0) > 0:
					self.window_expiry_date = add_days(getdate(self.offered_at), int(rule_row.offer_window_days))

		if self.result == "Từ chối" and self.offered_at and not self.cooldown_until:
			self.cooldown_until = add_days(getdate(self.offered_at), 90)

		if self.customer and self.offered_at and self.is_new():
			offer_date = getdate(self.offered_at)
			blocked = frappe.db.sql(
				"""
				SELECT name, cooldown_until
				FROM `tabDMX Cross-sell Offer`
				WHERE customer = %(customer)s
				  AND result = 'Từ chối'
				  AND DATE(offered_at) <= %(offer_date)s
				  AND cooldown_until >= %(offer_date)s
				  AND name != %(name)s
				ORDER BY cooldown_until DESC
				LIMIT 1
				""",
				{"customer": self.customer, "offer_date": offer_date, "name": self.name or ""},
				as_dict=True,
			)
			if blocked:
				frappe.throw(
					f"Khách hàng {self.customer} đang trong thời gian chặn đề xuất bán chéo đến ngày {blocked[0].cooldown_until} (theo {blocked[0].name})."
				)
