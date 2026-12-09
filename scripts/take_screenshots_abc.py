"""
Chụp 4 ảnh minh chứng Giai đoạn 2 (Custom App, Product Sync, Cost Center, Activity Type) vào screenshots/.

    pip install playwright pillow
    python -m playwright install chromium
    python scripts/take_screenshots_abc.py --base http://dmx.localhost:8088 \
        --user admin.dmx@dmx.vn --password admin123

Dùng lại hàm của take_screenshots.py. Một ảnh lỗi không làm dừng các ảnh còn lại.
"""
import argparse
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import take_screenshots as ts  # noqa: E402
from playwright.sync_api import sync_playwright  # noqa: E402

OUT = os.path.join(os.path.dirname(HERE), "screenshots")
ts.OUT = OUT  # Shooter.shot() ghi file tạm vào ts.OUT
W, H = ts.W, ts.H


def doctype_exists(page, dt):
    return page.evaluate(
        "(dt) => frappe.xcall('frappe.client.get_count', {doctype: 'DocType', filters: {name: dt}})", dt) > 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default=ts.default_base())
    ap.add_argument("--user", default="admin.dmx@dmx.vn")
    ap.add_argument("--password", default="admin123")
    ap.add_argument("--only", default="")
    ap.add_argument("--headed", action="store_true")
    ap.add_argument("--channel", default="chrome", help="chrome | msedge (khi không có chromium của Playwright)")
    a = ap.parse_args()
    os.makedirs(OUT, exist_ok=True)
    only = set(a.only.split(",")) if a.only else None
    failed = []

    with sync_playwright() as p:
        try:
            browser = p.chromium.launch(headless=not a.headed)
        except Exception:
            browser = p.chromium.launch(headless=not a.headed, channel=a.channel)
        ctx = browser.new_context(viewport={"width": W, "height": H}, locale="vi-VN",
                                  timezone_id="Asia/Ho_Chi_Minh", device_scale_factor=ts.SCALE)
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
        # Sau đăng nhập Frappe tự chuyển hướng sang /app; goto() ngay lúc đó có thể bị ERR_ABORTED -> thử lại
        time.sleep(3)
        for attempt in range(4):
            try:
                page.goto(a.base + "/app", wait_until="domcontentloaded")
                break
            except Exception as e:  # noqa: BLE001
                if "ERR_ABORTED" not in str(e) or attempt == 3:
                    raise
                time.sleep(3)
        page.wait_for_function("window.frappe && frappe.boot && frappe.boot.user", timeout=60000)
        s = ts.Shooter(page, a.base, user_email=a.user, scale=ts.SCALE)

        def want(n):
            return only is None or n in only

        def run(n, fn):
            if not want(n):
                return
            try:
                fn()
            except Exception as e:  # noqa: BLE001
                failed.append(n)
                print(f"!! ảnh {n} lỗi: {e}")

        # 09 – Installed Applications + Module Def
        def shot09():
            s.go("/app/installed-applications", wait=3)
            i1 = s.shot(clip_h=760)
            s.go("/app/module-def", selector=".list-row")
            i2 = s.shot(clip_h=480)
            s.save("09_installed_apps_dmx_crm_custom.png", [i1, i2])

        # 10 – Bidirectional Product Sync
        def shot10():
            imgs = []
            for dt, slug in (("ERPNext CRM Settings", "erpnext-crm-settings"), ("FCRM Settings", "fcrm-settings")):
                if not doctype_exists(page, dt):
                    continue
                s.go(f"/app/{slug}", wait=3)
                page.evaluate("""() => { const el = document.querySelector("[data-fieldname='sync_products']");
                                         if (el) el.scrollIntoView({block: 'center'}); }""")
                time.sleep(1)
                imgs.append(s.shot(clip_h=760))
                if page.query_selector("[data-fieldname='sync_products']"):
                    break  # đã thấy field cần chụp
            if not imgs:
                raise RuntimeError("không có doctype settings của CRM")
            s.save("10_fcrm_bidirectional_product_sync.png", imgs)

        # 11 – cây Cost Center
        def shot11():
            s.go("/app/cost-center/view/tree", wait=3)
            btn = page.query_selector("button:has-text('Mở rộng tất cả'), button:has-text('Expand All')")
            if btn:
                btn.click()
                time.sleep(3)
            s.save("11_cost_center_tree.png", [s.shot(clip_h=620)])

        # 12 – Activity Type kèm Costing Rate (Report view, chỉ các loại có costing_rate > 0)
        def shot12():
            s.go("/app/activity-type", wait=2)
            page.evaluate("""() => frappe.model.user_settings.save('Activity Type', 'Report', {fields: [
                ['name', 'Activity Type'], ['costing_rate', 'Activity Type']]})""")
            time.sleep(2)
            s.go("/app/activity-type/view/report?costing_rate=%5B%22%3E%22%2C0%5D", wait=4)
            page.evaluate("""() => {
                document.querySelectorAll('.dt-cell__content--header-1, .dt-cell__content--col-1').forEach(el => {
                    el.style.minWidth = '320px';
                    el.style.width = '320px';
                });
                document.querySelectorAll('.dt-cell__content--header-2, .dt-cell__content--col-2').forEach(el => {
                    el.style.minWidth = '240px';
                    el.style.width = '240px';
                });
            }""")
            time.sleep(1)
            s.save("12_activity_type_costing_rate.png", [s.shot(clip_h=560)])

        run("09", shot09)
        run("10", shot10)
        run("11", shot11)
        run("12", shot12)
        browser.close()

    if failed:
        raise SystemExit(f"Các ảnh lỗi: {', '.join(failed)} – chụp lại bằng --only {','.join(failed)}")


if __name__ == "__main__":
    main()
