"""
Giai đoạn 4 - Seed dữ liệu quy trình Tiếp nhận Khiếu nại – Bảo hành – Đổi trả
(BH-01..16, DT-01..06, KN-01..13 + 6 Issue mở rộng KN-14..19).
Idempotent, hỗ trợ --dry-run.

Chạy thử:
    docker compose exec -w /home/frappe/frappe-bench/sites frappe ../env/bin/python /workspace/scripts/seed_ext/40_aftersales.py dmx.localhost --dry-run
Chạy thật:
    docker compose exec -w /home/frappe/frappe-bench/sites frappe ../env/bin/python /workspace/scripts/seed_ext/40_aftersales.py dmx.localhost
"""
import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import frappe
from frappe.utils import add_days, flt, getdate

from common import (
    ABBR,
    BATCH_ID,
    COMPANY,
    HOTLINE,
    MANAGER_USER,
    WH_MAIN,
    WH_WARRANTY,
    create_communication,
    create_delivery_note,
    create_payment_entry,
    create_quotation,
    create_sales_invoice,
    create_sales_order,
    create_serial_no,
    create_service_order_via_api,
    create_stock_entry,
    create_timesheet,
    create_todo,
    find_existing,
    get_customer_by_code,
    get_item_rate,
    init_frappe,
    log,
    pick_user,
    set_creation,
)


def create_issue(
    case_id,
    customer,
    subject,
    issue_type,
    priority="Medium",
    status="Closed",
    owner="cskh01@dmx.vn",
    opening_date="2026-10-15",
    description="",
    tag="",
):
    marker_id = f"{case_id}:{tag}" if tag else case_id
    existing = find_existing("Issue", marker_id)
    if existing:
        return existing, False

    owner = pick_user(owner, "cskh01@dmx.vn")
    if not frappe.db.exists("Issue Type", issue_type):
        issue_type = "Lỗi sản phẩm"

    doc = frappe.get_doc({
        "doctype": "Issue",
        "subject": f"[EXT-{case_id}] {subject}",
        "customer": customer,
        "issue_type": issue_type,
        "priority": priority,
        "status": status,
        "raised_by": owner,
        "opening_date": opening_date,
        "description": f"<p>{description}</p>",
        "dmx_case_id": marker_id,
        "dmx_seed_batch": BATCH_ID,
    })
    doc.insert(ignore_permissions=True)
    frappe.db.set_value("Issue", doc.name, "owner", owner, update_modified=False)
    set_creation("Issue", doc.name, f"{opening_date} 09:30:00")
    return doc.name, True


def create_warranty_claim(
    case_id,
    customer,
    item_code,
    serial_no,
    complaint_date,
    complaint,
    status="Closed",
    warranty_status="Under Warranty",
    resolved_by="cskh01@dmx.vn",
    tag="",
):
    marker_id = f"{case_id}:{tag}" if tag else case_id
    existing = find_existing("Warranty Claim", marker_id)
    if existing:
        return existing, False

    item_name = frappe.db.get_value("Item", item_code, "item_name") or item_code
    doc = frappe.get_doc({
        "doctype": "Warranty Claim",
        "customer": customer,
        "company": COMPANY,
        "item_code": item_code,
        "item_name": item_name,
        "status": status,
        "complaint_date": complaint_date,
        "complaint": f"[EXT-{case_id} | {serial_no}] {complaint}",
        "warranty_amc_status": warranty_status,
        "resolved_by": pick_user(resolved_by, "cskh01@dmx.vn"),
        "dmx_case_id": marker_id,
        "dmx_seed_batch": BATCH_ID,
    })
    doc.insert(ignore_permissions=True)
    set_creation("Warranty Claim", doc.name, f"{complaint_date} 10:00:00")
    return doc.name, True


def create_return_request(
    case_id,
    customer,
    request_date,
    request_type,
    root_cause,
    decision,
    sales_invoice=None,
    item_code=None,
    serial_no="",
    purchase_date=None,
    days_since_purchase=0,
    otp_verified=1,
    service_package="Không có",
    applied_policy="",
    fee_percent=0,
    refund_or_diff_amount=0,
    linked_issue=None,
    linked_warranty_claim=None,
    credit_note=None,
    sla_due_date=None,
    is_sla_breached=0,
    notes="",
    tag="",
):
    marker_id = f"{case_id}:{tag}" if tag else case_id
    existing = find_existing("DMX Return Request", marker_id)
    if existing:
        return existing, False

    sla_due = sla_due_date or f"{add_days(getdate(request_date), 7)} 18:00:00"
    doc = frappe.get_doc({
        "doctype": "DMX Return Request",
        "customer": customer,
        "sales_invoice": sales_invoice,
        "item_code": item_code,
        "serial_no": serial_no,
        "purchase_date": purchase_date,
        "request_date": request_date,
        "days_since_purchase": int(days_since_purchase),
        "request_type": request_type,
        "root_cause": root_cause,
        "otp_verified": int(otp_verified),
        "service_package": service_package,
        "applied_policy": applied_policy,
        "fee_percent": flt(fee_percent),
        "decision": decision,
        "refund_or_diff_amount": flt(refund_or_diff_amount),
        "linked_issue": linked_issue,
        "linked_warranty_claim": linked_warranty_claim,
        "credit_note": credit_note,
        "sla_due_date": sla_due,
        "is_sla_breached": int(is_sla_breached),
        "notes": notes,
        "dmx_case_id": marker_id,
        "dmx_seed_batch": BATCH_ID,
    })
    doc.insert(ignore_permissions=True)
    set_creation("DMX Return Request", doc.name, f"{request_date} 10:15:00")
    return doc.name, True


def create_origin_sale(case_id, cust_info, item_code, buy_date, mop="Chuyển khoản / QR", serial_no=None, tag="orig"):
    cname = cust_info["customer_name"]
    rate = get_item_rate(item_code)
    items = [{"item_code": item_code, "qty": 1, "rate": rate}]
    so, _ = create_sales_order(case_id, cname, items, buy_date, delivery_date=buy_date, tag=tag)
    create_delivery_note(case_id, cname, items, buy_date, sales_order=so, tag=tag)
    si, _ = create_sales_invoice(case_id, cname, items, buy_date, sales_order=so, tag=tag)
    create_payment_entry(case_id, cname, rate, buy_date, mode_of_payment=mop, sales_invoice=si, tag=tag)
    if serial_no:
        create_serial_no(case_id, serial_no, item_code, buy_date, customer=cname)
    return si, rate


def create_credit_note_and_refund(case_id, cname, item_code, rate, return_against_si, req_date, mop="Chuyển khoản / QR", fee_pct=0, tag="cn"):
    refund_rate = round(flt(rate) * (1.0 - flt(fee_pct) / 100.0), -3)
    cn, _ = create_sales_invoice(
        case_id, cname, [{"item_code": item_code, "qty": 1, "rate": refund_rate}],
        req_date, is_return=1, return_against=return_against_si, tag=tag,
    )
    create_payment_entry(
        case_id, cname, refund_rate, req_date, mode_of_payment=mop,
        sales_invoice=cn, payment_type="Pay", remarks=f"Hoàn tiền {case_id} về {mop}", tag=f"{tag}_pay",
    )
    return cn, refund_rate


def create_compensation_je(case_id, amount, posting_date, remark):
    existing = find_existing("Journal Entry", case_id)
    if existing:
        return existing, False
    exp_acct = (
        frappe.db.get_value("Account", {"company": COMPANY, "root_type": "Expense", "is_group": 0}, "name")
        or f"Administrative Expenses - {ABBR}"
    )
    cash_acct = f"Cash - {ABBR}"
    je = frappe.get_doc({
        "doctype": "Journal Entry",
        "voucher_type": "Journal Entry",
        "company": COMPANY,
        "posting_date": posting_date,
        "user_remark": f"[EXT-{case_id}] {remark}",
        "accounts": [
            {"account": exp_acct, "debit_in_account_currency": flt(amount)},
            {"account": cash_acct, "credit_in_account_currency": flt(amount)},
        ],
        "dmx_case_id": case_id,
        "dmx_seed_batch": BATCH_ID,
    })
    je.insert(ignore_permissions=True)
    je.submit()
    set_creation("Journal Entry", je.name, f"{posting_date} 15:00:00")
    return je.name, True


