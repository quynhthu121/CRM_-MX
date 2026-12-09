# Copyright (c) 2026, Nhom CRM DMX UIT and contributors
# For license information, please see license.txt
"""API whitelisted cho giao diện "Điều phối đơn dịch vụ" (Frappe Desk Page `dmx-dispatch`).

Mọi hàm đọc/ghi dữ liệu thật từ DocType của site dmx.localhost:
- CRM Lead / CRM Deal / CRM Deal Status / Sales Order  (tổng quan KPI)
- DMX Service Order (+ DMX Service Batch, DMX Service Log), DMX Service Resource, DMX Service Survey
"""

import json

import frappe
from frappe import _
from frappe.utils import add_days, add_to_date, cint, flt, get_datetime, getdate, now_datetime, nowdate

ALLOWED_ROLES = {"System Manager", "Sales Manager", "Sales Master Manager", "Sales User", "Support Team"}
TARGET_REVENUE = 8_000_000_000  # chỉ tiêu 8 tỷ đồng / năm của đội bán hàng TP.HCM
DEAL_STAGES = ["Tiếp nhận nhu cầu", "Tư vấn sản phẩm", "Gửi báo giá", "Chốt đơn & Giao lắp", "Hoàn tất", "Thất bại"]
SLOTS = [("09:00", "11:00"), ("14:00", "16:00")]

DONE = "Hoàn tất"
CLOSED = "Đã đóng yêu cầu"
ORDER = "DMX Service Order"


# --------------------------------------------------------------------------- tiện ích
def _check():
	if not (set(frappe.get_roles()) & ALLOWED_ROLES):
		frappe.throw(_("Bạn không có quyền sử dụng chức năng Điều phối đơn dịch vụ."), frappe.PermissionError)


def _full_name(user=None):
	user = user or frappe.session.user
	return frappe.db.get_value("User", user, "full_name") or user


def _dt(value):
	return get_datetime(value) if value else None


def _fmt_dt(value):
	d = _dt(value)
	return d.strftime("%d/%m/%Y %H:%M") if d else ""


def _fmt_slot(start, end):
	s, e = _dt(start), _dt(end)
	if not s:
		return ""
	return f"{s.strftime('%d/%m/%Y')} ({s.strftime('%H:%M')} - {e.strftime('%H:%M') if e else ''})"


def _load(name, for_update=False):
	_check()
	if not frappe.db.exists(ORDER, name):
		frappe.throw(_("Không tìm thấy đơn điều phối {0}").format(name))
	return frappe.get_doc(ORDER, name)


def _batch(doc, idx):
	idx = cint(idx)
	for b in doc.batches:
		if b.idx == idx:
			return b
	frappe.throw(_("Không tìm thấy đợt {0} của đơn {1}").format(idx, doc.name))


def _log(doc, kind, content, batch_no=None, channel=None, outcome=None):
	doc.append("logs", {
		"log_at": now_datetime(), "kind": kind, "content": content, "batch_no": batch_no,
		"channel": channel, "outcome": outcome, "by_user": _full_name(),
	})


def _serialize(doc, with_logs=False):
	d = {
		"name": doc.name, "order_code": doc.order_code, "customer_name": doc.customer_name, "phone": doc.phone,
		"email": doc.email, "store": doc.store, "store_code": doc.store_code, "address": doc.address,
		"creator_name": doc.creator_name, "status": doc.status, "service_type": doc.service_type,
		"done_count": doc.done_count, "total_count": doc.total_count, "nearest_at": str(doc.nearest_at or ""),
		"todo_text": doc.todo_text, "todo_level": doc.todo_level, "completed_on": str(doc.completed_on or ""),
		"reconcile_note": doc.reconcile_note, "aftersales_status": doc.aftersales_status,
		"aftersales_owner": doc.aftersales_owner, "warranty_note": doc.warranty_note,
		"batches": [],
	}
	for b in doc.batches:
		d["batches"].append({
			k: (str(b.get(k)) if b.get(k) is not None and k.endswith(("_at", "_end", "_start")) else b.get(k))
			for k in ("idx", "batch_type", "items_desc", "batch_status", "requested_at", "confirmed_at", "confirmed_end",
					  "proposed_slot", "proposed_start", "proposed_end", "department", "assignee", "blocker_dept", "blocker_reason", "next_owner",
					  "store_check", "store_note", "transport_note", "tech_note", "assign_store", "assign_transport",
					  "assign_tech", "ready_at", "handover_at", "handover_doc", "result_note")
		})
	if with_logs:
		d["logs"] = [{
			"log_at": str(x.log_at or ""), "kind": x.kind, "batch_no": x.batch_no, "channel": x.channel,
			"outcome": x.outcome, "content": x.content, "by_user": x.by_user,
		} for x in sorted(doc.logs, key=lambda r: str(r.log_at or ""), reverse=True)]
	return d


