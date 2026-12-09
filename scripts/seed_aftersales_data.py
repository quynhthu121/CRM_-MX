"""
Seed dữ liệu mẫu cho quy trình Tiếp nhận Khiếu nại, Bảo hành & Đổi trả (A4.3.2 / A4.4 - Thạch Thanh Thủy).
Idempotent: chạy lại nhiều lần không tạo trùng.

    cd ~/frappe-bench/sites && ../env/bin/python /workspace/scripts/seed_aftersales_data.py dmx.localhost
"""
import os
import sys

import frappe
from frappe.utils import add_days, nowdate

SITE = sys.argv[1] if len(sys.argv) > 1 else "dmx.localhost"

ISSUES = [
    ("[DMX-KN01] Máy lạnh Daikin kêu to sau lắp đặt", "Lỗi lắp đặt", "High", "Open", "24521415@gm.uit.edu.vn",
     "Khách phản ánh dàn nóng rung mạnh khi chạy ban đêm, cần kỹ thuật Tận Tâm kiểm tra lại chân đế."),
    ("[DMX-KN02] Giao nhầm model tủ lạnh Panasonic 322L sang 255L", "Giao sai mẫu", "High", "Replied", "24521756@gm.uit.edu.vn",
     "Khách đặt TL-PN-322L nhưng kho giao nhầm mẫu dung tích nhỏ hơn, yêu cầu đổi trả ngay trong ngày."),
    ("[DMX-KN03] Nồi chiên không dầu Philips báo lỗi nguồn E1", "Lỗi sản phẩm", "Medium", "Open", "cskh02@dmx.vn",
     "Khách mới mua 5 ngày, thuộc diện đổi mới 30 ngày nếu lỗi nhà sản xuất."),
    ("[DMX-KN04] Máy giặt LG không xả nước sau khi lắp", "Lỗi lắp đặt", "High", "Resolved", "24521756@gm.uit.edu.vn",
     "Kỹ thuật đã kiểm tra ống thoát nước bị gập, xử lý xong và khách xác nhận hoạt động bình thường."),
    ("[DMX-KN05] Yêu cầu đổi trả Tivi QLED 55 inch bị hở sáng góc màn hình", "Lỗi sản phẩm", "High", "Open", "24521756@gm.uit.edu.vn",
     "Đã tiếp nhận ảnh chụp hiện trạng, chuyển đội bảo hành thẩm định đổi mới trong 48h theo SLA."),
    ("[DMX-KN06] Giao thiếu bộ phụ kiện ống đồng đi kèm máy lạnh", "Giao sai mẫu", "Medium", "Closed", "24521415@gm.uit.edu.vn",
     "Đã giao bổ sung đầy đủ vật tư tiêu chuẩn trong ngày, khách hài lòng."),
]

WARRANTIES = [
    ("ML-DK-1HP", "SN-DK-2026-8801", "Open", "Máy lạnh Daikin không lạnh sâu sau 3 tháng sử dụng, cần kiểm tra gas và bo mạch."),
    ("TL-PN-322L", "SN-PN-2026-5520", "Work In Progress", "Ngăn đông tủ lạnh Panasonic đóng tuyết bất thường, đã cử trạm bảo hành đến nhà."),
    ("MG-LG-10KG", "SN-LG-2026-3319", "Closed", "Bảo dưỡng định kỳ & thay van cấp nước máy giặt LG miễn phí trong hạn bảo hành 24 tháng."),
    ("MLN-KR-10LOI", "SN-KR-2026-7104", "Open", "Máy lọc nước Karofi báo thay lõi RO số 4 và kiểm tra rò rỉ cút nối."),
    ("TV-SS-55QLED", "SN-SS-2026-9042", "Work In Progress", "Kiểm tra điều khiển giọng nói Tivi Samsung QLED 55 inch không kết nối Bluetooth."),
]


def main():
    os.chdir("/home/frappe/frappe-bench/sites")
    frappe.init(site=SITE)
    frappe.connect()
    frappe.set_user("Administrator")
    try:
        customers = frappe.get_all("Customer", pluck="name", limit=15)
        if not customers:
            raise RuntimeError("Không tìm thấy Customer nào để gắn Issue/Warranty Claim.")

        added_issues = 0
        for idx, (subj, itype, prio, st, owner, desc) in enumerate(ISSUES):
            if frappe.db.exists("Issue", {"subject": subj}):
                continue
            cust = customers[idx % len(customers)]
            doc = frappe.get_doc({
                "doctype": "Issue",
                "subject": subj,
                "customer": cust,
                "issue_type": itype,
                "priority": prio,
                "status": st,
                "raised_by": owner,
                "description": f"<p>{desc}</p>",
                "opening_date": add_days(nowdate(), -(idx + 1)),
            })
            doc.insert(ignore_permissions=True)
            # Giữ owner (Created by) = Administrator để không làm lẫn dữ liệu cá nhân C6 của sinh viên
            added_issues += 1

        added_wc = 0
        for idx, (item_code, serial, st, complaint) in enumerate(WARRANTIES):
            if frappe.db.exists("Warranty Claim", {"complaint": ["like", f"%{serial}%"]}):
                continue
            if not frappe.db.exists("Item", item_code):
                continue
            cust = customers[(idx + 3) % len(customers)]
            item_name = frappe.db.get_value("Item", item_code, "item_name")
            doc = frappe.get_doc({
                "doctype": "Warranty Claim",
                "customer": cust,
                "item_code": item_code,
                "item_name": item_name,
                "status": st,
                "complaint_date": add_days(nowdate(), -(idx + 2)),
                "complaint": f"[{serial}] {complaint}",
                "warranty_amc_status": "Under Warranty",
                "resolved_by": "24521756@gm.uit.edu.vn",
            })
            doc.insert(ignore_permissions=True)
            added_wc += 1

        frappe.db.commit()
        print(f"[AfterSales] Added {added_issues} Issue (total={frappe.db.count('Issue')}), "
              f"{added_wc} Warranty Claim (total={frappe.db.count('Warranty Claim')})")
    finally:
        frappe.destroy()


if __name__ == "__main__":
    main()
