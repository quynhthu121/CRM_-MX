# Copyright (c) 2026, Nhom CRM DMX UIT and contributors
# For license information, please see license.txt
"""2 Nhân viên ảo AI Agent cho Điện Máy Xanh CRM (Tiêu chí B10 & xu hướng AI Agent):
1. DMX Sales Copilot: Skill A (Tư vấn cấu hình + Bán chéo) & Skill B (Chấm điểm Lead/Deal + Soạn kịch bản).
2. DMX Pipeline Auditor: Kiểm tra chỉ số SLA, Next Activity, tỷ lệ rớt đơn & đề xuất hành động khắc phục.
"""

import json
import os
import urllib.error
import urllib.request

import frappe
from frappe.utils import add_days, cint, escape_html, flt, nowdate


def _log_llm_error(title, exc):
	"""Chỉ ghi loại lỗi + mã HTTP: không ghi traceback/URL/header để tránh lộ API key trong Error Log."""
	detail = type(exc).__name__
	if isinstance(exc, urllib.error.HTTPError):
		detail += f" (HTTP {exc.code})"
	frappe.log_error(title=title, message=f"Gọi LLM thất bại: {detail}. Đã chuyển sang phương án dự phòng.")


def _call_llm(system_prompt, user_prompt):
	"""Gọi Gemini API hoặc OpenAI API nếu có key trong môi trường; fallback mượt sang DMX Smart Engine."""
	gemini_key = (os.environ.get("GEMINI_API_KEY") or frappe.conf.get("gemini_api_key") or "").strip()
	if gemini_key:
		try:
			url = "https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash:generateContent"
			payload = {
				"contents": [{"parts": [{"text": f"{system_prompt}\n\n{user_prompt}"}]}],
				"generationConfig": {"temperature": 0.4, "maxOutputTokens": 900},
			}
			req = urllib.request.Request(
				url,
				data=json.dumps(payload).encode("utf-8"),
				headers={"Content-Type": "application/json", "x-goog-api-key": gemini_key},
				method="POST",
			)
			with urllib.request.urlopen(req, timeout=12) as resp:
				data = json.loads(resp.read().decode("utf-8"))
				txt = data["candidates"][0]["content"]["parts"][0]["text"]
				if txt:
					return "Gemini 2.5 Flash (Google AI)", txt.strip()
		except Exception as exc:
			_log_llm_error("DMX AI Agent Gemini Fallback", exc)

	openai_key = (os.environ.get("OPENAI_API_KEY") or frappe.conf.get("openai_api_key") or "").strip()
	if openai_key:
		try:
			payload = {
				"model": "gpt-4o-mini",
				"messages": [
					{"role": "system", "content": system_prompt},
					{"role": "user", "content": user_prompt},
				],
				"temperature": 0.4,
			}
			req = urllib.request.Request(
				"https://api.openai.com/v1/chat/completions",
				data=json.dumps(payload).encode("utf-8"),
				headers={"Content-Type": "application/json", "Authorization": f"Bearer {openai_key}"},
				method="POST",
			)
			with urllib.request.urlopen(req, timeout=12) as resp:
				data = json.loads(resp.read().decode("utf-8"))
				txt = data["choices"][0]["message"]["content"]
				if txt:
					return "OpenAI GPT-4o-mini", txt.strip()
		except Exception as exc:
			_log_llm_error("DMX AI Agent OpenAI Fallback", exc)

	return "DMX Smart Engine (Local Fallback)", ""


def _cross_sell_advice(product_text):
	t = (product_text or "").lower()
	if "máy lạnh" in t or "ml-" in t or "điều hòa" in t:
		return (
			"Tư vấn Inverter công suất chuẩn (1 HP cho phòng ≤15m², 1.5 HP cho 15–20m²).",
			["DV-LAPDAT (Giao lắp Tận Tâm chuẩn kỹ thuật)", "DV-VESINH-ML (Vệ sinh & bơm gas định kỳ 180 ngày)", "MLN-KR-10LOI (Combo lọc không khí + nước sạch)"],
		)
	if "lọc nước" in t or "mln-" in t:
		return (
			"Tư vấn màng RO chuẩn quốc tế và lưu ý áp lực nguồn nước gia đình.",
			["DV-THAYLOI-LN (Gói nhắc thay lõi RO 90 ngày)", "DV-BAOHANH (Bảo hành mở rộng 1 đổi 1)", "NCD-SH-1L8 (Combo gia dụng nhà bếp)"],
		)
	if "tivi" in t or "tv-" in t or "qled" in t:
		return (
			"Tư vấn khoảng cách xem chuẩn 4K và lắp đặt treo tường thẩm mỹ.",
			["DV-LAPDAT (Lắp đặt giá treo Tận Tâm)", "DV-BAOHANH (Gói bảo hành mở rộng 24 tháng)", "LVS-SS-23L (Combo thiết bị tiện ích gia đình)"],
		)
	return (
		"Tư vấn đối chiếu diện tích sử dụng, mức tiết kiệm điện Inverter và chính sách 1 đổi 1 trong 30 ngày.",
		["DV-LAPDAT (Giao hàng & Lắp đặt Tận Tâm)", "DV-BAOHANH (Bảo hành mở rộng 24 tháng)"],
	)