# --------------------------------------------------------------------------- 1. TỔNG QUAN CRM
@frappe.whitelist()
def get_crm_overview():
	"""Tổng Lead, Deal theo giai đoạn, doanh thu thực tế so với chỉ tiêu 8 tỷ, theo nhân viên."""
	_check()
	deal_meta = frappe.get_meta("CRM Deal")
	value_field = next((f for f in ("deal_value", "expected_deal_value") if deal_meta.has_field(f)), None)

	# --- Lead
	leads_total = frappe.db.count("CRM Lead")
	leads_by_status = frappe.get_all(
		"CRM Lead", fields=["status", "count(name) as total"], group_by="status", order_by="total desc"
	)

	# --- Deal theo giai đoạn (giữ đúng thứ tự pipeline của DMX, bổ sung giai đoạn lạ nếu có)
	fields = ["status", "count(name) as total"]
	if value_field:
		fields.append(f"sum({value_field}) as value")
	rows = {r.status: r for r in frappe.get_all("CRM Deal", fields=fields, group_by="status")}
	colors = {}
	try:
		colors = {r.name: r.color for r in frappe.get_all("CRM Deal Status", fields=["name", "color"])}
	except Exception:
		pass
	order = DEAL_STAGES + [s for s in rows if s not in DEAL_STAGES]
	stages = [{
		"status": s, "total": cint(rows[s].total) if s in rows else 0,
		"value": flt(rows[s].get("value")) if s in rows else 0, "color": colors.get(s),
	} for s in order]

	# --- Doanh thu thực tế so với chỉ tiêu (ưu tiên Sales Order đã duyệt; fallback năm 2026 nếu năm hiện tại chưa có SO)
	year = getdate(nowdate()).year
	orders_count = frappe.db.count("Sales Order", {"docstatus": 1, "transaction_date": ["between", [f"{year}-01-01", f"{year}-12-31"]]})
	if not orders_count and year != 2026 and frappe.db.count("Sales Order", {"docstatus": 1, "transaction_date": ["between", ["2026-01-01", "2026-12-31"]]}):
		year = 2026
		orders_count = frappe.db.count("Sales Order", {"docstatus": 1, "transaction_date": ["between", ["2026-01-01", "2026-12-31"]]})
	revenue = flt(frappe.db.sql(
		"""select coalesce(sum(base_grand_total), 0) from `tabSales Order`
		   where docstatus = 1 and status != 'Cancelled' and year(transaction_date) = %s""",
		(year,),
	)[0][0])
	revenue_source = "Sales Order đã duyệt"
	if not revenue:
		revenue = flt(rows["Hoàn tất"].get("value")) if value_field and "Hoàn tất" in rows else 0
		revenue_source = "CRM Deal giai đoạn Hoàn tất"
	quotations = frappe.db.count("Quotation", {"docstatus": ["<", 2], "transaction_date": ["between", [f"{year}-01-01", f"{year}-12-31"]]})
	target = _get_target(year)

	# --- Theo nhân viên phụ trách (gop theo ten hien thi de tranh trung dong neu doi email)
	owners = frappe.get_all(
		"CRM Deal", fields=["deal_owner", "status", "count(name) as total"], group_by="deal_owner, status"
	)
	by_user = {}
	for r in owners:
		disp_name = _full_name(r.deal_owner) if r.deal_owner else "Chưa giao"
		e = by_user.setdefault(disp_name, {"user": r.deal_owner or "—", "name": disp_name, "total": 0, "won": 0, "lost": 0})
		e["total"] += cint(r.total)
		if r.status == "Hoàn tất":
			e["won"] += cint(r.total)
		if r.status == "Thất bại":
			e["lost"] += cint(r.total)

	won = cint(rows["Hoàn tất"].total) if "Hoàn tất" in rows else 0
	return {
		"leads_total": leads_total,
		"leads_by_status": [{"status": "Đủ điều kiện" if r.status == "Qualified" else (r.status or "Chưa phân loại"), "total": cint(r.total)} for r in leads_by_status],
		"deals_total": sum(s["total"] for s in stages),
		"deals_won": won,
		"stages": stages,
		"revenue": revenue,
		"revenue_source": revenue_source,
		"target": target,
		"revenue_percent": round(revenue * 100 / target, 1) if target else 0,
		"sales_orders": orders_count,
		"quotations": quotations,
		"year": year,
		"owners": sorted(by_user.values(), key=lambda x: -x["total"]),
		"dispatch": get_dispatch_stats(),
	}


