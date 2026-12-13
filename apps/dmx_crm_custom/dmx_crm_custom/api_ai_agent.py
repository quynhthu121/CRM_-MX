# Copyright (c) 2026, Nhom CRM DMX UIT and contributors
# For license information, please see license.txt
"""2 Nhân viên ảo AI Agent cho Điện Máy Xanh CRM (Tiêu chí B10 & xu hướng AI Agent):
1. DMX Sales Copilot: Skill A (Tư vấn cấu hình + Bán chéo) & Skill B (Chấm điểm Lead/Deal + Soạn kịch bản).
2. DMX Pipeline Auditor: Kiểm tra chỉ số SLA, Next Activity, tỷ lệ rớt đơn & đề xuất hành động khắc phục.

Cấu hình Gemini (KHÔNG ghi key vào Git/site_config vì backup site_config được commit):
- Đặt GEMINI_API_KEY=... trong file .env ở thư mục gốc repo (đã .gitignore), rồi: docker compose restart frappe
  (code đọc thẳng .env qua /workspace; KHÔNG dùng `docker compose up -d` ở bản dev vì sẽ dựng lại bench).
  Bản deploy: đặt trong .env.deploy (được truyền vào container qua docker-compose.deploy.yml).
- Tuỳ chọn GEMINI_MODEL (mặc định thử lần lượt DEFAULT_GEMINI_MODELS).
- Kiểm tra: bench --site dmx.localhost execute dmx_crm_custom.api_ai_agent.check_llm_connection
"""

import json
import os
import socket
import time
import urllib.error
import urllib.request

import frappe
from frappe.utils import add_days, cint, escape_html, flt, nowdate

GEMINI_ENDPOINT = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
# gemini-2.5-* chỉ còn mở cho tài khoản đã dùng trước đó (key mới sẽ bị 404) -> đặt cuối danh sách.
DEFAULT_GEMINI_MODELS = ("gemini-3.8-flash", "gemini-3.5-flash-lite", "gemini-2.5-flash")
LLM_TIMEOUT_S = 30
FALLBACK_PROVIDER = "DMX Smart Engine (Local Fallback)"


class _LLMError(Exception):
	"""Lỗi gọi LLM, chỉ mang thông tin an toàn (không chứa key/URL)."""

	def __init__(self, reason, retry_same=False, try_next_model=False):
		super().__init__(reason)
		self.reason = reason
		self.retry_same = retry_same
		self.try_next_model = try_next_model


def _dotenv_value(key):
	"""Đọc KEY từ file .env của repo (mount ở /workspace). Bản dev không có volume cho bench nên
	KHÔNG được `docker compose up -d` để nạp .env (sẽ dựng lại bench); đọc trực tiếp thì chỉ cần restart."""
	path = os.path.join(os.environ.get("REPO_DIR") or "/workspace", ".env")
	try:
		with open(path, encoding="utf-8-sig") as fh:
			for line in fh:
				line = line.strip()
				if line.startswith("export "):
					line = line[7:].strip()
				if not line or line.startswith("#") or "=" not in line:
					continue
				k, v = line.split("=", 1)
				if k.strip() == key:
					v = v.strip()
					if len(v) >= 2 and v[0] == v[-1] and v[0] in "\"'":
						v = v[1:-1]
					return v.strip()
	except OSError:
		pass
	return ""


def _conf_with_source(name):
	"""Thứ tự: biến môi trường -> site/common_site_config -> file .env của repo."""
	val = (os.environ.get(name.upper()) or "").strip()
	if val:
		return val, "biến môi trường"
	val = str(frappe.conf.get(name.lower()) or "").strip()
	if val:
		return val, "site_config / common_site_config"
	val = _dotenv_value(name.upper())
	if val:
		return val, "file .env của repo"
	return "", None


def _conf(name):
	return _conf_with_source(name)[0]


def _gemini_models():
	custom = _conf("gemini_model")
	models = [m.strip() for m in custom.split(",") if m.strip()] if custom else []
	for m in DEFAULT_GEMINI_MODELS:
		if m not in models:
			models.append(m)
	return models