def seed_aftersales(site, dry_run=False):
    if dry_run:
        log("40_aftersales", "[DRY-RUN] Sẽ seed 16 case BH, 6 case DT, 13 case KN + 6 Issue mở rộng (đạt >=40 Issue, >=20 WC, >=12 CN).")
        return

    init_frappe(site)
    try:
        # Đảm bảo tồn kho lịch sử ngày 2026-01-01 cho các hóa đơn gốc mua từ đầu năm 2026 (BH-07..BH-15)
        hist_items = [
            {"item_code": it.item_code, "qty": 30, "basic_rate": max(flt(it.valuation_rate) or flt(it.standard_rate) * 0.7, 50000), "t_warehouse": WH_MAIN}
            for it in frappe.get_all("Item", filters={"is_stock_item": 1, "disabled": 0}, fields=["item_code", "valuation_rate", "standard_rate"])
        ]
        create_stock_entry("MASTER-STOCK-HIST", "Material Receipt", hist_items, "2026-01-01",
                           remarks="Nhập tồn kho lịch sử đầu năm 2026 cho các đơn gốc bảo hành dài hạn")
        frappe.db.commit()
        # ========================== A. BẢO HÀNH (BH-01 .. BH-16) ==========================
        # BH-01 ⭐ DEMO: Tivi lỗi NSX tháng đầu (12 ngày), OTP khớp -> đổi tương đương
        c = get_customer_by_code("EXT-KH-01")
        si, rate = create_origin_sale("BH-01", c, "TV-SS-55QLED", "2026-11-16", serial_no="IMEI-TEST-BH01-OLD")
        create_serial_no("BH-01", "IMEI-TEST-BH01-NEW", "TV-SS-55QLED", "2026-11-28", customer=c["customer_name"])
        create_delivery_note("BH-01", c["customer_name"], [{"item_code": "TV-SS-55QLED", "qty": 1, "rate": rate}], "2026-11-28", tag="swap")
        iss, _ = create_issue("BH-01", c["customer_name"], "Tivi QLED 55 inch lỗi sọc màn hình NSX (tháng đầu)", "Đổi trả", "High", "Closed", "cskh01@dmx.vn", "2026-11-28",
                              "Case demo ⭐: Lỗi NSX sau 12 ngày, xác thực OTP khớp, đổi mới sản phẩm tương đương.")
        wc, _ = create_warranty_claim("BH-01", c["customer_name"], "TV-SS-55QLED", "IMEI-TEST-BH01-OLD", "2026-11-28", "Tấm nền sọc ngang lỗi NSX trong 30 ngày đầu.")
        create_return_request("BH-01", c["customer_name"], "2026-11-28", "Đổi lỗi NSX", "Lỗi NSX", "Đổi tương đương",
                              sales_invoice=si, item_code="TV-SS-55QLED", serial_no="IMEI-TEST-BH01-OLD",
                              purchase_date="2026-11-16", days_since_purchase=12, otp_verified=1,
                              applied_policy="Đổi tương đương 30 ngày lỗi NSX", linked_issue=iss, linked_warranty_claim=wc,
                              notes="Đã giao đổi sản phẩm mới serial IMEI-TEST-BH01-NEW.")
        create_timesheet("BH-01", c["customer_name"], "Bảo hành & Hỗ trợ kỹ thuật", 1.5, "2026-11-28 13:00:00", note="Kiểm tra & đổi mới BH-01")
        create_communication("BH-01", "Issue", iss, "Xác thực OTP & đổi mới Tivi", f"Tổng đài {HOTLINE} xác thực OTP khớp và xuất đổi mới trong ngày.", "Sent", "Phone", "2026-11-28 10:30:00", sender="cskh01@dmx.vn", tag="c1")

        # BH-02: Lỗi NSX tháng đầu (20 ngày), không có model tương đương -> hoàn tiền 100%
        c = get_customer_by_code("EXT-KH-02")
        si, rate = create_origin_sale("BH-02", c, "TV-LG-55QNED", "2026-09-20", mop="Chuyển khoản / QR", serial_no="IMEI-TEST-BH02")
        cn, ref_amt = create_credit_note_and_refund("BH-02", c["customer_name"], "TV-LG-55QNED", rate, si, "2026-10-10", mop="Chuyển khoản / QR")
        iss, _ = create_issue("BH-02", c["customer_name"], "Tivi QNED lỗi nguồn tháng đầu, hết model tương đương", "Đổi trả", "High", "Closed", "cskh02@dmx.vn", "2026-10-10",
                              "Lỗi NSX ngày thứ 20, không còn hàng tương đương → hoàn tiền 100% về tài khoản gốc.")
        wc, _ = create_warranty_claim("BH-02", c["customer_name"], "TV-LG-55QNED", "IMEI-TEST-BH02", "2026-10-10", "Lỗi bo nguồn NSX, hết hàng đổi tương đương.")
        create_return_request("BH-02", c["customer_name"], "2026-10-10", "Đổi lỗi NSX", "Lỗi NSX", "Hoàn tiền",
                              sales_invoice=si, item_code="TV-LG-55QNED", serial_no="IMEI-TEST-BH02",
                              purchase_date="2026-09-20", days_since_purchase=20, otp_verified=1,
                              applied_policy="Hoàn tiền 100% khi không có model tương đương", refund_or_diff_amount=ref_amt,
                              linked_issue=iss, linked_warranty_claim=wc, credit_note=cn)
        create_communication("BH-02", "Issue", iss, "Hoàn tiền 100% qua Credit Note", f"Đã lập Credit Note {cn} hoàn {ref_amt:,.0f}đ.", "Sent", "Phone", "2026-10-10 15:00:00", sender="cskh02@dmx.vn", tag="c1")

        # BH-03: Điện thoại lỗi (75 ngày) -> gửi TTBH hãng (Kho bảo hành - chờ hãng), trả ≤ 15 ngày làm việc
        c = get_customer_by_code("EXT-KH-03")
        si, _ = create_origin_sale("BH-03", c, "EXT-SS-A55", "2026-09-01", serial_no="IMEI-TEST-BH03")
        create_stock_entry("BH-03", "Material Transfer",
                           [{"item_code": "EXT-SS-A55", "qty": 1, "s_warehouse": WH_MAIN, "t_warehouse": WH_WARRANTY}],
                           "2026-11-15", remarks="Chuyển máy lỗi sang Kho bảo hành - chờ hãng (TTBH Samsung)")
        iss, _ = create_issue("BH-03", c["customer_name"], "Galaxy A55 mất sóng Wi-Fi sau 75 ngày", "Bảo hành", "Medium", "Closed", "cskh01@dmx.vn", "2026-11-15",
                              "Chuyển TTBH Chính hãng Samsung, trả máy sau 9 ngày làm việc (đạt cam kết <= 15 ngày).")
        wc, _ = create_warranty_claim("BH-03", c["customer_name"], "EXT-SS-A55", "IMEI-TEST-BH03", "2026-11-15", "Lỗi module Wi-Fi, gửi TTBH Samsung thay mainboard.")
        create_return_request("BH-03", c["customer_name"], "2026-11-15", "Bảo hành", "Lỗi NSX", "Chuyển BH hãng",
                              sales_invoice=si, item_code="EXT-SS-A55", serial_no="IMEI-TEST-BH03",
                              purchase_date="2026-09-01", days_since_purchase=75, applied_policy="Bảo hành hãng <= 15 ngày làm việc",
                              linked_issue=iss, linked_warranty_claim=wc)

        # BH-04: TTBH trễ cam kết (90 ngày) -> leo thang, đổi sản phẩm mới khách bù chênh lệch (QUÁ SLA)
        c = get_customer_by_code("EXT-KH-04")
        si, _ = create_origin_sale("BH-04", c, "TL-AQ-312L", "2026-09-01", serial_no="IMEI-TEST-BH04")
        si_diff, _ = create_sales_invoice("BH-04", c["customer_name"], [{"item_code": "TL-PN-322L", "qty": 1, "rate": 1800000}], "2026-11-29", tag="diff")
        create_payment_entry("BH-04", c["customer_name"], 1800000, "2026-11-29", mode_of_payment="Chuyển khoản / QR", sales_invoice=si_diff, tag="diff_pay")
        iss, _ = create_issue("BH-04", c["customer_name"], "TTBH hãng trễ hẹn bảo hành tủ lạnh > 22 ngày", "Bảo hành", "High", "Closed", "cskh01@dmx.vn", "2026-11-05",
                              "Quá SLA cam kết hãng -> Quản lý duyệt hỗ trợ đổi sang TL-PN-322L, khách bù 1.800.000đ.")
        wc, _ = create_warranty_claim("BH-04", c["customer_name"], "TL-AQ-312L", "IMEI-TEST-BH04", "2026-11-05", "Chờ linh kiện hãng quá hạn 22 ngày → chuyển đổi mới có bù.")
        create_return_request("BH-04", c["customer_name"], "2026-11-05", "Bảo hành", "Lỗi NSX", "Đổi sản phẩm mới – khách bù",
                              sales_invoice=si, item_code="TL-AQ-312L", serial_no="IMEI-TEST-BH04",
                              purchase_date="2026-09-01", days_since_purchase=65, applied_policy="Hãng trễ cam kết → đổi máy mới bù chênh lệch",
                              refund_or_diff_amount=1800000, linked_issue=iss, linked_warranty_claim=wc, is_sla_breached=1)
        create_todo("BH-04", "Issue", iss, MANAGER_USER, "Leo thang TTBH trễ cam kết BH-04", "2026-11-28", status="Closed", priority="High")

        # BH-05: Không sửa được (100 ngày) -> đổi sản phẩm mới khác model, khách bù
        c = get_customer_by_code("EXT-KH-05")
        si, _ = create_origin_sale("BH-05", c, "MG-AQ-9KG", "2026-09-01", serial_no="IMEI-TEST-BH05")
        si_diff, _ = create_sales_invoice("BH-05", c["customer_name"], [{"item_code": "MG-LG-10KG", "qty": 1, "rate": 2400000}], "2026-11-25", tag="diff")
        create_payment_entry("BH-05", c["customer_name"], 2400000, "2026-11-25", mode_of_payment="Tiền mặt (DMX)", sales_invoice=si_diff, tag="diff_pay")
        iss, _ = create_issue("BH-05", c["customer_name"], "Máy giặt Aqua không sửa được bo mạch, đổi lên LG 10kg", "Bảo hành", "Medium", "Closed", "cskh02@dmx.vn", "2026-11-20",
                              "TTBH xác nhận không sửa được → hỗ trợ đổi sang MG-LG-10KG, khách bù 2.400.000đ.")
        wc, _ = create_warranty_claim("BH-05", c["customer_name"], "MG-AQ-9KG", "IMEI-TEST-BH05", "2026-11-20", "Xác nhận không sửa được, đổi mới model khác.")
        create_return_request("BH-05", c["customer_name"], "2026-11-20", "Bảo hành", "Lỗi NSX", "Đổi sản phẩm mới – khách bù",
                              sales_invoice=si, item_code="MG-AQ-9KG", serial_no="IMEI-TEST-BH05",
                              purchase_date="2026-08-12", days_since_purchase=100, applied_policy="Không sửa được → đổi mới bù chênh lệch",
                              refund_or_diff_amount=2400000, linked_issue=iss, linked_warranty_claim=wc)

        # BH-06: Lỗi người dùng (40 ngày, trầy màn hình tivi) -> từ chối đổi trả, chuyển BH tính phí có Quotation
        c = get_customer_by_code("EXT-KH-06")
        si, _ = create_origin_sale("BH-06", c, "TV-TCL-50QLED", "2026-09-20", serial_no="IMEI-TEST-BH06")
        create_quotation("BH-06", c["customer_name"], [{"item_code": "EXT-DV-SUACHUA", "qty": 1, "rate": 2800000}], "2026-10-30",
                         remarks="Báo giá thay tấm nền tính phí do lỗi người dùng làm va đập/trầy màn hình")
        iss, _ = create_issue("BH-06", c["customer_name"], "Tivi bị trầy/vỡ góc màn hình do va đập", "Bảo hành", "Medium", "Closed", "cskh01@dmx.vn", "2026-10-30",
                              "Lỗi do người dùng → không đủ điều kiện đổi trả, đã gửi báo giá sửa chữa tính phí.")
        wc, _ = create_warranty_claim("BH-06", c["customer_name"], "TV-TCL-50QLED", "IMEI-TEST-BH06", "2026-10-30", "Trầy vỡ màn hình do tác động ngoại lực → chuyển sửa tính phí.", warranty_status="Out of Warranty")
        create_return_request("BH-06", c["customer_name"], "2026-10-30", "Bảo hành", "Lỗi người dùng", "Chuyển BH tính phí",
                              sales_invoice=si, item_code="TV-TCL-50QLED", serial_no="IMEI-TEST-BH06",
                              purchase_date="2026-09-20", days_since_purchase=40, applied_policy="Lỗi người dùng → sửa chữa tính phí",
                              linked_issue=iss, linked_warranty_claim=wc)

        # BH-07: Gói BH 1 đổi 1 (11 tháng), lỗi NSX tháng thứ 3 (95 ngày) -> đổi miễn phí
        c = get_customer_by_code("EXT-KH-07")
        si, rate = create_origin_sale("BH-07", c, "NCKD-PL-6L2", "2026-08-20", serial_no="IMEI-TEST-BH07")
        create_delivery_note("BH-07", c["customer_name"], [{"item_code": "NCKD-PL-6L2", "qty": 1, "rate": rate}], "2026-11-23", tag="swap")
        iss, _ = create_issue("BH-07", c["customer_name"], "Nồi chiên lỗi NSX tháng thứ 3 (có gói 1 đổi 1)", "Bảo hành", "Medium", "Closed", "cskh02@dmx.vn", "2026-11-23",
                              "Kích hoạt gói Bảo hành 1 đổi 1 (11 tháng), đổi mới miễn phí trong 5 ngày làm việc.")
        wc, _ = create_warranty_claim("BH-07", c["customer_name"], "NCKD-PL-6L2", "IMEI-TEST-BH07", "2026-11-23", "Lỗi bảng điều khiển, áp dụng gói BH 1 đổi 1.")
        create_return_request("BH-07", c["customer_name"], "2026-11-23", "Bảo hành", "Lỗi NSX", "Đổi tương đương",
                              sales_invoice=si, item_code="NCKD-PL-6L2", serial_no="IMEI-TEST-BH07",
                              purchase_date="2026-08-20", days_since_purchase=95, service_package="Bảo hành 1 đổi 1 (11 tháng)",
                              applied_policy="Gói 1 đổi 1 (11 tháng) <= 15 ngày làm việc", linked_issue=iss, linked_warranty_claim=wc)

        # BH-08: Gói BH mở rộng (300 ngày), chi phí sửa > giá trị gói -> bồi thường gói + khách bù
        c = get_customer_by_code("EXT-KH-17")
        si, _ = create_origin_sale("BH-08", c, "MRB-BS-13BO", "2026-02-01", serial_no="IMEI-TEST-BH08")
        si_diff, _ = create_sales_invoice("BH-08", c["customer_name"], [{"item_code": "MRB-BS-13BO", "qty": 1, "rate": 2500000}], "2026-11-28", tag="diff")
        create_payment_entry("BH-08", c["customer_name"], 2500000, "2026-11-28", mode_of_payment="Chuyển khoản / QR", sales_invoice=si_diff, tag="diff_pay")
        iss, _ = create_issue("BH-08", c["customer_name"], "Máy rửa chén hỏng bơm nhiệt, chi phí sửa vượt gói BH mở rộng", "Bảo hành", "Medium", "Closed", "cskh01@dmx.vn", "2026-11-26",
                              "Chi phí sửa > hạn mức gói BH mở rộng 24T → đổi tương đương, khách bù chênh lệch 2.500.000đ.")
        wc, _ = create_warranty_claim("BH-08", c["customer_name"], "MRB-BS-13BO", "IMEI-TEST-BH08", "2026-11-26", "Bồi thường gói BH mở rộng vượt chi phí sửa.")
        create_return_request("BH-08", c["customer_name"], "2026-11-26", "Bảo hành", "Lỗi NSX", "Bồi thường gói",
                              sales_invoice=si, item_code="MRB-BS-13BO", serial_no="IMEI-TEST-BH08",
                              purchase_date="2026-02-01", days_since_purchase=300, service_package="Bảo hành mở rộng 24 tháng",
                              applied_policy="Bồi thường gói BH mở rộng → đổi tương đương bù chênh lệch",
                              refund_or_diff_amount=2500000, linked_issue=iss, linked_warranty_claim=wc)

        # BH-09: Bảo hiểm rơi vỡ điện thoại (150 ngày) -> bồi thường gói
        c = get_customer_by_code("EXT-KH-08")
        si, _ = create_origin_sale("BH-09", c, "EXT-IP16-128", "2026-06-20", serial_no="IMEI-TEST-BH09")
        iss, _ = create_issue("BH-09", c["customer_name"], "iPhone 16 rơi vỡ màn hình (có gói Bảo hiểm rơi vỡ)", "Bảo hành", "Medium", "Closed", "cskh02@dmx.vn", "2026-11-17",
                              "Xác minh hợp lệ gói Bảo hiểm rơi vỡ 12T → thay màn hình chính hãng bồi thường gói trong 10 ngày.")
        wc, _ = create_warranty_claim("BH-09", c["customer_name"], "EXT-IP16-128", "IMEI-TEST-BH09", "2026-11-17", "Yêu cầu bồi thường gói Bảo hiểm rơi vỡ 12 tháng.")
        create_return_request("BH-09", c["customer_name"], "2026-11-17", "Bảo hành", "Lỗi người dùng", "Bồi thường gói",
                              sales_invoice=si, item_code="EXT-IP16-128", serial_no="IMEI-TEST-BH09",
                              purchase_date="2026-06-20", days_since_purchase=150, service_package="Bảo hiểm rơi vỡ",
                              applied_policy="Bảo hiểm rơi vỡ <= 15 ngày làm việc", linked_issue=iss, linked_warranty_claim=wc)

        # BH-10: Hư hỏng ngoài phạm vi gói (côn trùng/chuột cắn, 210 ngày) -> Từ chối
        c = get_customer_by_code("EXT-KH-09")
        si, _ = create_origin_sale("BH-10", c, "MLN-KR-10LOI", "2026-04-20", serial_no="IMEI-TEST-BH10")
        iss, _ = create_issue("BH-10", c["customer_name"], "Máy lọc nước bị chuột cắn đứt dây nguồn (ngoài phạm vi gói)", "Bảo hành", "Low", "Closed", "cskh01@dmx.vn", "2026-11-16",
                              "Hư hỏng do côn trùng/chuột cắn nằm ngoài phạm vi bảo hành mở rộng → từ chối bồi thường và giải thích rõ.")
        wc, _ = create_warranty_claim("BH-10", c["customer_name"], "MLN-KR-10LOI", "IMEI-TEST-BH10", "2026-11-16", "Từ chối do chuột cắn dây dẫn (ngoài phạm vi).", warranty_status="Out of Warranty")
        create_return_request("BH-10", c["customer_name"], "2026-11-16", "Bảo hành", "Lỗi người dùng", "Từ chối",
                              sales_invoice=si, item_code="MLN-KR-10LOI", serial_no="IMEI-TEST-BH10",
                              purchase_date="2026-04-20", days_since_purchase=210, service_package="Bảo hành mở rộng 12 tháng",
                              applied_policy="Loại trừ hư hỏng do côn trùng/động vật", linked_issue=iss, linked_warranty_claim=wc)

        # BH-11: Máy giặt danh sách 1 đổi 1 trong 180 ngày (120 ngày) -> đổi mới
        c = get_customer_by_code("EXT-KH-10")
        si, rate = create_origin_sale("BH-11", c, "MG-LG-10KG", "2026-07-15", serial_no="IMEI-TEST-BH11")
        create_delivery_note("BH-11", c["customer_name"], [{"item_code": "MG-LG-10KG", "qty": 1, "rate": rate}], "2026-11-12", tag="swap")
        iss, _ = create_issue("BH-11", c["customer_name"], "Máy giặt LG lỗi động cơ ngày thứ 120 (chương trình 180 ngày)", "Đổi trả", "Medium", "Closed", "cskh02@dmx.vn", "2026-11-12",
                              "Thuộc danh sách máy giặt áp dụng chính sách 1 đổi 1 trong 180 ngày → đổi mới.")
        wc, _ = create_warranty_claim("BH-11", c["customer_name"], "MG-LG-10KG", "IMEI-TEST-BH11", "2026-11-12", "Áp dụng chương trình 1 đổi 1 trong 180 ngày.")
        create_return_request("BH-11", c["customer_name"], "2026-11-12", "Đổi lỗi NSX", "Lỗi NSX", "Đổi tương đương",
                              sales_invoice=si, item_code="MG-LG-10KG", serial_no="IMEI-TEST-BH11",
                              purchase_date="2026-07-15", days_since_purchase=120, applied_policy="Chương trình 1 đổi 1 trong 180 ngày",
                              linked_issue=iss, linked_warranty_claim=wc)

        # BH-12: Quá hạn bảo hành (800 ngày) -> sửa tính phí -> nối sang BC-11 ở GĐ5
        c = get_customer_by_code("EXT-KH-18")
        si_fix, _ = create_sales_invoice("BH-12", c["customer_name"], [{"item_code": "EXT-DV-SUACHUA", "qty": 1, "rate": 1200000}], "2026-11-10", tag="fix")
        create_payment_entry("BH-12", c["customer_name"], 1200000, "2026-11-10", mode_of_payment="Tiền mặt (DMX)", sales_invoice=si_fix, tag="fix_pay")
        iss, _ = create_issue("BH-12", c["customer_name"], "Tủ lạnh hết hạn bảo hành (800 ngày) cần sửa tính phí", "Bảo hành", "Low", "Closed", "cskh01@dmx.vn", "2026-11-10",
                              "Đã sửa tính phí 1.200.000đ và chuyển gợi ý Trade-in / mua mới (BC-11).")
        wc, _ = create_warranty_claim("BH-12", c["customer_name"], "TL-PN-322L", "IMEI-TEST-BH12", "2026-11-10", "Hết bảo hành 24 tháng (800 ngày), sửa tính phí.", warranty_status="Out of Warranty")
        create_return_request("BH-12", c["customer_name"], "2026-11-10", "Bảo hành", "Lỗi NSX", "Chuyển BH tính phí",
                              item_code="TL-PN-322L", serial_no="IMEI-TEST-BH12", purchase_date="2024-09-01",
                              days_since_purchase=800, applied_policy="Hết hạn bảo hành → sửa tính phí & gợi ý BC-11",
                              refund_or_diff_amount=1200000, linked_issue=iss, linked_warranty_claim=wc)

        # BH-13: Mất phiếu/hóa đơn -> tra theo SĐT + OTP -> xử lý (30 ngày)
        c = get_customer_by_code("EXT-KH-11")
        si, _ = create_origin_sale("BH-13", c, "LVS-SS-23L", "2026-10-15", serial_no="IMEI-TEST-BH13")
        iss, _ = create_issue("BH-13", c["customer_name"], "Khách mất hóa đơn giấy, tra cứu SĐT + OTP để bảo hành", "Bảo hành", "Medium", "Closed", "cskh02@dmx.vn", "2026-11-14",
                              f"Tra cứu thành công bằng SĐT {c['mobile_no']}, xác thực OTP khớp → tiếp nhận bảo hành bình thường.")
        wc, _ = create_warranty_claim("BH-13", c["customer_name"], "LVS-SS-23L", "IMEI-TEST-BH13", "2026-11-14", "Mất phiếu bảo hành, xác thực SĐT + OTP hợp lệ.")
        create_return_request("BH-13", c["customer_name"], "2026-11-14", "Bảo hành", "Lỗi NSX", "Chuyển BH hãng",
                              sales_invoice=si, item_code="LVS-SS-23L", serial_no="IMEI-TEST-BH13",
                              purchase_date="2026-10-15", days_since_purchase=30, otp_verified=1,
                              applied_policy="Tra cứu SĐT mua hàng + xác thực OTP", linked_issue=iss, linked_warranty_claim=wc)

        # BH-14: OTP không khớp (25 ngày) -> từ chối xác thực
        c = get_customer_by_code("EXT-KH-12")
        si, _ = create_origin_sale("BH-14", c, "NCD-SH-1L8", "2026-10-20", serial_no="IMEI-TEST-BH14")
        iss, _ = create_issue("BH-14", c["customer_name"], "Yêu cầu đổi trả nhưng không xác thực được OTP chủ đơn", "Đổi trả", "Low", "Closed", "cskh01@dmx.vn", "2026-11-14",
                              "Người mang máy không nhận được mã OTP gửi về SĐT mua hàng → từ chối tiếp nhận đổi trả (Closed – không xác thực).")
        create_return_request("BH-14", c["customer_name"], "2026-11-14", "Đổi lỗi NSX", "Lỗi NSX", "Từ chối",
                              sales_invoice=si, item_code="NCD-SH-1L8", serial_no="IMEI-TEST-BH14",
                              purchase_date="2026-10-20", days_since_purchase=25, otp_verified=0,
                              applied_policy="Bắt buộc xác thực OTP chính chủ SĐT mua hàng", linked_issue=iss)

        # BH-15: Lỗi lặp lại (2 Warranty Claim cùng serial trong 30 ngày) -> leo thang đổi mới (150 ngày)
        c = get_customer_by_code("EXT-KH-13")
        si, rate = create_origin_sale("BH-15", c, "ML-PN-15HP", "2026-06-25", serial_no="IMEI-TEST-BH15")
        create_delivery_note("BH-15", c["customer_name"], [{"item_code": "ML-PN-15HP", "qty": 1, "rate": rate}], "2026-11-24", tag="swap")
        iss, _ = create_issue("BH-15", c["customer_name"], "Máy lạnh Panasonic lặp lại lỗi bo mạch lần 2 trong 30 ngày", "Bảo hành", "High", "Closed", "cskh01@dmx.vn", "2026-11-22",
                              "Phát sinh lỗi lặp lại lần 2 trong 30 ngày sau bảo hành → leo thang quản lý duyệt đổi mới.")
        create_warranty_claim("BH-15", c["customer_name"], "ML-PN-15HP", "IMEI-TEST-BH15", "2026-10-28", "Bảo hành lần 1: lỗi bo dàn lạnh.", tag="w1")
        wc2, _ = create_warranty_claim("BH-15", c["customer_name"], "ML-PN-15HP", "IMEI-TEST-BH15", "2026-11-22", "Bảo hành lần 2 (lặp lỗi trong 30 ngày) → leo thang đổi mới.", tag="w2")
        create_return_request("BH-15", c["customer_name"], "2026-11-22", "Bảo hành", "Lỗi NSX", "Đổi tương đương",
                              sales_invoice=si, item_code="ML-PN-15HP", serial_no="IMEI-TEST-BH15",
                              purchase_date="2026-06-25", days_since_purchase=150, applied_policy="Lỗi lặp lại >= 2 lần trong 30 ngày → đổi mới",
                              linked_issue=iss, linked_warranty_claim=wc2)

        # BH-16: Lỗi lắp đặt máy lạnh (6 ngày) -> DMX Service Order bảo hành + Timesheet + Issue Lỗi lắp đặt Resolved (nối J-02)
        c = get_customer_by_code("EXT-KH-19")
        si, _ = create_origin_sale("BH-16", c, "ML-DK-1HP", "2026-11-18", serial_no="IMEI-TEST-BH16")
        create_service_order_via_api("BH-16", c, "Chỉ dịch vụ tại nhà", "Kỹ thuật Tận Tâm kiểm tra & khắc phục rung/kêu dàn nóng miễn phí", "2026-11-24", complete=True)
        create_timesheet("BH-16", c["customer_name"], "Bảo hành & Hỗ trợ kỹ thuật", 1.5, "2026-11-24 10:00:00", note="Khắc phục lỗi lắp đặt BH-16")
        iss, _ = create_issue("BH-16", c["customer_name"], "Dàn nóng máy lạnh Daikin rung kêu sau lắp đặt 6 ngày", "Lỗi lắp đặt", "High", "Resolved", "cskh01@dmx.vn", "2026-11-24",
                              "Kỹ thuật Tận Tâm đã quay lại cân chỉnh chân đế và bọc cao su chống rung miễn phí.")
        create_return_request("BH-16", c["customer_name"], "2026-11-24", "Bảo hành", "Lỗi lắp đặt", "Chuyển BH hãng",
                              sales_invoice=si, item_code="ML-DK-1HP", serial_no="IMEI-TEST-BH16",
                              purchase_date="2026-11-18", days_since_purchase=6, applied_policy="Bảo hành lắp đặt miễn phí Tận Tâm",
                              linked_issue=iss)

        # ========================== B. ĐỔI TRẢ (DT-01 .. DT-06) ==========================
        # DT-01: Đổi ý trong cửa sổ (18 ngày), nguyên vẹn đủ phụ kiện -> trả hàng có phí 10%
        c = get_customer_by_code("EXT-KH-14")
        si, rate = create_origin_sale("DT-01", c, "NCD-CJ-1L8", "2026-10-01", mop="Tiền mặt (DMX)")
        cn, ref_amt = create_credit_note_and_refund("DT-01", c["customer_name"], "NCD-CJ-1L8", rate, si, "2026-10-19", mop="Tiền mặt (DMX)", fee_pct=10)
        create_stock_entry("DT-01", "Material Receipt", [{"item_code": "NCD-CJ-1L8", "qty": 1, "t_warehouse": WH_MAIN}], "2026-10-19", remarks="Nhập lại kho hàng đổi trả nguyên vẹn DT-01")
        iss, _ = create_issue("DT-01", c["customer_name"], "Đổi ý trả nồi cơm điện cao tần sau 18 ngày (phí 10%)", "Đổi trả", "Low", "Closed", "cskh02@dmx.vn", "2026-10-19",
                              "Hàng còn nguyên vẹn, đủ phụ kiện → hoàn tiền trừ 10% phí theo chính sách.")
        create_return_request("DT-01", c["customer_name"], "2026-10-19", "Đổi trả theo nhu cầu", "Đổi ý", "Hoàn tiền",
                              sales_invoice=si, item_code="NCD-CJ-1L8", purchase_date="2026-10-01", days_since_purchase=18,
                              applied_policy="Đổi trả theo nhu cầu tháng đầu thu phí 10%", fee_percent=10,
                              refund_or_diff_amount=ref_amt, linked_issue=iss, credit_note=cn)

        # DT-02: Đổi ý nhưng đã sử dụng / mất phụ kiện (22 ngày) -> Từ chối
        c = get_customer_by_code("EXT-KH-15")
        si, _ = create_origin_sale("DT-02", c, "NCKD-LK-5L5", "2026-10-02")
        iss, _ = create_issue("DT-02", c["customer_name"], "Yêu cầu trả nồi chiên đã sử dụng và thiếu vỉ hứng dầu", "Đổi trả", "Low", "Closed", "cskh01@dmx.vn", "2026-10-24",
                              "Sản phẩm đã qua sử dụng, trầy xước và thiếu phụ kiện → từ chối đổi trả theo nhu cầu.")
        create_return_request("DT-02", c["customer_name"], "2026-10-24", "Đổi trả theo nhu cầu", "Đổi ý", "Từ chối",
                              sales_invoice=si, item_code="NCKD-LK-5L5", purchase_date="2026-10-02", days_since_purchase=22,
                              applied_policy="Yêu cầu nguyên vẹn, đủ phụ kiện", linked_issue=iss)

        # DT-03: Đơn trả góp cần đổi trả (liên kết TG-13, mốc 10 ngày)
        c = get_customer_by_code("EXT-KH-08")
        tg13_si = find_existing("Sales Invoice", "TG-13")
        tg13_app = find_existing("DMX Installment Application", "TG-13")
        tg13_rate = get_item_rate("MS-LG-9KGHP")
        cn3, ref3 = create_credit_note_and_refund("DT-03", c["customer_name"], "MS-LG-9KGHP", tg13_rate, tg13_si, "2026-11-05", mop="Trả góp – Home Credit", fee_pct=10)
        if tg13_app:
            frappe.db.set_value("DMX Installment Application", tg13_app, "status", "Khách hủy", update_modified=False)
        iss, _ = create_issue("DT-03", c["customer_name"], "Đổi trả đơn trả góp TG-13 sau giải ngân (10 ngày)", "Đổi trả", "High", "Closed", "cskh01@dmx.vn", "2026-11-05",
                              f"Tất toán hoàn trả Home Credit, đóng hồ sơ {tg13_app} và lập Credit Note {cn3} hoàn phần trả trước sau bù trừ.")
        create_return_request("DT-03", c["customer_name"], "2026-11-05", "Đổi trả theo nhu cầu", "Đổi ý", "Hoàn tiền",
                              sales_invoice=tg13_si, item_code="MS-LG-9KGHP", purchase_date="2026-10-26", days_since_purchase=10,
                              applied_policy="Đổi trả đơn trả góp: hoàn CTTC + bù trừ trả trước", fee_percent=10,
                              refund_or_diff_amount=ref3, linked_issue=iss, credit_note=cn3)

        # DT-04: Hoàn tiền về thẻ/ví gốc (9 ngày), không tiền mặt
        c = get_customer_by_code("EXT-KH-16")
        si, rate = create_origin_sale("DT-04", c, "LVS-EL-20L", "2026-10-20", mop="Thẻ tín dụng / POS")
        cn4, ref4 = create_credit_note_and_refund("DT-04", c["customer_name"], "LVS-EL-20L", rate, si, "2026-10-29", mop="Thẻ tín dụng / POS", fee_pct=0)
        iss, _ = create_issue("DT-04", c["customer_name"], "Hoàn tiền về đúng thẻ tín dụng gốc (không chi tiền mặt)", "Đổi trả", "Medium", "Closed", "cskh02@dmx.vn", "2026-10-29",
                              "Hoàn đúng về phương thức thanh toán ban đầu: Thẻ tín dụng / POS.")
        create_return_request("DT-04", c["customer_name"], "2026-10-29", "Đổi lỗi NSX", "Lỗi NSX", "Hoàn tiền",
                              sales_invoice=si, item_code="LVS-EL-20L", purchase_date="2026-10-20", days_since_purchase=9,
                              applied_policy="Hoàn tiền về đúng phương thức thanh toán ban đầu", refund_or_diff_amount=ref4,
                              linked_issue=iss, credit_note=cn4)

        # DT-05: Đổi sang model khác, bù chênh lệch (14 ngày)
        c = get_customer_by_code("EXT-KH-20")
        si, rate = create_origin_sale("DT-05", c, "TV-TCL-50QLED", "2026-10-15")
        cn5, _ = create_credit_note_and_refund("DT-05", c["customer_name"], "TV-TCL-50QLED", rate, si, "2026-10-29", fee_pct=0)
        new_rate = get_item_rate("TV-SS-55QLED")
        si_new, _ = create_sales_invoice("DT-05", c["customer_name"], [{"item_code": "TV-SS-55QLED", "qty": 1, "rate": new_rate}], "2026-10-29", tag="newmodel")
        create_payment_entry("DT-05", c["customer_name"], new_rate, "2026-10-29", mode_of_payment="Chuyển khoản / QR", sales_invoice=si_new, tag="newmodel_pay")
        iss, _ = create_issue("DT-05", c["customer_name"], "Đổi Tivi TCL 50 inch lên Samsung 55 QLED, bù chênh lệch", "Đổi trả", "Medium", "Closed", "cskh01@dmx.vn", "2026-10-29",
                              f"Lập Credit Note {cn5} và xuất hóa đơn mới {si_new}, khách bù chênh lệch.")
        create_return_request("DT-05", c["customer_name"], "2026-10-29", "Đổi trả theo nhu cầu", "Đổi ý", "Đổi sản phẩm mới – khách bù",
                              sales_invoice=si, item_code="TV-TCL-50QLED", purchase_date="2026-10-15", days_since_purchase=14,
                              applied_policy="Đổi model cao hơn bù chênh lệch", refund_or_diff_amount=new_rate - rate,
                              linked_issue=iss, credit_note=cn5)

        # DT-06: Bảo giá hàng cao cấp: (a) 5 ngày -> hoàn chênh lệch 1tr; (b) 12 ngày -> Từ chối
        c6a = get_customer_by_code("EXT-KH-21")
        si6a, _ = create_origin_sale("DT-06", c6a, "TV-LG-65OLED", "2026-11-10", serial_no="IMEI-TEST-DT06A", tag="orig_a")
        cn6a, _ = create_credit_note_and_refund("DT-06", c6a["customer_name"], "TV-LG-65OLED", 1000000, si6a, "2026-11-15", tag="cn_a")
        iss6a, _ = create_issue("DT-06", c6a["customer_name"], "Bảo giá hàng cao cấp (5 ngày) – hoàn chênh lệch 1.000.000đ", "Giá & khuyến mãi", "Medium", "Closed", "cskh01@dmx.vn", "2026-11-15",
                                "Khách xuất trình hóa đơn nhà bán lẻ khác thấp hơn 1 triệu trong vòng 7 ngày → hoàn chênh lệch (1 lần/IMEI).", tag="a")
        create_return_request("DT-06", c6a["customer_name"], "2026-11-15", "Bảo giá", "Chênh lệch giá bán lẻ", "Hoàn tiền",
                              sales_invoice=si6a, item_code="TV-LG-65OLED", serial_no="IMEI-TEST-DT06A",
                              purchase_date="2026-11-10", days_since_purchase=5, applied_policy="Bảo giá hàng cao cấp trong 7 ngày (1 lần/IMEI)",
                              refund_or_diff_amount=1000000, linked_issue=iss6a, credit_note=cn6a, tag="a")

        c6b = get_customer_by_code("EXT-KH-22")
        si6b, _ = create_origin_sale("DT-06", c6b, "TV-SS-75QLED", "2026-11-05", serial_no="IMEI-TEST-DT06B", tag="orig_b")
        iss6b, _ = create_issue("DT-06", c6b["customer_name"], "Bảo giá hàng cao cấp quá hạn 12 ngày (>7 ngày) – từ chối", "Giá & khuyến mãi", "Low", "Closed", "cskh02@dmx.vn", "2026-11-17",
                                "Đã quá 7 ngày kể từ ngày xuất hàng → từ chối hoàn chênh lệch bảo giá.", tag="b")
        create_return_request("DT-06", c6b["customer_name"], "2026-11-17", "Bảo giá", "Chênh lệch giá bán lẻ", "Từ chối",
                              sales_invoice=si6b, item_code="TV-SS-75QLED", serial_no="IMEI-TEST-DT06B",
                              purchase_date="2026-11-05", days_since_purchase=12, applied_policy="Quá cửa sổ bảo giá 7 ngày",
                              linked_issue=iss6b, tag="b")

        # ========================== C. KHIẾU NẠI (KN-01 .. KN-13) ==========================
        # KN-01: Giao trễ hẹn -> xin lỗi + voucher DMXCSKH100K (trong SLA)
        c = get_customer_by_code("EXT-KH-19")
        iss, _ = create_issue("KN-01", c["customer_name"], "Giao hàng trễ hẹn 3 giờ so với khung giờ cam kết", "Giao hàng trễ", "Medium", "Closed", "cskh01@dmx.vn", "2026-11-20",
                              f"CSKH tổng đài {HOTLINE} đã gọi xin lỗi và tặng mã voucher DMXCSKH100K (100.000đ). Hoàn tất trong 4 giờ (đạt SLA).")
        create_communication("KN-01", "Issue", iss, "Xin lỗi & gửi mã voucher DMXCSKH100K", "Khách chấp nhận lời xin lỗi và mã ưu đãi.", "Sent", "Phone", "2026-11-20 13:00:00", sender="cskh01@dmx.vn", tag="c1")

        # KN-02: Thái độ nhân viên -> quản lý siêu thị xử lý nhưng QUÁ SLA
        c = get_customer_by_code("EXT-KH-23")
        iss, _ = create_issue("KN-02", c["customer_name"], "Phản ánh thái độ tư vấn chưa nhiệt tình tại quầy (Quá SLA)", "Dịch vụ & thái độ", "High", "Closed", MANAGER_USER, "2026-10-12",
                              "Quản lý siêu thị đã gọi xin lỗi và chấn chỉnh nhân viên; tổng thời gian xử lý 9 ngày làm việc (quá SLA 7 ngày).")
        create_return_request("KN-02", c["customer_name"], "2026-10-12", "Bảo hành", "Lỗi lắp đặt", "Chuyển BH hãng",
                              applied_policy="Khiếu nại dịch vụ quá SLA 7 ngày (đã leo thang QL)", linked_issue=iss, is_sla_breached=1)
        create_todo("KN-02", "Issue", iss, MANAGER_USER, "Leo thang quá SLA khiếu nại thái độ KN-02", "2026-10-21", status="Closed", priority="High")

        # KN-03: Giá khác niêm yết / thiếu quà khuyến mãi -> Credit Note bù 300k
        c = get_customer_by_code("EXT-KH-24")
        si3, _ = create_origin_sale("KN-03", c, "BT-SN-DOI", "2026-10-18")
        cn_kn3, _ = create_credit_note_and_refund("KN-03", c["customer_name"], "BT-SN-DOI", 300000, si3, "2026-10-20")
        iss, _ = create_issue("KN-03", c["customer_name"], "Thiếu quà tặng bộ nồi kèm bếp từ đôi theo chương trình", "Giá & khuyến mãi", "Medium", "Closed", "cskh02@dmx.vn", "2026-10-20",
                              f"Đã bù giá trị quà tặng 300.000đ qua Credit Note {cn_kn3}.")

        # KN-04: Hàng giao móp/trầy -> đổi hàng tương đương
        c = get_customer_by_code("EXT-KH-25")
        si4, r4 = create_origin_sale("KN-04", c, "TL-SH-401L", "2026-10-22")
        create_delivery_note("KN-04", c["customer_name"], [{"item_code": "TL-SH-401L", "qty": 1, "rate": r4}], "2026-10-23", tag="swap")
        iss, _ = create_issue("KN-04", c["customer_name"], "Tủ lạnh giao tới bị móp cạnh hông khi mở thùng", "Giao sai mẫu", "High", "Closed", "cskh01@dmx.vn", "2026-10-22",
                              "Xác nhận lỗi vận chuyển → đổi tủ lạnh mới nguyên seal ngay hôm sau.")
        create_return_request("KN-04", c["customer_name"], "2026-10-22", "Đổi lỗi NSX", "Giao sai-hỏng", "Đổi tương đương",
                              sales_invoice=si4, item_code="TL-SH-401L", purchase_date="2026-10-22", days_since_purchase=0,
                              applied_policy="Hàng giao móp/trầy đổi mới ngay", linked_issue=iss)

        # KN-05: Thợ làm hư hại tài sản khách (bể gạch) -> bồi thường + Journal Entry + QL duyệt (nối J-06)
        c = get_customer_by_code("EXT-KH-26")
        je5, _ = create_compensation_je("KN-05", 1500000, "2026-11-04", "Chi phí bồi thường bể gạch nhà khách khi khoan lắp máy lạnh (KN-05)")
        iss, _ = create_issue("KN-05", c["customer_name"], "Thợ lắp máy lạnh làm bể 2 viên gạch phòng khách – yêu cầu bồi thường", "Bồi thường thiệt hại", "High", "Closed", MANAGER_USER, "2026-11-02",
                              f"Quản lý duyệt chi bồi thường 1.500.000đ (Journal Entry {je5}). Khách vẫn không hài lòng và rời bỏ ở J-06.")
        create_todo("KN-05", "Issue", iss, MANAGER_USER, "Phê duyệt chi bồi thường thiệt hại KN-05 (1.5tr)", "2026-11-04", status="Closed", priority="High")
        create_timesheet("KN-05", c["customer_name"], "Bảo hành & Hỗ trợ kỹ thuật", 2.0, "2026-11-03 14:00:00", note="Khảo sát hiện trường bồi thường KN-05")

        # KN-06: Khách không hài lòng cách xử lý -> leo thang cấp 2 -> giải quyết (QUÁ SLA)
        c = get_customer_by_code("EXT-KH-27")
        iss, _ = create_issue("KN-06", c["customer_name"], "Khách chưa đồng ý phương án CSKH cấp 1 – leo thang cấp 2", "Dịch vụ & thái độ", "High", "Closed", MANAGER_USER, "2026-10-25",
                              "Leo thang từ CSKH cấp 1 lên Quản lý CSKH cấp 2; đã thống nhất phương án hỗ trợ kiểm tra tận nhà.")
        create_return_request("KN-06", c["customer_name"], "2026-10-25", "Bảo hành", "Lỗi lắp đặt", "Chuyển BH hãng",
                              applied_policy="Leo thang cấp 2 (quá SLA 7 ngày)", linked_issue=iss, is_sla_breached=1)
        create_communication("KN-06", "Issue", iss, "Cấp 1 phản hồi chưa đạt kỳ vọng", "Khách yêu cầu gặp quản lý cấp cao.", "Received", "Phone", "2026-10-27 10:00:00", sender="cskh01@dmx.vn", tag="l1")
        create_communication("KN-06", "Issue", iss, "Cấp 2 giải quyết dứt điểm", "Quản lý trực tiếp xin lỗi và cử kỹ thuật trưởng xử lý.", "Sent", "Phone", "2026-11-04 15:00:00", sender=MANAGER_USER, tag="l2")
        frappe.db.set_value("Issue", iss, "status", "Closed", update_modified=False)

        # KN-07: Khiếu nại trả góp (phí lạ) -> chuyển đối tác tài chính
        c = get_customer_by_code("EXT-KH-03")
        iss, _ = create_issue("KN-07", c["customer_name"], "Thắc mắc phí thu hộ trên sao kê khoản vay trả góp", "Trả góp / Tài chính", "Medium", "Closed", "cskh02@dmx.vn", "2026-11-08",
                              "Đã chuyển đối tác tài chính xử lý theo thẩm quyền (Kredivo 1900 25 25 42 / MWG Paylater 1900 636 686) và hướng dẫn khách đối soát.")
        create_communication("KN-07", "Issue", iss, "Chuyển đối tác tài chính", "Đã chuyển hồ sơ sang đối tác tài chính và cung cấp số tổng đài hỗ trợ trực tiếp.", "Sent", "Phone", "2026-11-08 14:00:00", sender="cskh02@dmx.vn", tag="c1")

        # KN-08: Khách VIP / nguy cơ lan truyền MXH -> ưu tiên Cao + DMX Social Interaction Khẩn cấp
        c = get_customer_by_code("EXT-KH-37")
        iss, _ = create_issue("KN-08", c["customer_name"], "Khách VIP phản ánh công khai trên Facebook Fanpage – ưu tiên xử lý gấp", "Dịch vụ & thái độ", "High", "Open", MANAGER_USER, "2026-11-29",
                              "Nguy cơ lan truyền mạng xã hội cao → gán mức ưu tiên High và tạo DMX Social Interaction Khẩn cấp.")
        if not find_existing("DMX Social Interaction", "KN-08"):
            si_soc = frappe.get_doc({
                "doctype": "DMX Social Interaction",
                "channel": "Facebook Fanpage",
                "interaction_time": "2026-11-29 18:30:00",
                "status": "Đang xử lý",
                "urgency": "Khẩn cấp",
                "customer": c["customer_name"],
                "assigned_to": MANAGER_USER,
                "message_content": "[EXT-KN-08] Khách VIP đăng bài phàn nàn lịch lắp đặt trên Fanpage, cần Quản lý liên hệ ngay trong 1 giờ!",
                "resolution_note": "Đã tiếp nhận xử lý khẩn cấp cấp Quản lý.",
                "dmx_case_id": "KN-08",
                "dmx_seed_batch": BATCH_ID,
            })
            si_soc.insert(ignore_permissions=True)

        # KN-09: Thiếu thông tin -> yêu cầu bổ sung -> quá hạn không phản hồi -> đóng
        c = get_customer_by_code("EXT-KH-31")
        iss, _ = create_issue("KN-09", c["customer_name"], "Khiếu nại thiếu ảnh chụp hóa đơn / serial – khách không phản hồi", "Bảo hành", "Low", "Closed", "cskh02@dmx.vn", "2026-10-14",
                              "Đã nhắn yêu cầu bổ sung ảnh serial 2 lần nhưng quá 7 ngày khách không phản hồi → đóng hồ sơ (không phản hồi).")
        create_communication("KN-09", "Issue", iss, "Yêu cầu bổ sung thông tin", "Nhắn Zalo OA đề nghị gửi ảnh tem serial máy.", "Sent", "Chat", "2026-10-14 11:00:00", sender="cskh02@dmx.vn", tag="c1")

        # KN-10: Khiếu nại trùng nhiều kênh (Zalo + Tổng đài 1800.1061 + Website) -> gộp 1 hồ sơ + 3 Communication
        c = get_customer_by_code("EXT-KH-32")
        iss, _ = create_issue("KN-10", c["customer_name"], "Khiếu nại giao thiếu dây cấp nước (gộp 3 kênh Zalo + 1800.1061 + Website)", "Giao sai mẫu", "Medium", "Closed", "cskh01@dmx.vn", "2026-11-12",
                              f"Khách gửi trùng trên Zalo OA, Tổng đài {HOTLINE} và Website → CSKH gộp thành 1 Issue duy nhất và giao bổ sung trong ngày.")
        create_communication("KN-10", "Issue", iss, "Tiếp nhận kênh Zalo OA", "Khách nhắn Zalo OA báo thiếu dây cấp nước.", "Received", "Chat", "2026-11-12 09:00:00", sender="cskh01@dmx.vn", tag="zalo")
        create_communication("KN-10", "Issue", iss, f"Tiếp nhận kênh Tổng đài {HOTLINE}", "Khách gọi tổng đài trùng nội dung → gộp hồ sơ.", "Received", "Phone", "2026-11-12 09:15:00", sender="cskh01@dmx.vn", tag="phone")
        create_communication("KN-10", "Issue", iss, "Tiếp nhận kênh Website", "Form Website trùng mã đơn → gộp và xác nhận đã giao đủ.", "Received", "Other", "2026-11-12 09:30:00", sender="cskh01@dmx.vn", tag="web")
        frappe.db.set_value("Issue", iss, "status", "Closed", update_modified=False)

        # KN-11 ⭐ DEMO: Giải quyết xong -> khảo sát 5★ -> bán chéo BC-10
        c = get_customer_by_code("EXT-KH-29")
        iss, _ = create_issue("KN-11", c["customer_name"], "Hỗ trợ hướng dẫn sử dụng & kiểm tra máy sấy LG tại nhà (Khảo sát 5★)", "Bảo hành", "Medium", "Closed", "cskh01@dmx.vn", "2026-11-28",
                              "Case demo ⭐: Xử lý nhanh trong 3 giờ, khách đánh giá hài lòng 5/5★ (CSAT=5) → chuyển gợi ý bán chéo BC-10.")
        create_communication("KN-11", "Issue", iss, "Khảo sát hài lòng sau xử lý: 5/5★", "Khách chấm 5 sao, khen kỹ thuật Tận Tâm nhiệt tình; đồng ý nghe tư vấn gói BH mở rộng (BC-10).", "Received", "Phone", "2026-11-28 16:00:00", sender="cskh01@dmx.vn", tag="csat5")
        frappe.db.set_value("Issue", iss, "status", "Closed", update_modified=False)

        # KN-12: Giải quyết xong -> khảo sát 1-2★ -> mở lại/leo thang, ghi nhận nguy cơ rời bỏ (QUÁ SLA)
        c = get_customer_by_code("EXT-KH-30")
        iss, _ = create_issue("KN-12", c["customer_name"], "Khảo sát 2★ sau xử lý bảo hành – mở lại hồ sơ (Nguy cơ rời bỏ)", "Dịch vụ & thái độ", "High", "Open", MANAGER_USER, "2026-11-25",
                              "Khách đánh giá 2/5★ (CSAT=2), chưa hài lòng thời gian chờ → mở lại Issue, leo thang Quản lý chăm sóc giữ chân.")
        create_return_request("KN-12", c["customer_name"], "2026-11-25", "Bảo hành", "Lỗi NSX", "Đang xử lý",
                              applied_policy="Mở lại sau khảo sát 2★ (quá SLA)", linked_issue=iss, is_sla_breached=1)
        create_communication("KN-12", "Issue", iss, "Khảo sát hài lòng: 2/5★ (Cảnh báo rời bỏ)", "Ghi nhận điểm CSAT 2/5, mở lại hồ sơ để quản lý liên hệ trực tiếp.", "Received", "Phone", "2026-11-27 11:00:00", sender="cskh02@dmx.vn", tag="csat2")

        # KN-13: Khách cao tuổi (dễ tổn thương) -> ưu tiên High + DMX Service Order hỗ trợ tận nhà
        c = get_customer_by_code("EXT-KH-28")
        create_service_order_via_api("KN-13", c, "Chỉ dịch vụ tại nhà", "Ưu tiên hỗ trợ tận nhà cho khách cao tuổi chỉnh kênh & hướng dẫn remote Tivi", "2026-11-27", complete=True)
        iss, _ = create_issue("KN-13", c["customer_name"], "Khách cao tuổi cần hỗ trợ cài đặt lại Tivi tận nhà (Ưu tiên)", "Dịch vụ & thái độ", "High", "Closed", "cskh01@dmx.vn", "2026-11-27",
                              "Khách thuộc nhóm người tiêu dùng dễ tổn thương (cao tuổi) → ưu tiên High, cử kỹ thuật đến nhà hỗ trợ miễn phí trong 2 giờ.")
        create_timesheet("KN-13", c["customer_name"], "Bảo hành & Hỗ trợ kỹ thuật", 1.0, "2026-11-27 10:00:00", note="Hỗ trợ tận nhà khách cao tuổi KN-13")

        # ========================== D. 6 ISSUE + 4 WARRANTY CLAIM BỔ SUNG (ĐẠT >=40 ISSUE, >=20 WC, >=12 CASE MỞ) ==========================
        extra_issues = [
            ("KN-14", "EXT-KH-33", "Máy lạnh chảy nước nhẹ sau 2 tuần – đang chờ kỹ thuật", "Lỗi lắp đặt", "High", "Open", "cskh01@dmx.vn", "2026-11-30", "ML-DK-1HP"),
            ("KN-15", "EXT-KH-34", "Tủ lạnh kêu rè ban đêm – đang hẹn lịch kiểm tra", "Bảo hành", "Medium", "Open", "cskh02@dmx.vn", "2026-11-30", "TL-PN-322L"),
            ("KN-16", "EXT-KH-35", "Hỏi tiến độ gửi TTBH hãng cho máy lọc nước Karofi", "Bảo hành", "Medium", "Replied", "cskh01@dmx.vn", "2026-11-29", "MLN-KR-10LOI"),
            ("KN-17", "EXT-KH-36", "Yêu cầu kiểm tra hóa đơn VAT điện tử cho Hộ KD", "Giá & khuyến mãi", "Low", "Open", "cskh02@dmx.vn", "2026-12-01", None),
            ("KN-18", "EXT-KH-38", "Máy sấy báo lỗi lọc bụi – đang chờ phản hồi khách", "Lỗi sản phẩm", "Medium", "Open", "cskh01@dmx.vn", "2026-12-01", "MS-EL-85KG"),
            ("KN-19", "EXT-KH-39", "Cần đổi khung giờ giao lắp sang cuối tuần", "Giao hàng trễ", "Low", "Open", "cskh02@dmx.vn", "2026-12-01", None),
        ]
        for cid, kcode, subj, itype, prio, st, own, odate, w_sku in extra_issues:
            cx = get_customer_by_code(kcode)
            ix, _ = create_issue(cid, cx["customer_name"], subj, itype, prio, st, own, odate, f"Hồ sơ đang mở {cid} phục vụ dashboard CSKH.")
            create_communication(cid, "Issue", ix, f"Tiếp nhận {cid}", f"Đã ghi nhận qua tổng đài {HOTLINE} và phân công {own}.", "Received", "Phone", f"{odate} 10:00:00", sender=own, tag="c1")
            if w_sku:
                create_warranty_claim(cid, cx["customer_name"], w_sku, f"IMEI-TEST-{cid}", odate, subj, status="Open" if st == "Open" else "Work In Progress", resolved_by=own)

        # Thêm 4 Credit Note nhỏ ở nhánh BH/DT bổ sung để chắc chắn >= 12 Credit Note
        for idx, (cid, kcode, sku, bdate, rdate) in enumerate([
            ("DT-07", "EXT-KH-40", "EXT-PK-OCAM", "2026-10-05", "2026-10-12"),
            ("DT-08", "EXT-KH-41", "EXT-PK-OPLUNG", "2026-10-10", "2026-10-18"),
            ("DT-09", "EXT-KH-42", "EXT-PK-SACDP", "2026-10-20", "2026-10-27"),
            ("DT-10", "EXT-KH-01", "EXT-PK-CUONGLUC", "2026-11-01", "2026-11-08"),
            ("DT-11", "EXT-KH-02", "EXT-PK-ONGTHOAT", "2026-11-05", "2026-11-11"),
        ], start=1):
            cx = get_customer_by_code(kcode)
            s_orig, r_orig = create_origin_sale(cid, cx, sku, bdate, mop="Tiền mặt (DMX)")
            cn_x, ref_x = create_credit_note_and_refund(cid, cx["customer_name"], sku, r_orig, s_orig, rdate, mop="Tiền mặt (DMX)")
            ix, _ = create_issue(cid, cx["customer_name"], f"Đổi trả phụ kiện {sku} trong 7 ngày", "Đổi trả", "Low", "Closed", "cskh02@dmx.vn", rdate, "Đổi trả phụ kiện nguyên hộp.")
            create_return_request(cid, cx["customer_name"], rdate, "Đổi trả theo nhu cầu", "Đổi ý", "Hoàn tiền",
                                  sales_invoice=s_orig, item_code=sku, purchase_date=bdate, days_since_purchase=7,
                                  applied_policy="Hoàn tiền phụ kiện nguyên seal", refund_or_diff_amount=ref_x,
                                  linked_issue=ix, credit_note=cn_x)

        frappe.db.commit()
        n_iss = frappe.db.count("Issue", {"dmx_seed_batch": BATCH_ID})
        n_wc = frappe.db.count("Warranty Claim", {"dmx_seed_batch": BATCH_ID})
        n_rr = frappe.db.count("DMX Return Request", {"dmx_seed_batch": BATCH_ID})
        n_cn = frappe.db.count("Sales Invoice", {"dmx_seed_batch": BATCH_ID, "is_return": 1})
        log("40_aftersales", f"HOÀN TẤT GIAI ĐOẠN 4: Issue={n_iss}, Warranty Claim={n_wc}, Return Request={n_rr}, Credit Note={n_cn}.")
    finally:
        frappe.destroy()


def main():
    parser = argparse.ArgumentParser(description="Giai đoạn 4 - Seed Khiếu nại, Bảo hành & Đổi trả (BH/DT/KN)")
    parser.add_argument("site", nargs="?", default="dmx.localhost")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    seed_aftersales(args.site, dry_run=args.dry_run)


if __name__ == "__main__":
    main()