def _get_target(year):
	"""Chỉ tiêu năm = tổng Target Detail của Sales Person thuộc Đội Bán Hàng TP.HCM; mặc định 8 tỷ."""
	try:
		total = frappe.db.sql(
			"""select coalesce(sum(td.target_amount), 0) from `tabTarget Detail` td
			   join `tabSales Person` sp on sp.name = td.parent
			   where td.parenttype = 'Sales Person' and td.fiscal_year = %s and sp.parent_sales_person like %s""",
			(str(year), "%TP.HCM%"),
		)[0][0]
		return flt(total) or TARGET_REVENUE
	except Exception:
		return TARGET_REVENUE


def get_dispatch_stats():
	rows = frappe.get_all(ORDER, fields=["status", "todo_level", "count(name) as total"], group_by="status, todo_level")
	s = {"total": 0, "open": 0, "blocked": 0, "waiting_reconcile": 0, "done": 0}
	for r in rows:
		n = cint(r.total)
		s["total"] += n
		if r.status in ("Hoàn thành",):
			s["done"] += n
		elif r.status == "Chờ đối soát":
			s["waiting_reconcile"] += n
		elif r.status != "Đã đóng":
			s["open"] += n
			if r.todo_level == "danger":
				s["blocked"] += n
	return s


# --------------------------------------------------------------------------- 2. DANH SÁCH / CHI TIẾT
@frappe.whitelist()
def get_filter_options():
	_check()
	stores = frappe.get_all(ORDER, pluck="store", distinct=True, order_by="store asc")
	return {
		"stores": [s for s in stores if s],
		"order_statuses": ["Đang mở", "Chờ đối soát", "Chờ điều phối", "Đang xử lý", "Đã chốt lịch", "Hoàn thành"],
		"service_types": ["Nhận tại cửa hàng", "Chỉ giao tận nơi", "Giao kèm lắp", "Chỉ dịch vụ tại nhà"],
		"batch_statuses": [
			"Chờ chuẩn bị hàng", "Đang chuẩn bị", "Sẵn sàng để nhận", "Chờ chốt lịch",
			"Kỹ thuật hết khung giờ", "Đang điều phối", "Đã chốt lịch · Chờ phân công",
			"Đã phân công", "Hoàn tất", "Đã đóng yêu cầu",
		],
		"stats": get_dispatch_stats(),
	}


@frappe.whitelist()
def get_orders(search=None, store=None, date_range=None, service_type=None, batch_status=None,
			   order_status=None, page_length=20, start=0):
	"""Danh sách đơn điều phối kèm các đợt phục vụ, ưu tiên đơn đang mở / vướng lịch lên đầu trang 1."""
	_check()
	conds, params = ["1=1"], {}
	if store:
		conds.append("o.store = %(store)s")
		params["store"] = store
	if order_status == "Đang mở":
		conds.append("o.status NOT IN ('Hoàn thành', 'Đã đóng')")
	elif order_status:
		conds.append("o.status = %(ost)s")
		params["ost"] = order_status
	if search:
		conds.append("(o.order_code LIKE %(q)s OR o.customer_name LIKE %(q)s OR o.phone LIKE %(q)s)")
		params["q"] = f"%{search.strip()}%"
	if service_type:
		conds.append("EXISTS (SELECT 1 FROM `tabDMX Service Batch` b WHERE b.parent = o.name AND b.batch_type = %(st)s)")
		params["st"] = service_type
	if batch_status:
		conds.append("EXISTS (SELECT 1 FROM `tabDMX Service Batch` b WHERE b.parent = o.name AND b.batch_status = %(bs)s)")
		params["bs"] = batch_status
	if date_range == "Hôm nay":
		conds.append("o.nearest_at IS NOT NULL AND DATE(o.nearest_at) = %(d0)s")
		params["d0"] = getdate(nowdate())
	elif date_range == "Quá hạn":
		conds.append("o.nearest_at IS NOT NULL AND DATE(o.nearest_at) < %(d0)s AND o.status NOT IN ('Hoàn thành', 'Đã đóng')")
		params["d0"] = getdate(nowdate())
	elif date_range == "7 ngày tới":
		conds.append("o.nearest_at IS NOT NULL AND DATE(o.nearest_at) BETWEEN %(d0)s AND %(d1)s")
		params["d0"], params["d1"] = getdate(nowdate()), getdate(add_days(nowdate(), 7))
	names = frappe.db.sql_list(
		f"""SELECT o.name FROM `tab{ORDER}` o
		    WHERE {' AND '.join(conds)}
		    ORDER BY CASE
		        WHEN o.status IN ('Hoàn thành', 'Đã đóng') THEN 2
		        WHEN o.todo_level = 'danger' THEN 0
		        ELSE 1
		    END ASC, o.nearest_at IS NULL ASC, o.nearest_at ASC, o.order_code DESC""",
		params,
	)

	total = len(names)
	start, page_length = cint(start), cint(page_length) or 20
	return {"total": total, "rows": [_serialize(frappe.get_doc(ORDER, n)) for n in names[start:start + page_length]]}