def _http_error_reason(exc):
	"""Lấy message lỗi của Google (không chứa key) để biết vì sao thất bại."""
	msg = ""
	try:
		body = json.loads(exc.read().decode("utf-8", "replace"))
		msg = (body.get("error") or {}).get("message") or ""
	except Exception:
		pass
	return f"HTTP {exc.code}" + (f": {msg[:160]}" if msg else "")


def _gemini_generate(api_key, model, system_prompt, user_prompt, json_mode, max_tokens):
	payload = {
		"systemInstruction": {"parts": [{"text": system_prompt}]},
		"contents": [{"role": "user", "parts": [{"text": user_prompt}]}],
		# maxOutputTokens tính cả token "suy nghĩ" của model Gemini 2.5/3.x -> để rộng, tránh mất câu trả lời.
		"generationConfig": {"temperature": 0.4, "maxOutputTokens": max_tokens},
	}
	if json_mode:
		payload["generationConfig"]["responseMimeType"] = "application/json"
	req = urllib.request.Request(
		GEMINI_ENDPOINT.format(model=model),
		data=json.dumps(payload).encode("utf-8"),
		headers={"Content-Type": "application/json", "x-goog-api-key": api_key},
		method="POST",
	)
	try:
		with urllib.request.urlopen(req, timeout=LLM_TIMEOUT_S) as resp:
			data = json.loads(resp.read().decode("utf-8"))
	except urllib.error.HTTPError as exc:
		reason = _http_error_reason(exc)
		if exc.code in (429, 500, 502, 503, 504):
			raise _LLMError(reason, retry_same=True, try_next_model=True)
		if exc.code == 404 or (exc.code == 400 and "model" in reason.lower()):
			raise _LLMError(reason, try_next_model=True)
		raise _LLMError(reason)  # 400/401/403: key sai, chưa bật API... -> đổi model không giúp được
	except (socket.timeout, TimeoutError):
		# Hết giờ là lỗi của model/mạng lúc đó -> thử model kế tiếp thay vì bỏ cuộc luôn.
		raise _LLMError(f"Hết thời gian chờ {LLM_TIMEOUT_S}s", try_next_model=True)
	except urllib.error.URLError as exc:
		raise _LLMError(f"Không kết nối được Google AI ({type(exc.reason).__name__})")

	block = (data.get("promptFeedback") or {}).get("blockReason")
	if block:
		raise _LLMError(f"Prompt bị chặn: {block}")
	candidates = data.get("candidates") or []
	if not candidates:
		raise _LLMError("Gemini không trả về candidate", try_next_model=True)
	cand = candidates[0]
	parts = (cand.get("content") or {}).get("parts") or []
	text = "".join(p.get("text", "") for p in parts if not p.get("thought")).strip()
	if not text:
		raise _LLMError(f"Câu trả lời rỗng (finishReason={cand.get('finishReason')})", try_next_model=True)
	if cand.get("finishReason") == "MAX_TOKENS" and json_mode:
		raise _LLMError("JSON bị cắt do MAX_TOKENS", try_next_model=True)
	return text


def _call_gemini(system_prompt, user_prompt, json_mode=False, max_tokens=8192):
	"""Trả (provider, text, error). Thử lần lượt các model; retry 1 lần khi 429/5xx."""
	api_key = _conf("gemini_api_key")
	if not api_key:
		return None, "", "Chưa cấu hình GEMINI_API_KEY"
	last_err = ""
	for model in _gemini_models():
		failure = None
		for attempt in range(2):
			try:
				text = _gemini_generate(api_key, model, system_prompt, user_prompt, json_mode, max_tokens)
				return f"Google Gemini ({model})", text, ""
			except _LLMError as err:
				failure = err
				last_err = f"{model}: {err.reason}"
				if err.retry_same and attempt == 0:
					time.sleep(2)
					continue
				break
		if failure is None or not failure.try_next_model:
			break
	return None, "", last_err


def _log_llm_error(title, reason):
	"""Ghi lỗi gọn (không traceback/URL/header) để không lộ API key trong Error Log."""
	frappe.log_error(title=title, message=f"Gọi LLM thất bại: {reason}. Đã chuyển sang phương án dự phòng.")


