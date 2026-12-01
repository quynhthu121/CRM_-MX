"""
Giai đoạn 2 - Seed dữ liệu quy trình Tư vấn & Bán hàng Trả góp (TG-01 .. TG-19 + 3 hồ sơ đang mở TG-20..22).
Idempotent, hỗ trợ --dry-run, chạy an toàn không gửi email thật.

Chạy thử:
    docker compose exec -w /home/frappe/frappe-bench/sites frappe ../env/bin/python /workspace/scripts/seed_ext/20_installment.py dmx.localhost --dry-run
Chạy thật:
    docker compose exec -w /home/frappe/frappe-bench/sites frappe ../env/bin/python /workspace/scripts/seed_ext/20_installment.py dmx.localhost
"""
import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import frappe
from frappe.utils import add_days, flt, getdate

from common import (
    BATCH_ID,
    MANAGER_USER,
    create_communication,
    create_deal,
    create_delivery_note,
    create_lead,
    create_payment_entry,
    create_quotation,
    create_sales_invoice,
    create_sales_order,
    create_serial_no,
    create_service_order_via_api,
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


def create_installment_app(
    case_id,
    customer,
    crm_deal,
    plan_code,
    order_value,
    down_payment,
    status,
    submitted_at,
    approved_at=None,
    disbursed_at=None,
    quotation=None,
    sales_order=None,
    sales_invoice=None,
    channel="Cửa hàng",
    assigned_to="sales03@dmx.vn",
    callback_due_at=None,
    callback_met=1,
    rejection_reason=None,
    missing_documents="",
    documents_verified=1,
    cardholder_verified=1,
    contract_no=None,
    applicant_note="",
    tag="",
):
    marker_id = f"{case_id}:{tag}" if tag else case_id
    existing = find_existing("DMX Installment Application", marker_id)
    if existing:
        return existing, False

    plan = frappe.get_doc("DMX Installment Plan", plan_code)
    loan_amt = max(flt(order_value) - flt(down_payment), 0)
    term = int(plan.term_months or 6)
    rate_m = flt(plan.interest_rate_monthly or 0)
    monthly = round(loan_amt * (1 + (rate_m / 100.0) * term) / term, -3) if term else 0
    valid_until = str(add_days(getdate(submitted_at[:10]), 7))

    doc = frappe.get_doc({
        "doctype": "DMX Installment Application",
        "customer": customer,
        "crm_deal": crm_deal,
        "quotation": quotation,
        "sales_order": sales_order,
        "sales_invoice": sales_invoice,
        "installment_plan": plan_code,
        "partner": plan.partner,
        "installment_type": plan.installment_type,
        "channel": channel,
        "assigned_to": pick_user(assigned_to),
        "order_value": flt(order_value),
        "down_payment": flt(down_payment),
        "loan_amount": loan_amt,
        "term_months": term,
        "interest_rate_monthly": rate_m,
        "monthly_payment": monthly,
        "status": status,
        "submitted_at": submitted_at,
        "approved_at": approved_at,
        "disbursed_at": disbursed_at,
        "valid_until": valid_until,
        "callback_due_at": callback_due_at,
        "callback_met": int(callback_met),
        "rejection_reason": rejection_reason or "",
        "missing_documents": missing_documents,
        "documents_verified": int(documents_verified),
        "cardholder_verified": int(cardholder_verified),
        "contract_no": contract_no or (f"HDTG-{case_id}-{tag or '1'}" if status in ("Đã duyệt", "Đã ký & trả trước", "Đã giải ngân", "Hoàn tất") else ""),
        "applicant_note": applicant_note,
        "dmx_case_id": marker_id,
        "dmx_seed_batch": BATCH_ID,
    })
    doc.insert(ignore_permissions=True)
    set_creation("DMX Installment Application", doc.name, submitted_at)
    return doc.name, True


def _plan_mop(plan_code):
    if "HC" in plan_code:
        return "Trả góp – Home Credit"
    if "KD" in plan_code:
        return "Trả góp – Kredivo"
    if "CC" in plan_code:
        return "Trả góp – Thẻ tín dụng"
    if "MWG" in plan_code:
        return "Ví trả sau – MWG Paylater"
    if "MOMO" in plan_code:
        return "Ví trả sau – MoMo"
    return "Trả góp – Home Credit"


def seed_installment(site, dry_run=False):
    if dry_run:
        log("20_installment", f"[DRY-RUN] Sẽ seed 19 case TG-01..TG-19 + 3 hồ sơ đang mở TG-20..TG-22 (tổng 27 hồ sơ trả góp).")
        return

    init_frappe(site)
    stats = {"apps": 0, "deals": 0, "si": 0}
    try:
        # Helper chạy 1 case thành công trọn chuỗi (Lead -> Deal -> Q -> SO -> DN -> SI -> PE -> App -> Comm -> TS)
        def full_success_case(
            case_id, cust_code, items, tx_date, plan_code, down_pct, owner, source="Cửa hàng trực tiếp",
            channel="Cửa hàng", app_status="Hoàn tất", discount_amount=0, coupon_code=None,
            with_dispatch=False, with_manager_todo=False, note="", callback_due_at=None,
            prior_reject=None, serial_prefix=None,
        ):
            cust = get_customer_by_code(cust_code)
            cname = cust["customer_name"]
            total_val = sum(flt(it.get("rate", get_item_rate(it["item_code"]))) * flt(it.get("qty", 1)) for it in items)
            net_val = max(total_val - flt(discount_amount), 0)
            down_pay = round(net_val * down_pct / 100.0, -3)
            loan_amt = net_val - down_pay
            pm_label = "Thẻ tín dụng" if "CC" in plan_code else "Trả góp 0% (Đối tác tài chính)"
            item_desc = ", ".join(it["item_code"] for it in items)

            lead_name, _ = create_lead(case_id, cust, source=source, status="Qualified", owner=owner,
                                       dt_str=f"{tx_date} 09:00:00", annual_revenue=net_val,
                                       product_interest=f"Trả góp {item_desc}", payment_method=pm_label)
            deal_name, d_new = create_deal(case_id, cust, status="Hoàn tất", owner=owner,
                                           dt_str=f"{tx_date} 09:30:00", deal_value=net_val, source=source,
                                           product_interest=f"Trả góp {item_desc}", payment_method=pm_label,
                                           closure_date=str(add_days(getdate(tx_date), 2)))
            stats["deals"] += int(d_new)

            q_name, _ = create_quotation(case_id, cname, items, tx_date, crm_deal=deal_name,
                                         discount_amount=discount_amount, coupon_code=coupon_code,
                                         remarks=note or f"Báo giá trả góp {case_id}")
            so_name, _ = create_sales_order(case_id, cname, items, tx_date,
                                            delivery_date=str(add_days(getdate(tx_date), 1)),
                                            quotation=q_name, discount_amount=discount_amount)
            dn_date = str(add_days(getdate(tx_date), 1))
            dn_name, _ = create_delivery_note(case_id, cname, items, dn_date, sales_order=so_name)
            si_name, si_new = create_sales_invoice(case_id, cname, items, dn_date, sales_order=so_name,
                                                   discount_amount=discount_amount)
            stats["si"] += int(si_new)

            if serial_prefix:
                create_serial_no(case_id, f"IMEI-TEST-{serial_prefix}", items[0]["item_code"], dn_date, customer=cname)

            # Thanh toán: trả trước (nếu có) + đối tác tài chính giải ngân
            if down_pay > 0:
                create_payment_entry(case_id, cname, down_pay, dn_date, mode_of_payment="Tiền mặt (DMX)",
                                     sales_invoice=si_name, remarks=f"Trả trước {down_pct}% ({case_id})", tag="down")
            if loan_amt > 0:
                create_payment_entry(case_id, cname, loan_amt, dn_date, mode_of_payment=_plan_mop(plan_code),
                                     sales_invoice=si_name, remarks=f"Đối tác giải ngân trả góp ({case_id})", tag="loan")

            # Nếu có hồ sơ bị từ chối / hết hạn trước đó trên cùng Deal
            if prior_reject:
                _, a_new0 = create_installment_app(
                    case_id, cname, deal_name, prior_reject["plan_code"], net_val, down_pay,
                    status=prior_reject["status"], submitted_at=f"{tx_date} 10:00:00",
                    quotation=q_name, channel=channel, assigned_to=owner,
                    rejection_reason=prior_reject.get("reason"),
                    cardholder_verified=prior_reject.get("cardholder_verified", 1),
                    applicant_note=prior_reject.get("note", ""), tag="v1",
                )
                stats["apps"] += int(a_new0)

            sub_dt = f"{tx_date} 11:30:00" if prior_reject else f"{tx_date} 10:15:00"
            app_dt = f"{tx_date} 12:30:00"
            disb_dt = f"{dn_date} 15:30:00"
            app_name, a_new = create_installment_app(
                case_id, cname, deal_name, plan_code, net_val, down_pay,
                status=app_status, submitted_at=sub_dt, approved_at=app_dt, disbursed_at=disb_dt,
                quotation=q_name, sales_order=so_name, sales_invoice=si_name,
                channel=channel, assigned_to=owner, callback_due_at=callback_due_at,
                applicant_note=note, tag="v2" if prior_reject else "",
            )
            stats["apps"] += int(a_new)

            if with_dispatch:
                create_service_order_via_api(case_id, cust, "Giao kèm lắp", f"{item_desc} ({case_id})", dn_date, complete=True)
                create_timesheet(case_id, cname, "Giao hàng & Lắp đặt Tận Tâm", 1.5, f"{dn_date} 09:30:00", note=f"Giao lắp {case_id}", tag="install")

            create_timesheet(case_id, cname, "Tư vấn bán hàng", 1.0, f"{tx_date} 09:30:00", note=f"Tư vấn trả góp {case_id}", tag="consult")

            if with_manager_todo:
                create_todo(case_id, "DMX Installment Application", app_name, MANAGER_USER,
                            f"Duyệt hồ sơ trả góp giá trị cao {case_id} ({item_desc})", tx_date, status="Closed", priority="High", tag="mgr")

            create_communication(case_id, "CRM Deal", deal_name, f"Tư vấn gói trả góp {plan_code}",
                                 f"Đã tư vấn kỳ hạn và mức trả trước {down_pay:,.0f}đ cho khách {cname}.",
                                 "Sent", "Phone", f"{tx_date} 09:45:00", sender=owner, tag="c1")
            create_communication(case_id, "DMX Installment Application", app_name, f"Kết quả thẩm định hồ sơ {case_id}",
                                 f"Hồ sơ trả góp {app_name} đã chuyển trạng thái {app_status}. {note}",
                                 "Received", "Chat", app_dt, sender=owner, tag="c2")
            return deal_name, si_name, app_name

        # TG-01 ⭐ DEMO (gần 2026-12-01)
        full_success_case(
            "TG-01", "EXT-KH-01", [{"item_code": "MG-LG-10KG", "qty": 1}], "2026-11-28",
            "EXT-PLAN-HC-0-6M", 30, "sales03@dmx.vn", app_status="Đã giải ngân",
            with_dispatch=True, note="Case demo ⭐: Tại quầy, Home Credit 0% 6T trả trước 30%, duyệt ngay & giao lắp hoàn tất.",
            serial_prefix="0001",
        )

        # TG-02: CTTC có lãi 12T, trả trước 20%; thiếu giấy tờ -> Cần bổ sung -> duyệt hôm sau
        d2, _, a2 = full_success_case(
            "TG-02", "EXT-KH-02", [{"item_code": "TL-PN-322L", "qty": 1}], "2026-09-10",
            "EXT-PLAN-HC-18-12M", 20, "sales04@dmx.vn",
            note="Lịch sử trạng thái: Đang thẩm định → Cần bổ sung (thiếu xác nhận thu nhập) → Bổ sung hôm sau → Đã duyệt → Hoàn tất.",
            serial_prefix="0002",
        )
        create_communication("TG-02", "DMX Installment Application", a2, "Yêu cầu bổ sung hồ sơ",
                             "Đối tác yêu cầu bổ sung sao kê/xác nhận thu nhập (chỉ đối chiếu, không lưu bản sao CCCD).",
                             "Received", "Phone", "2026-09-10 14:00:00", sender="sales04@dmx.vn", tag="c3")

        # TG-03: CTTC từ chối (CIC) -> chuyển thẻ tín dụng 0% cùng Deal -> thành công
        full_success_case(
            "TG-03", "EXT-KH-34", [{"item_code": "TV-SS-55QLED", "qty": 1}], "2026-09-14",
            "EXT-PLAN-CC-ACB-6M", 0, "sales03@dmx.vn",
            prior_reject={"plan_code": "EXT-PLAN-HC-0-6M", "status": "Từ chối", "reason": "Lịch sử nợ xấu / CIC",
                          "note": "Home Credit từ chối do lịch sử tín dụng, tư vấn chuyển sang thẻ tín dụng ACB 0%."},
            note="Chuyển đổi sang thẻ tín dụng ACB 0% 6 tháng thành công trên cùng CRM Deal.",
            serial_prefix="0003",
        )

        # TG-04: Bị từ chối (thu nhập không đủ) -> khách hạ model (ML-DK-1HP -> ML-CS-1HP) & trả tiền mặt
        c4 = get_customer_by_code("EXT-KH-35")
        v4_orig = get_item_rate("ML-DK-1HP")
        v4_new = get_item_rate("ML-CS-1HP")
        create_lead("TG-04", c4, source="Cửa hàng trực tiếp", status="Qualified", owner="sales03@dmx.vn",
                    dt_str="2026-09-18 09:00:00", annual_revenue=v4_orig, product_interest="ML-DK-1HP → hạ ML-CS-1HP",
                    payment_method="Tiền mặt (COD)")
        d4, d4_new = create_deal("TG-04", c4, status="Hoàn tất", owner="sales03@dmx.vn",
                                 dt_str="2026-09-18 09:30:00", deal_value=v4_new, source="Cửa hàng trực tiếp",
                                 product_interest="Hạ model ML-CS-1HP trả tiền mặt sau từ chối trả góp",
                                 payment_method="Tiền mặt (COD)", closure_date="2026-09-19")
        stats["deals"] += int(d4_new)
        q4_v1, _ = create_quotation("TG-04", c4["customer_name"], [{"item_code": "ML-DK-1HP", "qty": 1}], "2026-09-18",
                                    crm_deal=d4, cancel=True, remarks="Báo giá v1 ML-DK-1HP trả góp (hủy sau khi bị từ chối)", tag="v1")
        q4_v2, _ = create_quotation("TG-04", c4["customer_name"], [{"item_code": "ML-CS-1HP", "qty": 1}], "2026-09-18",
                                    crm_deal=d4, remarks="Báo giá v2 hạ model ML-CS-1HP trả tiền mặt", tag="v2")
        so4, _ = create_sales_order("TG-04", c4["customer_name"], [{"item_code": "ML-CS-1HP", "qty": 1}], "2026-09-18", quotation=q4_v2)
        create_delivery_note("TG-04", c4["customer_name"], [{"item_code": "ML-CS-1HP", "qty": 1}], "2026-09-19", sales_order=so4)
        si4, si4_new = create_sales_invoice("TG-04", c4["customer_name"], [{"item_code": "ML-CS-1HP", "qty": 1}], "2026-09-19", sales_order=so4)
        stats["si"] += int(si4_new)
        create_payment_entry("TG-04", c4["customer_name"], v4_new, "2026-09-19", mode_of_payment="Tiền mặt (DMX)", sales_invoice=si4)
        _, a4_new = create_installment_app("TG-04", c4["customer_name"], d4, "EXT-PLAN-HC-0-6M", v4_orig, round(v4_orig * 0.2, -3),
                                           status="Từ chối", submitted_at="2026-09-18 10:00:00", quotation=q4_v1,
                                           rejection_reason="Thu nhập không đủ", applicant_note="Khách hạ model ML-CS-1HP và trả tiền mặt.")
        stats["apps"] += int(a4_new)
        create_communication("TG-04", "CRM Deal", d4, "Tư vấn hạ model sau từ chối trả góp",
                             "Hồ sơ trả góp ML-DK-1HP không đạt thu nhập, khách đồng ý chuyển sang ML-CS-1HP trả tiền mặt.",
                             "Sent", "Phone", "2026-09-18 11:30:00", sender="sales03@dmx.vn", tag="c1")
        create_timesheet("TG-04", c4["customer_name"], "Tư vấn bán hàng", 1.0, "2026-09-18 09:30:00", note="Tư vấn TG-04")

        # TG-05: Bị từ chối -> khách bỏ (Deal Thất bại)
        c5 = get_customer_by_code("EXT-KH-36")
        v5 = get_item_rate("TV-SN-55BRV")
        create_lead("TG-05", c5, source="Cửa hàng trực tiếp", status="Qualified", owner="sales04@dmx.vn",
                    dt_str="2026-09-22 10:00:00", annual_revenue=v5, product_interest="TV-SN-55BRV trả góp",
                    payment_method="Trả góp 0% (Đối tác tài chính)")
        d5, d5_new = create_deal("TG-05", c5, status="Thất bại", owner="sales04@dmx.vn",
                                 dt_str="2026-09-22 10:30:00", deal_value=v5, source="Cửa hàng trực tiếp",
                                 product_interest="TV-SN-55BRV trả góp", payment_method="Trả góp 0% (Đối tác tài chính)",
                                 lost_reason="Hồ sơ trả góp không được duyệt", closure_date="2026-09-22")
        stats["deals"] += int(d5_new)
        q5, _ = create_quotation("TG-05", c5["customer_name"], [{"item_code": "TV-SN-55BRV", "qty": 1}], "2026-09-22", crm_deal=d5)
        _, a5_new = create_installment_app("TG-05", c5["customer_name"], d5, "EXT-PLAN-HC-18-12M", v5, round(v5 * 0.2, -3),
                                           status="Từ chối", submitted_at="2026-09-22 11:00:00", quotation=q5,
                                           rejection_reason="Lịch sử nợ xấu / CIC", applicant_note="Khách dừng mua sau khi hồ sơ bị từ chối.")
        stats["apps"] += int(a5_new)
        create_communication("TG-05", "CRM Deal", d5, "Thông báo kết quả từ chối", "Đã báo kết quả không duyệt, khách chọn chưa mua.",
                             "Sent", "Phone", "2026-09-22 14:00:00", sender="sales04@dmx.vn", tag="c1")

        # TG-06: Thẻ tín dụng 0% 6T, trả trước >= 1 triệu, TV QNED
        full_success_case(
            "TG-06", "EXT-KH-03", [{"item_code": "TV-LG-55QNED", "qty": 1}], "2026-09-26",
            "EXT-PLAN-CC-VPB-6M", 15, "sales03@dmx.vn",
            note="Trả trước > 1 triệu + chuyển đổi trả góp 0% 6 tháng qua thẻ tín dụng VPBank.",
            serial_prefix="0006",
        )

        # TG-07: Thẻ chuyển đổi thất bại vì sát ngày sao kê -> chuyển CTTC thành công
        full_success_case(
            "TG-07", "EXT-KH-04", [{"item_code": "ML-PN-15HP", "qty": 1}], "2026-10-02",
            "EXT-PLAN-HC-0-6M", 30, "sales04@dmx.vn",
            prior_reject={"plan_code": "EXT-PLAN-CC-ACB-6M", "status": "Từ chối",
                          "reason": "Sát ngày sao kê thẻ tín dụng",
                          "note": "Giao dịch cách ngày sao kê < 5 ngày nên ngân hàng không hỗ trợ chuyển đổi."},
            note="Chuyển sang gói Home Credit 0% 6 tháng thành công.",
            serial_prefix="0007",
        )

        # TG-08: Ví trả sau MWG Paylater 4 tháng 0% tại cửa hàng, điện thoại
        full_success_case(
            "TG-08", "EXT-KH-31", [{"item_code": "EXT-SS-A55", "qty": 1}], "2026-10-06",
            "EXT-PLAN-MWG-0-4M", 0, "sales03@dmx.vn",
            note="Khách trẻ 18-22 thanh toán qua Ví trả sau MWG Paylater 0% 4 tháng tại quầy.",
            serial_prefix="0008",
        )

        # TG-09: Mua hộ/tặng: người nhận != chủ thẻ -> xác thực thất bại (0) -> đổi người đứng tên (1) -> Hoàn tất
        full_success_case(
            "TG-09", "EXT-KH-39", [{"item_code": "TL-AQ-312L", "qty": 1}], "2026-10-10",
            "EXT-PLAN-CC-TCB-12M", 0, "sales04@dmx.vn",
            prior_reject={"plan_code": "EXT-PLAN-CC-TCB-12M", "status": "Từ chối",
                          "reason": "Không xác thực được chủ thẻ", "cardholder_verified": 0,
                          "note": "Người nhận không phải chủ thẻ và chưa xác thực được chủ thẻ."},
            note="Đã đổi sang chủ thẻ chính chủ đứng tên hồ sơ (cardholder_verified = 1).",
            serial_prefix="0009",
        )

        # TG-10: Online (Website) đặt trước 18:00 -> gọi lại trong 2h (đạt SLA) -> duyệt
        full_success_case(
            "TG-10", "EXT-KH-05", [{"item_code": "MG-EL-10KG", "qty": 1}], "2026-10-14",
            "EXT-PLAN-KD-0-4M", 0, "sales01@dmx.vn", source="Website Điện Máy Xanh", channel="Online",
            callback_due_at="2026-10-14 12:15:00",
            note="Đơn online đặt trước 18:00, đối tác gọi lại trong vòng 2 giờ (đạt SLA).",
            serial_prefix="0010",
        )

        # TG-11: Online đặt sau 18:00, gọi 3 lần không bắt máy -> Hết hạn, Deal Thất bại
        c11 = get_customer_by_code("EXT-KH-06")
        v11 = get_item_rate("ML-DK-15HP")
        create_lead("TG-11", c11, source="Website Điện Máy Xanh", status="Qualified", owner="sales02@dmx.vn",
                    dt_str="2026-10-18 19:30:00", annual_revenue=v11, product_interest="ML-DK-15HP trả góp online",
                    payment_method="Trả góp 0% (Đối tác tài chính)")
        d11, d11_new = create_deal("TG-11", c11, status="Thất bại", owner="sales02@dmx.vn",
                                   dt_str="2026-10-18 19:45:00", deal_value=v11, source="Website Điện Máy Xanh",
                                   product_interest="ML-DK-15HP trả góp online",
                                   payment_method="Trả góp 0% (Đối tác tài chính)",
                                   lost_reason="Không liên lạc được khách", closure_date="2026-10-20")
        stats["deals"] += int(d11_new)
        q11, _ = create_quotation("TG-11", c11["customer_name"], [{"item_code": "ML-DK-15HP", "qty": 1}], "2026-10-18", crm_deal=d11)
        a11, a11_new = create_installment_app("TG-11", c11["customer_name"], d11, "EXT-PLAN-HC-0-6M", v11, round(v11 * 0.3, -3),
                                              status="Hết hạn", submitted_at="2026-10-18 19:50:00", quotation=q11,
                                              channel="Online", assigned_to="sales02@dmx.vn",
                                              callback_due_at="2026-10-19 12:00:00", callback_met=1,
                                              applicant_note="Đặt sau 18:00; đã gọi trước 12:00 hôm sau 3 lần nhưng khách không bắt máy.")
        stats["apps"] += int(a11_new)
        for idx, tm in enumerate(("2026-10-19 09:00:00", "2026-10-19 11:30:00", "2026-10-19 16:00:00"), start=1):
            create_communication("TG-11", "DMX Installment Application", a11, f"Gọi xác nhận hồ sơ lần {idx}",
                                 f"Gọi điện xác nhận hồ sơ trả góp online lần {idx} — thuê bao không nghe máy.",
                                 "Sent", "Phone", tm, sender="sales02@dmx.vn", tag=f"call{idx}")

        # TG-12: Khách đổi ý trước giải ngân -> hủy hồ sơ không phí, SO docstatus=2
        c12 = get_customer_by_code("EXT-KH-07")
        v12 = get_item_rate("TL-LG-470MD")
        create_lead("TG-12", c12, source="Cửa hàng trực tiếp", status="Qualified", owner="sales03@dmx.vn",
                    dt_str="2026-10-22 10:00:00", annual_revenue=v12, product_interest="TL-LG-470MD trả góp",
                    payment_method="Trả góp 0% (Đối tác tài chính)")
        d12, d12_new = create_deal("TG-12", c12, status="Thất bại", owner="sales03@dmx.vn",
                                   dt_str="2026-10-22 10:20:00", deal_value=v12, source="Cửa hàng trực tiếp",
                                   product_interest="TL-LG-470MD trả góp",
                                   payment_method="Trả góp 0% (Đối tác tài chính)",
                                   lost_reason="Khách hủy sau khi được duyệt", closure_date="2026-10-23")
        stats["deals"] += int(d12_new)
        q12, _ = create_quotation("TG-12", c12["customer_name"], [{"item_code": "TL-LG-470MD", "qty": 1}], "2026-10-22", crm_deal=d12)
        so12, _ = create_sales_order("TG-12", c12["customer_name"], [{"item_code": "TL-LG-470MD", "qty": 1}], "2026-10-22",
                                     quotation=q12, cancel=True)
        _, a12_new = create_installment_app("TG-12", c12["customer_name"], d12, "EXT-PLAN-HC-0-6M", v12, round(v12 * 0.3, -3),
                                            status="Khách hủy", submitted_at="2026-10-22 10:30:00",
                                            approved_at="2026-10-22 11:30:00", quotation=q12, sales_order=so12,
                                            applicant_note="Khách đổi ý trước khi giải ngân, hủy hồ sơ không phát sinh phí.")
        stats["apps"] += int(a12_new)
        create_communication("TG-12", "CRM Deal", d12, "Khách yêu cầu hủy trước giải ngân",
                             "Khách báo thay đổi kế hoạch tài chính trước khi giải ngân; đã hủy SO và đóng hồ sơ không phí.",
                             "Received", "Phone", "2026-10-23 09:30:00", sender="sales03@dmx.vn", tag="c1")

        # TG-13: Đổi ý sau giải ngân/đã giao -> liên kết DT-03 ở GĐ4
        full_success_case(
            "TG-13", "EXT-KH-08", [{"item_code": "MS-LG-9KGHP", "qty": 1}], "2026-10-25",
            "EXT-PLAN-HC-0-6M", 30, "sales04@dmx.vn",
            note="Đã giao và giải ngân; khách đổi ý sau 10 ngày → chuyển sang quy trình Đổi trả (liên kết DT-03).",
            serial_prefix="0013",
        )

        # TG-14: Giá trị cao (TV-LG-65OLED, 24 tháng) cần quản lý duyệt
        full_success_case(
            "TG-14", "EXT-KH-17", [{"item_code": "TV-LG-65OLED", "qty": 1}], "2026-10-29",
            "EXT-PLAN-HC-15-24M", 30, "sales03@dmx.vn", app_status="Đã giải ngân",
            with_dispatch=True, with_manager_todo=True,
            note="Đơn giá trị cao >32 triệu kỳ hạn 24 tháng, đã được manager.sales@dmx.vn phê duyệt.",
            serial_prefix="0014",
        )

        # TG-15: Nhiều sản phẩm trong 1 hợp đồng 12 tháng (tủ lạnh + máy giặt + tivi)
        full_success_case(
            "TG-15", "EXT-KH-23",
            [{"item_code": "TL-PN-322L", "qty": 1}, {"item_code": "MG-AQ-9KG", "qty": 1}, {"item_code": "TV-TCL-50QLED", "qty": 1}],
            "2026-11-03", "EXT-PLAN-KD-19-12M", 10, "sales04@dmx.vn", with_dispatch=True,
            note="Trả góp nhiều sản phẩm (3 thiết bị) trong 1 hợp đồng Kredivo 12 tháng.",
            serial_prefix="0015",
        )

        # TG-16: Còn hợp đồng cũ chưa tất toán -> từ chối -> tất toán -> nộp lại duyệt
        full_success_case(
            "TG-16", "EXT-KH-09", [{"item_code": "ML-DK-2HP", "qty": 1}], "2026-11-07",
            "EXT-PLAN-HC-18-12M", 20, "sales03@dmx.vn",
            prior_reject={"plan_code": "EXT-PLAN-HC-18-12M", "status": "Từ chối",
                          "reason": "Còn hợp đồng cũ chưa tất toán",
                          "note": "Khách còn hợp đồng cũ với đối tác; hướng dẫn tất toán xong nộp lại."},
            note="Đã tất toán hợp đồng cũ và nộp lại hồ sơ mới được duyệt.",
            serial_prefix="0016",
        )

        # TG-17: Khách cao tuổi (>60) -> con đứng tên -> duyệt
        full_success_case(
            "TG-17", "EXT-KH-27", [{"item_code": "TL-SH-401L", "qty": 1}], "2026-11-11",
            "EXT-PLAN-HC-0-6M", 30, "sales03@dmx.vn",
            note="Khách hàng cao tuổi (>60 tuổi); con ruột đứng tên hợp đồng trả góp, người nhận là khách hàng.",
            serial_prefix="0017",
        )

        # TG-18: Đã duyệt nhưng hết hàng, quá hạn hiệu lực 7 ngày -> làm lại khi có hàng
        full_success_case(
            "TG-18", "EXT-KH-10", [{"item_code": "TL-SS-635SBS", "qty": 1}], "2026-11-15",
            "EXT-PLAN-HC-0-6M", 30, "sales04@dmx.vn",
            prior_reject={"plan_code": "EXT-PLAN-HC-0-6M", "status": "Hết hạn",
                          "note": "Hồ sơ đầu hết hiệu lực sau 7 ngày do model tạm hết hàng tại kho."},
            note="Làm lại hồ sơ mới ngay khi hàng về kho và hoàn tất giao lắp.",
            serial_prefix="0018",
        )

        # TG-19: Trả góp + voucher/khuyến mãi, trả trước 0đ
        full_success_case(
            "TG-19", "EXT-KH-32", [{"item_code": "EXT-LT-ASUS15", "qty": 1}], "2026-11-19",
            "EXT-PLAN-MOMO-0-4M", 0, "sales01@dmx.vn", source="Zalo OA",
            discount_amount=500000, coupon_code="EXT-VOUCHER-TRAGOP-500K",
            note="Áp dụng voucher khuyến mãi 500.000đ + trả trước 0đ qua MoMo Ví Trả Sau 4 tháng 0%.",
            serial_prefix="0019",
        )

        # 3 hồ sơ ĐANG MỞ (TG-20, TG-21, TG-22) cho dashboard gần 2026-12-01
        open_specs = [
            ("TG-20", "EXT-KH-11", "TV-SS-75QLED", "2026-11-29", "EXT-PLAN-HC-15-24M", "Đang thẩm định", "Gửi báo giá", "sales01@dmx.vn"),
            ("TG-21", "EXT-KH-12", "MG-SS-12KG", "2026-11-30", "EXT-PLAN-KD-19-12M", "Cần bổ sung", "Tư vấn sản phẩm", "sales02@dmx.vn"),
            ("TG-22", "EXT-KH-13", "ML-TS-2HP", "2026-12-01", "EXT-PLAN-CC-ACB-6M", "Đã duyệt", "Chốt đơn & Giao lắp", "sales03@dmx.vn"),
        ]
        for cid, kcode, item_code, dt_s, pcode, app_st, deal_st, own in open_specs:
            c = get_customer_by_code(kcode)
            val = get_item_rate(item_code)
            create_lead(cid, c, source="Website Điện Máy Xanh", status="Qualified", owner=own,
                        dt_str=f"{dt_s} 09:00:00", annual_revenue=val, product_interest=f"Trả góp {item_code}",
                        payment_method="Trả góp 0% (Đối tác tài chính)")
            dn_open, d_new = create_deal(cid, c, status=deal_st, owner=own, dt_str=f"{dt_s} 09:30:00",
                                         deal_value=val, source="Website Điện Máy Xanh",
                                         product_interest=f"Trả góp {item_code}",
                                         payment_method="Trả góp 0% (Đối tác tài chính)", closure_date="2026-12-05")
            stats["deals"] += int(d_new)
            qo, _ = create_quotation(cid, c["customer_name"], [{"item_code": item_code, "qty": 1}], dt_s, crm_deal=dn_open)
            _, a_new = create_installment_app(
                cid, c["customer_name"], dn_open, pcode, val, round(val * 0.2, -3),
                status=app_st, submitted_at=f"{dt_s} 10:30:00",
                approved_at=f"{dt_s} 11:30:00" if app_st == "Đã duyệt" else None,
                quotation=qo, channel="Online", assigned_to=own,
                missing_documents="Chờ khách bổ sung ảnh xác nhận thu nhập" if app_st == "Cần bổ sung" else "",
                applicant_note=f"Hồ sơ đang mở cho dashboard ({app_st}).",
            )
            stats["apps"] += int(a_new)

        frappe.db.commit()
        tot_apps = frappe.db.count("DMX Installment Application", {"dmx_seed_batch": BATCH_ID})
        log("20_installment", f"HOÀN TẤT GIAI ĐOẠN 2: +{stats['apps']} hồ sơ mới (tổng batch={tot_apps}), +{stats['deals']} Deal, +{stats['si']} SI.")
    finally:
        frappe.destroy()


def main():
    parser = argparse.ArgumentParser(description="Giai đoạn 2 - Seed quy trình Trả góp (TG-01..22)")
    parser.add_argument("site", nargs="?", default="dmx.localhost")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    seed_installment(args.site, dry_run=args.dry_run)


if __name__ == "__main__":
    main()
