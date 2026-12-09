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


def cleanup(opener, base, h, lead_name, deal_name, so_name, woo_lead=None, cust_name=None, org_name=None):
    """Xóa toàn bộ bản ghi test qua REST (SO -> Notification/Note -> Deal -> Lead -> Customer/Org/Integration Request)."""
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
    for dt, fld in (("CRM Notification", "reference_name"), ("FCRM Note", "reference_docname"), ("Integration Request", "reference_docname")):
        if not refs:
            continue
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
    delete("CRM Organization", org_name)
    delete("Customer", cust_name)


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
    assert st == 200 and res.get("message") == "Logged In", f"Login failed: {st} {res}"
    print(f"[0] Login: HTTP {st} -> {res.get('message')}")

    # 1. GET CRM Lead list
    q = urllib.parse.urlencode({"fields": json.dumps(["name", "lead_name", "source", "status"]), "limit_page_length": 5})
    st, res = req(opener, "GET", f"{args.base}/api/resource/CRM%20Lead?{q}", h)
    assert st == 200 and isinstance(res.get("data"), list) and len(res["data"]) > 0, f"GET CRM Lead failed: {st}"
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
    msg2 = res.get("message") or {}
    lead_name = msg2.get("lead")
    assert st == 200 and msg2.get("status") == "ok" and lead_name, f"wp_lead_webhook failed: {st} {res}"
    print(f"[2] POST wp_lead_webhook (SĐT mới {TEST_PHONE_LEAD}): HTTP {st} -> {msg2}")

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
    cust_name = msg.get("customer")
    assert st == 200 and msg.get("status") == "ok" and deal_name and so_name, f"woo_order_webhook failed: {st} {res}"
    print(f"[3] POST woo_order_webhook: HTTP {st} -> deal={deal_name}, so={so_name}, lead={woo_lead}, owner={msg.get('owner')}")

    # 4. PUT Update Deal (giữ thẻ WOO-99001 & chuyển sang Hoàn tất)
    st, res = req(opener, "PUT", f"{args.base}/api/resource/CRM%20Deal/{urllib.parse.quote(deal_name)}", h, {
        "status": "Hoàn tất",
        "next_step": f"Đã xác nhận và hoàn tất đơn WOO-{TEST_ORDER_ID} qua API PUT",
    })
    deal_data = res.get("data") or {}
    assert st == 200 and deal_data.get("status") == "Hoàn tất" and f"WOO-{TEST_ORDER_ID}" in (deal_data.get("next_step") or ""), f"PUT Deal failed: {st} {res}"
    print(f"[4] PUT CRM Deal ({deal_name}): HTTP {st} -> status={deal_data.get('status')}")

    # 5. GET Customer Warranty Lookup (hợp lệ) + chặn truy vấn SĐT không hợp lệ
    st, res = req(opener, "GET", f"{args.base}/api/method/dmx_crm_custom.api_a49.dmx_check_warranty?phone=0909123456", h)
    assert st == 200 and isinstance(res.get("message"), dict), f"Warranty lookup failed: {st} {res}"
    print(f"[5] GET dmx_check_warranty: HTTP {st} -> {str(res.get('message'))[:120]}")
    st, res = req(opener, "GET", f"{args.base}/api/method/dmx_crm_custom.api_a49.dmx_check_warranty?phone=0", h, allow_error=True)
    bad = (res.get("message") or {}).get("status") if isinstance(res.get("message"), dict) else None
    assert st >= 400 or bad == "error", f"Invalid phone should be rejected: {st} {res}"
    print(f"[5b] GET dmx_check_warranty?phone=0 (phải bị từ chối): HTTP {st} -> status={bad}")

    # 6. POST Query Report (kiểm tra đủ cả 3 Script Reports)
    for rep_name in (
        "DMX CRM Profitability Report",
        "DMX CLV and ABC Costing Report",
        "DMX CRM Conversion Funnel Report",
    ):
        st, res = req(opener, "POST", f"{args.base}/api/method/frappe.desk.query_report.run", h, {
            "report_name": rep_name,
            "filters": {},
        })
        rows = len((res.get("message") or {}).get("result") or [])
        assert st == 200 and rows > 0, f"Report '{rep_name}' failed: HTTP {st}, rows={rows}"
        print(f"[6] POST query_report ({rep_name}): HTTP {st} -> {rows} rows")

    if args.keep_data:
        print("Giữ lại dữ liệu test (--keep-data).")
    else:
        cleanup(opener, args.base, h, lead_name, deal_name, so_name, woo_lead, cust_name=cust_name, org_name="Trần Minh Quân")
        print("Đã dọn toàn bộ bản ghi test tạm (Lead/Deal/Sales Order/Customer/Org/Integration Request).")


if __name__ == "__main__":
    main()