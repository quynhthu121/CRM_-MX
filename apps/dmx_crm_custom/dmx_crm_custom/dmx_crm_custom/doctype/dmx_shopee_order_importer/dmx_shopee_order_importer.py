import csv
import io
import json
import os
import re

import frappe
from frappe.model.document import Document
from frappe.utils import add_days, flt, nowdate

from dmx_crm_custom.api_a49 import (
	_normalize_phone,
	ensure_crm_org_and_contact,
	pick_deal_owner,
	resolve_sales_person,
)


class DMXShopeeOrderImporter(Document):
	def _load_orders(self):
		"""Đọc danh sách đơn hàng Shopee từ JSON payload hoặc file CSV/JSON đính kèm."""
		if self.import_source_type == "JSON Payload":
			if not (self.json_payload or "").strip():
				frappe.throw("Vui lòng dán JSON payload danh sách đơn hàng Shopee.")
			data = json.loads(self.json_payload)
			return data.get("orders", data) if isinstance(data, dict) else data

		if not self.source_file:
			frappe.throw("Vui lòng đính kèm tệp CSV hoặc JSON đơn hàng Shopee.")

		file_doc = frappe.get_doc("File", {"file_url": self.source_file})
		file_path = file_doc.get_full_path()
		if not os.path.exists(file_path):
			frappe.throw(f"Không tìm thấy tệp trên máy chủ: {self.source_file}")

		with open(file_path, encoding="utf-8-sig") as f:
			raw = f.read()

		if file_path.lower().endswith(".json"):
			data = json.loads(raw)
			return data.get("orders", data) if isinstance(data, dict) else data

		# Parse CSV: mỗi dòng là 1 item hoặc 1 đơn, gom theo shopee_order_sn
		orders_map = {}
		reader = csv.DictReader(io.StringIO(raw))
		for row in reader:
			sn = (row.get("shopee_order_sn") or "").strip()
			if not sn:
				continue
			if sn not in orders_map:
				orders_map[sn] = {
					"shopee_order_sn": sn,
					"buyer_name": (row.get("buyer_name") or "").strip(),
					"phone": (row.get("phone") or "").strip(),
					"email": (row.get("email") or "").strip(),
					"address": (row.get("address") or "TP. Hồ Chí Minh").strip(),
					"payment_method": (row.get("payment_method") or "Chuyển khoản / QR").strip(),
					"items": [],
				}
			orders_map[sn]["items"].append({
				"sku": (row.get("sku") or "").strip(),
				"qty": flt(row.get("qty") or 1),
				"rate": flt(row.get("rate") or 0),
			})
		return list(orders_map.values())

	@frappe.whitelist()
	def run_import(self):
		orders = self._load_orders()
		if not isinstance(orders, list) or not orders:
			frappe.throw("Không có đơn hàng hợp lệ nào trong dữ liệu đầu vào.")

		company = (
			frappe.db.get_single_value("Global Defaults", "default_company")
			or frappe.db.get_value("Company", {}, "name")
		)
		default_cg = frappe.db.get_value("Customer Group", {"is_group": 0}, "name") or "Khách lẻ"
		default_ter = frappe.db.get_value("Territory", {"is_group": 0}, "name") or "TP. Hồ Chí Minh"
		default_wh = frappe.db.get_value("Warehouse", {"company": company, "is_group": 0}, "name")

		if not frappe.db.exists("CRM Lead Source", "Shopee"):
			frappe.get_doc({"doctype": "CRM Lead Source", "source_name": "Shopee"}).insert(ignore_permissions=True)

		logs = []
		created = 0
		skipped = 0
		errors = 0

		try:
			for order in orders:
				sn = (order.get("shopee_order_sn") or "").strip()
				if not sn:
					errors += 1
					logs.append("[LỖI] Bỏ qua bản ghi thiếu shopee_order_sn.")
					continue

				# Kiểm tra trùng mã đơn Shopee qua Sales Order.po_no
				existing_so = frappe.db.get_value("Sales Order", {"po_no": sn}, "name")
				if existing_so:
					skipped += 1
					logs.append(f"[TRÙNG] {sn} đã tồn tại ({existing_so}) -> bỏ qua.")
					continue

				frappe.db.savepoint("shopee_row")
				try:
					buyer_name = (order.get("buyer_name") or f"Khách Shopee {sn}").strip()
					raw_phone = (order.get("phone") or "").strip()
					norm_phone = _normalize_phone(raw_phone)
					if "*" in raw_phone or len(norm_phone) < 10:
						digits_sn = "".join(c for c in sn if c.isdigit())[-7:].zfill(7)
						phone = f"090{digits_sn}"
					else:
						phone = norm_phone

					raw_email = (order.get("email") or "").strip().lower()
					if not raw_email or "*" in raw_email or "@" not in raw_email:
						safe_sn = re.sub(r"[^a-zA-Z0-9]", "", sn.lower()) or "order"
						email = f"shopee.{safe_sn}@example.com"
					else:
						email = raw_email

					# 1. Tìm hoặc tạo Customer
					cust_name = (
						frappe.db.get_value("Customer", {"customer_name": buyer_name}, "name")
						or (phone and frappe.db.get_value("Customer", {"mobile_no": phone}, "name"))
					)
					if not cust_name:
						cust = frappe.get_doc({
							"doctype": "Customer",
							"customer_name": buyer_name,
							"customer_type": "Individual",
							"customer_group": default_cg,
							"territory": default_ter,
							"mobile_no": phone,
							"email_id": email,
						})
						cust.insert(ignore_permissions=True)
						cust_name = cust.name

					# 2. Khớp SKU với Item trong ERPNext
					so_items = []
					total_val = 0.0
					missing_skus = []
					for it in order.get("items") or []:
						sku = (it.get("sku") or "").strip()
						qty = flt(it.get("qty") or 1)
						rate = flt(it.get("rate") or 0)
						if not sku or not frappe.db.exists("Item", sku):
							missing_skus.append(sku or "<trống>")
							continue
						if rate <= 0:
							rate = flt(frappe.db.get_value("Item", sku, "standard_rate")) or 0
						row = {
							"item_code": sku,
							"qty": qty,
							"rate": rate,
							"delivery_date": add_days(nowdate(), 2),
						}
						if default_wh:
							row["warehouse"] = default_wh
						so_items.append(row)
						total_val += qty * rate

					if not so_items:
						frappe.db.rollback(save_point="shopee_row")
						errors += 1
						logs.append(f"[LỖI] {sn}: Không khớp mã SKU nào trong ERPNext ({', '.join(missing_skus)}).")
						continue

					deal_owner = pick_deal_owner(created)

					# 3. Tạo Sales Order + gắn sales_team
					so_dict = {
						"doctype": "Sales Order",
						"customer": cust_name,
						"company": company,
						"po_no": sn,
						"transaction_date": nowdate(),
						"delivery_date": add_days(nowdate(), 2),
						"currency": "VND",
						"items": so_items,
					}
					sp = resolve_sales_person(deal_owner)
					if sp:
						so_dict["sales_team"] = [{"sales_person": sp, "allocated_percentage": 100}]
					so = frappe.get_doc(so_dict)
					so.insert(ignore_permissions=True)

					# 4. Tạo CRM Deal tương ứng trên Pipeline (đủ organization, contacts, email, mobile_no, deal_owner, ABC/CLV)
					org_name, contact_name, c_email, c_phone = ensure_crm_org_and_contact(
						buyer_name, phone=phone, email=email, org_name=buyer_name
					)
					c_phone = (c_phone or "").strip() or phone
					c_email = (c_email or "").strip() or email

					has_install = any(r["item_code"].startswith(("ML-", "MLN-")) for r in so_items)
					mkt_cost = 160_000
					consult_cost = 80_000
					install_cost = 180_000 if has_install else 0
					total_abc = mkt_cost + consult_cost + install_cost
					est_clv = round((total_val * 0.27 * 1.8) - total_abc)
					net_profit = round((total_val * 0.27) - total_abc)

					deal = frappe.new_doc("CRM Deal")
					deal.organization = org_name
					deal.organization_name = org_name
					deal.erpnext_customer = cust_name
					deal.first_name = buyer_name
					deal.lead_name = buyer_name
					deal.deal_owner = deal_owner
					deal.status = "Chốt đơn & Giao lắp" if frappe.db.exists("CRM Deal Status", "Chốt đơn & Giao lắp") else "Qualification"
					deal.currency = "VND"
					deal.source = "Shopee"
					deal.territory = (
						"Miền Nam"
						if frappe.db.exists("CRM Territory", "Miền Nam")
						else (default_ter if frappe.db.exists("CRM Territory", default_ter) else frappe.db.get_value("CRM Territory", {}, "name"))
					)
					deal.annual_revenue = total_val
					deal.deal_value = total_val
					deal.expected_deal_value = total_val
					for fn, val in (
						("custom_sales_team", "Đội Kinh doanh Online"),
						("custom_marketing_cost", mkt_cost),
						("custom_sales_consult_cost", consult_cost),
						("custom_install_warranty_cost", install_cost),
						("custom_total_abc_cost", total_abc),
						("custom_estimated_clv", est_clv),
						("custom_net_profit", net_profit),
					):
						if deal.meta.has_field(fn):
							deal.set(fn, val)
					deal.expected_closure_date = add_days(nowdate(), 3)
					deal.append("contacts", {
						"contact": contact_name,
						"full_name": buyer_name,
						"email": c_email,
						"mobile_no": c_phone,
						"is_primary": 1,
					})
					deal.email = c_email
					deal.mobile_no = c_phone
					if deal.meta.has_field("custom_product_interest"):
						deal.custom_product_interest = ", ".join(r["item_code"] for r in so_items)
					if deal.meta.has_field("custom_payment_method"):
						from dmx_crm_custom.api_webhook import _normalize_payment
						deal.custom_payment_method = _normalize_payment(order.get("payment_method")) or "Chuyển khoản / QR"
					if deal.meta.has_field("custom_installation_survey"):
						deal.custom_installation_survey = (
							"Cần lắp đặt cơ bản" if has_install else "Không cần lắp đặt (Chỉ giao hàng)"
						)
					if deal.meta.has_field("custom_vip_tier"):
						deal.custom_vip_tier = "Khách mới"
					deal.insert(ignore_permissions=True)
					deal.add_comment("Comment", f"Đồng bộ tự động từ sàn Shopee: Mã đơn <b>{frappe.utils.escape_html(sn)}</b> → Sales Order <b>{so.name}</b>.")

					created += 1
					logs.append(
						f"[OK] {sn} → Customer: {cust_name} | Sales Order: {so.name} | CRM Deal: {deal.name} ({total_val:,.0f} VNĐ)"
					)
				except Exception as row_exc:
					frappe.db.rollback(save_point="shopee_row")
					errors += 1
					logs.append(f"[LỖI] {sn}: {row_exc}")
		except Exception as loop_exc:
			errors += 1
			logs.append(f"[LỖI HỆ THỐNG] {loop_exc}")

		self.total_orders = len(orders)
		self.created_count = created
		self.skipped_duplicates = skipped
		self.import_log = "\n".join(logs)
		if errors == 0:
			self.status = "Đã đồng bộ"
		elif created > 0 or skipped > 0:
			self.status = "Đồng bộ một phần"
		else:
			self.status = "Lỗi"
		self.save(ignore_permissions=True)
		frappe.db.commit()

		return {
			"status": self.status,
			"total_orders": self.total_orders,
			"created_count": self.created_count,
			"skipped_duplicates": self.skipped_duplicates,
			"log": self.import_log,
		}
