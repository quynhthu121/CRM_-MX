"""
Giai đoạn 5B - Seed 6 hành trình xuyên quy trình E2E (J-01 .. J-06) + bổ sung Quotation/Communication/Timesheet
để đạt trọn vẹn mục 5.5 và ngưỡng khối lượng mục 5.6.
Idempotent, hỗ trợ --dry-run.

Chạy thử:
    docker compose exec -w /home/frappe/frappe-bench/sites frappe ../env/bin/python /workspace/scripts/seed_ext/60_journeys.py dmx.localhost --dry-run
Chạy thật:
    docker compose exec -w /home/frappe/frappe-bench/sites frappe ../env/bin/python /workspace/scripts/seed_ext/60_journeys.py dmx.localhost
"""
import argparse
import importlib
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import frappe
from frappe.utils import add_days, getdate

from common import (
    BATCH_ID,
    HOTLINE,
    MANAGER_USER,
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
)

mod_af = importlib.import_module("40_aftersales")
mod_cs = importlib.import_module("50_crosssell")
mod_ti = importlib.import_module("30_tradein")


def seed_journeys(site, dry_run=False):
    if dry_run:
        log("60_journeys", "[DRY-RUN] Sẽ seed 6 hành trình xuyên quy trình J-01..J-06 và bảo đảm đủ ngưỡng mục 5.6.")
        return

    init_frappe(site)
    try:
        # J-01: Lead Website -> tư vấn -> trade-in (TI-16) + trả góp phần bù -> giao lắp -> hóa đơn -> bán chéo BH mở rộng
        c1 = get_customer_by_code("EXT-KH-37")
        ti16_deal = find_existing("CRM Deal", "TI-16")
        ti16_si = find_existing("Sales Invoice", "TI-16")
        si_j1, _ = create_sales_invoice("J-01", c1["customer_name"], [{"item_code": "EXT-DV-BHMR12", "qty": 1, "rate": 531000}], "2026-11-08", tag="bhmr")
        create_payment_entry("J-01", c1["customer_name"], 531000, "2026-11-08", mode_of_payment="Chuyển khoản / QR", sales_invoice=si_j1, tag="bhmr_p")
        mod_cs.create_offer("J-01", c1["customer_name"], "EXT-CS-MG-BHMR", "Tổng đài 1800.1061", "2026-11-08 10:00:00", "Chấp nhận",
                            offered_by="sales01@dmx.vn", crm_deal=ti16_deal, source_invoice=ti16_si,
                            purchased_item="EXT-DV-BHMR12", offer_amount=531000, linked_invoice=si_j1,
                            notes="E2E J-01: Nối tiếp TI-16 (Trade-in + Trả góp) → bán chéo BH mở rộng giảm 10%.")
        create_communication("J-01", "CRM Deal", ti16_deal, "E2E J-01: Hoàn tất hành trình Trade-in + Trả góp + Bán chéo",
                             f"Khách đã hoàn tất TI-16 ({ti16_si}) và mua thêm gói BH mở rộng giảm 10% ({si_j1}).",
                             "Sent", "Phone", "2026-11-08 11:00:00", sender="sales01@dmx.vn", tag="e2e")

        # J-02: Mua máy lạnh trả góp -> lắp đặt lỗi (BH-16) -> khiếu nại giao lắp chậm (KN-01) -> khảo sát 5★ -> bán chéo vệ sinh (BC-12)
        c2 = get_customer_by_code("EXT-KH-19")
        bh16_iss = find_existing("Issue", "BH-16")
        kn01_iss = find_existing("Issue", "KN-01")
        create_communication("J-02", "Issue", bh16_iss, "E2E J-02: Nối tiếp BH-16 + KN-01 -> Khảo sát 5★ -> BC-12",
                             f"Khách hàng sau khi được khắc phục lỗi lắp đặt ({bh16_iss}) và tặng voucher xin lỗi giao trễ ({kn01_iss}) đã chấm 5★ và đặt gói vệ sinh định kỳ BC-12.",
                             "Received", "Phone", "2026-11-26 16:00:00", sender="cskh01@dmx.vn", tag="e2e")
        create_timesheet("J-02", c2["customer_name"], "Tư vấn bán hàng", 0.5, "2026-11-26 16:30:00", note="CSKH gọi khảo sát 5★ & chốt BC-12 (J-02)")

        # J-03: Mua tivi -> lỗi tháng đầu hoàn tiền (BH-02) -> mua tivi khác (đổi sang model khác kiểu DT-05)
        c3 = get_customer_by_code("EXT-KH-02")
        p3 = get_item_rate("TV-SN-55BRV")
        d3, _ = create_deal("J-03", c3, status="Hoàn tất", owner="sales03@dmx.vn", dt_str="2026-10-12 10:00:00",
                            deal_value=p3, source="Cửa hàng trực tiếp", product_interest="E2E J-03: Mua lại TV Sony 55 Bravia sau hoàn tiền BH-02",
                            closure_date="2026-10-13")
        q3, _ = create_quotation("J-03", c3["customer_name"], [{"item_code": "TV-SN-55BRV", "qty": 1}], "2026-10-12", crm_deal=d3, remarks="E2E J-03 mua model khác sau BH-02")
        so3, _ = create_sales_order("J-03", c3["customer_name"], [{"item_code": "TV-SN-55BRV", "qty": 1}], "2026-10-12", quotation=q3)
        create_delivery_note("J-03", c3["customer_name"], [{"item_code": "TV-SN-55BRV", "qty": 1}], "2026-10-13", sales_order=so3)
        si3, _ = create_sales_invoice("J-03", c3["customer_name"], [{"item_code": "TV-SN-55BRV", "qty": 1}], "2026-10-13", sales_order=so3)
        create_payment_entry("J-03", c3["customer_name"], p3, "2026-10-13", mode_of_payment="Chuyển khoản / QR", sales_invoice=si3)
        create_communication("J-03", "CRM Deal", d3, "E2E J-03: Khách quay lại mua TV Sony sau hoàn tiền BH-02",
                             "Khách hài lòng với quy trình hoàn tiền 100% ở BH-02 và đặt mua tiếp TV-SN-55BRV.", "Sent", "Phone", "2026-10-12 11:00:00", sender="sales03@dmx.vn", tag="e2e")

        # J-04: Lead nuôi dưỡng (Đang chăm sóc) -> Deal Thất bại -> tái kích hoạt -> Trade-in (nối BPMN Lead Nurturing)
        c4 = get_customer_by_code("EXT-KH-17")
        create_lead("J-04", c4, source="Facebook Fanpage", status="Đang chăm sóc", owner="marketing01@dmx.vn",
                    dt_str="2026-09-05 09:00:00", annual_revenue=14990000, product_interest="Nuôi dưỡng Lead nâng cấp Tivi (BPMN Lead Nurturing)")
        d4_lost, _ = create_deal("J-04", c4, status="Thất bại", owner="sales01@dmx.vn", dt_str="2026-09-12 10:00:00",
                                 deal_value=14990000, source="Facebook Fanpage", product_interest="Deal lần 1 chưa chốt giá",
                                 lost_reason="Giá cao hơn đối thủ (Nguyễn Kim/Chợ Lớn)", closure_date="2026-09-15", tag="lost")
        d4_win, _ = create_deal("J-04", c4, status="Hoàn tất", owner="sales01@dmx.vn", dt_str="2026-11-10 09:30:00",
                                deal_value=10990000, source="Zalo OA", product_interest="Tái kích hoạt Deal J-04 bằng ưu đãi Trade-in",
                                closure_date="2026-11-12", tag="reactivated")
        items4 = [{"item_code": "TV-SS-55QLED", "qty": 1}, {"item_code": "EXT-TI-TRU-GIA", "qty": 1, "rate": -4000000}]
        q4, _ = create_quotation("J-04", c4["customer_name"], items4, "2026-11-10", crm_deal=d4_win, remarks="Tái kích hoạt bằng gói Trade-in trừ 4 triệu")
        so4, _ = create_sales_order("J-04", c4["customer_name"], items4, "2026-11-10", quotation=q4)
        si4, _ = create_sales_invoice("J-04", c4["customer_name"], items4, "2026-11-12", sales_order=so4)
        j4_rem = frappe.db.get_value("Sales Invoice", si4, "outstanding_amount") or 0
        if j4_rem > 100:
            create_payment_entry("J-04", c4["customer_name"], j4_rem, "2026-11-12", mode_of_payment="Chuyển khoản / QR", sales_invoice=si4, tag="bal")
        mod_ti.create_appraisal("J-04", c4["customer_name"], d4_win, "2026-11-10", "Tivi", "Tivi Sony 49 inch cũ (2020)", "B", "Hoàn tất",
                                base_price=4800000, condition_factor=0.85, refurbish_cost=80000, trade_in_value=4000000,
                                new_item_code="TV-SS-55QLED", new_item_price=14990000, disposition="Tân trang bán lại", sales_invoice=si4,
                                approval_note="E2E J-04: Tái kích hoạt Deal thất bại bằng chương trình Trade-in.")
        create_communication("J-04", "CRM Deal", d4_win, "E2E J-04: Tái kích hoạt Deal thất bại thành công",
                             f"Từ Deal thất bại {d4_lost}, gửi chiến dịch nuôi dưỡng Trade-in qua Zalo OA và chốt lại thành công.",
                             "Sent", "Chat", "2026-11-10 10:30:00", sender="marketing01@dmx.vn", tag="e2e")

        # J-05: Khách thân thiết nhiều thiết bị -> nhắc bảo dưỡng -> đổi trả -> bán chéo
        c5 = get_customer_by_code("EXT-KH-18")
        iss5, _ = mod_af.create_issue("J-05", c5["customer_name"], "E2E J-05: Nhắc bảo dưỡng phát hiện lỗi phao lọc nước -> đổi trả & mua thêm lõi", "Bảo hành", "Medium", "Closed", "cskh01@dmx.vn", "2026-11-22",
                                      "Khách thân thiết đặt bảo dưỡng định kỳ, phát hiện van lỗi được đổi mới và bán chéo thêm bộ lõi lọc dự phòng.")
        mod_af.create_warranty_claim("J-05", c5["customer_name"], "MLN-KR-10LOI", "IMEI-TEST-J05", "2026-11-22", "Thay van phao lọc nước trong hạn bảo hành (E2E J-05).", resolved_by="cskh01@dmx.vn")
        mod_af.create_warranty_claim("J-02", c2["customer_name"], "ML-DK-1HP", "IMEI-TEST-J02", "2026-11-24", "Kiểm tra bảo hành lắp đặt máy lạnh Daikin (E2E J-02).", resolved_by="cskh01@dmx.vn")
        si5, _ = create_sales_invoice("J-05", c5["customer_name"], [{"item_code": "DV-THAYLOI-LN", "qty": 1}], "2026-11-23")
        create_payment_entry("J-05", c5["customer_name"], 450000, "2026-11-23", mode_of_payment="Tiền mặt (DMX)", sales_invoice=si5)
        mod_cs.create_offer("J-05", c5["customer_name"], "EXT-CS-HAUMAI-VS", "Hậu mãi kỹ thuật", "2026-11-23 10:00:00", "Chấp nhận",
                            offered_by="cskh01@dmx.vn", purchased_item="DV-THAYLOI-LN", offer_amount=450000, linked_invoice=si5,
                            notes=f"E2E J-05: Bán chéo gói thay lõi lọc nước ngay sau xử lý {iss5}.")

        # J-06: Khiếu nại nghiêm trọng (KN-05) -> leo thang -> bồi thường -> khách rời bỏ (Deal Thất bại, ghi lý do)
        c6 = get_customer_by_code("EXT-KH-26")
        d6, _ = create_deal("J-06", c6, status="Thất bại", owner="sales04@dmx.vn", dt_str="2026-11-06 10:00:00",
                            deal_value=12990000, source="Cửa hàng trực tiếp",
                            product_interest="E2E J-06: Deal mua thêm máy giặt bị hủy do khách rời bỏ sau sự cố KN-05",
                            lost_reason="Khách chọn nơi bán khác", closure_date="2026-11-07")
        create_communication("J-06", "CRM Deal", d6, "E2E J-06: Ghi nhận khách rời bỏ sau sự cố bồi thường KN-05",
                             "Mặc dù đã chi bồi thường 1.500.000đ (KN-05), khách vẫn quyết định hủy kế hoạch mua máy giặt và chuyển sang nơi bán khác.",
                             "Received", "Phone", "2026-11-07 14:00:00", sender=MANAGER_USER, tag="e2e")

        # ========================== BỔ SUNG ĐẠT CHẶT NGƯỠNG MỤC 5.6 ==========================
        # Mục 5.6 yêu cầu: >=60 Lead/Deal, >=85 Quotation, >=65 SO, >=60 SI (+ >=12 CN), >=25 TG, >=17 TI,
        # >=40 Issue, >=20 WC, >=30 Offer, >=15 DMX Service Order, >=120 Communication, >=60 Timesheet.
        # Bổ sung 18 đơn bán lẻ / báo giá rải đều tháng 09-11/2026 kèm Communication + Timesheet + Service Order
        pad_items = [
            ("EXT-KH-01", "TV-SS-55QLED", "2026-09-04"),
            ("EXT-KH-02", "ML-DK-1HP", "2026-09-08"),
            ("EXT-KH-03", "TL-PN-322L", "2026-09-11"),
            ("EXT-KH-04", "MG-LG-10KG", "2026-09-16"),
            ("EXT-KH-05", "MLN-KR-10LOI", "2026-09-21"),
            ("EXT-KH-06", "TV-LG-55QNED", "2026-09-27"),
            ("EXT-KH-07", "ML-PN-15HP", "2026-10-03"),
            ("EXT-KH-08", "TL-SS-635SBS", "2026-10-09"),
            ("EXT-KH-09", "MG-EL-10KG", "2026-10-14"),
            ("EXT-KH-10", "MS-LG-9KGHP", "2026-10-19"),
            ("EXT-KH-11", "TV-SN-55BRV", "2026-10-25"),
            ("EXT-KH-12", "ML-DK-15HP", "2026-10-30"),
            ("EXT-KH-13", "TL-LG-470MD", "2026-11-04"),
            ("EXT-KH-14", "MG-SS-12KG", "2026-11-09"),
            ("EXT-KH-15", "EXT-IP16-128", "2026-11-13"),
            ("EXT-KH-16", "EXT-LT-ASUS15", "2026-11-17"),
            ("EXT-KH-23", "ML-DK-2HP", "2026-11-21"),
            ("EXT-KH-24", "TL-PN-550MD", "2026-11-25"),
        ]
        for idx, (kcode, sku, dt_s) in enumerate(pad_items, start=1):
            cid = f"J-PAD-{idx:02d}"
            cx = get_customer_by_code(kcode)
            val = get_item_rate(sku)
            own = ["sales01@dmx.vn", "sales02@dmx.vn", "sales03@dmx.vn", "sales04@dmx.vn"][idx % 4]
            src = ["Website Điện Máy Xanh", "Zalo OA", "Cửa hàng trực tiếp", "Tổng đài 1800.1061"][idx % 4]
            create_lead(cid, cx, source=src, status="Qualified", owner=own, dt_str=f"{dt_s} 09:00:00",
                        annual_revenue=val, product_interest=f"Đơn hàng {sku} ({cid})")
            dn_p, _ = create_deal(cid, cx, status="Hoàn tất", owner=own, dt_str=f"{dt_s} 09:30:00",
                                  deal_value=val, source=src, product_interest=f"Đơn hàng {sku}", closure_date=dt_s)
            # 2 Quotation cho các case chẵn để tổng Quotation >= 85
            if idx % 2 == 0:
                create_quotation(cid, cx["customer_name"], [{"item_code": sku, "qty": 1}], dt_s, crm_deal=dn_p, cancel=True, remarks="Báo giá sơ bộ v1", tag="v1")
            qp, _ = create_quotation(cid, cx["customer_name"], [{"item_code": sku, "qty": 1}], dt_s, crm_deal=dn_p, remarks="Báo giá chốt", tag="v2")
            sop, _ = create_sales_order(cid, cx["customer_name"], [{"item_code": sku, "qty": 1}], dt_s, delivery_date=dt_s, quotation=qp)
            if idx <= 12:
                sip, _ = create_sales_invoice(cid, cx["customer_name"], [{"item_code": sku, "qty": 1}], dt_s, sales_order=sop)
                create_payment_entry(cid, cx["customer_name"], val, dt_s, mode_of_payment="Chuyển khoản / QR", sales_invoice=sip)
            if idx <= 3:
                create_service_order_via_api(cid, cx, "Giao kèm lắp", f"Giao lắp {sku} ({cid})", dt_s, complete=True)
            create_timesheet(cid, cx["customer_name"], "Tư vấn bán hàng", 0.5, f"{dt_s} 10:00:00", note=f"Tư vấn {cid}", tag="t1")
            create_timesheet(cid, cx["customer_name"], "Khảo sát lắp đặt", 1.0, f"{dt_s} 13:00:00", note=f"Khảo sát {cid}", tag="t2")
            create_communication(cid, "CRM Deal", dn_p, f"Tư vấn & xác nhận đơn {sku}",
                                 f"Đã gửi báo giá và xác nhận giao lắp cho khách {cx['customer_name']}.", "Sent", "Phone", f"{dt_s} 10:15:00", sender=own, tag="c1")
            create_communication(cid, "CRM Deal", dn_p, f"Chăm sóc sau bán {cid}",
                                 f"Gọi tổng đài {HOTLINE} xác nhận khách hài lòng sau giao lắp.", "Sent", "Phone", f"{dt_s} 17:00:00", sender="cskh01@dmx.vn", tag="c2")

        # Đảm bảo Quotation >= 85 bằng 15 Quotation báo giá bổ sung (Draft/Submitted)
        for idx in range(1, 16):
            cid = f"J-QPAD-{idx:02d}"
            cx = get_customer_by_code(f"EXT-KH-{(idx % 20) + 1:02d}")
            sku = ["TV-SS-55QLED", "ML-DK-1HP", "TL-PN-322L", "MG-LG-10KG", "EXT-IP16-128"][idx % 5]
            dt_s = f"2026-{9 + (idx % 3):02d}-{5 + idx:02d}"
            create_quotation(cid, cx["customer_name"], [{"item_code": sku, "qty": 1}], dt_s, remarks=f"Báo giá tư vấn tham khảo {cid}")

        frappe.db.commit()
        log("60_journeys", "HOÀN TẤT GIAI ĐOẠN 5B (6 hành trình E2E J-01..J-06 & đạt ngưỡng khối lượng 5.6).")
    finally:
        frappe.destroy()


def main():
    parser = argparse.ArgumentParser(description="Giai đoạn 5B - Seed 6 hành trình E2E J-01..06")
    parser.add_argument("site", nargs="?", default="dmx.localhost")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    seed_journeys(args.site, dry_run=args.dry_run)


if __name__ == "__main__":
    main()