@frappe.whitelist()
def run_sales_copilot(doctype, docname, apply_actions=0):
	"""Nhân viên ảo 1 (DMX Sales Copilot): chạy Skill A (Tư vấn & Bán chéo) + Skill B (Chấm điểm & Kịch bản)."""
	if doctype not in ("CRM Lead", "CRM Deal") or not frappe.db.exists(doctype, docname):
		frappe.throw("Hồ sơ không hợp lệ.")
	doc = frappe.get_doc(doctype, docname)
	doc.check_permission("read")

	customer_name = doc.get("organization") or doc.get("organization_name") or doc.get("lead_name") or doc.get("first_name") or doc.name
	product = doc.get("custom_product_interest") or "Thiết bị điện máy DMX"
	revenue = flt(doc.get("deal_value") or doc.get("expected_deal_value") or doc.get("annual_revenue") or 0)
	payment = doc.get("custom_payment_method") or "Chưa xác định"
	note = doc.get("custom_customer_note") or ""
	source = doc.get("source") or "Khác"

	# Tính điểm AI Lead/Deal Scoring (0..100)
	score = 45
	if revenue >= 20_000_000:
		score += 20
	elif revenue >= 10_000_000:
		score += 12
	elif revenue > 0:
		score += 6
	if doc.get("mobile_no"):
		score += 10
	if doc.get("email") and not str(doc.get("email")).endswith("@example.com"):
		score += 5
	if "trả góp" in payment.lower() or "công nợ" in payment.lower() or "chuyển khoản" in payment.lower():
		score += 8
	if source in ("Website WordPress", "Website WooCommerce", "Cửa hàng trực tiếp"):
		score += 10
	urgent_cnt = 0
	if frappe.db.exists("DocType", "DMX Social Interaction"):
		urgent_cnt = frappe.db.count("DMX Social Interaction", {"status": ["!=", "Đã giải quyết"], "urgency": "Khẩn cấp"})
	if doc.get("sla_status") == "Failed":
		score = max(score - 12, 20)
	score = min(max(score, 15), 98)

	cfg_tip, upsell_items = _cross_sell_advice(product)
	tier_label = "NÓNG (Ưu tiên chốt trong 24h)" if score >= 75 else ("ẤM (Cần gửi báo giá chi tiết)" if score >= 55 else "CẦN NUÔI DƯỠNG")

	system_prompt = (
		"Bạn là DMX Sales Copilot của Điện Máy Xanh. Hãy trả lời ngắn gọn bằng tiếng Việt theo 2 phần: "
		"(1) Skill A - Tư vấn kỹ thuật & Gợi ý bán chéo 2-3 món; "
		"(2) Skill B - Kịch bản gọi điện/Zalo cá nhân hóa 4-5 câu có nêu ưu đãi Tận Tâm."
	)
	user_prompt = (
		f"Hồ sơ: {doctype} {doc.name} | Khách hàng: {customer_name} | Nguồn: {source} | "
		f"Sản phẩm quan tâm: {product} | Giá trị dự kiến: {int(revenue):,} VND | Thanh toán: {payment} | "
		f"Ghi chú: {note} | Điểm AI: {score}/100 ({tier_label})."
	)
	provider, llm_text = _call_llm(system_prompt, user_prompt)

	if llm_text:
		analysis_html = (
			f"<p><b>Đánh giá AI Score:</b> <b>{score}/100</b> — {escape_html(tier_label)} "
			f"<i>(Nguồn: {escape_html(provider)})</i></p>"
			f"<pre style='white-space:pre-wrap;font-family:inherit;margin:0'>{escape_html(llm_text)}</pre>"
		)
		suggested_script = llm_text
	else:
		upsell_li = "".join(f"<li>{escape_html(x)}</li>" for x in upsell_items)
		analysis_html = (
			f"<p><b>Skill B — Chấm điểm AI:</b> <b>{score}/100 ({escape_html(tier_label)})</b> · "
			f"Giá trị: <b>{int(revenue):,} ₫</b> · Thanh toán: {escape_html(payment)}</p>"
			f"<p><b>Skill A — Tư vấn & Bán chéo gợi ý:</b> {escape_html(cfg_tip)}</p>"
			f"<ul>{upsell_li}</ul>"
		)
		suggested_script = (
			f"Chào anh/chị {customer_name}, em là chuyên viên tư vấn Điện Máy Xanh hỗ trợ yêu cầu '{product}'. "
			f"Hiện sản phẩm đang có sẵn hàng hỗ trợ giao lắp Tận Tâm, ưu đãi {payment} và bảo hành 1 đổi 1 trong 30 ngày. "
			f"Em xin phép gửi kèm báo giá chi tiết và gói {', '.join(x.split(' (')[0] for x in upsell_items[:2])} để mình tối ưu chi phí ạ."
		)

	log_doc = frappe.get_doc({
		"doctype": "DMX AI Agent Log",
		"agent_role": "DMX Sales Copilot (Tư vấn & Chấm điểm)",
		"skill_executed": f"Skill A+B: Tư vấn & Scoring ({doc.name})",
		"reference_doctype": doctype,
		"reference_docname": doc.name,
		"ai_score": score,
		"llm_provider": provider,
		"executed_by": frappe.session.user,
		"analysis_summary": analysis_html,
		"suggested_script": suggested_script,
	}).insert(ignore_permissions=True)

	if cint(apply_actions):
		frappe.get_doc({
			"doctype": "FCRM Note",
			"title": f"[AI Copilot - {score}/100] Kịch bản tư vấn {customer_name}"[:140],
			"content": f"{analysis_html}<hr><p><b>Kịch bản đề xuất:</b><br>{escape_html(suggested_script)}</p>",
			"reference_doctype": doctype,
			"reference_docname": doc.name,
		}).insert(ignore_permissions=True)
		if frappe.db.exists("DocType", "CRM Task"):
			frappe.get_doc({
				"doctype": "CRM Task",
				"title": f"[AI Copilot] Gọi tư vấn theo kịch bản - {customer_name}"[:140],
				"priority": "High" if score >= 75 else "Medium",
				"status": "Todo",
				"assigned_to": doc.get("deal_owner") or doc.get("lead_owner") or frappe.session.user,
				"due_date": f"{add_days(nowdate(), 1)} 09:30:00",
				"reference_doctype": doctype,
				"reference_docname": doc.name,
				"description": f"<p>{escape_html(suggested_script)}</p>",
			}).insert(ignore_permissions=True)

	frappe.db.commit()
	return {
		"status": "ok",
		"log_name": log_doc.name,
		"score": score,
		"tier": tier_label,
		"provider": provider,
		"analysis_html": analysis_html,
		"suggested_script": suggested_script,
		"urgent_social_count": urgent_cnt,
	}


