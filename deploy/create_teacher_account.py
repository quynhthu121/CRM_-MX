"""
Tạo/cập nhật tài khoản System Manager cho giảng viên (idempotent) và kiểm chứng đăng nhập.

Chạy TRONG container frappe của stack deploy:
    docker compose -f docker-compose.deploy.yml --env-file .env.deploy exec frappe bash -c \
      "cd ~/frappe-bench/sites && ../env/bin/python /workspace/deploy/create_teacher_account.py dmx.localhost"

Tham số thêm:
    --rotate   sinh mật khẩu mới dù tài khoản đã có (mặc định: giữ mật khẩu đã cấp)
    --delete   xoá tài khoản (dùng để dọn tài khoản test, ví dụ teacher-test@example.com)

Biến môi trường: TEACHER_EMAIL, TEACHER_FULL_NAME (bắt buộc), DMX_DOMAIN, DMX_PUBLIC_PORT (để ghi URL).
Mật khẩu KHÔNG in ra màn hình; được ghi vào /workspace/deploy/secrets/teacher_credentials.txt
(= deploy/secrets/ trong repo trên máy chủ, đã nằm trong .gitignore).
"""
import json
import os
import secrets
import string
import sys
import urllib.error
import urllib.parse
import urllib.request

import frappe
from frappe.utils.password import update_password

SECRETS_DIR = "/workspace/deploy/secrets"
CRED_FILE = os.path.join(SECRETS_DIR, "teacher_credentials.txt")

# Vai trò tối thiểu: System Manager (toàn quyền quản trị + thấy mọi Lead/Deal theo permissions.py),
# Sales Manager / Sales Master Manager / Sales User (vào /crm, Quotation, Sales Order, danh mục bán hàng),
# Accounts User (Sales Invoice, báo cáo lợi nhuận/CLV). Không thêm HR/Maintenance/Workspace Manager.
TEACHER_ROLES = ["System Manager", "Sales Manager", "Sales Master Manager", "Sales User", "Accounts User"]
COUNT_DOCTYPES = ["CRM Lead", "CRM Deal", "Quotation", "Sales Order"]


def log(msg):
    print(f"[teacher] {msg}", flush=True)


def gen_password(n=20):
    alphabet = string.ascii_letters + string.digits
    while True:
        pw = "".join(secrets.choice(alphabet) for _ in range(n))
        if any(c.islower() for c in pw) and any(c.isupper() for c in pw) and any(c.isdigit() for c in pw):
            return pw


def public_url():
    domain = (os.environ.get("DMX_DOMAIN") or "").strip()
    port = (os.environ.get("DMX_PUBLIC_PORT") or "443").strip()
    if not domain:
        return "(chưa đặt DMX_DOMAIN)"
    return f"https://{domain}" if port == "443" else f"https://{domain}:{port}"


def read_saved_password(email):
    if not os.path.exists(CRED_FILE):
        return None
    data = {}
    with open(CRED_FILE, encoding="utf-8") as f:
        for line in f:
            if ":" in line:
                k, v = line.split(":", 1)
                data[k.strip()] = v.strip()
    return data.get("Mật khẩu") if data.get("Email", "").lower() == email else None


