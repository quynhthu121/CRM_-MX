"""
Phần 5 - Script kiểm thử tự động đầu-cuối hệ thống Frappe CRM Điện Máy Xanh (verify_crm_system.py).
Chạy trong container:
    cd ~/frappe-bench/sites && ../env/bin/python /workspace/scripts/verify_crm_system.py dmx.localhost
"""
import json
import os
import sys
import urllib.request

import frappe
from frappe.desk.query_report import run as run_report

SITE = sys.argv[1] if len(sys.argv) > 1 else "dmx.localhost"
CHECKS = []


def check(name, ok, detail=""):
    CHECKS.append((name, bool(ok), str(detail)))
    tag = "PASS" if ok else "FAIL"
    print(f"[{tag}] {name}: {detail}", flush=True)


def cleanup_verify_data():
    """Xóa toàn bộ bản ghi test do webhook giả lập (đơn WOO-99002) tạo ra để không làm bẩn dữ liệu thật."""
    db = frappe.db
    db.commit()  # bỏ snapshot cũ (REPEATABLE READ) để thấy bản ghi webhook vừa commit ở tiến trình khác
    tag, phone, cust = "WOO-99002", "0908777666", "Lê Thị Verify"

    def kill(doctype, name):
        try:
            db.sql("delete from `tabCRM Notification` where reference_name=%s", (name,))
            doc = frappe.get_doc(doctype, name)
            if getattr(doc, "docstatus", 0) == 1:
                doc.cancel()
            frappe.delete_doc(doctype, name, force=1, ignore_permissions=True)
        except Exception as e:  # dọn dẹp không được làm hỏng kết quả kiểm thử
            print(f"[cleanup] bỏ qua {doctype} {name}: {e}", flush=True)

    for n in db.get_all("Sales Order", filters={"po_no": ["in", [tag, "WC-99002"]]}, pluck="name"):
        kill("Sales Order", n)
    deals = db.get_all("CRM Deal", filters={"next_step": ["like", f"%{tag}%"]}, pluck="name")
    for n in db.get_all("FCRM Note", filters={"title": ["like", f"%#99002%"]}, pluck="name"):
        kill("FCRM Note", n)
    for n in deals:
        kill("CRM Deal", n)
    for n in db.get_all("CRM Lead", filters={"mobile_no": phone}, pluck="name"):
        kill("CRM Lead", n)
    for n in db.get_all("CRM Organization", filters={"organization_name": cust}, pluck="name"):
        kill("CRM Organization", n)
    for n in db.get_all("Customer", filters={"customer_name": cust}, pluck="name"):
        kill("Customer", n)
    for n in db.get_all("Integration Request", filters={"data": ["like", "%99002%"]}, pluck="name"):
        kill("Integration Request", n)
    db.commit()


