"""
Đặt lại mật khẩu mạnh cho Administrator và mọi tài khoản demo (idempotent).

Chính sách nhóm đã chốt: MỘT mật khẩu mạnh chung = ADMIN_PASSWORD trong .env.deploy
cho Administrator + mọi System User đang bật (kể cả OWNER_EMAIL). Tài khoản giảng viên
(TEACHER_EMAIL) giữ mật khẩu riêng do create_teacher_account.py cấp – script này không đụng tới.
Rủi ro đã ghi nhận: lộ mật khẩu chung = lộ mọi tài khoản demo.

THỨ TỰ: verify_crm_system.py xanh -> chạy script này -> chạy lại verify (verify không phụ thuộc mật khẩu).

Chạy TRONG container frappe của stack deploy:
    docker compose -f docker-compose.deploy.yml --env-file .env.deploy exec frappe bash -c \
      "cd ~/frappe-bench/sites && ../env/bin/python /workspace/deploy/harden_passwords.py dmx.localhost"

Không in mật khẩu. Danh sách tài khoản + mật khẩu chung ghi vào deploy/secrets/demo_accounts.txt.
"""
import os
import sys

import frappe
from frappe.utils.password import update_password

SECRETS_DIR = "/workspace/deploy/secrets"
OUT_FILE = os.path.join(SECRETS_DIR, "demo_accounts.txt")
TEACHER_CRED_FILE = os.path.join(SECRETS_DIR, "teacher_credentials.txt")
WEAK = {"admin123", "admin", "123456", "password", ""}


def log(msg):
    print(f"[harden] {msg}", flush=True)


def get_teacher_emails():
    emails = set()
    env_email = (os.environ.get("TEACHER_EMAIL") or "").strip().lower()
    if env_email:
        emails.add(env_email)
    if os.path.exists(TEACHER_CRED_FILE):
        with open(TEACHER_CRED_FILE, encoding="utf-8") as f:
            for line in f:
                if line.startswith("Email:"):
                    val = line.split(":", 1)[1].strip().lower()
                    if val:
                        emails.add(val)
    return emails


def main():
    site = sys.argv[1] if len(sys.argv) > 1 else os.environ.get("SITE_NAME", "dmx.localhost")
    password = os.environ.get("ADMIN_PASSWORD") or ""
    if password in WEAK or len(password) < 16:
        log("ADMIN_PASSWORD trống/yếu (< 16 ký tự hoặc admin123) – dừng. Sinh lại bằng deploy/gen_secrets.")
        sys.exit(2)
    teachers = get_teacher_emails()

    frappe.init(site=site, sites_path=".")
    frappe.connect()
    frappe.set_user("Administrator")
    try:
        users = frappe.get_all(
            "User",
            filters={"enabled": 1, "user_type": "System User", "name": ["not in", ["Guest"]]},
            pluck="name",
            order_by="name",
        )
        if "Administrator" not in users:
            users.insert(0, "Administrator")
        changed = []
        for u in users:
            if u.lower() in teachers:
                log("bỏ qua tài khoản giảng viên (mật khẩu riêng)")
                continue
            update_password(u, password, logout_all_sessions=True)
            changed.append(u)
        frappe.db.commit()
    finally:
        frappe.destroy()

    os.makedirs(SECRETS_DIR, exist_ok=True)
    fd = os.open(OUT_FILE, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        f.write("Tài khoản demo – mật khẩu CHUNG (= ADMIN_PASSWORD trong .env.deploy)\n")
        f.write(f"Mật khẩu: {password}\n\n")
        for u in changed:
            f.write(f"{u}\n")
    log(f"Đã đặt mật khẩu chung cho {len(changed)} tài khoản; danh sách ghi vào {OUT_FILE} (không hiển thị mật khẩu)")


if __name__ == "__main__":
    main()
