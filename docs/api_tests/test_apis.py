"""
Bộ script kiểm thử 6 kịch bản REST API & Webhook cho Frappe CRM Điện Máy Xanh (Tiêu chí A4.7 & A4.8).
Chạy từ máy host:
    python docs/api_tests/test_apis.py --base http://localhost:8088 --host dmx.localhost
"""
import argparse
import json
import urllib.request
import urllib.parse
import http.cookiejar


def req(opener, method, url, headers, body=None):
    data = json.dumps(body).encode("utf-8") if body is not None else None
    r = urllib.request.Request(url, data=data, headers=headers, method=method)
    with opener.open(r, timeout=20) as resp:
        return resp.status, json.loads(resp.read().decode("utf-8"))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default="http://localhost:8088")
    ap.add_argument("--host", default="dmx.localhost")
    ap.add_argument("--user", default="Administrator")
    ap.add_argument("--password", default="admin123")
    args = ap.parse_args()

    cj = http.cookiejar.CookieJar()
    opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(cj))
    h = {"Content-Type": "application/json", "Host": args.host}

    # 0. Login
    st, res = req(opener, "POST", f"{args.base}/api/method/login", h, {"usr": args.user, "pwd": args.password})
    print(f"[0] Login: HTTP {st} -> {res.get('message')}")

    # 1. GET CRM Lead list
    q = urllib.parse.urlencode({"fields": json.dumps(["name", "lead_name", "source", "status"]), "limit_page_length": 5})
    st, res = req(opener, "GET", f"{args.base}/api/resource/CRM%20Lead?{q}", h)
    print(f"[1] GET CRM Lead: HTTP {st} -> {len(res.get('data', []))} rows")

    # 2. POST WP Lead Form Webhook
    st, res = req(opener, "POST", f"{args.base}/api/method/dmx_crm_custom.api_webhook.wp_lead_webhook", h, {
        "full_name": "Nguyễn Văn Kiểm Thử",
        "phone": "0909123456",
        "email": "kiemthu.wp@example.com",
        "product_interest": "ML-DK-1HP",
        "payment_method": "Trả góp 0%",
        "note": "Test API A4.7/A4.8",
    })
    print(f"[2] POST wp_lead_webhook: HTTP {st} -> {res.get('message')}")

    # 3. POST WooCommerce Order Webhook
    st, res = req(opener, "POST", f"{args.base}/api/method/dmx_crm_custom.api_webhook.woo_order_webhook", h, {
        "id": 99001,
        "status": "processing",
        "currency": "VND",
        "total": "13490000",
        "billing": {
            "first_name": "Trần Minh",
            "last_name": "Quân",
            "phone": "+84918222333",
            "email": "tranminhquan@example.com",
            "address_1": "227 Nguyễn Văn Cừ, Q.5",
            "city": "TP. Hồ Chí Minh",
        },
        "line_items": [
            {"sku": "ML-PN-15HP", "name": "Máy lạnh Panasonic Inverter 1.5 HP", "quantity": 1, "price": 13490000, "total": "13490000"}
        ],
    })
    msg = res.get("message") or {}
    deal_name = msg.get("deal")
    print(f"[3] POST woo_order_webhook: HTTP {st} -> deal={deal_name}, lead={msg.get('lead')}, owner={msg.get('owner')}")

    # 4. PUT Update Deal
    if deal_name:
        st, res = req(opener, "PUT", f"{args.base}/api/resource/CRM%20Deal/{urllib.parse.quote(deal_name)}", h, {
            "next_step": "Đã xác nhận đơn WOO-99001 qua API PUT"
        })
        print(f"[4] PUT CRM Deal ({deal_name}): HTTP {st}")

    # 5. GET Customer Warranty Lookup
    st, res = req(opener, "GET", f"{args.base}/api/method/dmx_crm_custom.api_a49.dmx_check_warranty?phone=0901234567", h)
    print(f"[5] GET dmx_check_warranty: HTTP {st} -> {str(res.get('message'))[:120]}")

    # 6. POST Query Report
    st, res = req(opener, "POST", f"{args.base}/api/method/frappe.desk.query_report.run", h, {
        "report_name": "DMX CRM Profitability Report",
        "filters": {},
    })
    rows = len((res.get("message") or {}).get("result") or [])
    print(f"[6] POST query_report (Profitability): HTTP {st} -> {rows} rows")


if __name__ == "__main__":
    main()