@frappe.whitelist()
def get_order(name):
	doc = _load(name)
	data = _serialize(doc, with_logs=True)
	data["feasibility"] = {b.idx: get_feasibility(doc, b) for b in doc.batches if b.batch_status not in (DONE, CLOSED)}
	return data


@frappe.whitelist()
def get_sibling_orders(name):
	"""Các đơn khác của cùng khách (dùng cho thanh chuyển đơn mẫu ở trang chi tiết)."""
	doc = _load(name)
	rows = frappe.get_all(ORDER, filters={"phone": doc.phone}, fields=["name", "service_type", "status"], order_by="name asc")
	return rows


@frappe.whitelist()
def create_order(customer_name, phone, store, items_desc, batch_type="Nhận tại cửa hàng", requested_at=None,
				 address=None, email=None, store_code=None):
	"""Tạo đơn điều phối mới (1 đợt) từ form 'Tạo đơn mới'."""
	_check()
	if not (customer_name and phone and store and items_desc):
		frappe.throw(_("Vui lòng nhập đủ Khách hàng, Số điện thoại, Cửa hàng và Thiết bị / Sản phẩm."))
	doc = frappe.get_doc({
		"doctype": ORDER, "customer_name": customer_name.strip(), "phone": phone.strip(), "email": email,
		"store": store, "store_code": store_code, "address": address, "creator_name": _full_name(),
		"status": "Chờ điều phối",
		"batches": [{
			"batch_type": batch_type, "items_desc": items_desc, "requested_at": requested_at or None,
			"batch_status": "Chờ chuẩn bị hàng" if batch_type == "Nhận tại cửa hàng" else "Chờ chốt lịch",
			"department": "Vận hành cửa hàng / Kho" if batch_type == "Nhận tại cửa hàng" else "Giao nhận",
		}],
	})
	_log(doc, "Hệ thống", f"{_full_name()} tạo đơn điều phối mới", 1)
	doc.insert()
	return {"name": doc.name, "message": _("Đã tạo đơn {0}").format(doc.name)}


# --------------------------------------------------------------------------- 3. KHẢ NĂNG ĐÁP ỨNG 3 BÊN
def _capacity_ok(department, start, end, exclude_order=None):
	"""Còn trống nếu số đợt đã phân công trùng khung giờ < tổng 'Số ca đồng thời' của nguồn lực đang hoạt động."""
	col = {"Giao nhận": "assign_transport", "Kỹ thuật giao lắp & dịch vụ": "assign_tech"}[department]
	cap = frappe.db.sql(
		"select coalesce(sum(capacity), 0) from `tabDMX Service Resource` where department = %s and is_active = 1",
		(department,),
	)[0][0]
	if not cap:  # chưa khai báo nguồn lực => không chặn
		return True, 0, 0
	busy = frappe.db.sql(
		f"""select count(*) from `tabDMX Service Batch` b
		    where b.parenttype = %s and b.batch_status = 'Đã phân công' and ifnull(b.{col}, '') != ''
		      and b.confirmed_at < %s and b.confirmed_end > %s and b.parent != %s""",
		(ORDER, end, start, exclude_order or ""),
	)[0][0]
	return cint(busy) < cint(cap), cint(busy), cint(cap)


