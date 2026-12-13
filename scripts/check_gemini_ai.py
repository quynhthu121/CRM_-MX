"""Kiểm tra tích hợp Gemini cho AI Agent (không in API key).

Chạy (PowerShell, thư mục gốc repo):
  docker compose exec frappe bash -c "cd /home/frappe/frappe-bench/sites && ../env/bin/python /workspace/scripts/check_gemini_ai.py dmx.localhost"
Kết quả ĐẠT khi cả 3 bước đều in "Google Gemini (...)".
Lưu ý: bước 2 và 3 tạo 2 bản ghi DMX AI Agent Log thật (không tạo Note/Task).
"""
import sys

import frappe

SITE = sys.argv[1] if len(sys.argv) > 1 else "dmx.localhost"
frappe.init(site=SITE, sites_path=".")
frappe.connect()
frappe.set_user("Administrator")
try:
	from dmx_crm_custom import api_ai_agent as A

	ok_all = True
	r = A.check_llm_connection()
	print("[1] Kết nối Gemini")
	print("    key đã cấu hình :", r["gemini_key_configured"], "| nguồn:", r["key_source"])
	print("    thứ tự model    :", ", ".join(r["models_tried_in_order"]))
	print("    kết quả         :", "ĐẠT" if r["ok"] else "KHÔNG ĐẠT", "|", r["provider"] or r["error"], f"| {r['seconds']}s")
	if r["reply"]:
		print("    Gemini trả lời  :", r["reply"])
	ok_all &= bool(r["ok"])

	deal = frappe.get_all("CRM Deal", order_by="modified desc", limit=1, pluck="name")
	if deal:
		c = A.run_sales_copilot("CRM Deal", deal[0], apply_actions=0)
		gem = str(c["provider"]).startswith("Google Gemini")
		ok_all &= gem
		print(f"[2] Sales Copilot trên {deal[0]}: {'ĐẠT' if gem else 'KHÔNG ĐẠT'} | {c['provider']} | điểm {c['score']} | log {c['log_name']}")
		print("    Kịch bản:", (c["suggested_script"] or "")[:300].replace("\n", " "))
	else:
		print("[2] Bỏ qua: chưa có CRM Deal")

	a = A.run_pipeline_auditor()
	gem = str(a["provider"]).startswith("Google Gemini")
	ok_all &= gem
	print(f"[3] Pipeline Auditor: {'ĐẠT' if gem else 'KHÔNG ĐẠT'} | {a['provider']} | sức khỏe {a['health_score']}% | log {a['log_name']}")
	print("    Đề xuất:", (a["suggested_script"] or "")[:300].replace("\n", " "))
	print("\nTỔNG KẾT:", "ĐẠT – Gemini đang chạy thật" if ok_all else "CHƯA ĐẠT – xem thông báo lỗi ở trên")
finally:
	frappe.destroy()