def write_credentials(email, full_name, password):
    os.makedirs(SECRETS_DIR, exist_ok=True)
    url = public_url()
    fd = os.open(CRED_FILE, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        f.write("Tài khoản giảng viên – hệ thống CRM & SRM Điện Máy Xanh\n")
        f.write(f"Họ tên: {full_name}\n")
        f.write(f"URL: {url}/crm  (giao diện CRM)  |  {url}/app  (ERPNext Desk)\n")
        f.write(f"Email: {email}\n")
        f.write(f"Mật khẩu: {password}\n")
        f.write("Gửi cho thầy qua kênh riêng; không đưa file này lên Git.\n")
    try:
        os.chmod(CRED_FILE, 0o600)
    except OSError:
        pass


# ------------------------------------------------------------------ kiểm chứng qua HTTP
def http(method, path, site, cookie=None, data=None):
    headers = {"Host": site, "Accept": "application/json"}
    body = None
    if data is not None:
        body = urllib.parse.urlencode(data).encode()
        headers["Content-Type"] = "application/x-www-form-urlencoded"
    if cookie:
        headers["Cookie"] = cookie
    req = urllib.request.Request(f"http://127.0.0.1:8000{path}", data=body, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return r.status, r.headers, r.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        return e.code, e.headers, e.read().decode("utf-8", "replace")


def verify_login(site, email, password, admin_counts):
    ok = True
    st, headers, _ = http("POST", "/api/method/login", site, data={"usr": email, "pwd": password})
    sid = None
    for c in headers.get_all("Set-Cookie") or []:
        if c.startswith("sid="):
            sid = c.split(";", 1)[0]
    log(f"Đăng nhập HTTP: status={st}, có session={'có' if sid and sid != 'sid=Guest' else 'không'}")
    if st != 200 or not sid or sid == "sid=Guest":
        return False
    for page in ("/app", "/crm"):
        st, _, _ = http("GET", page, site, cookie=sid)
        log(f"Mở {page}: status={st}")
        ok &= st == 200
    for dt in COUNT_DOCTYPES:
        q = urllib.parse.urlencode({"doctype": dt})
        st, _, body = http("GET", f"/api/method/frappe.client.get_count?{q}", site, cookie=sid)
        seen = json.loads(body).get("message") if st == 200 else None
        same = seen == admin_counts[dt]
        log(f"{dt}: thầy thấy {seen} / Administrator thấy {admin_counts[dt]} -> {'KHỚP' if same else 'LỆCH'}")
        ok &= same
    http("GET", "/api/method/logout", site, cookie=sid)
    return ok


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    flags = {a for a in sys.argv[1:] if a.startswith("--")}
    site = args[0] if args else os.environ.get("SITE_NAME", "dmx.localhost")
    email = (os.environ.get("TEACHER_EMAIL") or "").strip().lower()
    full_name = (os.environ.get("TEACHER_FULL_NAME") or "").strip()
    if not email or not full_name:
        log("Thiếu TEACHER_EMAIL hoặc TEACHER_FULL_NAME – dừng (không tự đoán).")
        sys.exit(2)
    if email.endswith("@gmail.com"):
        log("CẢNH BÁO: email @gmail.com sẽ làm mục P0 của verify_crm_system.py FAIL.")

    frappe.init(site=site, sites_path=".")
    frappe.connect()
    frappe.set_user("Administrator")
    try:
        if "--delete" in flags:
            if frappe.db.exists("User", email):
                frappe.delete_doc("User", email, force=True, ignore_permissions=True)
                frappe.db.commit()
                log(f"Đã xoá tài khoản {email}")
            if os.path.exists(CRED_FILE) and read_saved_password(email) is not None:
                os.remove(CRED_FILE)
                log("Đã xoá file thông tin đăng nhập tương ứng")
            return

        existed = frappe.db.exists("User", email)
        user = frappe.get_doc("User", email) if existed else frappe.new_doc("User")
        if not existed:
            user.email = email
        user.send_welcome_email = 0
        user.first_name = full_name
        user.middle_name = ""
        user.last_name = ""
        user.language = "vi"
        user.time_zone = "Asia/Ho_Chi_Minh"
        user.user_type = "System User"
        user.enabled = 1
        user.save(ignore_permissions=True)
        user.add_roles(*TEACHER_ROLES)

        password = None if "--rotate" in flags else read_saved_password(email)
        if not existed or password is None:
            password = gen_password()
            update_password(email, password)
            write_credentials(email, full_name, password)
            log(f"Đã đặt mật khẩu mới, ghi vào {CRED_FILE} (không hiển thị)")
        else:
            log("Tài khoản đã có – giữ nguyên mật khẩu đã cấp (dùng --rotate để đổi)")
        frappe.db.commit()
        log(f"{'Cập nhật' if existed else 'Tạo'} tài khoản {email}, vai trò: {', '.join(TEACHER_ROLES)}")

        admin_counts = {dt: frappe.db.count(dt) for dt in COUNT_DOCTYPES}
    finally:
        frappe.destroy()

    ok = verify_login(site, email, password, admin_counts)
    log("KIỂM CHỨNG: ĐẠT" if ok else "KIỂM CHỨNG: CHƯA ĐẠT (xem các dòng phía trên)")
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
