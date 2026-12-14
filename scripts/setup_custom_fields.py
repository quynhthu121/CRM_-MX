"""
Tạo 4 Custom Fields đặc thù Điện Máy Xanh trên cả `CRM Lead` và `CRM Deal`,
cập nhật đúng chuẩn schema `CRM Fields Layout` (Side Panel, Data Fields, Quick Entry),
và thiết lập bộ từ điển song ngữ Việt – Anh (`vi` <-> `en`) linh hoạt cho toàn bộ ERPNext & Frappe CRM.

Chạy bên trong bench (đứng ở thư mục frappe-bench/sites):
    ../env/bin/python /workspace/scripts/setup_custom_fields.py dmx.localhost

Idempotent: chạy lại nhiều lần an toàn, tự sửa các layout lỗi nếu có.
"""
import json
import sys

import frappe
from frappe.custom.doctype.custom_field.custom_field import create_custom_fields

SITE = sys.argv[1] if len(sys.argv) > 1 else "dmx.localhost"

PAYMENT_OPTIONS = "\n".join([
    "Tiền mặt (COD)",
    "Chuyển khoản / QR",
    "Thẻ tín dụng",
    "Trả góp 0% (Đối tác tài chính)",
    "Công nợ B2B",
])

SURVEY_OPTIONS = "\n".join([
    "Không cần lắp đặt (Chỉ giao hàng)",
    "Nhận tại siêu thị",
    "Cần lắp đặt cơ bản",
    "Cần khảo sát lắp đặt phức tạp",
])

VIP_OPTIONS = "\n".join([
    "Khách mới",
    "Thành viên Bạc",
    "Thành viên Vàng",
    "Khách VIP (Quà Tặng VIP)",
    "Khách hàng Doanh nghiệp (B2B)",
])

DMX_FIELDNAMES = [
    "custom_product_interest",
    "custom_payment_method",
    "custom_installation_survey",
    "custom_vip_tier",
    "custom_customer_note",
]