def get_feasibility(doc, b):
	start = _dt(b.confirmed_at or b.requested_at)
	rows = []
	rows.append({
		"dept": "Vận hành cửa hàng / Kho", "icon": "store", "check": "Hàng và điểm bàn giao",
		"result": b.store_check or "Chưa kiểm tra", "ok": b.store_check == "Có hàng",
		"note": b.store_note or (f"Hàng tại {doc.store}" if b.store_check == "Có hàng" else "Chờ kho xác nhận tồn"),
	})
	for dept, icon, check, label_ok, label_bad in (
		("Giao nhận", "truck", "Tuyến và khung giờ giao", "Có thể giao trong khung giờ yêu cầu", "Hết xe trong khung giờ yêu cầu"),
		("Kỹ thuật giao lắp & dịch vụ", "wrench", "Lịch kỹ thuật và vật tư", "Đủ kỹ thuật viên", "Hết khung giờ kỹ thuật"),
	):
		if b.batch_type in ("Nhận tại cửa hàng",) or (b.batch_type == "Chỉ giao tận nơi" and dept.startswith("Kỹ thuật")) \
				or (b.batch_type == "Chỉ dịch vụ tại nhà" and dept == "Giao nhận"):
			continue
		if start:
			ok, busy, cap = _capacity_ok(dept, start, _dt(b.confirmed_end) or add_to_date(start, hours=2), doc.name)
		else:
			ok, busy, cap = True, 0, 0
		bd = (b.blocker_dept or "").lower()
		dl = dept.lower()
		is_blocked_dept = (
			("kỹ thuật" in bd and "kỹ thuật" in dl)
			or ("giao nhận" in bd and "giao nhận" in dl)
			or ("kho" in bd and "kho" in dl)
			or (not bd and "kỹ thuật" in dl and b.batch_status == "Kỹ thuật hết khung giờ")
		)
		if b.batch_status == "Kỹ thuật hết khung giờ" and is_blocked_dept:
			ok = False
		note = b.transport_note if dept == "Giao nhận" else b.tech_note
		if not ok and b.blocker_reason and is_blocked_dept:
			note = b.blocker_reason
		rows.append({
			"dept": dept, "icon": icon, "check": check, "ok": ok,
			"result": label_ok if ok else label_bad,
			"note": note or (f"{busy}/{cap} ca đã chốt trong khung giờ này" if cap else "Chưa khai báo nguồn lực"),
		})
	return {"rows": rows, "updated_at": str(now_datetime())}


@frappe.whitelist()
def get_slot_suggestions(name, batch_idx):
	"""Các khung giờ thay thế (7 ngày tới) kèm khả năng đáp ứng Giao nhận / Kỹ thuật."""
	doc = _load(name)
	b = _batch(doc, batch_idx)
	base = getdate(b.requested_at) if b.requested_at else getdate(nowdate())
	base = max(base, getdate(nowdate()))
	out = []
	for i in range(0, 8):
		day = getdate(add_days(base, i))
		for s, e in SLOTS:
			start, end = get_datetime(f"{day} {s}:00"), get_datetime(f"{day} {e}:00")
			t_ok, t_busy, t_cap = _capacity_ok("Giao nhận", start, end, doc.name)
			k_ok, k_busy, k_cap = _capacity_ok("Kỹ thuật giao lắp & dịch vụ", start, end, doc.name)
			need_tech = b.batch_type in ("Giao kèm lắp", "Chỉ dịch vụ tại nhà")
			need_trans = b.batch_type in ("Giao kèm lắp", "Chỉ giao tận nơi")
			ok = (t_ok or not need_trans) and (k_ok or not need_tech)
			if ok:
				out.append({
					"date": str(day), "start": f"{day} {s}:00", "end": f"{day} {e}:00", "label_time": f"{s} – {e}",
					"transport": f"Giao nhận: {'Sẵn sàng' if t_ok else 'Kín lịch'}" + (f" ({t_busy}/{t_cap})" if t_cap else ""),
					"tech": f"Kỹ thuật: {'Sẵn sàng' if k_ok else 'Kín lịch'}" + (f" ({k_busy}/{k_cap})" if k_cap else ""),
					"transport_ok": t_ok, "tech_ok": k_ok,
				})
		if len(out) >= 6:
			break
	return {"batch": {"idx": b.idx, "items_desc": b.items_desc, "requested_at": str(b.requested_at or ""),
					  "proposed_slot": b.proposed_slot, "batch_status": b.batch_status,
					  "blocker_reason": b.blocker_reason},
			"slots": out[:6]}


