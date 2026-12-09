"""
Chụp ảnh minh chứng (A4.9 / A4.10) cho giao diện "Điều phối đơn dịch vụ" chạy trên dmx.localhost.

    pip install playwright pillow
    python -m playwright install chromium
    python scripts/take_screenshots_dispatch.py --base http://dmx.localhost:8088 \
        --user admin.dmx@dmx.vn --password admin123

Ảnh lưu vào screenshots/. Dùng lại hàm của take_screenshots.py.
"""
import argparse
import os
import sys
import time

from playwright.sync_api import sync_playwright

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import take_screenshots as ts  # noqa: E402

ts.OUT = os.path.join(os.path.dirname(HERE), "screenshots")
ORD = "ORD-2026-8801"
SHOTS = [
    # file, đường dẫn Desk, selector chờ, chiều cao
    ("13_dispatch_tong_quan_crm.png", "/app/dmx-dispatch/overview", ".sd-kpis", 900),
    ("14_dispatch_danh_sach.png", "/app/dmx-dispatch", ".sd-row", 900),
    ("15_dispatch_chi_tiet_don.png", f"/app/dmx-dispatch/order/{ORD}", ".sd-bcard", 1300),
    ("16_dispatch_de_xuat_lich.png", f"/app/dmx-dispatch/reschedule/{ORD}/2", ".sd-slot", 900),
    ("17_dispatch_phan_cong.png", "/app/dmx-dispatch/assign/ORD-2026-8802/1", ".sd-steps", 1000),
    ("18_dispatch_ban_giao.png", "/app/dmx-dispatch/handover/ORD-2026-8806/1", ".sd-table", 1000),
    ("19_dispatch_doi_soat.png", "/app/dmx-dispatch/reconcile/ORD-2026-8803", ".sd-table", 900),
    ("20_dispatch_sau_ban.png", "/app/dmx-dispatch/aftersales/ORD-2026-8803", ".sd-card", 1100),
    ("21_dispatch_khao_sat.png", "/app/dmx-dispatch/survey/ORD-2026-8805/1", ".sd-form", 1400),
]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default=ts.default_base())
    ap.add_argument("--user", default="admin.dmx@dmx.vn")
    ap.add_argument("--password", default="admin123")
    ap.add_argument("--only", default="", help="vd: 14,15")
    ap.add_argument("--headed", action="store_true")
    ap.add_argument("--channel", default="chrome")
    a = ap.parse_args()
    os.makedirs(ts.OUT, exist_ok=True)
    only = set(a.only.split(",")) if a.only else None

    with sync_playwright() as p:
        try:
            browser = p.chromium.launch(headless=not a.headed)
        except Exception:
            browser = p.chromium.launch(headless=not a.headed, channel=a.channel)
        ctx = browser.new_context(viewport={"width": ts.W, "height": ts.H}, locale="vi-VN",
                                  timezone_id="Asia/Ho_Chi_Minh", device_scale_factor=1)
        page = ctx.new_page()
        page.goto(a.base + "/login", wait_until="domcontentloaded")
        page.fill("#login_email", a.user)
        page.fill("#login_password", a.password)
        page.click(".btn-login")
        page.wait_for_function("document.cookie.includes('user_id=') && !document.cookie.includes('user_id=Guest')", timeout=30000)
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
        s = ts.Shooter(page, a.base, user_email=a.user, scale=1)
        for fname, path, selector, h in SHOTS:
            if only and fname[:2] not in only:
                continue
            s.go(path, selector=selector, wait=2.5)
            page.evaluate("document.querySelector('.layout-side-section') && (document.querySelector('.layout-side-section').style.display='none')")
            s.save(fname, [s.shot(clip_h=h)])
        browser.close()
    print("Xong – ảnh trong", ts.OUT)


if __name__ == "__main__":
    main()