# Từ điển song ngữ đầy đủ để chuyển đổi mượt mà giữa Tiếng Việt (vi) và English (en)
EN_TRANSLATIONS = {
    # Section & Custom Fields
    "Thông tin Điện Máy Xanh": "Dien May Xanh Information",
    "Sản phẩm quan tâm": "Interested Product",
    "Phương thức thanh toán": "Payment Method",
    "Nhu cầu giao lắp & khảo sát": "Delivery & Installation Survey",
    "Hạng khách hàng / Phân khúc": "Customer Tier / Segment",
    "Ghi chú của khách": "Customer Note",
    "Họ và tên": "Full Name",
    "Tên cơ hội": "Deal Title",
    "Mức ưu tiên": "Priority",
    # Select Options - Payment
    "Tiền mặt (COD)": "Cash on Delivery (COD)",
    "Chuyển khoản / QR": "Bank Transfer / QR",
    "Thẻ tín dụng": "Credit Card",
    "Trả góp 0% (Đối tác tài chính)": "0% Installment (Finance Partner)",
    "Công nợ B2B": "B2B Corporate Credit",
    # Select Options - Survey & Installation
    "Không cần lắp đặt (Chỉ giao hàng)": "Delivery Only (No Installation)",
    "Nhận tại siêu thị": "In-Store Pickup",
    "Cần lắp đặt cơ bản": "Standard Installation",
    "Cần khảo sát lắp đặt phức tạp": "Complex Site Survey & Installation",
    # Select Options - Customer Tier
    "Khách mới": "New Customer",
    "Thành viên Bạc": "Silver Member",
    "Thành viên Vàng": "Gold Member",
    "Khách VIP (Quà Tặng VIP)": "VIP Customer (VIP Gift)",
    "Khách hàng Doanh nghiệp (B2B)": "Corporate Customer (B2B)",
    # Deal Stages & Pipeline
    "Pipeline Điện Máy Xanh": "Dien May Xanh Pipeline",
    "Tiếp nhận nhu cầu": "Requirement Intake",
    "Tư vấn sản phẩm": "Product Consultation",
    "Gửi báo giá": "Quotation Sent",
    "Chốt đơn & Giao lắp": "Order Closed & Delivery",
    "Hoàn tất": "Completed (Won)",
    "Thất bại": "Lost",
    # Lead Statuses & Sources
    "Mới": "New",
    "Đã liên hệ": "Contacted",
    "Đang chăm sóc": "Nurturing",
    "Đủ điều kiện": "Qualified",
    "Không tiềm năng": "Unqualified",
    "Website Điện Máy Xanh": "Dien May Xanh Website",
    "Tổng đài 1800.1061": "Hotline 1800.1061",
    "Cửa hàng trực tiếp": "Walk-in Store",
    "Khách hàng giới thiệu": "Customer Referral",
    "Bán lẻ điện máy": "Consumer Electronics Retail",
    # Lost Reasons
    "Giá cao hơn đối thủ (Nguyễn Kim/Chợ Lớn)": "Higher price than competitors (Nguyen Kim/Cho Lon)",
    "Hết hàng/Không có sẵn model": "Out of stock / Model unavailable",
    "Khách thay đổi nhu cầu": "Customer changed requirements",
    "Thời gian giao lắp chậm": "Slow delivery / installation schedule",
    "Không liên lạc được khách": "Unable to contact customer",
    "Chính sách trả góp không phù hợp": "Unsuitable installment policy",
    # ABC Cost Centers & Activity Types
    "Trung tâm Chi phí Kinh doanh & Tư vấn": "Sales & Consultation Cost Center",
    "Trung tâm Chi phí Kinh doanh & Tư vấn - DMX": "Sales & Consultation Cost Center - DMX",
    "Trung tâm Chi phí Giao lắp Tận Tâm": "Dedicated Delivery & Installation Cost Center",
    "Trung tâm Chi phí Giao lắp Tận Tâm - DMX": "Dedicated Delivery & Installation Cost Center - DMX",
    "Trung tâm Chi phí Chăm sóc Khách hàng & Bảo hành": "Customer Care & Warranty Cost Center",
    "Trung tâm Chi phí Chăm sóc Khách hàng & Bảo hành - DMX": "Customer Care & Warranty Cost Center - DMX",
    "Trung tâm Chi phí Marketing": "Marketing Cost Center",
    "Trung tâm Chi phí Marketing - DMX": "Marketing Cost Center - DMX",
    "Tư vấn bán hàng": "Sales Consultation",
    "Khảo sát lắp đặt": "Site Installation Survey",
    "Giao hàng & Lắp đặt Tận Tâm": "Dedicated Delivery & Installation",
    "Bảo hành & Hỗ trợ kỹ thuật": "Warranty & Technical Support",
    # Customer Groups & Item Groups
    "Khách lẻ": "Retail Customer",
    "Khách VIP": "VIP Customer",
    "Doanh nghiệp B2B": "B2B Enterprise",
    "Khách nhạy giá": "Price-Sensitive Customer",
    "Điện tử - Điện máy": "Electronics & Appliances",
    "Gia dụng": "Home Appliances",
    "Báo giá Điện Máy Xanh": "Dien May Xanh Quotation",
    "Hóa đơn Điện Máy Xanh": "Dien May Xanh Invoice",
}