def _call_openai(system_prompt, user_prompt, json_mode=False):
	openai_key = _conf("openai_api_key")
	if not openai_key:
		return None, "", ""
	payload = {
		"model": "gpt-4o-mini",
		"messages": [
			{"role": "system", "content": system_prompt},
			{"role": "user", "content": user_prompt},
		],
		"temperature": 0.4,
	}
	if json_mode:
		payload["response_format"] = {"type": "json_object"}
	req = urllib.request.Request(
		"https://api.openai.com/v1/chat/completions",
		data=json.dumps(payload).encode("utf-8"),
		headers={"Content-Type": "application/json", "Authorization": f"Bearer {openai_key}"},
		method="POST",
	)
	try:
		with urllib.request.urlopen(req, timeout=LLM_TIMEOUT_S) as resp:
			data = json.loads(resp.read().decode("utf-8"))
		txt = (data["choices"][0]["message"]["content"] or "").strip()
		if txt:
			return "OpenAI GPT-4o-mini", txt, ""
		return None, "", "OpenAI trả về rỗng"
	except urllib.error.HTTPError as exc:
		return None, "", f"OpenAI {_http_error_reason(exc)}"
	except Exception as exc:
		return None, "", f"OpenAI {type(exc).__name__}"


def _call_llm(system_prompt, user_prompt, json_mode=False):
	"""Gọi Gemini (ưu tiên) -> OpenAI -> DMX Smart Engine. Trả (provider, text)."""
	provider, text, err = _call_gemini(system_prompt, user_prompt, json_mode=json_mode)
	if text:
		return provider, text
	if err and err != "Chưa cấu hình GEMINI_API_KEY":
		_log_llm_error("DMX AI Agent Gemini Fallback", err)
	provider, text, err2 = _call_openai(system_prompt, user_prompt, json_mode=json_mode)
	if text:
		return provider, text
	if err2:
		_log_llm_error("DMX AI Agent OpenAI Fallback", err2)
	reason = err or err2
	label = FALLBACK_PROVIDER if not reason else f"DMX Smart Engine (Gemini lỗi: {reason})"
	return label[:140], ""


def _parse_json(text):
	"""Đọc JSON từ câu trả lời (chịu được ```json ... ``` bao quanh)."""
	t = (text or "").strip()
	if t.startswith("```"):
		t = t.strip("`")
		t = t[4:] if t.lower().startswith("json") else t
	start, end = t.find("{"), t.rfind("}")
	if start == -1 or end <= start:
		return None
	try:
		return json.loads(t[start : end + 1])
	except ValueError:
		return None


@frappe.whitelist()
def check_llm_connection():
	"""Kiểm tra kết nối Gemini (chỉ System Manager). Không bao giờ trả về key."""
	frappe.only_for("System Manager")
	key, source = _conf_with_source("gemini_api_key")
	result = {
		"gemini_key_configured": bool(key),
		"key_source": source,
		"models_tried_in_order": _gemini_models(),
	}
	t0 = time.time()
	provider, text, err = _call_gemini(
		"Bạn là trợ lý kiểm tra kết nối. Chỉ trả lời đúng một câu ngắn bằng tiếng Việt.",
		"Trả lời đúng câu: Kết nối Gemini thành công.",
		max_tokens=2048,
	)
	result.update({
		"ok": bool(text),
		"provider": provider,
		"reply": text[:200],
		"error": err or None,
		"seconds": round(time.time() - t0, 2),
	})
	return result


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


SALES_COPILOT_ROLE = "DMX Sales Copilot (Tư vấn & Chấm điểm)"


def _customer_label(doc):
	full = " ".join(x for x in (doc.get("first_name"), doc.get("last_name")) if x)
	return doc.get("organization") or doc.get("organization_name") or doc.get("lead_name") or full or doc.name


def _apply_copilot_actions(doc, doctype, customer_name, score, analysis_html, suggested_script):
	"""Lưu FCRM Note + tạo CRM Task gọi lại từ đúng kết quả AI người dùng đã xem."""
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
			"priority": "High" if cint(score) >= 75 else "Medium",
			"status": "Todo",
			"assigned_to": doc.get("deal_owner") or doc.get("lead_owner") or frappe.session.user,
			"due_date": f"{add_days(nowdate(), 1)} 09:30:00",
			"reference_doctype": doctype,
			"reference_docname": doc.name,
			"description": f"<p>{escape_html(suggested_script)}</p>",
		}).insert(ignore_permissions=True)