@frappe.whitelist()
def run_pipeline_auditor():
	"""Nhân viên ảo 2 (DMX Pipeline Auditor): Kiểm tra chỉ số SLA, Next Activity, tỷ lệ rớt đơn & đề xuất."""
	open_deals = frappe.get_all(
		"CRM Deal",
		filters={"status": ["not in", ["Hoàn tất", "Thất bại"]]},
		fields=["name", "deal_owner", "custom_sales_team", "expected_closure_date", "deal_value", "sla_status"],
	)
	total_open = len(open_deals)
	active_tasks = set(
		frappe.get_all(
			"CRM Task",
			filters={"reference_doctype": "CRM Deal", "status": ["in", ["Todo", "In Progress"]]},
			pluck="reference_docname",
		)
	)
	with_next = sum(1 for d in open_deals if d.name in active_tasks)
	pct_next = round((with_next / total_open) * 100, 1) if total_open else 100.0

	overdue_7d = frappe.db.count(
		"CRM Task",
		{"status": ["in", ["Todo", "In Progress"]], "due_date": ["<", f"{add_days(nowdate(), -7)} 00:00:00"]},
	)
	total_deals = frappe.db.count("CRM Deal") or 1
	sla_ok = frappe.db.count("CRM Deal", {"sla_status": "Fulfilled"})
	sla_pct = round((sla_ok / total_deals) * 100, 1)

	lost_top = frappe.db.sql(
		"SELECT IFNULL(lost_reason,'Khác') r, COUNT(*) c FROM `tabCRM Deal` WHERE status='Thất bại' GROUP BY r ORDER BY c DESC LIMIT 3",
		as_dict=True,
	)
	team_rev = frappe.db.sql(
		"SELECT IFNULL(custom_sales_team,'Chưa phân đội') team, SUM(IFNULL(deal_value,0)) rev, COUNT(*) cnt "
		"FROM `tabCRM Deal` WHERE status='Hoàn tất' GROUP BY team ORDER BY rev DESC",
		as_dict=True,
	)

	health = round(min(100, (pct_next * 0.45) + (sla_pct * 0.35) + (20 if overdue_7d == 0 else 5)))
	metrics_summary = (
		f"Cơ hội đang mở: {total_open} | Có Next Activity: {with_next}/{total_open} ({pct_next}%) | "
		f"Activity quá hạn >7 ngày: {overdue_7d} | SLA đạt: {sla_pct}% | "
		f"Top lý do thất bại: {', '.join(f'{x.r} ({x.c})' for x in lost_top)}."
	)
	provider, llm_text = _call_llm(
		"Bạn là DMX Pipeline Auditor (Nhân viên ảo kiểm toán chỉ số CRM). Hãy chẩn đoán ngắn gọn từ số liệu và đưa ra 3 hành động ưu tiên.",
		metrics_summary,
	)

	team_rows = "".join(
		f"<li><b>{escape_html(t.team)}</b>: {t.cnt} đơn Won — {int(t.rev or 0):,} ₫</li>" for t in team_rev
	)
	analysis_html = (
		f"<p><b>Chỉ số Sức khỏe Pipeline tổng hợp:</b> <b>{health}%</b> <i>({escape_html(provider)})</i></p>"
		f"<ul>"
		f"<li><b>Cơ hội đang mở có bước tiếp theo (Next Activity):</b> {with_next}/{total_open} (<b>{pct_next}%</b> — ngưỡng chuẩn ≥ 80%)</li>"
		f"<li><b>Công việc quá hạn &gt; 7 ngày:</b> <b>{overdue_7d}</b> (ngưỡng chuẩn = 0)</li>"
		f"<li><b>Tỷ lệ đạt SLA toàn hệ thống:</b> <b>{sla_pct}%</b></li>"
		f"<li><b>Top nguyên nhân thất bại:</b> {escape_html(', '.join(f'{x.r} ({x.c})' for x in lost_top) or 'Chưa có')}</li>"
		f"</ul>"
		f"<p><b>Doanh thu chốt đơn (Won) theo Đội bán hàng:</b></p><ul>{team_rows}</ul>"
	)
	if llm_text:
		analysis_html += f"<hr><pre style='white-space:pre-wrap;font-family:inherit;margin:0'>{escape_html(llm_text)}</pre>"

	suggested_script = llm_text or (
		"1. Ưu tiên xử lý dứt điểm các cơ hội chưa có Next Activity để duy trì ≥ 90%.\n"
		"2. Rà soát nhóm nguyên nhân thất bại hàng đầu để tung ưu đãi trả góp 0% hoặc voucher bảo dưỡng.\n"
		"3. Đối soát định kỳ giữa Đội Kinh doanh Online và Đội Kinh doanh Cửa hàng vào 17:00 thứ Sáu hằng tuần."
	)

	log_doc = frappe.get_doc({
		"doctype": "DMX AI Agent Log",
		"agent_role": "DMX Pipeline Auditor (Kiểm toán Pipeline & SLA)",
		"skill_executed": f"Kiểm toán Pipeline & SLA ({total_open} cơ hội mở)",
		"ai_score": health,
		"llm_provider": provider,
		"executed_by": frappe.session.user,
		"analysis_summary": analysis_html,
		"suggested_script": suggested_script,
	}).insert(ignore_permissions=True)
	frappe.db.commit()

	return {
		"status": "ok",
		"log_name": log_doc.name,
		"health_score": health,
		"provider": provider,
		"analysis_html": analysis_html,
		"suggested_script": suggested_script,
	}
