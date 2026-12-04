"""
Bộ script kiểm thử 6 kịch bản REST API & Webhook cho Frappe CRM Điện Máy Xanh (Tiêu chí A4.7 & A4.8).
Chạy từ máy host:
    python docs/api_tests/test_apis.py --base http://localhost:8088 --host dmx.localhost
Mặc định tự dọn dữ liệu test sau khi chạy; thêm --keep-data để giữ lại (chụp minh chứng).
"""
import argparse
import http.cookiejar
import json
import time
import urllib.error
import urllib.parse
import urllib.request

TEST_PHONE_LEAD = "09%08d" % (int(time.time()) % 100000000)  # SĐT mới mỗi lần chạy => kiểm tra nhánh INSERT
TEST_ORDER_ID = 99001


def req(opener, method, url, headers, body=None, allow_error=False):
    data = json.dumps(body).encode("utf-8") if body is not None else None
    r = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with opener.open(r, timeout=30) as resp:
            return resp.status, json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        if not allow_error:
            raise
        try:
            return e.code, json.loads(e.read().decode("utf-8"))
        except Exception:
            return e.code, {}


def cleanup(opener, base, h, lead_name, deal_name, so_name, woo_lead=None):
    """Xóa bản ghi test qua REST (SO -> CRM Notification -> Deal -> Lead)."""
    def delete(doctype, name):
        if not name:
            return
        url = f"{base}/api/resource/{urllib.parse.quote(doctype)}/{urllib.parse.quote(name)}"
        try:
            req(opener, "DELETE", url, h)
        except Exception as e:
            print(f"    (bỏ qua xóa {doctype} {name}: {e})")

    if so_name:
        try:
            req(opener, "POST", f"{base}/api/method/frappe.client.cancel", h, {"doctype": "Sales Order", "name": so_name})
        except Exception:
            pass
    delete("Sales Order", so_name)
    refs = [n for n in (lead_name, deal_name, woo_lead) if n]
    for dt, fld in (("CRM Notification", "reference_name"), ("FCRM Note", "reference_docname")):
        q = urllib.parse.urlencode({"filters": json.dumps([[fld, "in", refs]]), "limit_page_length": 100})
        try:
            _, res = req(opener, "GET", f"{base}/api/resource/{urllib.parse.quote(dt)}?{q}", h)
            for n in res.get("data", []):
                delete(dt, n["name"])
        except Exception as e:
            print(f"    (bỏ qua xóa {dt}: {e})")
    delete("CRM Deal", deal_name)
    delete("CRM Lead", lead_name)
    delete("CRM Lead", woo_lead)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default="http://localhost:8088")
    ap.add_argument("--host", default="dmx.localhost")
    ap.add_argument("--user", default="Administrator")
    ap.add_argument("--password", default="admin123")
    ap.add_argument("--keep-data", action="store_true", help="Không dọn bản ghi test sau khi chạy")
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

    # 2. POST WP Lead Form Webhook (SĐT mới + phương thức thanh toán dạng form WordPress)
    st, res = req(opener, "POST", f"{args.base}/api/method/dmx_crm_custom.api_webhook.wp_lead_webhook", h, {
        "full_name": "Nguyễn Văn Kiểm Thử",
        "phone": TEST_PHONE_LEAD,
        "email": "kiemthu.wp@example.com",
        "product_interest": "ML-DK-1HP",
        "payment_method": "Trả góp 0%",
        "note": "Test API A4.7/A4.8",
    })
    lead_name = (res.get("message") or {}).get("lead")
    print(f"[2] POST wp_lead_webhook (SĐT mới {TEST_PHONE_LEAD}): HTTP {st} -> {res.get('message')}")

    # 3. POST WooCommerce Order Webhook (tạo Lead + Deal + Sales Order)
    st, res = req(opener, "POST", f"{args.base}/api/method/dmx_crm_custom.api_webhook.woo_order_webhook", h, {
        "id": TEST_ORDER_ID,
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
    deal_name, so_name, woo_lead = msg.get("deal"), msg.get("sales_order"), msg.get("lead")
    print(f"[3] POST woo_order_webhook: HTTP {st} -> deal={deal_name}, so={so_name}, lead={msg.get('lead')}, owner={msg.get('owner')}")

    # 4. PUT Update Deal
    if deal_name:
        st, res = req(opener, "PUT", f"{args.base}/api/resource/CRM%20Deal/{urllib.parse.quote(deal_name)}", h, {
            "next_step": f"Đã xác nhận đơn WOO-{TEST_ORDER_ID} qua API PUT"
        })
        print(f"[4] PUT CRM Deal ({deal_name}): HTTP {st}")

    # 5. GET Customer Warranty Lookup (hợp lệ) + chặn truy vấn SĐT không hợp lệ
    st, res = req(opener, "GET", f"{args.base}/api/method/dmx_crm_custom.api_a49.dmx_check_warranty?phone=0901234567", h)
    print(f"[5] GET dmx_check_warranty: HTTP {st} -> {str(res.get('message'))[:120]}")
    st, res = req(opener, "GET", f"{args.base}/api/method/dmx_crm_custom.api_a49.dmx_check_warranty?phone=0", h)
    bad = (res.get("message") or {}).get("status")
    print(f"[5b] GET dmx_check_warranty?phone=0 (phải bị từ chối): HTTP {st} -> status={bad}")

    # 6. POST Query Report
    st, res = req(opener, "POST", f"{args.base}/api/method/frappe.desk.query_report.run", h, {
        "report_name": "DMX CRM Profitability Report",
        "filters": {},
    })
    rows = len((res.get("message") or {}).get("result") or [])
    print(f"[6] POST query_report (Profitability): HTTP {st} -> {rows} rows")

    if args.keep_data:
        print("Giữ lại dữ liệu test (--keep-data).")
    else:
        cleanup(opener, args.base, h, lead_name, deal_name, so_name, woo_lead)
        print("Đã dọn bản ghi test (Lead/Deal/Sales Order). Khách hàng/Organization WooCommerce được giữ lại để tái sử dụng.")


if __name__ == "__main__":
    main()