def main():
    os.chdir("/home/frappe/frappe-bench/sites")
    frappe.init(site=SITE)
    frappe.connect()
    frappe.set_user("Administrator")
    db = frappe.db

    try:
        # 1. Bảo mật & Tắt gửi mail thật (hoặc cho phép nếu chủ động bật MUTE_EMAILS=0)
        mute = frappe.get_site_config().get("mute_emails")
        mute_env = os.environ.get("MUTE_EMAILS", "1").strip()
        out_accts = db.count("Email Account", {"enable_outgoing": 1})
        keep_gmail = [
            (os.environ.get(k) or "").strip().lower()
            for k in ("OWNER_EMAIL", "TEACHER_EMAIL", "LECTURER_EMAIL")
            if (os.environ.get(k) or "").strip()
        ] or [""]
        gmail_enabled = db.sql(
            "SELECT COUNT(*) FROM tabUser WHERE enabled=1 AND name LIKE '%%@gmail.com' AND LOWER(name) NOT IN %s",
            (tuple(keep_gmail),),
        )[0][0]
        if mute_env == "0":
            check("P0. Email live đang bật (MUTE_EMAILS=0)", mute == 0, f"mute_emails={mute}, outgoing_accounts={out_accts}")
        else:
            check("P0. Tắt gửi mail thật (mute_emails & outgoing=0)", mute == 1 and out_accts == 0,
                  f"mute_emails={mute}, outgoing_accounts={out_accts}")
        check("P0. Đã disable user Gmail demo cũ", gmail_enabled == 0, f"enabled_gmail_users={gmail_enabled}")
        pause = frappe.get_site_config().get("pause_scheduler")
        check("P0. Scheduler không bị tạm dừng (pause_scheduler=0)", not pause, f"pause_scheduler={pause}")

        # 2. Cấu hình A4.2.1
        ar_cnt = db.count("Assignment Rule", {"disabled": 0})
        crm_sla_cnt = db.count("CRM Service Level Agreement", {"enabled": 1})
        erp_sla_cnt = db.count("Service Level Agreement", {"enabled": 1})
        lr_cnt = db.count("CRM Lost Reason")
        pf_ok = db.exists("Print Format", "Báo giá Điện Máy Xanh") and db.exists("Print Format", "Hóa đơn Điện Máy Xanh")
        check("P1. Assignment Rule >= 2", ar_cnt >= 2, f"count={ar_cnt}")
        check("P1. SLA >= 2 (CRM + ERPNext)", crm_sla_cnt >= 2 and erp_sla_cnt >= 2,
              f"CRM_SLA={crm_sla_cnt}, ERP_SLA={erp_sla_cnt}")
        check("P1. CRM Lost Reason >= 5", lr_cnt >= 5, f"count={lr_cnt}")
        check("P1. Print Format Báo giá & Hóa đơn DMX", bool(pf_ok), f"exists={bool(pf_ok)}")

        # 3. Dữ liệu sạch & đủ trường (A4.2.2 & A4.5)
        lead_cnt = db.count("CRM Lead")
        deal_cnt = db.count("CRM Deal")
        org_cnt = db.count("CRM Organization")
        item_cnt = db.count("Item", {"disabled": 0})
        note_cnt = db.count("FCRM Note")
        task_cnt = db.count("CRM Task")
        check("P2. Khối lượng dữ liệu (>=100 Lead, >=60 Deal, >=45 Org, >=20 Item)",
              lead_cnt >= 100 and deal_cnt >= 60 and org_cnt >= 45 and item_cnt >= 20,
              f"Lead={lead_cnt}, Deal={deal_cnt}, Org={org_cnt}, Item={item_cnt}, Note={note_cnt}, Task={task_cnt}")

        lead_bad = db.sql("""
            SELECT COUNT(*) FROM `tabCRM Lead`
            WHERE IFNULL(mobile_no,'')='' OR IFNULL(source,'')='' OR IFNULL(territory,'')=''
               OR IFNULL(lead_owner,'')='' OR IFNULL(annual_revenue,0)<=0
        """)[0][0]
        deal_bad = db.sql("""
            SELECT COUNT(*) FROM `tabCRM Deal`
            WHERE IFNULL(organization,'')='' OR IFNULL(source,'')='' OR IFNULL(territory,'')=''
               OR IFNULL(deal_owner,'')='' OR IFNULL(deal_value,0)<=0
               OR (status='Thất bại' AND IFNULL(lost_reason,'')='')
        """)[0][0]
        item_bad = db.sql("""
            SELECT COUNT(*) FROM tabItem
            WHERE disabled=0 AND (
                (is_stock_item=1 AND (IFNULL(standard_rate,0)<=0 OR IFNULL(valuation_rate,0)<=0))
                OR (is_stock_item=0 AND (IFNULL(standard_rate,0)<0 OR IFNULL(valuation_rate,0)<0))
            )
        """)[0][0]
        lead_months = len(db.sql("SELECT DISTINCT DATE_FORMAT(creation,'%Y-%m') FROM `tabCRM Lead`"))
        deal_months = len(db.sql("SELECT DISTINCT DATE_FORMAT(creation,'%Y-%m') FROM `tabCRM Deal`"))
        check("P2. 0 Lead/Deal/Item thiếu trường bắt buộc",
              lead_bad == 0 and deal_bad == 0 and item_bad == 0,
              f"lead_bad={lead_bad}, deal_bad={deal_bad}, item_bad={item_bad}")
        check("P2. Dữ liệu rải >= 6 tháng liên tiếp", lead_months >= 6 and deal_months >= 6,
              f"lead_months={lead_months}, deal_months={deal_months}")

        banh_cnt = db.count("Customer", {"customer_name": ["like", "%Bành Thị Bưởi%"]})
        check("P2. Không còn khách hàng mẫu 'Bành Thị Bưởi'", banh_cnt == 0, f"count={banh_cnt}")

        # 4. Webhook WooCommerce giả lập -> HTTP 200 OK
        old_ss_active = db.count("Server Script", {"name": ["in", ["DMX WooCommerce Order Webhook", "DMX WordPress Lead Webhook"]], "disabled": 0})
        check("P3. 2 Server Script cũ đã disable", old_ss_active == 0, f"active_old_scripts={old_ss_active}")

        payload = json.dumps({
            "id": 99002,
            "status": "processing",
            "currency": "VND",
            "total": "10490000",
            "billing": {
                "first_name": "Lê Thị", "last_name": "Verify",
                "phone": "+84908777666", "email": "verify.woo@example.com",
                "address_1": "128 Trần Quang Khải", "city": "TP. Hồ Chí Minh",
            },
            "line_items": [{"sku": "ML-DK-1HP", "name": "Máy lạnh Daikin Inverter 1 HP", "quantity": 1, "price": 10490000, "total": "10490000"}],
        }).encode("utf-8")
        headers = {"Content-Type": "application/json", "Host": SITE}
        secret = frappe.conf.get("dmx_webhook_secret")
        if secret:
            headers["X-DMX-Webhook-Token"] = str(secret)
        req = urllib.request.Request(
            "http://127.0.0.1:8000/api/method/dmx_crm_custom.api_webhook.woo_order_webhook",
            data=payload,
            headers=headers,
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=15) as resp:
            http_st = resp.status
            body = json.loads(resp.read().decode("utf-8")).get("message") or {}
        check("P3. Webhook WooCommerce HTTP 200 & tạo CRM Lead/Deal/Sales Order",
              http_st == 200 and body.get("status") == "ok" and bool(body.get("deal")) and bool(body.get("sales_order")),
              f"HTTP={http_st}, deal={body.get('deal')}, so={body.get('sales_order')}, owner={body.get('owner')}, ir={body.get('integration_request')}")
        cleanup_verify_data()

        shopee_cnt = db.count("DMX Shopee Order Importer") if db.exists("DocType", "DMX Shopee Order Importer") else 0
        check("P3. DMX Shopee Order Importer >= 1", shopee_cnt >= 1, f"count={shopee_cnt}")

        # 5. Script Reports & Dashboard Charts & KPI Number Cards (A4.6 & A4.9.2)
        for rep in ("DMX CRM Profitability Report", "DMX CLV and ABC Costing Report", "DMX CRM Conversion Funnel Report"):
            r = run_report(rep, filters={})
            rows = r.get("result") or []
            check(f"P4. Script Report '{rep}'", len(rows) > 0, f"rows={len(rows)}, has_chart={bool(r.get('chart'))}")

        from dmx_crm_custom import api_dashboard
        kpis = {
            "conversion_rate": api_dashboard.kpi_conversion_rate()["value"],
            "sla_rate": api_dashboard.kpi_sla_rate()["value"],
            "won_revenue": api_dashboard.kpi_won_revenue()["value"],
            "aov": api_dashboard.kpi_aov()["value"],
        }
        check("P4. Tất cả KPI Number Cards > 0", all(v > 0 for v in kpis.values()), json.dumps(kpis))

        dash_exists = db.exists("Dashboard", "DMX CRM Executive Dashboard")
        chart_cnt = db.count("Dashboard Chart", {"chart_name": ["like", "DMX - %"]})
        card_cnt = db.count("Number Card", {"label": ["like", "DMX - %"]})
        check("P4. Dashboard tổng hợp DMX & Charts/Cards",
              dash_exists and chart_cnt >= 7 and card_cnt >= 5,
              f"dashboard={bool(dash_exists)}, charts={chart_cnt}, cards={card_cnt}")

        cfs_cnt = db.count("CRM Form Script") if db.exists("DocType", "CRM Form Script") else 0
        check("P4. CRM Form Script >= 1", cfs_cnt >= 1, f"count={cfs_cnt}")

        pct_cards = ["DMX - Tỷ lệ chuyển đổi Lead sang Deal (%)", "DMX - Tỷ lệ đạt SLA (%)"]
        bad_curr = [c for c in pct_cards if db.exists("Number Card", c) and (db.get_value("Number Card", c, "currency") or "") != ""]
        check("P4. Number Card (%) có currency=''", len(bad_curr) == 0, f"bad_cards={bad_curr}")

        passed = sum(1 for _, ok, _ in CHECKS if ok)
        print(f"\n=== TỔNG KẾT KIỂM THỬ: {passed}/{len(CHECKS)} PASS ===", flush=True)
        if passed < len(CHECKS):
            sys.exit(1)
    finally:
        frappe.destroy()


if __name__ == "__main__":
    main()