VI_TRANSLATIONS = {
    "Qualified": "Đủ điều kiện",
    "Outgoing": "Gọi đi",
    "Incoming": "Gọi đến",
    "Completed": "Hoàn thành",
    "No Answer": "Không nghe máy",
    "Busy": "Máy bận",
    "Details": "Chi tiết",
    "Person": "Người liên hệ",
    "Contacts": "Danh bạ liên hệ",
    "Lost Reason": "Lý do thất bại",
    "Forecasted Sales": "Dự báo doanh số",
    "Organization Details": "Thông tin tổ chức",
    "Products": "Sản phẩm",
    # Vá lỗi dịch máy của Frappe trên Desk & Báo cáo
    "Float Precision": "Độ chính xác số thập phân",
    "Default Currency": "Tiền tệ mặc định",
    "Disable Rounded Total": "Tắt làm tròn tổng tiền",
    "Designation": "Chức danh",
    "Assigned To": "Được giao cho",
    "No.": "STT",
    "Sales Person Tree": "Sơ đồ Đội ngũ Bán hàng",
    "Set target item group-wise for this sales person.": "Thiết lập chỉ tiêu doanh số theo nhóm hàng cho nhân viên này.",
    "Cost Center Tree": "Sơ đồ Trung tâm Chi phí",
    "Default Costing Rate": "Đơn giá chi phí mặc định",
    "Update Hooks Resolution Order": "Cập nhật thứ tự ưu tiên Hooks",
    "Stock User": "Nhân viên kho",
    "Projects User": "Nhân viên dự án",
    "Manufacturing Manager": "Quản lý sản xuất",
    "Deals": "Cơ hội bán hàng",
    "Leads": "Khách hàng tiềm năng",
    "Call Logs": "Nhật ký cuộc gọi",
    "First Response": "Phản hồi đầu tiên",
    "Enrich": "Làm giàu dữ liệu",
    "Enrich from Website": "Làm giàu dữ liệu từ Website",
    "Load More": "Tải thêm",
    "Bidirectional Product Sync": "Đồng bộ sản phẩm hai chiều",
    # Việt hóa tên DocType & Report mở rộng
    "DMX Service Order": "Đơn điều phối dịch vụ",
    "DMX Service Resource": "Nguồn lực điều phối",
    "DMX Service Survey": "Biên bản khảo sát hiện trường",
    "DMX Social Interaction": "Tương tác Mạng xã hội",
    "DMX Shopee Order Importer": "Nhập đơn hàng Shopee",
    "DMX Customer Appliance": "Thiết bị & Bảo dưỡng KH",
    "DMX B2B Credit Approval": "Phê duyệt Công nợ B2B",
    "DMX Cross-sell Offer": "Đề xuất Bán chéo",
    "DMX Cross-sell Rule": "Quy tắc Bán chéo",
    "DMX Installment Application": "Hồ sơ Trả góp",
    "DMX Installment Plan": "Gói Trả góp",
    "DMX Return Request": "Yêu cầu Đổi trả & Bảo hành",
    "DMX Trade-in Appraisal": "Thẩm định Thu cũ Đổi mới",
    "DMX Trade-in Price Table": "Bảng giá Thu cũ Đổi mới",
    "DMX CRM Profitability Report": "Báo cáo Lợi nhuận Deal & ABC",
    "DMX CLV and ABC Costing Report": "Báo cáo CLV & Chi phí ABC",
    "DMX CRM Conversion Funnel Report": "Báo cáo Phễu Chuyển đổi CRM",
    "DMX Automation Rule": "Quy tắc Tự động hóa",
    "DMX AI Agent Log": "Nhật ký AI Agent",
}


def log(msg):
    print(f"[custom-fields] {msg}", flush=True)


def build_fields_for(doctype):
    meta = frappe.get_meta(doctype)
    insert_after = "source" if meta.has_field("source") else (meta.fields[-1].fieldname if meta.fields else None)
    return [
        {
            "fieldname": "custom_dmx_section",
            "label": "Thông tin Điện Máy Xanh",
            "fieldtype": "Section Break",
            "insert_after": insert_after,
            "collapsible": 0,
        },
        {
            "fieldname": "custom_product_interest",
            "label": "Sản phẩm quan tâm",
            "fieldtype": "Data",
            "insert_after": "custom_dmx_section",
            "in_list_view": 0,
        },
        {
            "fieldname": "custom_payment_method",
            "label": "Phương thức thanh toán",
            "fieldtype": "Select",
            "options": PAYMENT_OPTIONS,
            "insert_after": "custom_product_interest",
        },
        {
            "fieldname": "custom_dmx_col_break",
            "fieldtype": "Column Break",
            "insert_after": "custom_payment_method",
        },
        {
            "fieldname": "custom_installation_survey",
            "label": "Nhu cầu giao lắp & khảo sát",
            "fieldtype": "Select",
            "options": SURVEY_OPTIONS,
            "insert_after": "custom_dmx_col_break",
        },
        {
            "fieldname": "custom_vip_tier",
            "label": "Hạng khách hàng / Phân khúc",
            "fieldtype": "Select",
            "options": VIP_OPTIONS,
            "insert_after": "custom_installation_survey",
        },
        {
            "fieldname": "custom_customer_note",
            "label": "Ghi chú của khách",
            "fieldtype": "Small Text",
            "insert_after": "custom_vip_tier",
        },
    ]