# --------------------------------------------------------------------------- 4. ĐỀ XUẤT / PHẢN HỒI LỊCH
@frappe.whitelist()
def report_blocked(name, batch_idx, department, reason):
	"""Bộ phận báo vướng lịch → đơn chuyển sang 'Kỹ thuật hết khung giờ', chờ Kinh doanh đề xuất lịch mới."""
	doc = _load(name)
	b = _batch(doc, batch_idx)
	b.batch_status = "Kỹ thuật hết khung giờ"
	b.blocker_dept, b.blocker_reason, b.next_owner = department, reason, "Kinh doanh"
	doc.status = "Đang xử lý"
	_log(doc, "Hệ thống", f"{department} báo vướng lịch đợt {b.idx}: {reason}", b.idx)
	doc.save()
	return _serialize(doc)


@frappe.whitelist()
def propose_schedule(name, batch_idx, start, end, message=None, channel="Zalo ZNS / SMS"):
	doc = _load(name)
	b = _batch(doc, batch_idx)
	if not start or not end:
		frappe.throw(_("Vui lòng chọn một khung giờ đề xuất."))
	if get_datetime(end) <= get_datetime(start):
		frappe.throw(_("Thời gian kết thúc phải lớn hơn thời gian bắt đầu."))
	b.proposed_slot = _fmt_slot(start, end)
	b.confirmed_at, b.confirmed_end = None, None
	b.batch_status = "Chờ chốt lịch"
	b.next_owner = "Khách hàng"
	b.proposed_start, b.proposed_end = start, end
	_log(doc, "Đề xuất lịch", (message or "").strip() or f"Đề xuất khung giờ {b.proposed_slot}", b.idx, channel,
		 f"Đã gửi {doc.phone}")
	doc.save()
	return _serialize(doc)


@frappe.whitelist()
def respond_schedule(name, batch_idx, result, reason=None, action=None):
	"""Ghi nhận phản hồi của khách: 'agree' | 'refuse' | 'pending'."""
	doc = _load(name)
	b = _batch(doc, batch_idx)
	if result == "agree":
		start, end = b.proposed_start, b.proposed_end
		if not start or not end:
			frappe.throw(_("Chưa có phương án nào được gửi cho khách ở đợt này."))
		b.confirmed_at, b.confirmed_end = start, end
		b.batch_status = "Đã chốt lịch · Chờ phân công"
		b.blocker_reason, b.blocker_dept, b.next_owner = None, None, "Giao nhận / Kỹ thuật"
		b.proposed_start = b.proposed_end = None
		if doc.status not in ("Hoàn thành", "Đã đóng"):
			doc.status = "Đã chốt lịch"
		_log(doc, "Phản hồi khách", f"Khách đồng ý, đã chốt lịch {_fmt_slot(start, end)}", b.idx, outcome="Khách đồng ý")
	elif result == "refuse":
		if not (reason or "").strip() or not (action or "").strip():
			frappe.throw(_("Vui lòng nhập Lý do từ chối và Hướng xử lý."))
		b.batch_status = CLOSED
		b.result_note = f"Khách từ chối: {reason.strip()} → {action.strip()}"
		b.confirmed_at = b.confirmed_end = None
		_log(doc, "Phản hồi khách", b.result_note, b.idx, outcome="Khách từ chối")
	else:
		b.batch_status = "Chờ chốt lịch"
		_log(doc, "Phản hồi khách", "Khách chưa phản hồi – chờ xác nhận lại", b.idx, outcome="Chờ xác nhận lại")
	doc.save()
	return _serialize(doc)


# --------------------------------------------------------------------------- 5. PHÂN CÔNG
@frappe.whitelist()
def get_resources():
	_check()
	rows = frappe.get_all(
		"DMX Service Resource", filters={"is_active": 1},
		fields=["name", "department", "store", "detail", "phone", "shift_note"], order_by="department asc, name asc",
	)
	groups = {}
	for r in rows:
		groups.setdefault(r.department, []).append(r)
	return groups


