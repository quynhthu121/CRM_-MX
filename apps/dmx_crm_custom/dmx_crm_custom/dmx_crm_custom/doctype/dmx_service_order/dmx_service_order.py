# Copyright (c) 2026, Nhom CRM DMX UIT and contributors
# For license information, please see license.txt

import frappe
from frappe.model.document import Document
from frappe.utils import get_datetime, now_datetime

DONE = "Hoàn tất"
CLOSED = "Đã đóng yêu cầu"
BLOCKED = ("Kỹ thuật hết khung giờ",)
FINAL_ORDER_STATUS = ("Hoàn thành", "Đã đóng")


def next_order_code():
	"""ORD-<năm>-<số tăng dần>, bắt đầu từ 8801 giống đơn mẫu trong thiết kế."""
	prefix = f"ORD-{now_datetime().year}-"
	last = frappe.db.sql(
		"select max(cast(substring_index(name, '-', -1) as unsigned)) from `tabDMX Service Order` where name like %s",
		(prefix + "%",),
	)[0][0]
	return f"{prefix}{(last or 8800) + 1}"


class DMXServiceOrder(Document):
	def autoname(self):
		if not self.order_code:
			self.order_code = next_order_code()
		self.name = self.order_code

	def validate(self):
		self.service_type = "Đa chặng" if len(self.batches or []) > 1 else "Một chặng"
		self.compute_summary()

	# ------------------------------------------------------------------ tổng hợp tiến độ
	def compute_summary(self):
		batches = [b for b in (self.batches or []) if b.batch_status != CLOSED]
		self.total_count = len(batches)
		self.done_count = len([b for b in batches if b.batch_status == DONE])

		# lịch hẹn gần nhất của các đợt còn mở; nếu đã xong hết thì lấy thời điểm hoàn tất mới nhất
		open_b = [b for b in batches if b.batch_status != DONE]
		times = [get_datetime(b.confirmed_at or b.requested_at) for b in open_b if (b.confirmed_at or b.requested_at)]
		if not times:
			times = [get_datetime(b.handover_at or b.confirmed_at or b.requested_at) for b in batches
					 if (b.handover_at or b.confirmed_at or b.requested_at)]
			self.nearest_at = max(times) if times else None
		else:
			self.nearest_at = min(times)

		self.todo_text, self.todo_level = self.compute_todo(open_b)

		if self.status not in FINAL_ORDER_STATUS:
			if self.total_count and self.done_count == self.total_count:
				self.status = "Chờ đối soát"
			elif not self.total_count and (self.batches or []):
				self.status = "Đã đóng"
			elif self.status == "Chờ đối soát":
				self.status = "Đang xử lý"

	@staticmethod
	def compute_todo(open_batches):
		if not open_batches:
			return "Không (Đã hoàn tất toàn bộ)", "ok"
		b = open_batches[0]
		for cand in open_batches:  # ưu tiên đợt đang bị vướng
			if cand.batch_status in BLOCKED:
				b = cand
				break
		st = b.batch_status
		if st in BLOCKED:
			return f"{b.next_owner or 'Kinh doanh'} cần đề xuất lịch mới", "danger"
		if st in ("Chờ chuẩn bị hàng", "Đang chuẩn bị"):
			return "Chờ Kho chuẩn bị hàng", "info"
		if st == "Sẵn sàng để nhận":
			return "Chờ khách đến nhận hàng", "info"
		if st == "Chờ chốt lịch":
			return "Chờ chốt lịch với khách", "warn"
		if st == "Đang điều phối":
			return f"Đang điều phối {b.assignee or ''}".strip(), "warn"
		if st == "Đã chốt lịch · Chờ phân công":
			return "Chờ phân công giao nhận & lắp đặt", "warn"
		if st == "Đã phân công":
			return "Đã phân công · chờ thực hiện", "info"
		return st, "info"