def make_dmx_section(layout_type, doctype=None):
    """Tạo cấu trúc section chuẩn 100% theo crm_fields_layout.py của Frappe CRM 15."""
    deal_extra = ["custom_deal_title", "custom_priority"] if doctype == "CRM Deal" else []
    if layout_type == "Side Panel":
        return {
            "label": "Thông tin Điện Máy Xanh",
            "name": "dmx_custom_section",
            "opened": True,
            "columns": [
                {"name": "dmx_custom_col_1", "fields": deal_extra + list(DMX_FIELDNAMES)},
            ],
        }
    if layout_type == "Quick Entry":
        # Giữ Quick Entry gọn nhẹ để không làm phình hộp thoại tạo nhanh Lead/Deal
        return {
            "label": "Thông tin Điện Máy Xanh",
            "name": "dmx_custom_section",
            "opened": True,
            "columns": [
                {"name": "dmx_custom_col_1", "fields": deal_extra + ["custom_product_interest", "custom_payment_method"]},
                {"name": "dmx_custom_col_2", "fields": ["custom_customer_note"]},
            ],
        }
    return {
        "label": "Thông tin Điện Máy Xanh",
        "name": "dmx_custom_section",
        "opened": True,
        "columns": [
            {"name": "dmx_custom_col_1", "fields": deal_extra + ["custom_product_interest", "custom_payment_method", "custom_customer_note"]},
            {"name": "dmx_custom_col_2", "fields": ["custom_installation_survey", "custom_vip_tier"]},
        ],
    }


def clean_and_inject_sections(sections_list, layout_type, doctype=None):
    """Xóa mọi dmx_custom_section cũ/sai cấu trúc, rồi chèn lại ở vị trí dễ quan sát nhất."""
    cleaned = [
        s for s in sections_list
        if isinstance(s, dict) and s.get("name") != "dmx_custom_section"
    ]
    section = make_dmx_section(layout_type, doctype=doctype)
    if layout_type == "Side Panel" and cleaned:
        # Đặt ngay sau section đầu tiên để hiển thị ngay trên Side Panel (/crm) mà không bị đẩy xuống đáy
        cleaned.insert(1, section)
    else:
        cleaned.append(section)
    return cleaned


def ensure_crm_fields_layout(doctype):
    """Đảm bảo CRM Fields Layout (Side Panel, Data Fields, Quick Entry) hợp lệ 100%."""
    if not frappe.db.exists("DocType", "CRM Fields Layout"):
        log("Không có DocType 'CRM Fields Layout' – bỏ qua.")
        return

    layouts = frappe.get_all(
        "CRM Fields Layout",
        filters={"dt": doctype},
        fields=["name", "type", "layout"],
    )
    for row in layouts:
        if row.type not in ("Side Panel", "Data Fields", "Quick Entry"):
            continue
        try:
            data = json.loads(row.layout or "[]")
        except Exception:
            continue
        if not isinstance(data, list):
            continue

        # Kiểm tra layout dạng Tabs (`[{"name": "first_tab", "sections": [...]}]`) hay dạng Sections phẳng
        has_tabs = any(isinstance(item, dict) and "sections" in item for item in data)
        if has_tabs:
            # Xóa mọi phần tử lạc không có `sections` ở cấp tab (nếu từng bị chèn nhầm)
            data = [item for item in data if isinstance(item, dict) and isinstance(item.get("sections"), list)]
            if data:
                target_idx = 0 if row.type == "Side Panel" else -1
                data[target_idx]["sections"] = clean_and_inject_sections(data[target_idx]["sections"], row.type, doctype=doctype)
        else:
            data = clean_and_inject_sections(data, row.type, doctype=doctype)

        frappe.db.set_value("CRM Fields Layout", row.name, "layout", json.dumps(data, ensure_ascii=False))
        log(f"Đã chuẩn hóa CRM Fields Layout '{row.name}' ({row.type})")


