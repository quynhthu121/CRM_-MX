"""
Giai đoạn 5A - Seed dữ liệu quy trình Bán chéo (BC-01..17 + 15 đề xuất bổ sung -> >= 33 Offer).
Kiểm tra trực tiếp cơ chế chặn đề xuất 90 ngày (BC-16).
Idempotent, hỗ trợ --dry-run.

Chạy thử:
    docker compose exec -w /home/frappe/frappe-bench/sites frappe ../env/bin/python /workspace/scripts/seed_ext/50_crosssell.py dmx.localhost --dry-run
Chạy thật:
    docker compose exec -w /home/frappe/frappe-bench/sites frappe ../env/bin/python /workspace/scripts/seed_ext/50_crosssell.py dmx.localhost
"""
import argparse
import importlib
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import frappe
from frappe.utils import add_days, flt, getdate

from common import (
    BATCH_ID,
    create_communication,
    create_deal,
    create_delivery_note,
    create_lead,
    create_payment_entry,
    create_quotation,
    create_sales_invoice,
    create_sales_order,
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

create_installment_app = importlib.import_module("20_installment").create_installment_app


def create_offer(
    case_id,
    customer,
    rule_code,
    channel,
    offered_at,
    result,
    offered_by="sales03@dmx.vn",
    crm_deal=None,
    source_invoice=None,
    purchased_item=None,
    offer_amount=0,
    linked_invoice=None,
    window_expiry_date=None,
    cooldown_until=None,
    decline_reason="",
    compatibility_warning="",
    notes="",
    tag="",
):
    marker_id = f"{case_id}:{tag}" if tag else case_id
    existing = find_existing("DMX Cross-sell Offer", marker_id)
    if existing:
        return existing, False

    doc = frappe.get_doc({
        "doctype": "DMX Cross-sell Offer",
        "customer": customer,
        "crm_deal": crm_deal,
        "source_invoice": source_invoice,
        "rule": rule_code,
        "channel": channel,
        "offered_at": offered_at,
        "offered_by": pick_user(offered_by),
        "result": result,
        "decline_reason": decline_reason,
        "purchased_item": purchased_item,
        "offer_amount": flt(offer_amount),
        "linked_invoice": linked_invoice,
        "window_expiry_date": window_expiry_date,
        "cooldown_until": cooldown_until,
        "compatibility_warning": compatibility_warning,
        "notes": notes,
        "dmx_case_id": marker_id,
        "dmx_seed_batch": BATCH_ID,
    })
    doc.insert(ignore_permissions=True)
    set_creation("DMX Cross-sell Offer", doc.name, offered_at)
    return doc.name, True


def seed_crosssell(site, dry_run=False):
    if dry_run:
        log("50_crosssell", "[DRY-RUN] Sẽ seed 17 case BC-01..BC-17 + 15 đề xuất bổ sung (tổng >= 33 Offer, kiểm chứng chặn 90 ngày BC-16).")
        return

    init_frappe(site)
    try:
        # BC-01 ⭐ DEMO: Mua máy lạnh -> vật tư + lắp đặt + vệ sinh -> mua đủ (SI nhiều dòng, Appliance 180 ngày)
        c1 = get_customer_by_code("EXT-KH-01")
        items1 = [
            {"item_code": "ML-DK-15HP", "qty": 1},
            {"item_code": "EXT-VT-ONGDONG", "qty": 4},
            {"item_code": "EXT-VT-DAYDIEN", "qty": 5},
            {"item_code": "EXT-VT-CB", "qty": 1},
            {"item_code": "EXT-VT-GIADO", "qty": 1},
            {"item_code": "EXT-DV-LAPML", "qty": 1},
            {"item_code": "DV-VESINH-ML", "qty": 1},
        ]
        tot1 = sum(get_item_rate(x["item_code"]) * x["qty"] for x in items1)
        create_lead("BC-01", c1, source="Cửa hàng trực tiếp", status="Qualified", owner="sales03@dmx.vn",
                    dt_str="2026-11-28 08:30:00", annual_revenue=tot1, product_interest="Máy lạnh + combo vật tư lắp đặt")
        d1, _ = create_deal("BC-01", c1, status="Hoàn tất", owner="sales03@dmx.vn", dt_str="2026-11-28 09:00:00",
                            deal_value=tot1, source="Cửa hàng trực tiếp", product_interest="BC-01 Máy lạnh + Vật tư + Lắp đặt + Vệ sinh",
                            closure_date="2026-11-28")
        q1, _ = create_quotation("BC-01", c1["customer_name"], items1, "2026-11-28", crm_deal=d1, remarks="Case demo ⭐ BC-01")
        so1, _ = create_sales_order("BC-01", c1["customer_name"], items1, "2026-11-28", delivery_date="2026-11-28", quotation=q1)
        create_delivery_note("BC-01", c1["customer_name"], items1, "2026-11-28", sales_order=so1)
        si1, _ = create_sales_invoice("BC-01", c1["customer_name"], items1, "2026-11-28", sales_order=so1)
        create_payment_entry("BC-01", c1["customer_name"], tot1, "2026-11-28", mode_of_payment="Chuyển khoản / QR", sales_invoice=si1)
        create_service_order_via_api("BC-01", c1, "Giao kèm lắp", "Giao lắp ML-DK-15HP + vật tư ống đồng 4m (BC-01)", "2026-11-28", complete=True)
        create_timesheet("BC-01", c1["customer_name"], "Giao hàng & Lắp đặt Tận Tâm", 2.0, "2026-11-28 14:00:00", note="Giao lắp BC-01")
        create_offer("BC-01", c1["customer_name"], "EXT-CS-ML-VATTU", "Cửa hàng", "2026-11-28 09:15:00", "Chấp nhận",
                     offered_by="sales03@dmx.vn", crm_deal=d1, source_invoice=si1, purchased_item="EXT-DV-LAPML",
                     offer_amount=tot1 - get_item_rate("ML-DK-15HP"), linked_invoice=si1,
                     notes="Case demo ⭐: Khách mua trọn bộ vật tư + lắp đặt + gói vệ sinh; hook tự sinh DMX Customer Appliance 180 ngày.")

        # BC-02: Mua tivi -> gợi ý giá treo/loa thanh/chống sét -> chấp nhận một phần
        c2 = get_customer_by_code("EXT-KH-02")
        items2 = [{"item_code": "TV-SS-55QLED", "qty": 1}, {"item_code": "EXT-PK-GIATREO", "qty": 1}, {"item_code": "EXT-PK-OCAM", "qty": 1}]
        tot2 = sum(get_item_rate(x["item_code"]) for x in items2)
        d2, _ = create_deal("BC-02", c2, status="Hoàn tất", owner="sales04@dmx.vn", dt_str="2026-09-15 10:00:00", deal_value=tot2, product_interest="Tivi + giá treo + chống sét")
        q2, _ = create_quotation("BC-02", c2["customer_name"], items2, "2026-09-15", crm_deal=d2)
        so2, _ = create_sales_order("BC-02", c2["customer_name"], items2, "2026-09-15", quotation=q2)
        si2, _ = create_sales_invoice("BC-02", c2["customer_name"], items2, "2026-09-15", sales_order=so2)
        create_payment_entry("BC-02", c2["customer_name"], tot2, "2026-09-15", mode_of_payment="Tiền mặt (DMX)", sales_invoice=si2)
        create_offer("BC-02", c2["customer_name"], "EXT-CS-TV-PHUKIEN", "Cửa hàng", "2026-09-15 10:15:00", "Chấp nhận một phần",
                     offered_by="sales04@dmx.vn", crm_deal=d2, source_invoice=si2, purchased_item="EXT-PK-GIATREO",
                     offer_amount=740000, linked_invoice=si2, notes="Khách lấy giá treo + ổ cắm chống sét, chưa lấy loa thanh Soundbar.")

        # BC-03: Mua máy giặt -> BH mở rộng giảm 10% (Pricing Rule) -> Chấp nhận
        c3 = get_customer_by_code("EXT-KH-03")
        bhmr_disc = round(get_item_rate("EXT-DV-BHMR12") * 0.9, -3)
        items3 = [{"item_code": "MG-LG-10KG", "qty": 1}, {"item_code": "EXT-DV-BHMR12", "qty": 1, "rate": bhmr_disc}]
        tot3 = get_item_rate("MG-LG-10KG") + bhmr_disc
        d3, _ = create_deal("BC-03", c3, status="Hoàn tất", owner="sales03@dmx.vn", dt_str="2026-09-20 10:00:00", deal_value=tot3, product_interest="Máy giặt + BH mở rộng giảm 10%")
        q3, _ = create_quotation("BC-03", c3["customer_name"], items3, "2026-09-20", crm_deal=d3)
        so3, _ = create_sales_order("BC-03", c3["customer_name"], items3, "2026-09-20", quotation=q3)
        si3, _ = create_sales_invoice("BC-03", c3["customer_name"], items3, "2026-09-20", sales_order=so3)
        create_payment_entry("BC-03", c3["customer_name"], tot3, "2026-09-20", mode_of_payment="Chuyển khoản / QR", sales_invoice=si3)
        create_offer("BC-03", c3["customer_name"], "EXT-CS-MG-BHMR", "Cửa hàng", "2026-09-20 10:10:00", "Chấp nhận",
                     offered_by="sales03@dmx.vn", crm_deal=d3, source_invoice=si3, purchased_item="EXT-DV-BHMR12",
                     offer_amount=bhmr_disc, linked_invoice=si3, notes="Áp dụng Pricing Rule EXT-PR-BHMR-10PCT giảm 10% BH mở rộng.")

        # BC-04: Mua tủ lạnh -> từ chối BH mở rộng ("hãng đã bảo hành 2 năm") -> chặn 90 ngày
        c4 = get_customer_by_code("EXT-KH-04")
        create_offer("BC-04", c4["customer_name"], "EXT-CS-MG-BHMR", "Cửa hàng", "2026-09-25 11:00:00", "Từ chối",
                     offered_by="sales04@dmx.vn", decline_reason="Hãng đã bảo hành 2 năm nên chưa có nhu cầu mua thêm.",
                     cooldown_until="2026-12-24")

        # BC-05: Mua điện thoại -> Bảo hiểm rơi vỡ + phụ kiện cùng ngày -> Chấp nhận
        c5 = get_customer_by_code("EXT-KH-05")
        items5 = [{"item_code": "EXT-IP16-128", "qty": 1}, {"item_code": "EXT-DV-BHRV12", "qty": 1}, {"item_code": "EXT-PK-OPLUNG", "qty": 1}, {"item_code": "EXT-PK-CUONGLUC", "qty": 1}]
        tot5 = sum(get_item_rate(x["item_code"]) for x in items5)
        d5, _ = create_deal("BC-05", c5, status="Hoàn tất", owner="sales03@dmx.vn", dt_str="2026-10-01 10:00:00", deal_value=tot5, product_interest="iPhone 16 + Bảo hiểm rơi vỡ + Phụ kiện")
        q5, _ = create_quotation("BC-05", c5["customer_name"], items5, "2026-10-01", crm_deal=d5)
        so5, _ = create_sales_order("BC-05", c5["customer_name"], items5, "2026-10-01", quotation=q5)
        si5, _ = create_sales_invoice("BC-05", c5["customer_name"], items5, "2026-10-01", sales_order=so5)
        create_payment_entry("BC-05", c5["customer_name"], tot5, "2026-10-01", mode_of_payment="Thẻ tín dụng / POS", sales_invoice=si5)
        create_offer("BC-05", c5["customer_name"], "EXT-CS-DT-BHRV", "Cửa hàng", "2026-10-01 10:20:00", "Chấp nhận",
                     offered_by="sales03@dmx.vn", crm_deal=d5, source_invoice=si5, purchased_item="EXT-DV-BHRV12",
                     offer_amount=1630000, linked_invoice=si5)

        # BC-06: Mua BH 1 đổi 1 sau 3 ngày (trong cửa sổ 7 ngày) -> SI bổ sung
        c6 = get_customer_by_code("EXT-KH-06")
        si6_orig, _ = create_sales_invoice("BC-06", c6["customer_name"], [{"item_code": "EXT-SS-A55", "qty": 1}], "2026-10-05", tag="orig")
        create_payment_entry("BC-06", c6["customer_name"], get_item_rate("EXT-SS-A55"), "2026-10-05", mode_of_payment="Chuyển khoản / QR", sales_invoice=si6_orig, tag="orig_p")
        si6_add, _ = create_sales_invoice("BC-06", c6["customer_name"], [{"item_code": "EXT-DV-BH1D1", "qty": 1}], "2026-10-08", tag="add")
        create_payment_entry("BC-06", c6["customer_name"], get_item_rate("EXT-DV-BH1D1"), "2026-10-08", mode_of_payment="Chuyển khoản / QR", sales_invoice=si6_add, tag="add_p")
        create_offer("BC-06", c6["customer_name"], "EXT-CS-BH1D1", "Tổng đài 1800.1061", "2026-10-08 09:30:00", "Chấp nhận",
                     offered_by="cskh01@dmx.vn", source_invoice=si6_orig, purchased_item="EXT-DV-BH1D1",
                     offer_amount=790000, linked_invoice=si6_add, window_expiry_date="2026-10-12",
                     notes="Mua bổ sung gói BH 1 đổi 1 (11 tháng) sau 3 ngày — hợp lệ trong cửa sổ 7 ngày.")

        # BC-07: Muốn mua BH mở rộng sau 35 ngày (>30 ngày) -> Hết hạn
        c7 = get_customer_by_code("EXT-KH-07")
        create_offer("BC-07", c7["customer_name"], "EXT-CS-MG-BHMR", "Zalo OA", "2026-10-15 10:00:00", "Hết hạn",
                     offered_by="cskh02@dmx.vn", window_expiry_date="2026-10-10",
                     notes="Đã quá 30 ngày kể từ ngày xuất hóa đơn (35 ngày) → hết cửa sổ mua kèm BH mở rộng.")

        # BC-08: Hủy gói BH: (a) <=30 ngày chưa bồi thường -> Credit Note hoàn 100%; (b) >30 ngày -> không hoàn
        c8a = get_customer_by_code("EXT-KH-09")
        si8a, _ = create_sales_invoice("BC-08", c8a["customer_name"], [{"item_code": "EXT-DV-BHMR12", "qty": 1}], "2026-10-05", tag="a_orig")
        create_payment_entry("BC-08", c8a["customer_name"], 590000, "2026-10-05", mode_of_payment="Chuyển khoản / QR", sales_invoice=si8a, tag="a_p")
        cn8a, _ = create_sales_invoice("BC-08", c8a["customer_name"], [{"item_code": "EXT-DV-BHMR12", "qty": 1, "rate": 590000}], "2026-10-20", is_return=1, return_against=si8a, tag="a_cn")
        create_payment_entry("BC-08", c8a["customer_name"], 590000, "2026-10-20", mode_of_payment="Chuyển khoản / QR", sales_invoice=cn8a, payment_type="Pay", tag="a_ref")
        create_offer("BC-08", c8a["customer_name"], "EXT-CS-MG-BHMR", "Cửa hàng", "2026-10-05 10:00:00", "Hủy",
                     offered_by="cskh01@dmx.vn", source_invoice=si8a, linked_invoice=cn8a,
                     notes="Nhánh (a): Hủy gói BH mở rộng trong 15 ngày (<=30 ngày), chưa phát sinh bồi thường → hoàn 100% qua Credit Note.", tag="a")

        c8b = get_customer_by_code("EXT-KH-10")
        create_offer("BC-08", c8b["customer_name"], "EXT-CS-MG-BHMR", "Tổng đài 1800.1061", "2026-10-22 14:00:00", "Chấp nhận",
                     offered_by="cskh02@dmx.vn", purchased_item="EXT-DV-BHMR12", offer_amount=590000,
                     notes="Nhánh (b): Khách yêu cầu hủy sau 45 ngày (>30 ngày) → không đủ điều kiện hoàn tiền, giữ nguyên hiệu lực gói.", tag="b")

        # BC-09: Gói tặng kèm theo chương trình máy lạnh (dòng giá 0đ)
        c9 = get_customer_by_code("EXT-KH-11")
        items9 = [{"item_code": "ML-PN-15HP", "qty": 1}, {"item_code": "EXT-DV-BHMR12", "qty": 1, "rate": 0}]
        tot9 = get_item_rate("ML-PN-15HP")
        q9, _ = create_quotation("BC-09", c9["customer_name"], items9, "2026-10-28", remarks="Tặng kèm gói BH mở rộng 12T (0đ)")
        so9, _ = create_sales_order("BC-09", c9["customer_name"], items9, "2026-10-28", quotation=q9)
        si9, _ = create_sales_invoice("BC-09", c9["customer_name"], items9, "2026-10-28", sales_order=so9)
        create_payment_entry("BC-09", c9["customer_name"], tot9, "2026-10-28", mode_of_payment="Chuyển khoản / QR", sales_invoice=si9)
        create_offer("BC-09", c9["customer_name"], "EXT-CS-ML-TANG", "Cửa hàng", "2026-10-28 10:30:00", "Chấp nhận",
                     offered_by="sales03@dmx.vn", source_invoice=si9, purchased_item="EXT-DV-BHMR12",
                     offer_amount=0, linked_invoice=si9, notes="Chương trình tặng gói BH mở rộng 0đ khi mua máy lạnh.")

        # BC-10: Sau khiếu nại hài lòng 5★ (từ KN-11) -> đề xuất BH mở rộng
        c10 = get_customer_by_code("EXT-KH-29")
        si10, _ = create_sales_invoice("BC-10", c10["customer_name"], [{"item_code": "EXT-DV-BHMR12", "qty": 1}], "2026-11-28", tag="add")
        create_payment_entry("BC-10", c10["customer_name"], 590000, "2026-11-28", mode_of_payment="Chuyển khoản / QR", sales_invoice=si10, tag="add_p")
        create_offer("BC-10", c10["customer_name"], "EXT-CS-MG-BHMR", "Tổng đài 1800.1061", "2026-11-28 16:30:00", "Chấp nhận",
                     offered_by="cskh01@dmx.vn", purchased_item="EXT-DV-BHMR12", offer_amount=590000, linked_invoice=si10,
                     notes="Bán chéo thành công ngay sau khi khách đánh giá 5★ ở KN-11.")

        # BC-11: Sau bảo hành quá hạn (từ BH-12) -> đề xuất Trade-in / mua mới -> Hoãn + ToDo gọi lại
        c11 = get_customer_by_code("EXT-KH-18")
        off11, _ = create_offer("BC-11", c11["customer_name"], "EXT-CS-COMBO-GD", "Hậu mãi kỹ thuật", "2026-11-12 11:00:00", "Hoãn",
                                offered_by="cskh01@dmx.vn", notes="Liên kết BH-12: Khách cân nhắc Trade-in tủ lạnh cũ sang model Inverter mới vào tháng sau.")
        create_todo("BC-11", "DMX Cross-sell Offer", off11, "sales03@dmx.vn", "Gọi lại tư vấn Trade-in cho khách sau BH-12", "2026-12-05", status="Open", priority="Medium")

        # BC-12: Nhắc vệ sinh máy lạnh theo DMX Customer Appliance (180 ngày) -> đặt lịch DMX Service Order -> Appliance Đã hoàn tất
        c12 = get_customer_by_code("EXT-KH-19")
        app_name = frappe.db.get_value("DMX Customer Appliance", {"customer": c12["customer_name"]}, "name")
        if not app_name:
            app_doc = frappe.get_doc({
                "doctype": "DMX Customer Appliance",
                "customer": c12["customer_name"],
                "customer_phone": c12["mobile_no"],
                "customer_email": c12["email_id"],
                "item_code": "ML-DK-1HP",
                "item_name": "Máy lạnh Daikin Inverter 1 HP",
                "purchase_date": "2026-05-25",
                "maintenance_cycle": "180 ngày - Vệ sinh máy lạnh",
                "cycle_days": 180,
                "next_due_date": "2026-11-21",
                "warranty_expiry_date": "2028-05-25",
                "reminder_status": "Đã hoàn tất",
                "notes": "[EXT-BC-12] Khách đặt lịch vệ sinh định kỳ 180 ngày thành công.",
                "dmx_case_id": "BC-12",
                "dmx_seed_batch": BATCH_ID,
            })
            app_doc.insert(ignore_permissions=True)
            app_name = app_doc.name
        else:
            frappe.db.set_value("DMX Customer Appliance", app_name, "reminder_status", "Đã hoàn tất", update_modified=False)

        create_service_order_via_api("BC-12", c12, "Chỉ dịch vụ tại nhà", "Vệ sinh & bơm gas máy lạnh định kỳ 180 ngày (BC-12)", "2026-11-26", complete=True)
        si12, _ = create_sales_invoice("BC-12", c12["customer_name"], [{"item_code": "DV-VESINH-ML", "qty": 1}], "2026-11-26")
        create_payment_entry("BC-12", c12["customer_name"], 250000, "2026-11-26", mode_of_payment="Tiền mặt (DMX)", sales_invoice=si12)
        create_timesheet("BC-12", c12["customer_name"], "Bảo hành & Hỗ trợ kỹ thuật", 1.0, "2026-11-26 14:00:00", note="Vệ sinh máy lạnh định kỳ BC-12")
        create_offer("BC-12", c12["customer_name"], "EXT-CS-HAUMAI-VS", "Tổng đài 1800.1061", "2026-11-25 09:00:00", "Chấp nhận",
                     offered_by="cskh01@dmx.vn", purchased_item="DV-VESINH-ML", offer_amount=250000, linked_invoice=si12,
                     notes=f"Đặt lịch từ nhắc bảo dưỡng {app_name} → đã hoàn tất dịch vụ.")

        # BC-13: Khách thân thiết có máy cũ >=5 năm -> Product Bundle Combo Gia đình -> Deal mới
        c13 = get_customer_by_code("EXT-KH-17")
        p13 = get_item_rate("EXT-COMBO-TV-GIA-DINH")
        d13, _ = create_deal("BC-13", c13, status="Hoàn tất", owner="sales03@dmx.vn", dt_str="2026-11-05 10:00:00",
                             deal_value=p13, source="Khách hàng giới thiệu", product_interest="Combo Gia đình TV 55 QLED + Loa thanh + Giá treo")
        q13, _ = create_quotation("BC-13", c13["customer_name"], [{"item_code": "EXT-COMBO-TV-GIA-DINH", "qty": 1}], "2026-11-05", crm_deal=d13)
        so13, _ = create_sales_order("BC-13", c13["customer_name"], [{"item_code": "EXT-COMBO-TV-GIA-DINH", "qty": 1}], "2026-11-05", quotation=q13)
        si13, _ = create_sales_invoice("BC-13", c13["customer_name"], [{"item_code": "EXT-COMBO-TV-GIA-DINH", "qty": 1}], "2026-11-06", sales_order=so13)
        create_payment_entry("BC-13", c13["customer_name"], p13, "2026-11-06", mode_of_payment="Chuyển khoản / QR", sales_invoice=si13)
        create_offer("BC-13", c13["customer_name"], "EXT-CS-COMBO-GD", "Cửa hàng", "2026-11-05 10:15:00", "Chấp nhận",
                     offered_by="sales03@dmx.vn", crm_deal=d13, purchased_item="EXT-COMBO-TV-GIA-DINH",
                     offer_amount=p13, linked_invoice=si13, notes="Khách thân thiết nâng cấp combo gia đình từ Product Bundle.")

        # BC-14: Up-sell Tivi 55" -> 65" (Quotation thay thế v1 hủy -> v2 chốt)
        c14 = get_customer_by_code("EXT-KH-20")
        p14 = get_item_rate("TV-LG-65OLED")
        d14, _ = create_deal("BC-14", c14, status="Hoàn tất", owner="sales04@dmx.vn", dt_str="2026-11-10 09:30:00", deal_value=p14, product_interest="Up-sell Tivi 55 → 65 OLED")
        create_quotation("BC-14", c14["customer_name"], [{"item_code": "TV-SS-55QLED", "qty": 1}], "2026-11-10", crm_deal=d14, cancel=True, remarks="Báo giá ban đầu 55 inch", tag="v1")
        q14, _ = create_quotation("BC-14", c14["customer_name"], [{"item_code": "TV-LG-65OLED", "qty": 1}], "2026-11-10", crm_deal=d14, remarks="Báo giá Up-sell 65 inch OLED", tag="v2")
        so14, _ = create_sales_order("BC-14", c14["customer_name"], [{"item_code": "TV-LG-65OLED", "qty": 1}], "2026-11-10", quotation=q14)
        si14, _ = create_sales_invoice("BC-14", c14["customer_name"], [{"item_code": "TV-LG-65OLED", "qty": 1}], "2026-11-11", sales_order=so14)
        create_payment_entry("BC-14", c14["customer_name"], p14, "2026-11-11", mode_of_payment="Chuyển khoản / QR", sales_invoice=si14)
        create_offer("BC-14", c14["customer_name"], "EXT-CS-UPSELL-TV", "Cửa hàng", "2026-11-10 10:00:00", "Chấp nhận",
                     offered_by="sales04@dmx.vn", crm_deal=d14, purchased_item="TV-LG-65OLED",
                     offer_amount=p14 - get_item_rate("TV-SS-55QLED"), linked_invoice=si14, notes="Up-sell thành công từ 55 QLED lên 65 OLED.")

        # BC-15: Đơn lớn -> đề xuất trả góp 0% (bán chéo dịch vụ tài chính, liên TG)
        c15 = get_customer_by_code("EXT-KH-21")
        p15 = get_item_rate("TL-PN-550MD")
        d15, _ = create_deal("BC-15", c15, status="Hoàn tất", owner="sales03@dmx.vn", dt_str="2026-11-14 09:30:00",
                             deal_value=p15, product_interest="Tủ lạnh 550L + bán chéo trả góp 0%", payment_method="Trả góp 0% (Đối tác tài chính)")
        q15, _ = create_quotation("BC-15", c15["customer_name"], [{"item_code": "TL-PN-550MD", "qty": 1}], "2026-11-14", crm_deal=d15)
        so15, _ = create_sales_order("BC-15", c15["customer_name"], [{"item_code": "TL-PN-550MD", "qty": 1}], "2026-11-14", quotation=q15)
        si15, _ = create_sales_invoice("BC-15", c15["customer_name"], [{"item_code": "TL-PN-550MD", "qty": 1}], "2026-11-15", sales_order=so15)
        down15 = round(p15 * 0.3, -3)
        create_payment_entry("BC-15", c15["customer_name"], down15, "2026-11-15", mode_of_payment="Tiền mặt (DMX)", sales_invoice=si15, tag="down")
        create_payment_entry("BC-15", c15["customer_name"], p15 - down15, "2026-11-15", mode_of_payment="Trả góp – Home Credit", sales_invoice=si15, tag="loan")
        create_installment_app("BC-15", c15["customer_name"], d15, "EXT-PLAN-HC-0-6M", p15, down15, status="Hoàn tất",
                               submitted_at="2026-11-14 10:30:00", approved_at="2026-11-14 11:30:00", disbursed_at="2026-11-15 15:00:00",
                               quotation=q15, sales_order=so15, sales_invoice=si15, applicant_note="Bán chéo dịch vụ trả góp 0% cho đơn lớn BC-15.")
        create_offer("BC-15", c15["customer_name"], "EXT-CS-FIN-TG0", "Cửa hàng", "2026-11-14 10:00:00", "Chấp nhận",
                     offered_by="sales03@dmx.vn", crm_deal=d15, source_invoice=si15, linked_invoice=si15,
                     offer_amount=p15, notes="Bán chéo gói trả góp 0% Home Credit thành công.")

        # BC-16: Khách từ chối mọi đề xuất -> chặn đề xuất 90 ngày (kiểm chứng bằng script!)
        c16 = get_customer_by_code("EXT-KH-36")
        create_offer("BC-16", c16["customer_name"], "EXT-CS-TV-PHUKIEN", "Cửa hàng", "2026-10-05 10:00:00", "Từ chối",
                     offered_by="sales04@dmx.vn", decline_reason="Khách từ chối mọi gói bán chéo, yêu cầu không chào lại.",
                     cooldown_until="2027-01-03")
        # Kiểm chứng thực tế: thử tạo Offer mới trong vòng 90 ngày -> phải bị chặn!
        blocked_ok = False
        try:
            test_doc = frappe.get_doc({
                "doctype": "DMX Cross-sell Offer",
                "customer": c16["customer_name"],
                "rule": "EXT-CS-MG-BHMR",
                "channel": "Zalo OA",
                "offered_at": "2026-11-01 10:00:00",
                "result": "Đang đề xuất",
            })
            test_doc.insert(ignore_permissions=True)
        except frappe.ValidationError:
            blocked_ok = True
        if not blocked_ok:
            raise RuntimeError("BC-16 FAIL: Cơ chế chặn đề xuất bán chéo 90 ngày không hoạt động!")
        log("50_crosssell", "BC-16 VERIFIED: Cơ chế chặn đề xuất trong 90 ngày hoạt động chính xác.")

        # BC-17: Gợi ý vật tư sai công suất -> kiểm tra tương thích phát hiện -> Hủy bản đầu, Chấp nhận bản sau
        c17 = get_customer_by_code("EXT-KH-22")
        create_offer("BC-17", c17["customer_name"], "EXT-CS-ML-VATTU", "Cửa hàng", "2026-11-18 09:30:00", "Hủy",
                     offered_by="sales03@dmx.vn",
                     compatibility_warning="CẢNH BÁO TƯƠNG THÍCH: Máy lạnh 2HP cần ống đồng 6/12 & CB 20A, bản đầu chọn nhầm vật tư 1HP → Hủy bản đầu.",
                     tag="v1")
        si17, _ = create_sales_invoice("BC-17", c17["customer_name"], [{"item_code": "EXT-VT-ONGDONG", "qty": 5}, {"item_code": "EXT-VT-CB", "qty": 1}], "2026-11-18")
        create_payment_entry("BC-17", c17["customer_name"], 5 * 180000 + 120000, "2026-11-18", mode_of_payment="Tiền mặt (DMX)", sales_invoice=si17)
        create_offer("BC-17", c17["customer_name"], "EXT-CS-ML-VATTU", "Cửa hàng", "2026-11-18 10:00:00", "Chấp nhận",
                     offered_by="sales03@dmx.vn", purchased_item="EXT-VT-ONGDONG", offer_amount=1020000, linked_invoice=si17,
                     notes="Đã điều chỉnh đúng quy cách vật tư cho máy lạnh 2HP → khách đồng ý.", tag="v2")

        # 14 Offer bổ sung (chủ yếu Từ chối / Hoãn / Đang đề xuất để đạt tổng >= 32 Offer và tỷ lệ chấp nhận ~38%)
        extra_offers = [
            ("BC-18", "EXT-KH-12", "EXT-CS-TV-PHUKIEN", "Cửa hàng", "2026-09-18 10:00:00", "Từ chối", "Đã có giá treo cũ ở nhà"),
            ("BC-19", "EXT-KH-13", "EXT-CS-MG-BHMR", "Cửa hàng", "2026-09-22 11:00:00", "Từ chối", "Chi phí cao, chỉ dùng BH hãng"),
            ("BC-20", "EXT-KH-14", "EXT-CS-DT-BHRV", "Zalo OA", "2026-09-28 14:00:00", "Từ chối", "Dùng cẩn thận, không cần BH rơi vỡ"),
            ("BC-21", "EXT-KH-15", "EXT-CS-BH1D1", "Tổng đài 1800.1061", "2026-10-04 09:30:00", "Hoãn", "Hẹn hỏi ý kiến gia đình"),
            ("BC-22", "EXT-KH-16", "EXT-CS-TV-PHUKIEN", "Cửa hàng", "2026-10-12 15:00:00", "Từ chối", "Chưa có nhu cầu loa thanh"),
            ("BC-23", "EXT-KH-23", "EXT-CS-MG-BHMR", "Website Điện Máy Xanh", "2026-10-18 10:00:00", "Từ chối", "Hộ KD muốn tối ưu chi phí đầu tư"),
            ("BC-24", "EXT-KH-24", "EXT-CS-ML-VATTU", "Cửa hàng", "2026-10-24 11:00:00", "Từ chối", "Đã có sẵn ống đồng âm tường"),
            ("BC-25", "EXT-KH-25", "EXT-CS-BH1D1", "Zalo OA", "2026-11-02 10:00:00", "Hết hạn", "Quá cửa sổ 7 ngày chưa chốt"),
            ("BC-26", "EXT-KH-26", "EXT-CS-MG-BHMR", "Cửa hàng", "2026-11-08 14:00:00", "Từ chối", "Không có nhu cầu gia hạn"),
            ("BC-27", "EXT-KH-27", "EXT-CS-HAUMAI-VS", "Tổng đài 1800.1061", "2026-11-15 09:00:00", "Hoãn", "Hẹn vệ sinh máy lạnh đầu tháng 12"),
            ("BC-28", "EXT-KH-28", "EXT-CS-TV-PHUKIEN", "Cửa hàng", "2026-11-20 10:30:00", "Từ chối", "Để bàn không cần treo tường"),
            ("BC-29", "EXT-KH-31", "EXT-CS-DT-BHRV", "Cửa hàng", "2026-11-29 15:00:00", "Đang đề xuất", "Đang cân nhắc gói 6 tháng"),
            ("BC-30", "EXT-KH-32", "EXT-CS-BH1D1", "Zalo OA", "2026-11-30 11:00:00", "Đang đề xuất", "Còn 5 ngày trong cửa sổ 7 ngày"),
            ("BC-31", "EXT-KH-33", "EXT-CS-MG-BHMR", "Tổng đài 1800.1061", "2026-12-01 09:30:00", "Đang đề xuất", "Vừa gửi báo giá BH mở rộng giảm 10%"),
        ]
        for cid, kcode, rcode, ch, dt_s, res, reason in extra_offers:
            cx = get_customer_by_code(kcode)
            create_offer(cid, cx["customer_name"], rcode, ch, dt_s, res, offered_by="sales02@dmx.vn",
                         decline_reason=reason if res == "Từ chối" else "", notes=reason)

        frappe.db.commit()
        tot_off = frappe.db.count("DMX Cross-sell Offer", {"dmx_seed_batch": BATCH_ID})
        log("50_crosssell", f"HOÀN TẤT GIAI ĐOẠN 5A: Tổng Cross-sell Offer batch={tot_off}.")
    finally:
        frappe.destroy()


def main():
    parser = argparse.ArgumentParser(description="Giai đoạn 5A - Seed quy trình Bán chéo (BC-01..31)")
    parser.add_argument("site", nargs="?", default="dmx.localhost")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    seed_crosssell(args.site, dry_run=args.dry_run)


if __name__ == "__main__":
    main()