@frappe.whitelist()
def save_assignment(name, batch_idx, assign_store=None, assign_transport=None, assign_tech=None):
	doc = _load(name)
	b = _batch(doc, batch_idx)
	if b.batch_status not in ("Đã chốt lịch · Chờ phân công", "Đã phân công", "Đang điều phối"):
		frappe.throw(_("Chỉ phân công được khi đợt đã chốt lịch với khách."))
	needs = {"Nhận tại cửa hàng": ("store",), "Chỉ giao tận nơi": ("store", "transport"),
			 "Giao kèm lắp": ("store", "transport", "tech"), "Chỉ dịch vụ tại nhà": ("tech",)}[b.batch_type]
	vals = {"store": assign_store, "transport": assign_transport, "tech": assign_tech}
	for k in needs:
		if not vals[k]:
			frappe.throw(_("Vui lòng chọn đầy đủ người / đội phụ trách cho các công đoạn bắt buộc."))
	start = _dt(b.confirmed_at)
	if start:
		end = _dt(b.confirmed_end) or add_to_date(start, hours=2)
		for col, res_name in (
			("assign_store", vals["store"] if "store" in needs else None),
			("assign_transport", vals["transport"] if "transport" in needs else None),
			("assign_tech", vals["tech"] if "tech" in needs else None),
		):
			if not res_name:
				continue
			cap = cint(frappe.db.get_value("DMX Service Resource", res_name, "capacity") or 1)
			busy = frappe.db.sql(
				f"""SELECT COUNT(*) FROM `tabDMX Service Batch` b
				    WHERE b.parenttype = %s
				      AND b.batch_status = 'Đã phân công'
				      AND b.{col} = %s
				      AND b.confirmed_at < %s
				      AND COALESCE(b.confirmed_end, DATE_ADD(b.confirmed_at, INTERVAL 2 HOUR)) > %s
				      AND NOT (b.parent = %s AND b.idx = %s)""",
				(ORDER, res_name, end, start, doc.name, b.idx),
			)[0][0]
			if cint(busy) >= max(cap, 1):
				frappe.throw(
					_("Nguồn lực '{0}' đã được phân công kín lịch trong khung giờ {1} ({2}/{3} ca).").format(
						res_name, _fmt_slot(start, end), cint(busy), max(cap, 1)
					)
				)
	b.assign_store, b.assign_transport, b.assign_tech = (vals["store"] if "store" in needs else None,
														 vals["transport"] if "transport" in needs else None,
														 vals["tech"] if "tech" in needs else None)
	b.assignee = " → ".join(x for x in (b.assign_store, b.assign_transport, b.assign_tech) if x)
	b.batch_status = "Đã phân công"
	b.next_owner = "Kho bàn giao" if "store" in needs else "Kỹ thuật thực hiện"
	doc.status = "Đang xử lý"
	_log(doc, "Hệ thống", f"Phân công đợt {b.idx}: {b.assignee}", b.idx)
	doc.save()
	return _serialize(doc)


# --------------------------------------------------------------------------- 6. NHẬN HÀNG / BÀN GIAO
@frappe.whitelist()
def confirm_ready(name, batch_idx):
	"""Bước 1 – Kho xác nhận đã chuẩn bị đủ hàng."""
	doc = _load(name)
	b = _batch(doc, batch_idx)
	b.batch_status = "Sẵn sàng để nhận" if b.batch_type == "Nhận tại cửa hàng" else "Đã phân công"
	b.ready_at = now_datetime()
	b.store_check = "Có hàng"
	_log(doc, "Bàn giao", f"Kho xác nhận đã chuẩn bị hàng cho đợt {b.idx}", b.idx)
	doc.save()
	return _serialize(doc)


@frappe.whitelist()
def save_handover(name, batch_idx, handover_at=None, note=None):
	"""Bước 2 – ghi nhận khách đã nhận hàng / kỹ thuật hoàn tất → đợt 'Hoàn tất'."""
	doc = _load(name)
	b = _batch(doc, batch_idx)
	if b.batch_type == "Nhận tại cửa hàng" and not b.ready_at:
		frappe.throw(_("Kho chưa xác nhận sẵn sàng (Bước 1)."))
	b.handover_at = handover_at or now_datetime()
	b.result_note = (note or "").strip()
	b.handover_doc = b.handover_doc or f"BG-SHOP-{doc.order_code.split('-')[-1]}-D{b.idx}"
	b.batch_status = DONE
	b.next_owner = None
	_log(doc, "Bàn giao", f"Hoàn tất đợt {b.idx} – biên bản {b.handover_doc}. {b.result_note}", b.idx)
	doc.save()
	return _serialize(doc)


# --------------------------------------------------------------------------- 7. ĐỐI SOÁT & SAU BÁN
@frappe.whitelist()
def complete_order(name, note=None):
	doc = _load(name)
	if doc.status != "Chờ đối soát":
		frappe.throw(_("Chỉ hoàn thành được đơn khi tất cả các đợt đã hoàn tất (hiện: {0}/{1}).")
					 .format(doc.done_count, doc.total_count))
	doc.status = "Hoàn thành"
	doc.completed_on = now_datetime()
	doc.reconcile_note = (note or "").strip()
	doc.aftersales_status = "Chờ CSKH tiếp nhận"
	_log(doc, "Đối soát", f"Đối soát & hoàn thành đơn. {doc.reconcile_note}")
	doc.save()
	return _serialize(doc, with_logs=True)