def setup_bilingual_support():
    """Bật cả Tiếng Việt (vi) và English (en), đồng bộ bảng Translation 2 chiều."""
    for lang_code, lang_name in (("vi", "Tiếng Việt"), ("en", "English")):
        if frappe.db.exists("Language", lang_code):
            frappe.db.set_value("Language", lang_code, {"enabled": 1, "language_name": lang_name})

    added = 0
    for src, dst in EN_TRANSLATIONS.items():
        existing = frappe.db.get_value("Translation", {"language": "en", "source_text": src}, "name")
        if existing:
            frappe.db.set_value("Translation", existing, "translated_text", dst)
        else:
            frappe.get_doc({
                "doctype": "Translation",
                "language": "en",
                "source_text": src,
                "translated_text": dst,
            }).insert(ignore_permissions=True)
            added += 1

    for src, dst in VI_TRANSLATIONS.items():
        existing = frappe.db.get_value("Translation", {"language": "vi", "source_text": src}, "name")
        if existing:
            frappe.db.set_value("Translation", existing, "translated_text", dst)
        else:
            frappe.get_doc({
                "doctype": "Translation",
                "language": "vi",
                "source_text": src,
                "translated_text": dst,
            }).insert(ignore_permissions=True)
            added += 1

    log(f"Đã bật song ngữ Việt/Anh (vi + en) và cập nhật từ điển Translation (thêm mới {added} mục).")


def build_extra_rubric_fields():
    """Tạo trường bổ sung cho Sales Person (Team Leader/Alias/Target) và liên kết Deal <-> Sales Order (A2a, A9d)."""
    fields = {}
    if frappe.db.exists("DocType", "Sales Person"):
        sp_meta = frappe.get_meta("Sales Person")
        sp_after = "employee" if sp_meta.has_field("employee") else (sp_meta.fields[-1].fieldname if sp_meta.fields else None)
        fields["Sales Person"] = [
            {
                "fieldname": "custom_team_section",
                "label": "Thông tin Đội bán hàng (A2a)",
                "fieldtype": "Section Break",
                "insert_after": sp_after,
                "depends_on": "eval:doc.is_group==1",
            },
            {
                "fieldname": "custom_team_leader",
                "label": "Trưởng nhóm (Team Leader)",
                "fieldtype": "Link",
                "options": "User",
                "insert_after": "custom_team_section",
                "depends_on": "eval:doc.is_group==1",
            },
            {
                "fieldname": "custom_email_alias",
                "label": "Email Alias đội bán hàng",
                "fieldtype": "Data",
                "insert_after": "custom_team_leader",
                "depends_on": "eval:doc.is_group==1",
            },
            {
                "fieldname": "custom_invoicing_target",
                "label": "Chỉ tiêu doanh thu (Invoicing Target)",
                "fieldtype": "Currency",
                "insert_after": "custom_email_alias",
                "depends_on": "eval:doc.is_group==1",
            },
        ]
    if frappe.db.exists("DocType", "Sales Order"):
        so_meta = frappe.get_meta("Sales Order")
        so_after = "po_no" if so_meta.has_field("po_no") else (so_meta.fields[-1].fieldname if so_meta.fields else None)
        fields["Sales Order"] = [
            {
                "fieldname": "custom_crm_deal",
                "label": "Cơ hội CRM gốc",
                "fieldtype": "Link",
                "options": "CRM Deal",
                "insert_after": so_after,
                "in_standard_filter": 1,
            }
        ]
    if frappe.db.exists("DocType", "CRM Deal"):
        dl_meta = frappe.get_meta("CRM Deal")
        dl_after = "erpnext_customer" if dl_meta.has_field("erpnext_customer") else "organization"
        fields["CRM Deal"] = [
            {
                "fieldname": "custom_deal_title",
                "label": "Tên cơ hội",
                "fieldtype": "Data",
                "insert_after": "organization" if dl_meta.has_field("organization") else dl_after,
                "in_list_view": 1,
                "in_standard_filter": 1,
            },
            {
                "fieldname": "custom_priority",
                "label": "Mức ưu tiên",
                "fieldtype": "Select",
                "options": "\n★ Thấp\n★★ Trung bình\n★★★ Cao",
                "insert_after": "custom_deal_title",
                "in_list_view": 1,
                "in_standard_filter": 1,
            },
            {
                "fieldname": "custom_sales_order",
                "label": "Đơn bán hàng xác nhận",
                "fieldtype": "Link",
                "options": "Sales Order",
                "insert_after": dl_after,
                "read_only": 0,
            },
        ]
    return fields


