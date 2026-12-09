# Copyright (c) 2026, Nhom CRM DMX UIT and contributors
# For license information, please see license.txt

from frappe.model.document import Document
from frappe.utils import cint, now_datetime


class DMXServiceSurvey(Document):
	def before_save(self):
		if not self.report_no and self.order:
			no = self.order.split("-")[-1].zfill(5)
			batch = cint(self.batch_no or 1)
			self.report_no = f"BB-{now_datetime().year}/{no}-D{batch}-KS"
