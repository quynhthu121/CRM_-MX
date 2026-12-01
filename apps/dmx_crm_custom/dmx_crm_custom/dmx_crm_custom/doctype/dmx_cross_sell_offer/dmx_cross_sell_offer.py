import frappe
from frappe.model.document import Document
from frappe.utils import add_days, getdate


class DMXCrosssellOffer(Document):
	def validate(self):
		if self.result == "Từ chối" and self.offered_at and not self.cooldown_until:
			self.cooldown_until = add_days(getdate(self.offered_at), 90)

		if self.customer and self.offered_at and self.is_new():
			offer_date = getdate(self.offered_at)
			blocked = frappe.db.get_value(
				"DMX Cross-sell Offer",
				{
					"customer": self.customer,
					"result": "Từ chối",
					"cooldown_until": [">=", offer_date],
					"name": ["!=", self.name or ""],
				},
				["name", "cooldown_until"],
				as_dict=True,
			)
			if blocked:
				frappe.throw(
					f"Khách hàng {self.customer} đang trong thời gian chặn đề xuất bán chéo đến ngày {blocked.cooldown_until} (theo {blocked.name})."
				)