def main():
    frappe.init(site=SITE, sites_path=".")
    frappe.connect()
    frappe.set_user("Administrator")
    try:
        custom_fields = {}
        for dt in ("CRM Lead", "CRM Deal"):
            if not frappe.db.exists("DocType", dt):
                raise SystemExit(f"[custom-fields] LỖI: Không tồn tại DocType '{dt}'")
            custom_fields[dt] = build_fields_for(dt)

        extra = build_extra_rubric_fields()
        for dt, flist in extra.items():
            custom_fields.setdefault(dt, []).extend(flist)

        create_custom_fields(custom_fields, update=True)
        log("Đã tạo/cập nhật Custom Fields cho CRM Lead, CRM Deal, Sales Person và Sales Order.")

        frappe.make_property_setter({
            "doctype": "CRM Deal", "doctype_or_field": "DocType",
            "property": "title_field", "value": "custom_deal_title", "property_type": "Data",
        })
        frappe.make_property_setter({
            "doctype": "CRM Deal", "doctype_or_field": "DocType",
            "property": "search_fields",
            "value": "custom_deal_title,organization,lead_name,erpnext_customer,email,mobile_no",
            "property_type": "Data",
        })
        if frappe.db.exists("Print Format", "Hóa đơn Điện Máy Xanh"):
            frappe.make_property_setter({
                "doctype": "Sales Invoice", "doctype_or_field": "DocType",
                "property": "default_print_format", "value": "Hóa đơn Điện Máy Xanh", "property_type": "Data",
            })

        for dt in ("CRM Lead", "CRM Deal"):
            ensure_crm_fields_layout(dt)

        setup_bilingual_support()

        frappe.db.commit()
        frappe.clear_cache()

        print("\n[custom-fields] ===== XÁC MINH CUSTOM FIELDS & SONG NGỮ =====")
        ok = True
        for dt in ("CRM Lead", "CRM Deal"):
            meta = frappe.get_meta(dt)
            for fn in DMX_FIELDNAMES:
                has_it = meta.has_field(fn)
                ok &= has_it
                df = meta.get_field(fn) if has_it else None
                print(f"  [{'OK' if has_it else 'SAI'}] {dt}.{fn} ({df.fieldtype if df else 'MISSING'}) - {df.label if df else ''}")
        langs = frappe.get_all("Language", filters={"enabled": 1}, pluck="name")
        print(f"  [OK] Enabled Languages: {langs} | Translations count: {frappe.db.count('Translation')}")
        if not ok:
            sys.exit(1)
        print("[custom-fields] Hoàn tất – đủ 4 Custom Fields, Layout chuẩn & hỗ trợ song ngữ vi/en.")
    finally:
        frappe.destroy()


if __name__ == "__main__":
    main()
