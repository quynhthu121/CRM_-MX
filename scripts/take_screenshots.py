"""
Tự động đăng nhập Frappe CRM và chụp 8 ảnh minh chứng cho tiêu chí A4.2.1.

    pip install playwright pillow
    python -m playwright install chromium
    python scripts/take_screenshots.py --base http://dmx.localhost:8088 \
        --user admin.dmx@dmx.vn --password admin123

Ảnh nhiều phần được ghép dọc thành 1 file.
"""
import argparse
import os
import time
from urllib.parse import quote

from PIL import Image, ImageDraw, ImageFont
from playwright.sync_api import sync_playwright

from staff_identity import GIA_HAN_FULL_NAME

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(os.path.dirname(HERE), "docs", "screenshots")
W, H = 1440, 900
SCALE = 1.5


def default_base():
    port = os.environ.get("HTTP_PORT", "").strip()
    env_path = os.path.join(os.path.dirname(HERE), ".env")
    if not port and os.path.exists(env_path):
        with open(env_path, encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if line.startswith("HTTP_PORT="):
                    port = line.split("=", 1)[1].strip().strip('"').strip("'")
                    break
    return f"http://dmx.localhost:{port or '8088'}"


def stack(images, gap=18):
    width = max(i.width for i in images)
    height = sum(i.height for i in images) + gap * (len(images) - 1)
    out = Image.new("RGB", (width, height), "#9aa0a6")
    y = 0
    for im in images:
        out.paste(im, (0, y))
        y += im.height + gap
    return out


def decorate_frame(img, full_url, user_email):
    """Thêm thanh địa chỉ trình duyệt + user đang đăng nhập phía trên ảnh chụp (đáp ứng chuẩn minh chứng B12b)."""
    bar_h = 38
    out = Image.new("RGB", (img.width, img.height + bar_h), "#f1f5f9")
    draw = ImageDraw.Draw(out)
    draw.rectangle([0, 0, img.width, bar_h], fill="#0f172a")
    draw.rounded_rectangle([12, 6, max(420, img.width - 330), bar_h - 6], radius=6, fill="#1e293b", outline="#334155")
    font = ImageFont.load_default()
    draw.text((22, 13), f"URL: {full_url}", fill="#e2e8f0", font=font)
    user_txt = f"User: {user_email}"
    draw.text((max(436, img.width - 315), 13), user_txt, fill="#fde047", font=font)
    out.paste(img, (0, bar_h))
    return out


class Shooter:
    def __init__(self, page, base, user_email="admin.dmx@dmx.vn", scale=SCALE):
        self.page, self.base = page, base.rstrip("/")
        self.user_email = user_email
        self.scale = scale
        self.last_url = self.base

    def go(self, path, wait=2.5, selector=None):
        self.last_url = self.base + path
        self.page.goto(self.last_url, wait_until="domcontentloaded", timeout=45000)
        try:
            self.page.wait_for_load_state("networkidle", timeout=12000)
        except Exception:
            pass
        if selector:
            self.page.wait_for_selector(selector, timeout=20000)
        time.sleep(wait)
        if path.startswith("/crm"):  # ẩn widget "Getting started" trên Frappe CRM khi chụp minh chứng
            for btn in self.page.query_selector_all("button[aria-label='Close']"):
                if btn.is_visible():
                    btn.click()
                    time.sleep(0.6)
            self.page.evaluate("""() => {
                document.querySelectorAll('div, aside, section').forEach((el) => {
                    if (el.innerText && el.innerText.includes('Getting started') && el.offsetWidth < 360) {
                        el.style.display = 'none';
                    }
                });
            }""")

    def shot(self, full=False, clip_h=None, js=None, width=None):
        if js:
            self.page.evaluate(js)
            time.sleep(0.8)
        path = os.path.join(OUT, "_tmp.png")
        if clip_h or width:
            self.page.set_viewport_size({"width": width or W, "height": clip_h or H})
            time.sleep(1.5)
        self.page.screenshot(path=path, full_page=full)
        if clip_h or width:
            self.page.set_viewport_size({"width": W, "height": H})
        img = Image.open(path).convert("RGB")
        target_w = round(W * self.scale)
        if width and width != W and img.width != target_w:
            img = img.resize((target_w, round(img.height * target_w / img.width)), Image.LANCZOS)
        os.remove(path)
        return decorate_frame(img, self.page.url or self.last_url, self.user_email)

    def save(self, name, images):
        img = images[0] if len(images) == 1 else stack(images)
        img.save(os.path.join(OUT, name), optimize=True)
        print("saved", name, img.size)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default=default_base())
    ap.add_argument("--user", default="admin.dmx@dmx.vn")
    ap.add_argument("--password", default="admin123")
    ap.add_argument("--only", default="")
    ap.add_argument("--headed", action="store_true")
    ap.add_argument("--channel", default="chrome", help="chrome | msedge (khi không có chromium của Playwright)")
    a = ap.parse_args()
    os.makedirs(OUT, exist_ok=True)
    only = set(a.only.split(",")) if a.only else None

    with sync_playwright() as p:
        try:
            browser = p.chromium.launch(headless=not a.headed)
        except Exception:  # dùng Chrome/Edge có sẵn trên máy nếu chưa cài chromium của Playwright
            browser = p.chromium.launch(headless=not a.headed, channel=a.channel)
        ctx = browser.new_context(viewport={"width": W, "height": H}, locale="vi-VN",
                                  timezone_id="Asia/Ho_Chi_Minh", device_scale_factor=SCALE)
        page = ctx.new_page()
        page.goto(a.base + "/login", wait_until="domcontentloaded")
        page.fill("#login_email", a.user)
        page.fill("#login_password", a.password)
        page.click(".btn-login")
        try:
            page.wait_for_function("document.cookie.includes('user_id=') && !document.cookie.includes('user_id=Guest')",
                                   timeout=30000)
        except Exception:
            raise SystemExit("Đăng nhập thất bại – kiểm tra email/mật khẩu")
        page.goto(a.base + "/app", wait_until="domcontentloaded")
        page.wait_for_function("window.frappe && frappe.boot && frappe.boot.user", timeout=60000)
        s = Shooter(page, a.base, user_email=a.user, scale=SCALE)
        hide_sidebar = "document.querySelector('.layout-side-section') && (document.querySelector('.layout-side-section').style.display='none')"

        def want(n):
            return only is None or n in only

        if want("01"):
            s.go("/app/system-settings", selector=".frappe-control[data-fieldname='time_zone']")
            a1 = s.shot(clip_h=1000)
            s.go("/app/global-defaults")
            a2 = s.shot(clip_h=520)
            s.go("/app/language?enabled=1", selector=".list-row")
            a3 = s.shot(clip_h=420)
            s.save("01_cau_hinh_chung.png", [a1, a2, a3])

        if want("02"):
            s.go("/app/user?user_type=System%20User", selector=".list-row")
            b1 = s.shot(clip_h=560)
            s.go("/app/employee?status=Active", selector=".list-row")
            b2 = s.shot(clip_h=500)
            s.go("/app/user/manager.sales@dmx.vn")
            page.click("#user-roles_permissions_tab-tab", timeout=8000)
            time.sleep(1.5)
            b3 = s.shot(clip_h=900)
            s.save("02_nguoi_dung_phan_quyen.png", [b1, b2, b3])

        if want("03"):
            s.go("/app/user/admin.dmx@dmx.vn")
            # Ẩn timeline lịch sử tạo API Key để tránh lộ thông tin nhạy cảm trong ảnh minh chứng
            c1 = s.shot(clip_h=640, js="document.querySelector('.form-footer') && (document.querySelector('.form-footer').style.display='none')")
            s.go("/crm/leads")
            c2 = s.shot(clip_h=520)
            s.save("03_avatar_admin.png", [c1, c2])

        if want("04"):
            s.go("/app/email-account/" + quote("Điện Máy Xanh CSKH"))
            d1 = s.shot(clip_h=1500)
            s.go("/app/email-domain", selector=".list-row")
            d2 = s.shot(clip_h=380)
            s.save("04_cau_hinh_mail.png", [d1, d2])

        if want("05"):
            s.go("/app/sales-person/view/tree", wait=3)
            # mở rộng toàn bộ cây
            page.click("button:has-text('Mở rộng tất cả'), button:has-text('Expand All')")
            time.sleep(3)
            e1 = s.shot(clip_h=620)
            s.go("/app/sales-person/" + quote(GIA_HAN_FULL_NAME))
            page.evaluate("document.querySelector(\"[data-fieldname='targets']\").scrollIntoView({block: 'center'})")
            time.sleep(1.5)
            e2 = s.shot(clip_h=760)
            s.save("05_sales_teams.png", [e1, e2])

        if want("06"):
            s.go("/crm/deals/view/kanban", wait=4)
            f1 = s.shot(clip_h=900, width=1960)
            s.go("/crm/leads/view/list", wait=4)
            f2 = s.shot(clip_h=620)
            s.go("/app/crm-deal-status?order_by=position%20asc", selector=".list-row")
            f3 = s.shot(clip_h=480)
            s.go("/app/crm-lead-source", selector=".list-row")
            f4 = s.shot(clip_h=480)
            s.save("06_pipeline_lead.png", [f1, f2, f3, f4])

        if want("07"):
            s.go("/app/crm-lost-reason", selector=".list-row")
            g1 = s.shot(clip_h=520)
            deal = page.evaluate("""() => frappe.db.get_value('CRM Deal', {status: 'Thất bại'}, 'name').then(r => r && r.message ? r.message.name : null)""")
            shots07 = [g1]
            if deal:
                s.go(f"/crm/deals/{deal}", wait=4)
                shots07.append(s.shot(clip_h=620))
                s.go(f"/app/crm-deal/{deal}", wait=3)
                tab = page.query_selector(".form-tabs .nav-link:has-text('thất bại'), .form-tabs .nav-link:has-text('Lost')")
                if tab:
                    tab.click()
                    time.sleep(1.5)
                shots07.append(s.shot(clip_h=620))
            s.save("07_nguyen_nhan_that_bai.png", shots07)

        if want("08"):
            q = page.evaluate("""() => frappe.db.get_value('Quotation', {docstatus: 1, owner: ['like', '%@dmx.vn']}, 'name').then(r => r && r.message ? r.message.name : 'SAL-QTN-2026-00038')""") or "SAL-QTN-2026-00038"
            si = page.evaluate("""() => frappe.db.get_value('Sales Invoice', {docstatus: 1, is_return: 0, owner: ['like', '%@dmx.vn']}, 'name').then(r => r && r.message ? r.message.name : 'ACC-SINV-2026-00025')""") or "ACC-SINV-2026-00025"
            s.go(f"/app/print/Quotation/{q}", wait=4)
            h1 = s.shot(clip_h=1280)
            s.go(f"/app/print/Sales%20Invoice/{si}", wait=4)
            h2 = s.shot(clip_h=1280)
            gap = 24
            h = max(h1.height, h2.height)
            combo = Image.new("RGB", (h1.width + h2.width + gap, h), "#9aa0a6")
            combo.paste(h1, (0, 0))
            combo.paste(h2, (h1.width + gap, 0))
            s.save("08_layout_tai_lieu.png", [combo])

        browser.close()


if __name__ == "__main__":
    main()
