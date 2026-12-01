"""
Giai đoạn 3 - Seed dữ liệu quy trình Thu cũ Đổi mới (Trade-in: TI-01 .. TI-19 + TI-20 đang mở).
Bám sát đầy đủ các gateway G1..G6 trong BPMN Trade-in.
Idempotent, hỗ trợ --dry-run.

Chạy thử:
    docker compose exec -w /home/frappe/frappe-bench/sites frappe ../env/bin/python /workspace/scripts/seed_ext/30_tradein.py dmx.localhost --dry-run
Chạy thật:
    docker compose exec -w /home/frappe/frappe-bench/sites frappe ../env/bin/python /workspace/scripts/seed_ext/30_tradein.py dmx.localhost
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
    WH_RECYCLE,
    WH_REFURB,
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
    create_stock_entry,
    create_timesheet,
    create_todo,
    find_existing,
    get_customer_by_code,
    get_item_rate,
    init_frappe,
    log,
    set_creation,
)
import importlib
create_installment_app_safe = importlib.import_module("20_installment").create_installment_app


def create_appraisal(
    case_id,
    customer,
    crm_deal,
    appraisal_date,
    category,
    brand_model,
    grade,
    status,
    base_price=0,
    condition_factor=1.0,
    refurbish_cost=0,
    trade_in_value=0,
    subsidy_amount=0,
    voucher_amount=0,
    new_item_code=None,
    new_item_price=0,
    appraisal_location="Tại cửa hàng",
    manufacture_year=2022,
    serial_imei=None,
    power_ok=1,
    screen_ok=1,
    touch_ok=1,
    no_icloud_lock=1,
    no_knox_lock=1,
    accessories_complete=1,
    ownership_pledge_signed=0,
    battery_health_pct=0,
    battery_cycles=0,
    requires_manager_approval=0,
    approved_by=None,
    revaluation_count=1,
    approval_note="",
    rejection_reason="",
    actual_grade_on_pickup="",
    adjusted_trade_in_value=0,
    disposition="",
    stock_entry=None,
    sales_invoice=None,
    dmx_service_order=None,
):
    existing = find_existing("DMX Trade-in Appraisal", case_id)
    if existing:
        return existing, False

    eff_val = flt(adjusted_trade_in_value) if flt(adjusted_trade_in_value) > 0 else flt(trade_in_value)
    pay_diff = max(flt(new_item_price) - eff_val - flt(subsidy_amount) - flt(voucher_amount), 0) if new_item_price else 0

    doc = frappe.get_doc({
        "doctype": "DMX Trade-in Appraisal",
        "customer": customer,
        "crm_deal": crm_deal,
        "appraisal_date": appraisal_date,
        "appraisal_location": appraisal_location,
        "category": category,
        "brand_model": brand_model,
        "manufacture_year": manufacture_year,
        "serial_imei": serial_imei or f"IMEI-TEST-{case_id}",
        "grade": grade,
        "status": status,
        "power_ok": int(power_ok),
        "screen_ok": int(screen_ok),
        "touch_ok": int(touch_ok),
        "no_icloud_lock": int(no_icloud_lock),
        "no_knox_lock": int(no_knox_lock),
        "accessories_complete": int(accessories_complete),
        "ownership_pledge_signed": int(ownership_pledge_signed),
        "battery_health_pct": int(battery_health_pct),
        "battery_cycles": int(battery_cycles),
        "base_price": flt(base_price),
        "condition_factor": flt(condition_factor),
        "refurbish_cost": flt(refurbish_cost),
        "trade_in_value": flt(trade_in_value),
        "subsidy_amount": flt(subsidy_amount),
        "voucher_amount": flt(voucher_amount),
        "new_item_code": new_item_code,
        "new_item_price": flt(new_item_price),
        "customer_pay_diff": pay_diff,
        "requires_manager_approval": int(requires_manager_approval or flt(trade_in_value) > 5_000_000 or flt(subsidy_amount) > 2_000_000),
        "approved_by": approved_by,
        "revaluation_count": int(revaluation_count),
        "approval_note": approval_note,
        "rejection_reason": rejection_reason,
        "actual_grade_on_pickup": actual_grade_on_pickup,
        "adjusted_trade_in_value": flt(adjusted_trade_in_value),
        "disposition": disposition,
        "stock_entry": stock_entry,
        "sales_invoice": sales_invoice,
        "dmx_service_order": dmx_service_order,
        "dmx_case_id": case_id,
        "dmx_seed_batch": BATCH_ID,
    })
    doc.insert(ignore_permissions=True)
    set_creation("DMX Trade-in Appraisal", doc.name, f"{appraisal_date} 10:00:00")
    return doc.name, True


def seed_tradein(site, dry_run=False):
    if dry_run:
        log("30_tradein", "[DRY-RUN] Sẽ seed 19 case TI-01..TI-19 (đủ gateway G1..G6 BPMN) + 1 phiếu đang mở TI-20.")
        return

    init_frappe(site)
    stats = {"appraisals": 0, "deals": 0, "si": 0}
    try:
        def full_tradein_case(
            case_id, cust_code, tx_date, category, brand_model, old_stock_sku, grade, factor, base_price,
            refurbish_cost, subsidy, new_item_code, owner, location="Tại cửa hàng",
            extra_items=None, disposition="Tân trang bán lại", wh_in=WH_REFURB,
            need_mgr=False, reval_cnt=1, approval_note="", actual_grade="", adj_val=0,
            with_dispatch=True, with_installment=False, battery_pct=0, battery_cyc=0,
            pledge=0, two_quotations=False, app_status="Hoàn tất",
        ):
            cust = get_customer_by_code(cust_code)
            cname = cust["customer_name"]
            new_price = get_item_rate(new_item_code)
            ti_val = round(base_price * factor - refurbish_cost, -3)
            eff_ti = adj_val if adj_val > 0 else ti_val
            pay_diff = max(new_price - eff_ti - subsidy, 0)

            items = [{"item_code": new_item_code, "qty": 1, "rate": new_price}]
            if extra_items:
                items.extend(extra_items)
            items.append({"item_code": "EXT-TI-TRU-GIA", "qty": 1, "rate": -eff_ti, "description": f"Trừ giá trị thu cũ ({brand_model} - Hạng {actual_grade or grade})"})
            if subsidy > 0:
                items.append({"item_code": "EXT-TI-VOUCHER", "qty": 1, "rate": -subsidy, "description": f"Trợ giá Thu cũ Đổi mới ({case_id})"})

            extra_sum = sum(flt(x.get("rate", get_item_rate(x["item_code"]))) * flt(x.get("qty", 1)) for x in (extra_items or []))
            final_total = max(pay_diff + extra_sum, 0)

            create_lead(case_id, cust, source="Cửa hàng trực tiếp", status="Qualified", owner=owner,
                        dt_str=f"{tx_date} 09:00:00", annual_revenue=new_price,
                        product_interest=f"Thu cũ {brand_model} đổi {new_item_code}",
                        payment_method="Trả góp 0% (Đối tác tài chính)" if with_installment else "Chuyển khoản / QR")
            deal_name, d_new = create_deal(
                case_id, cust, status="Hoàn tất", owner=owner, dt_str=f"{tx_date} 09:30:00",
                deal_value=max(final_total, 500000), source="Cửa hàng trực tiếp",
                product_interest=f"Trade-in {brand_model} → {new_item_code}",
                payment_method="Trả góp 0% (Đối tác tài chính)" if with_installment else "Chuyển khoản / QR",
                closure_date=str(add_days(getdate(tx_date), 2)),
            )
            stats["deals"] += int(d_new)

            if two_quotations:
                items_v1 = [dict(x) for x in items]
                for x in items_v1:
                    if x["item_code"] == "EXT-TI-TRU-GIA":
                        x["rate"] = -(eff_ti - 500000)
                create_quotation(case_id, cname, items_v1, tx_date, crm_deal=deal_name, cancel=True,
                                 remarks="Báo giá v1 trước khi khách thương lượng (G5)", tag="v1")

            q_name, _ = create_quotation(case_id, cname, items, tx_date, crm_deal=deal_name,
                                         remarks=f"Báo giá Trade-in {case_id}: {brand_model} → {new_item_code}",
                                         tag="v2" if two_quotations else "")
            so_name, _ = create_sales_order(case_id, cname, items, tx_date,
                                            delivery_date=str(add_days(getdate(tx_date), 1)), quotation=q_name)
            dn_date = str(add_days(getdate(tx_date), 1))
            dn_items = [x for x in items if x["item_code"] not in ("EXT-TI-TRU-GIA", "EXT-TI-VOUCHER")]
            create_delivery_note(case_id, cname, dn_items, dn_date, sales_order=so_name)

            # Nhập kho máy cũ (Stock Entry Material Receipt vào Kho tân trang / Kho tái chế)
            se_name, _ = create_stock_entry(
                case_id, "Material Receipt",
                [{"item_code": old_stock_sku, "qty": 1, "basic_rate": max(eff_ti, 300000), "t_warehouse": wh_in}],
                dn_date, remarks=f"Nhập kho máy cũ thu hồi {brand_model} ({disposition})",
            )

            si_name, si_new = create_sales_invoice(case_id, cname, items, dn_date, sales_order=so_name)
            stats["si"] += int(si_new)

            if with_installment:
                down_p = round(final_total * 0.2, -3)
                loan_p = final_total - down_p
                create_payment_entry(case_id, cname, down_p, dn_date, mode_of_payment="Tiền mặt (DMX)", sales_invoice=si_name, tag="down")
                create_payment_entry(case_id, cname, loan_p, dn_date, mode_of_payment="Trả góp – Home Credit", sales_invoice=si_name, tag="loan")
                create_installment_app_safe(
                    case_id, cname, deal_name, "EXT-PLAN-HC-0-6M", final_total, down_p,
                    status="Hoàn tất", submitted_at=f"{tx_date} 11:00:00",
                    approved_at=f"{tx_date} 12:00:00", disbursed_at=f"{dn_date} 16:00:00",
                    quotation=q_name, sales_order=so_name, sales_invoice=si_name,
                    assigned_to=owner, applicant_note="Trả góp phần chênh lệch bù trừ của đơn Trade-in TI-16.",
                )
            else:
                create_payment_entry(case_id, cname, final_total, dn_date, mode_of_payment="Chuyển khoản / QR", sales_invoice=si_name)

            dso_name = None
            if with_dispatch:
                dso_name, _ = create_service_order_via_api(
                    case_id, cust, "Giao kèm lắp", f"Giao lắp {new_item_code} + thu hồi {brand_model}", dn_date, complete=True
                )
                create_timesheet(case_id, cname, "Giao hàng & Lắp đặt Tận Tâm", 1.5, f"{dn_date} 09:30:00", note=f"Giao lắp & thu cũ {case_id}", tag="inst")

            create_timesheet(case_id, cname, "Tư vấn bán hàng", 1.0, f"{tx_date} 09:30:00", note=f"Thẩm định & tư vấn {case_id}", tag="cons")

            app_name, a_new = create_appraisal(
                case_id, cname, deal_name, tx_date, category, brand_model, grade, app_status,
                base_price=base_price, condition_factor=factor, refurbish_cost=refurbish_cost,
                trade_in_value=ti_val, subsidy_amount=subsidy, new_item_code=new_item_code, new_item_price=new_price,
                appraisal_location=location, requires_manager_approval=1 if (need_mgr or ti_val > 5_000_000 or subsidy > 2_000_000) else 0,
                approved_by=MANAGER_USER if (need_mgr or ti_val > 5_000_000 or subsidy > 2_000_000) else None,
                revaluation_count=reval_cnt, approval_note=approval_note,
                actual_grade_on_pickup=actual_grade, adjusted_trade_in_value=adj_val,
                disposition=disposition, stock_entry=se_name, sales_invoice=si_name, dmx_service_order=dso_name,
                battery_health_pct=battery_pct, battery_cycles=battery_cyc, ownership_pledge_signed=pledge,
            )
            stats["appraisals"] += int(a_new)

            if need_mgr or ti_val > 5_000_000 or subsidy > 2_000_000:
                create_todo(case_id, "DMX Trade-in Appraisal", app_name, MANAGER_USER,
                            f"Phê duyệt giá thu cũ / trợ giá {case_id} ({brand_model})", tx_date, status="Closed", priority="High", tag="mgr")

            create_communication(case_id, "DMX Trade-in Appraisal", app_name, f"Thẩm định máy cũ {brand_model}",
                                 f"Đã chấm hạng {grade}, giá thu {eff_ti:,.0f}đ, trợ giá {subsidy:,.0f}đ, đích xử lý: {disposition}.",
                                 "Sent", "Phone", f"{tx_date} 11:00:00", sender=owner, tag="c1")
            create_communication(case_id, "CRM Deal", deal_name, f"Hoàn tất Trade-in {case_id}",
                                 f"Đã bàn giao {new_item_code}, thu hồi {brand_model} ({se_name}) và xuất hóa đơn {si_name}.",
                                 "Sent", "Chat", f"{dn_date} 16:00:00", sender=owner, tag="c2")
            return deal_name, si_name, app_name

        # TI-01 ⭐ DEMO (gần 2026-12-01, đường chính BPMN)
        full_tradein_case(
            "TI-01", "EXT-KH-14", "2026-11-27", "Tivi", "Samsung 4K 50 inch cũ (2023)", "TV-TCL-50QLED",
            "A", 1.0, 4800000, 0, 1000000, "TV-SS-55QLED", "sales03@dmx.vn",
            approval_note="Case demo ⭐: Hạng A khớp phiếu thẩm định, đường chính BPMN Trade-in.",
        )

        # TI-02: Tủ lạnh hạng B, thẩm định tại nhà cùng chuyến giao
        full_tradein_case(
            "TI-02", "EXT-KH-15", "2026-09-12", "Tủ lạnh", "Tủ lạnh Samsung 280L cũ (2021)", "TL-AQ-312L",
            "B", 0.85, 5500000, 275000, 1000000, "TL-PN-322L", "sales04@dmx.vn", location="Tại nhà",
            approval_note="Thẩm định trực tiếp tại nhà khách cùng chuyến giao lắp.",
        )

        # TI-03: Máy lạnh cũ hạng C -> ML-DK-15HP + DV-LAPDAT + EXT-DV-THAODO
        full_tradein_case(
            "TI-03", "EXT-KH-16", "2026-09-17", "Máy lạnh", "Máy lạnh LG 1.5HP đời 2019", "ML-CS-1HP",
            "C", 0.65, 4800000, 320000, 800000, "ML-DK-15HP", "sales03@dmx.vn", location="Tại nhà",
            extra_items=[{"item_code": "DV-LAPDAT", "qty": 1}, {"item_code": "EXT-DV-THAODO", "qty": 1}],
            approval_note="Kèm công tháo dỡ máy cũ + lắp đặt mới; tự sinh DMX Customer Appliance 180 ngày.",
        )

        # TI-04: Máy giặt hạng D (hỏng) -> chỉ thu tái chế, giá thấp, không trợ giá
        full_tradein_case(
            "TI-04", "EXT-KH-18", "2026-09-21", "Máy giặt", "Máy giặt Toshiba 8kg hỏng board (2017)", "MG-AQ-9KG",
            "D", 0.25, 4500000, 0, 0, "MG-LG-10KG", "sales04@dmx.vn",
            disposition="Tái chế", wh_in=WH_RECYCLE,
            approval_note="Hạng D hư hỏng nặng → nhập Kho thu hồi - tái chế, không áp dụng trợ giá.",
        )

        # TI-05 ⭐ DEMO: iPhone cũ -> iPhone 16 mới, trợ giá tối đa 3 triệu
        full_tradein_case(
            "TI-05", "EXT-KH-19", "2026-11-29", "Điện thoại", "iPhone 13 128GB VN/A (2022)", "EXT-IP13-OLD",
            "A", 1.0, 8500000, 0, 3000000, "EXT-IP16-128", "sales03@dmx.vn", need_mgr=True, with_dispatch=False,
            approval_note="Case demo ⭐: Thu cũ lên đời iPhone 16, trợ giá tối đa 3.000.000đ, quản lý đã duyệt.",
        )

        # TI-06 (G2): iPhone dính iCloud/khóa mạng -> Không thu, Deal Thất bại
        c6 = get_customer_by_code("EXT-KH-20")
        create_lead("TI-06", c6, source="Cửa hàng trực tiếp", status="Qualified", owner="sales03@dmx.vn",
                    dt_str="2026-09-25 09:00:00", annual_revenue=20990000, product_interest="Trade-in iPhone dính iCloud")
        d6, dn6 = create_deal("TI-06", c6, status="Thất bại", owner="sales03@dmx.vn", dt_str="2026-09-25 09:30:00",
                              deal_value=20990000, source="Cửa hàng trực tiếp", product_interest="Trade-in iPhone 12 cũ",
                              lost_reason="Máy cũ không đủ điều kiện thu", closure_date="2026-09-25")
        stats["deals"] += int(dn6)
        _, an6 = create_appraisal("TI-06", c6["customer_name"], d6, "2026-09-25", "Điện thoại", "iPhone 12 Lock dính iCloud",
                                  "Không thu", "Không đủ điều kiện", no_icloud_lock=0, new_item_code="EXT-IP16-128",
                                  new_item_price=20990000, rejection_reason="Gateway G2: iPhone khóa mạng và dính iCloud, thuộc danh mục không thu.")
        stats["appraisals"] += int(an6)
        create_communication("TI-06", "CRM Deal", d6, "Từ chối thu cũ tại G2 (iCloud)",
                             "Kỹ thuật kiểm tra máy dính iCloud không thoát được → từ chối thu cũ.", "Sent", "Phone", "2026-09-25 10:30:00", sender="sales03@dmx.vn", tag="c1")

        # TI-07 (G2): Samsung dính KNOX trả góp -> Không thu, Deal Thất bại
        c7 = get_customer_by_code("EXT-KH-21")
        create_lead("TI-07", c7, source="Cửa hàng trực tiếp", status="Qualified", owner="sales04@dmx.vn",
                    dt_str="2026-09-29 10:00:00", annual_revenue=9990000, product_interest="Trade-in Samsung dính KNOX")
        d7, dn7 = create_deal("TI-07", c7, status="Thất bại", owner="sales04@dmx.vn", dt_str="2026-09-29 10:30:00",
                              deal_value=9990000, source="Cửa hàng trực tiếp", product_interest="Trade-in Samsung A53 cũ",
                              lost_reason="Máy cũ không đủ điều kiện thu", closure_date="2026-09-29")
        stats["deals"] += int(dn7)
        _, an7 = create_appraisal("TI-07", c7["customer_name"], d7, "2026-09-29", "Điện thoại", "Samsung Galaxy A53 (dính KNOX)",
                                  "Không thu", "Không đủ điều kiện", no_knox_lock=0, new_item_code="EXT-SS-A55",
                                  new_item_price=9990000, rejection_reason="Gateway G2: Samsung dính KNOX trả góp chưa tất toán, không đủ điều kiện thu.")
        stats["appraisals"] += int(an7)

        # TI-08 (G2): Máy chỉ lên nguồn khi cắm sạc / liệt cảm ứng -> Không thu, nhưng khách vẫn mua máy mới giá gốc
        c8 = get_customer_by_code("EXT-KH-22")
        p8 = get_item_rate("TV-TCL-50QLED")
        create_lead("TI-08", c8, source="Cửa hàng trực tiếp", status="Qualified", owner="sales03@dmx.vn",
                    dt_str="2026-10-03 09:00:00", annual_revenue=p8, product_interest="Trade-in thất bại G2, mua mới giá gốc")
        d8, dn8 = create_deal("TI-08", c8, status="Hoàn tất", owner="sales03@dmx.vn", dt_str="2026-10-03 09:30:00",
                              deal_value=p8, source="Cửa hàng trực tiếp", product_interest="Mua TV-TCL-50QLED giá gốc",
                              closure_date="2026-10-04")
        stats["deals"] += int(dn8)
        q8, _ = create_quotation("TI-08", c8["customer_name"], [{"item_code": "TV-TCL-50QLED", "qty": 1}], "2026-10-03", crm_deal=d8)
        so8, _ = create_sales_order("TI-08", c8["customer_name"], [{"item_code": "TV-TCL-50QLED", "qty": 1}], "2026-10-03", quotation=q8)
        create_delivery_note("TI-08", c8["customer_name"], [{"item_code": "TV-TCL-50QLED", "qty": 1}], "2026-10-04", sales_order=so8)
        si8, si8_new = create_sales_invoice("TI-08", c8["customer_name"], [{"item_code": "TV-TCL-50QLED", "qty": 1}], "2026-10-04", sales_order=so8)
        stats["si"] += int(si8_new)
        create_payment_entry("TI-08", c8["customer_name"], p8, "2026-10-04", mode_of_payment="Tiền mặt (DMX)", sales_invoice=si8)
        _, an8 = create_appraisal("TI-08", c8["customer_name"], d8, "2026-10-03", "Điện thoại", "Máy tính bảng cũ liệt cảm ứng",
                                  "Không thu", "Không đủ điều kiện", power_ok=0, touch_ok=0, new_item_code="TV-TCL-50QLED",
                                  new_item_price=p8, sales_invoice=si8,
                                  rejection_reason="Gateway G2: Chỉ lên nguồn khi cắm sạc và liệt cảm ứng → không thu; khách chuyển sang mua mới giá gốc.")
        stats["appraisals"] += int(an8)

        # TI-09 (G1): Khách không đồng ý giá sơ bộ -> Deal Thất bại
        c9 = get_customer_by_code("EXT-KH-24")
        create_lead("TI-09", c9, source="Zalo OA", status="Qualified", owner="sales01@dmx.vn",
                    dt_str="2026-10-07 10:00:00", annual_revenue=14990000, product_interest="Tư vấn giá sơ bộ Trade-in Tivi")
        d9, dn9 = create_deal("TI-09", c9, status="Thất bại", owner="sales01@dmx.vn", dt_str="2026-10-07 10:20:00",
                              deal_value=14990000, source="Zalo OA", product_interest="Trade-in Tivi Sony 43 inch",
                              lost_reason="Giá thu cũ thấp / không đồng ý", closure_date="2026-10-07")
        stats["deals"] += int(dn9)
        _, an9 = create_appraisal("TI-09", c9["customer_name"], d9, "2026-10-07", "Tivi", "Sony 43 inch đời 2018",
                                  "C", "Sơ bộ", base_price=4000000, condition_factor=0.65, trade_in_value=2600000,
                                  new_item_code="TV-SS-55QLED", new_item_price=14990000,
                                  rejection_reason="Gateway G1: Khách kỳ vọng 4.5 triệu, không đồng ý giá thu sơ bộ 2.6 triệu.")
        stats["appraisals"] += int(an9)

        # TI-10 (G3->G4): Giá thu > 5 triệu -> quản lý duyệt
        full_tradein_case(
            "TI-10", "EXT-KH-25", "2026-10-11", "Tivi", "LG OLED 55 inch cũ (2023)", "TV-LG-55QNED",
            "A", 1.0, 6000000, 0, 1500000, "TV-LG-65OLED", "sales03@dmx.vn", need_mgr=True,
            approval_note="Gateway G3→G4: Giá thu 6.000.000đ (>5 triệu), manager.sales@dmx.vn đã phê duyệt.",
        )

        # TI-11 (G4 từ chối -> định giá lại lần 2 -> duyệt)
        _, _, a11 = full_tradein_case(
            "TI-11", "EXT-KH-26", "2026-10-15", "Tủ lạnh", "Panasonic 420L cũ (2022)", "TL-SH-401L",
            "B", 0.85, 6500000, 325000, 1200000, "TL-PN-550MD", "sales04@dmx.vn", need_mgr=True, reval_cnt=2,
            approval_note="Gateway G4: Lần 1 bị Từ chối duyệt do chưa trừ chi phí khôi phục; định giá lại lần 2 (revaluation_count=2) → Đã duyệt.",
        )
        create_communication("TI-11", "DMX Trade-in Appraisal", a11, "G4 Từ chối duyệt lần 1 -> Định giá lại",
                             "Quản lý yêu cầu bổ sung chi phí khôi phục 325.000đ rồi trình duyệt lại lần 2 → đã duyệt.",
                             "Received", "Chat", "2026-10-15 11:30:00", sender=MANAGER_USER, tag="g4loop")

        # TI-12 (G5 thương lượng -> 2 phiên bản Quotation -> chấp nhận)
        full_tradein_case(
            "TI-12", "EXT-KH-28", "2026-10-19", "Máy lạnh", "Daikin Inverter 1.5HP (2022)", "ML-DK-1HP",
            "A", 1.0, 4800000, 0, 1000000, "ML-DK-2HP", "sales03@dmx.vn", reval_cnt=2, two_quotations=True,
            approval_note="Gateway G5: Khách thương lượng giá thu, phát hành Quotation v2 tăng giá thu 500k → khách chấp nhận.",
        )

        # TI-13 (G5 từ chối báo giá cuối)
        c13 = get_customer_by_code("EXT-KH-29")
        p13 = get_item_rate("MG-SS-12KG")
        create_lead("TI-13", c13, source="Cửa hàng trực tiếp", status="Qualified", owner="sales04@dmx.vn",
                    dt_str="2026-10-23 09:00:00", annual_revenue=p13, product_interest="Trade-in máy giặt G5 từ chối")
        d13, dn13 = create_deal("TI-13", c13, status="Thất bại", owner="sales04@dmx.vn", dt_str="2026-10-23 09:30:00",
                                deal_value=p13, source="Cửa hàng trực tiếp", product_interest="Trade-in máy giặt Electrolux 8kg",
                                lost_reason="Khách từ chối báo giá trade-in", closure_date="2026-10-24")
        stats["deals"] += int(dn13)
        create_quotation("TI-13", c13["customer_name"],
                         [{"item_code": "MG-SS-12KG", "qty": 1}, {"item_code": "EXT-TI-TRU-GIA", "qty": 1, "rate": -3100000}],
                         "2026-10-23", crm_deal=d13, remarks="Báo giá Trade-in bị khách từ chối tại G5")
        _, an13 = create_appraisal("TI-13", c13["customer_name"], d13, "2026-10-23", "Máy giặt", "Electrolux 8kg (2020)",
                                   "B", "Đã thẩm định", base_price=4500000, condition_factor=0.85, refurbish_cost=725000,
                                   trade_in_value=3100000, new_item_code="MG-SS-12KG", new_item_price=p13,
                                   rejection_reason="Gateway G5: Khách từ chối báo giá cuối do muốn giữ máy cũ dùng thêm.")
        stats["appraisals"] += int(an13)

        # TI-14 (G6 không khớp -> xuống hạng B->C -> điều chỉnh giá -> khách đồng ý)
        full_tradein_case(
            "TI-14", "EXT-KH-30", "2026-10-27", "Tivi", "Samsung 55 inch cũ (2021)", "TV-TCL-50QLED",
            "B", 0.85, 6000000, 300000, 1000000, "TV-SN-55BRV", "sales03@dmx.vn", location="Tại nhà",
            actual_grade="C", adj_val=3600000, app_status="Điều chỉnh sau thu hồi",
            approval_note="Gateway G6: Khi thu hồi phát hiện 1 điểm chết màn hình → xuống hạng B→C, điều chỉnh giá thu từ 4.8tr còn 3.6tr; khách đồng ý.",
        )

        # TI-15 (G6 không khớp -> khách không đồng ý -> trả máy cũ, mua máy mới giá gốc)
        c15 = get_customer_by_code("EXT-KH-33")
        p15 = get_item_rate("TL-LG-470MD")
        create_lead("TI-15", c15, source="Cửa hàng trực tiếp", status="Qualified", owner="sales04@dmx.vn",
                    dt_str="2026-11-01 09:00:00", annual_revenue=p15, product_interest="Trade-in G6 khách rút lại, mua giá gốc")
        d15, dn15 = create_deal("TI-15", c15, status="Hoàn tất", owner="sales04@dmx.vn", dt_str="2026-11-01 09:30:00",
                                deal_value=p15, source="Cửa hàng trực tiếp", product_interest="Mua TL-LG-470MD giá gốc (rút máy cũ)",
                                closure_date="2026-11-02")
        stats["deals"] += int(dn15)
        q15, _ = create_quotation("TI-15", c15["customer_name"], [{"item_code": "TL-LG-470MD", "qty": 1}], "2026-11-01", crm_deal=d15)
        so15, _ = create_sales_order("TI-15", c15["customer_name"], [{"item_code": "TL-LG-470MD", "qty": 1}], "2026-11-01", quotation=q15)
        create_delivery_note("TI-15", c15["customer_name"], [{"item_code": "TL-LG-470MD", "qty": 1}], "2026-11-02", sales_order=so15)
        si15, si15_new = create_sales_invoice("TI-15", c15["customer_name"], [{"item_code": "TL-LG-470MD", "qty": 1}], "2026-11-02", sales_order=so15)
        stats["si"] += int(si15_new)
        create_payment_entry("TI-15", c15["customer_name"], p15, "2026-11-02", mode_of_payment="Chuyển khoản / QR", sales_invoice=si15)
        _, an15 = create_appraisal("TI-15", c15["customer_name"], d15, "2026-11-01", "Tủ lạnh", "Tủ lạnh Sharp 300L (2020)",
                                   "B", "Khách rút lại", base_price=5500000, condition_factor=0.85, trade_in_value=4675000,
                                   actual_grade_on_pickup="C", adjusted_trade_in_value=3200000, disposition="Trả khách",
                                   new_item_code="TL-LG-470MD", new_item_price=p15, sales_invoice=si15,
                                   rejection_reason="Gateway G6: Không đồng ý giá điều chỉnh sau thu hồi → nhận lại máy cũ và thanh toán đủ giá máy mới.")
        stats["appraisals"] += int(an15)

        # TI-16: Trade-in + trả góp phần chênh lệch (liên TG & J-01)
        full_tradein_case(
            "TI-16", "EXT-KH-37", "2026-11-06", "Máy giặt", "Máy giặt Samsung 9kg (2022)", "MG-AQ-9KG",
            "A", 1.0, 4500000, 0, 1000000, "MG-SS-12KG", "sales01@dmx.vn", with_installment=True,
            approval_note="Trade-in kết hợp trả góp Home Credit 0% 6 tháng trên phần chênh lệch (nối E2E J-01).",
        )

        # TI-17: Laptop cũ pin <85% và >400 chu kỳ -> giảm hạng A->B
        full_tradein_case(
            "TI-17", "EXT-KH-38", "2026-11-12", "Laptop", "Dell Inspiron 15 i5 (2021)", "EXT-LT-ASUS15",
            "B", 0.85, 7500000, 450000, 1500000, "EXT-LT-ASUS15", "sales03@dmx.vn", need_mgr=True,
            with_dispatch=False, battery_pct=78, battery_cyc=460,
            approval_note="Pin 78% (<85%) và 460 chu kỳ (>400) [Giả định] → giảm từ hạng A xuống hạng B.",
        )

        # TI-18: Thu gom tái chế KHÔNG mua máy mới (kinh tế tuần hoàn) -> Stock Entry Kho tái chế + Coupon 100k, không SI
        c18 = get_customer_by_code("EXT-KH-40")
        create_lead("TI-18", c18, source="Website Điện Máy Xanh", status="Qualified", owner="sales02@dmx.vn",
                    dt_str="2026-11-18 09:00:00", annual_revenue=500000, product_interest="Đăng ký thu gom tái chế thiết bị điện tử cũ")
        d18, dn18 = create_deal("TI-18", c18, status="Hoàn tất", owner="sales02@dmx.vn", dt_str="2026-11-18 09:30:00",
                                deal_value=500000, source="Website Điện Máy Xanh",
                                product_interest="Thu gom tái chế tivi cũ (tặng voucher 100k, không mua máy mới)",
                                closure_date="2026-11-19")
        stats["deals"] += int(dn18)
        se18, _ = create_stock_entry("TI-18", "Material Receipt",
                                     [{"item_code": "TV-CS-43FHD", "qty": 1, "basic_rate": 200000, "t_warehouse": WH_RECYCLE}],
                                     "2026-11-19", remarks="Thu gom tái chế tivi cũ không mua máy mới (áp dụng TP.HCM [Giả định])")
        dso18, _ = create_service_order_via_api("TI-18", c18, "Chỉ dịch vụ tại nhà", "Thu gom tivi cũ tái chế tận nhà + cấp chứng nhận & voucher 100k", "2026-11-19", complete=True)
        _, an18 = create_appraisal("TI-18", c18["customer_name"], d18, "2026-11-18", "Tivi", "Tivi LED 32 inch hỏng màn (2015)",
                                   "D", "Hoàn tất", base_price=400000, condition_factor=0.25, trade_in_value=100000,
                                   voucher_amount=100000, appraisal_location="Tại nhà", disposition="Tái chế",
                                   stock_entry=se18, dmx_service_order=dso18,
                                   approval_note="Chương trình thu gom tái chế không mua máy mới; cấp chứng nhận & tặng voucher DMXGREEN100K (100.000đ).")
        stats["appraisals"] += int(an18)

        # TI-19: Khách không có hóa đơn máy cũ -> ký cam kết sở hữu + CCCD (chỉ cờ)
        full_tradein_case(
            "TI-19", "EXT-KH-41", "2026-11-22", "Máy lạnh", "Panasonic 1HP cũ (không còn hóa đơn)", "ML-PN-1HP",
            "B", 0.85, 4800000, 200000, 800000, "ML-PN-15HP", "sales03@dmx.vn", pledge=1,
            approval_note="Khách không còn hóa đơn gốc; đã ký cam kết sở hữu hợp pháp và đối chiếu CCCD (chỉ lưu cờ ownership_pledge_signed=1).",
        )

        # TI-20: 1 phiếu thẩm định ĐANG MỞ (Chờ duyệt) ngày 2026-11-30 cho dashboard
        c20 = get_customer_by_code("EXT-KH-42")
        create_lead("TI-20", c20, source="Cửa hàng trực tiếp", status="Qualified", owner="sales04@dmx.vn",
                    dt_str="2026-11-30 10:00:00", annual_revenue=20990000, product_interest="Trade-in iPhone chờ quản lý duyệt")
        d20, dn20 = create_deal("TI-20", c20, status="Gửi báo giá", owner="sales04@dmx.vn", dt_str="2026-11-30 10:30:00",
                                deal_value=20990000, source="Cửa hàng trực tiếp", product_interest="Trade-in iPhone 14 Pro chờ duyệt",
                                closure_date="2026-12-04")
        stats["deals"] += int(dn20)
        a20, an20 = create_appraisal("TI-20", c20["customer_name"], d20, "2026-11-30", "Điện thoại", "iPhone 14 Pro 128GB (2023)",
                                     "A", "Chờ duyệt", base_price=9000000, condition_factor=1.0, trade_in_value=9000000,
                                     subsidy_amount=3000000, new_item_code="EXT-IP16-128", new_item_price=20990000,
                                     requires_manager_approval=1, approval_note="Đang chờ manager.sales@dmx.vn duyệt mức thu 9tr + trợ giá 3tr.")
        stats["appraisals"] += int(an20)
        create_todo("TI-20", "DMX Trade-in Appraisal", a20, MANAGER_USER, "Duyệt phiếu thẩm định Trade-in TI-20 (>5tr)", "2026-12-01", status="Open", priority="High")

        frappe.db.commit()
        tot = frappe.db.count("DMX Trade-in Appraisal", {"dmx_seed_batch": BATCH_ID})
        log("30_tradein", f"HOÀN TẤT GIAI ĐOẠN 3: +{stats['appraisals']} phiếu thẩm định (tổng batch={tot}), +{stats['deals']} Deal, +{stats['si']} SI.")
    finally:
        frappe.destroy()


def main():
    parser = argparse.ArgumentParser(description="Giai đoạn 3 - Seed quy trình Thu cũ Đổi mới (TI-01..20)")
    parser.add_argument("site", nargs="?", default="dmx.localhost")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    seed_tradein(args.site, dry_run=args.dry_run)


if __name__ == "__main__":
    main()
