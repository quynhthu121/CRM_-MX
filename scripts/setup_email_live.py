"""
Bật Email 2 chiều thật (Gmail SMTP/IMAP) cho tiêu chí A3 & C2b khi triển khai trên VPS.
Chỉ bật khi đã cấu hình SMTP_EMAIL và GMAIL_APP_PASSWORD trong .env.

Chạy trong container:
    cd ~/frappe-bench/sites && ../env/bin/python /workspace/scripts/setup_email_live.py dmx.localhost
"""
import os
import sys

import frappe
from frappe.installer import update_site_config

SITE = sys.argv[1] if len(sys.argv) > 1 else "dmx.localhost"


def main():
	smtp_email = (os.environ.get("SMTP_EMAIL") or "").strip().lower()
	app_pw = (os.environ.get("GMAIL_APP_PASSWORD") or "").strip()
	if not smtp_email or not app_pw:
		raise SystemExit("[EMAIL-LIVE] Thiếu SMTP_EMAIL hoặc GMAIL_APP_PASSWORD trong .env!")

	os.chdir("/home/frappe/frappe-bench/sites")
	frappe.init(site=SITE)
	frappe.connect()
	frappe.set_user("Administrator")
	try:
		update_site_config("mute_emails", 0)
		if not frappe.db.exists("Email Domain", "gmail.com"):
			frappe.get_doc({
				"doctype": "Email Domain",
				"domain_name": "gmail.com",
				"email_server": "imap.gmail.com",
				"use_imap": 1,
				"use_ssl": 1,
				"incoming_port": 993,
				"smtp_server": "smtp.gmail.com",
				"use_tls": 1,
				"smtp_port": 587,
			}).insert(ignore_permissions=True)

		acc_name = "DMX Gmail Gateway"
		if frappe.db.exists("Email Account", acc_name):
			doc = frappe.get_doc("Email Account", acc_name)
		else:
			doc = frappe.new_doc("Email Account")
			doc.email_account_name = acc_name
		doc.email_id = smtp_email
		doc.domain = "gmail.com"
		doc.email_server = "imap.gmail.com"
		doc.use_imap = 1
		doc.use_ssl = 1
		doc.incoming_port = 993
		doc.smtp_server = "smtp.gmail.com"
		doc.use_tls = 1
		doc.smtp_port = 587
		doc.password = app_pw
		doc.awaiting_password = 0
		doc.enable_incoming = 1
		doc.default_incoming = 1
		doc.enable_outgoing = 1
		doc.default_outgoing = 1
		doc.append_to = "CRM Lead"
		doc.always_use_account_email_id_as_sender = 1
		doc.save(ignore_permissions=True)
		frappe.db.commit()
		print(f"[EMAIL-LIVE] Đã bật SMTP/IMAP Gmail cho {smtp_email} (mute_emails=0, append_to=CRM Lead).")
	finally:
		frappe.destroy()


if __name__ == "__main__":
	main()