@frappe.whitelist()
def run_sales_copilot(doctype, docname, apply_actions=0, log_name=None, script=None):
	"""Nhân viên ảo 1 (DMX Sales Copilot): chạy Skill A (Tư vấn & Bán chéo) + Skill B (Chấm điểm & Kịch bản).

	- apply_actions=0: phân tích, gọi Gemini, ghi DMX AI Agent Log.
	- apply_actions=1 + log_name: lưu Note/Task từ đúng log đã xem (không gọi AI lại); `script` = kịch bản đã sửa.
	- apply_actions=1 không có log_name: phân tích rồi lưu luôn (tương thích Postman cũ).
	"""
	if doctype not in ("CRM Lead", "CRM Deal") or not frappe.db.exists(doctype, docname):
		frappe.throw("Hồ sơ không hợp lệ.")
	doc = frappe.get_doc(doctype, docname)
	doc.check_permission("read")
	customer_name = _customer_label(doc)

	if cint(apply_actions) and log_name:
		doc.check_permission("write")
		log = frappe.get_doc("DMX AI Agent Log", log_name)
		if log.agent_role != SALES_COPILOT_ROLE or log.reference_doctype != doctype or log.reference_docname != docname:
			frappe.throw("Nhật ký AI không thuộc hồ sơ này.")
		final_script = (script or log.suggested_script or "").strip()
		if final_script != (log.suggested_script or "").strip():
			log.db_set("suggested_script", final_script, update_modified=False)
		_apply_copilot_actions(doc, doctype, customer_name, log.ai_score, log.analysis_summary, final_script)
		frappe.db.commit()
		return {
			"status": "ok",
			"applied": 1,
			"log_name": log.name,
			"score": log.ai_score,
			"provider": log.llm_provider,
			"analysis_html": log.analysis_summary,
			"suggested_script": final_script,
		}

	product = doc.get("custom_product_interest") or "Thiết bị điện máy DMX"
	revenue = flt(doc.get("deal_value") or doc.get("expected_deal_value") or doc.get("annual_revenue") or 0)
	payment = doc.get("custom_payment_method") or "Chưa xác định"
	note = doc.get("custom_customer_note") or ""
	source = doc.get("source") or "Khác"

	# Chấm điểm Lead/Deal theo quy tắc minh bạch (0..100) - cố định, không phụ thuộc LLM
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
	allowed_codes = [x.split(" (")[0] for x in upsell_items]
	tier_label = "NÓNG (Ưu tiên chốt trong 24h)" if score >= 75 else ("ẤM (Cần gửi báo giá chi tiết)" if score >= 55 else "CẦN NUÔI DƯỠNG")

	system_prompt = (
		"Bạn là DMX Sales Copilot - trợ lý bán hàng của Điện Máy Xanh (bán lẻ điện máy, TP.HCM). "
		"Viết tiếng Việt có dấu, lịch sự, xưng 'em', gọi khách 'anh/chị'. Không bịa giá, khuyến mãi hay mã sản phẩm. "
		"Chỉ gợi ý bán chéo bằng các mã có trong danh sách được cung cấp. "
		"Trả về DUY NHẤT một đối tượng JSON với các khóa: "
		'"tu_van" (chuỗi, 2-3 câu tư vấn kỹ thuật - Skill A), '
		'"ban_cheo" (mảng 2-3 phần tử {"ma": mã trong danh sách, "ly_do": 1 câu}), '
		'"kich_ban" (chuỗi, kịch bản gọi điện/Zalo 4-5 câu cá nhân hóa, nêu dịch vụ giao lắp Tận Tâm - Skill B), '
		'"buoc_tiep_theo" (chuỗi, 1 hành động cụ thể cho nhân viên trong 24h).'
	)
	user_prompt = (
		f"Hồ sơ: {doctype} {doc.name}\nKhách hàng: {customer_name}\nTrạng thái: {doc.get('status') or '-'}\n"
		f"Nguồn: {source}\nSản phẩm quan tâm: {product}\nGiá trị dự kiến: {int(revenue):,} VND\n"
		f"Thanh toán: {payment}\nHạng VIP: {doc.get('custom_vip_tier') or '-'}\nGhi chú: {note or '-'}\n"
		f"Điểm chấm theo quy tắc: {score}/100 ({tier_label})\nGợi ý cấu hình nội bộ: {cfg_tip}\n"
		f"Danh sách mã bán chéo được phép: {'; '.join(upsell_items)}"
	)
	provider, llm_text = _call_llm(system_prompt, user_prompt, json_mode=True)
	parsed = _parse_json(llm_text) if llm_text else None
	score_line = (
		f"<p><b>Skill B — Chấm điểm:</b> <b>{score}/100</b> — {escape_html(tier_label)} · "
		f"Giá trị: <b>{int(revenue):,} ₫</b> · Thanh toán: {escape_html(payment)} "
		f"<i>(Nguồn AI: {escape_html(provider)})</i></p>"
	)

	if parsed and str(parsed.get("kich_ban") or "").strip():
		picks = []
		for it in parsed.get("ban_cheo") or []:
			if not isinstance(it, dict):
				continue
			code = str(it.get("ma") or "").strip()
			match = next((x for x in upsell_items if x.split(" (")[0] == code), None)
			if match and match not in [p[0] for p in picks]:
				picks.append((match, str(it.get("ly_do") or "").strip()))
		if not picks:
			picks = [(x, "") for x in upsell_items]
		upsell_li = "".join(
			f"<li>{escape_html(m)}{(' — ' + escape_html(r)) if r else ''}</li>" for m, r in picks
		)
		next_step = str(parsed.get("buoc_tiep_theo") or "").strip()
		analysis_html = (
			score_line
			+ f"<p><b>Skill A — Tư vấn:</b> {escape_html(str(parsed.get('tu_van') or cfg_tip))}</p>"
			+ f"<p><b>Gợi ý bán chéo:</b></p><ul>{upsell_li}</ul>"
			+ (f"<p><b>Bước tiếp theo (24h):</b> {escape_html(next_step)}</p>" if next_step else "")
		)
		suggested_script = str(parsed["kich_ban"]).strip()
	elif llm_text:
		analysis_html = score_line + f"<pre style='white-space:pre-wrap;font-family:inherit;margin:0'>{escape_html(llm_text)}</pre>"
		suggested_script = llm_text
	else:
		upsell_li = "".join(f"<li>{escape_html(x)}</li>" for x in upsell_items)
		analysis_html = (
			score_line
			+ f"<p><b>Skill A — Tư vấn & Bán chéo gợi ý:</b> {escape_html(cfg_tip)}</p>"
			+ f"<ul>{upsell_li}</ul>"
		)
		suggested_script = (
			f"Chào anh/chị {customer_name}, em là chuyên viên tư vấn Điện Máy Xanh hỗ trợ yêu cầu '{product}'. "
			f"Hiện sản phẩm đang có sẵn hàng hỗ trợ giao lắp Tận Tâm, ưu đãi {payment} và bảo hành 1 đổi 1 trong 30 ngày. "
			f"Em xin phép gửi kèm báo giá chi tiết và gói {', '.join(allowed_codes[:2])} để mình tối ưu chi phí ạ."
		)

	log_doc = frappe.get_doc({
		"doctype": "DMX AI Agent Log",
		"agent_role": SALES_COPILOT_ROLE,
		"skill_executed": f"Skill A+B: Tư vấn & Scoring ({doc.name})",
		"reference_doctype": doctype,
		"reference_docname": doc.name,
		"ai_score": score,
		"llm_provider": provider[:140],
		"executed_by": frappe.session.user,
		"analysis_summary": analysis_html,
		"suggested_script": suggested_script,
	}).insert(ignore_permissions=True)

	if cint(apply_actions):
		doc.check_permission("write")
		_apply_copilot_actions(doc, doctype, customer_name, score, analysis_html, suggested_script)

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
		"Bạn là DMX Pipeline Auditor - nhân viên ảo kiểm toán chỉ số CRM của Điện Máy Xanh. "
		"Viết tiếng Việt có dấu, văn bản thuần (không Markdown, không dấu *). Chỉ dựa trên số liệu được cung cấp, không bịa thêm số. "
		"Gồm: 1 câu chẩn đoán tổng quan, sau đó đúng 3 hành động ưu tiên đánh số 1., 2., 3. (mỗi hành động 1-2 câu, có người phụ trách và thời hạn).",
		metrics_summary + f" Chỉ số sức khỏe Pipeline: {health}%.",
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
		"llm_provider": provider[:140],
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