@frappe.whitelist()
def accept_aftersales(name):
	doc = _load(name)
	if doc.status != "Hoàn thành":
		frappe.throw(_("Đơn chưa hoàn thành nên chưa chuyển CSKH."))
	doc.aftersales_status = "CSKH đã tiếp nhận"
	doc.aftersales_owner = _full_name()
	_log(doc, "Liên hệ CSKH", f"{_full_name()} tiếp nhận hồ sơ bàn giao")
	doc.save()
	return _serialize(doc, with_logs=True)


@frappe.whitelist()
def log_contact(name, contacted_at=None, channel=None, outcome=None, support_request=None, note=None):
	doc = _load(name)
	if doc.aftersales_status in (None, "", "Chờ CSKH tiếp nhận"):
		frappe.throw(_("Hãy bấm 'Tiếp nhận bàn giao' trước khi ghi nhận liên hệ."))
	if not (channel and outcome):
		frappe.throw(_("Vui lòng chọn Kênh liên hệ và Kết quả."))
	if outcome == "Khách yêu cầu hỗ trợ phát sinh":
		if not (support_request or "").strip():
			frappe.throw(_("Vui lòng nhập nội dung yêu cầu hỗ trợ."))
		doc.aftersales_status = "Có yêu cầu hỗ trợ"
		frappe.get_doc({
			"doctype": "ToDo", "allocated_to": frappe.session.user, "reference_type": ORDER, "reference_name": doc.name,
			"description": f"[Sau bán {doc.name}] {doc.customer_name} ({doc.phone}): {support_request.strip()}",
			"date": nowdate(), "priority": "High",
		}).insert(ignore_permissions=True)
	elif outcome.startswith("Khách xác nhận"):
		doc.aftersales_status = "Đã chăm sóc xong"
	text = " – ".join(x for x in ((support_request or "").strip(), (note or "").strip()) if x)
	doc.append("logs", {"log_at": contacted_at or now_datetime(), "kind": "Liên hệ CSKH", "channel": channel,
						"outcome": outcome, "content": text, "by_user": _full_name()})
	doc.save()
	return _serialize(doc, with_logs=True)


# --------------------------------------------------------------------------- 8. KHẢO SÁT HIỆN TRƯỜNG
@frappe.whitelist()
def get_survey(name, batch_idx=1):
	doc = _load(name)
	existing = frappe.db.get_value("DMX Service Survey", {"order": name, "batch_no": cint(batch_idx)}, "name")
	if existing:
		survey_doc = frappe.get_doc("DMX Service Survey", existing)
		s = survey_doc.as_dict()
		s["materials"] = [m.as_dict() for m in survey_doc.get("materials", [])]
	else:
		b = _batch(doc, batch_idx)
		s = {"name": None, "order": name, "batch_no": cint(batch_idx), "status": "Đang khảo sát",
			 "project": b.items_desc, "materials": [], "pipe_standard": 5}
	s["order_info"] = _serialize(doc)
	return s


@frappe.whitelist()
def save_survey(name, batch_idx, data):
	doc = _load(name)
	data = json.loads(data) if isinstance(data, str) else data
	existing = frappe.db.get_value("DMX Service Survey", {"order": name, "batch_no": cint(batch_idx)}, "name")
	s = frappe.get_doc("DMX Service Survey", existing) if existing else frappe.new_doc("DMX Service Survey")
	s.order, s.batch_no = name, cint(batch_idx)
	for k in ("survey_at", "technician", "project", "building_type", "survey_reason", "indoor_pos", "outdoor_pos",
			  "pipe_length", "pipe_standard", "building_rules", "height_method", "drilling_plan", "tech_note",
			  "customer_signed", "readiness", "status"):
		if k in data:
			s.set(k, data[k] if data[k] != "" else None)
	s.materials = []
	for m in data.get("materials") or []:
		if (m.get("item") or "").strip():
			s.append("materials", {k: m.get(k) for k in ("item", "spec", "qty", "supply", "extra_cost")})
	s.save()
	_log(doc, "Hệ thống", f"Lưu biên bản khảo sát {s.report_no} (đợt {s.batch_no})", s.batch_no)
	doc.save()
	return {"name": s.name, "report_no": s.report_no}
