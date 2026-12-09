"""
Phần 2 - Làm sạch & Đồng bộ hóa dữ liệu (Master Data + Transactional Data - A4.2.2 & A4.5).
Idempotent: chạy lại nhiều lần không tạo trùng, chuẩn hóa 100% trường bắt buộc, rải 6 tháng liên tiếp,
tính tự động chi phí ABC / CAC / CLV / Lợi nhuận ròng và xuất CSV đồng bộ sang WooCommerce.

Chạy trong container:
    cd ~/frappe-bench/sites && ../env/bin/python /workspace/scripts/seed_part2_data.py dmx.localhost
"""
import csv
import os
import random
import sys
from datetime import datetime, timedelta

import frappe
from frappe.custom.doctype.custom_field.custom_field import create_custom_fields

SITE = sys.argv[1] if len(sys.argv) > 1 else "dmx.localhost"
REPO = os.environ.get("REPO_DIR", os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

RNG = random.Random(20261130)

# Bản ghi của dataset mở rộng / B2B / cá nhân không bị làm sạch ghi đè (chỉ chuẩn hóa dữ liệu gốc)
PROTECTED_NAMES = {"CRM-DEAL-2026-00028"}
PHOTO_SKUS = ["TV-SS-55QLED", "ML-DK-1HP", "ML-PN-15HP", "TL-PN-322L", "MG-LG-10KG",
              "MLN-KR-10LOI", "NCKD-PL-6L2", "NCD-SH-1L8", "LVS-SS-23L"]  # SKU đã có ảnh thật trong theme WooCommerce


def is_protected(doctype, row):
    if row.get("name") in PROTECTED_NAMES:
        return True
    if frappe.get_meta(doctype).has_field("dmx_seed_batch") and frappe.db.get_value(doctype, row.get("name"), "dmx_seed_batch"):
        return True
    return str(row.get("custom_product_interest") or "").startswith("Dự án nâng cấp")

# Phân bổ nhân viên -> Sales Team
OWNER_TEAM = {
    "sales01@dmx.vn": "Đội Kinh doanh Online",
    "sales02@dmx.vn": "Đội Kinh doanh Online",
    "sales03@dmx.vn": "Đội Kinh doanh Cửa hàng",
    "sales04@dmx.vn": "Đội Kinh doanh Cửa hàng",
    "24521756@gm.uit.edu.vn": "Đội Kinh doanh Online",
    "24521415@gm.uit.edu.vn": "Đội Kinh doanh Online",
    "24521724@gm.uit.edu.vn": "Đội Kinh doanh Cửa hàng",
    "24520449@gm.uit.edu.vn": "Đội Kinh doanh Cửa hàng",
    "cskh02@dmx.vn": "Đội CSKH & Bảo hành",
}
ONLINE_OWNERS = ["sales01@dmx.vn", "sales02@dmx.vn", "24521756@gm.uit.edu.vn", "24521415@gm.uit.edu.vn"]
STORE_OWNERS = ["sales03@dmx.vn", "sales04@dmx.vn", "24521724@gm.uit.edu.vn", "24520449@gm.uit.edu.vn"]
ALL_SALES_OWNERS = [
    "sales01@dmx.vn", "sales02@dmx.vn", "sales03@dmx.vn", "sales04@dmx.vn",
    "24521756@gm.uit.edu.vn", "24521415@gm.uit.edu.vn",
    "24521724@gm.uit.edu.vn", "24520449@gm.uit.edu.vn", "cskh02@dmx.vn",
]

# Chuẩn hóa nguồn kênh về 6 nguồn chính (A4.2.1 & A4.8)
SOURCE_MAP = {
    "Facebook Fanpage": "Facebook",
    "Tổng đài 1800.1061": "Hotline DMX",
    "WooCommerce": "Website WooCommerce",
    "Website Điện Máy Xanh": "Lead Form WordPress",
    "Khách hàng giới thiệu": "Zalo OA",
    "Shopee": "Website WooCommerce",
    "Bảo dưỡng": "Hotline DMX",
}
STD_SOURCES = ["Website WooCommerce", "Lead Form WordPress", "Facebook", "Hotline DMX",
               "Cửa hàng trực tiếp", "Zalo OA"]
ONLINE_SOURCES = {"Website WooCommerce", "Lead Form WordPress", "Facebook", "Zalo OA"}

# Chi phí Marketing / CAC bình quân theo nguồn (VNĐ)
SOURCE_CAC = {
    "Facebook": 340_000,
    "Website WooCommerce": 220_000,
    "Lead Form WordPress": 180_000,
    "Hotline DMX": 140_000,
    "Zalo OA": 120_000,
    "Cửa hàng trực tiếp": 95_000,
}

TERRITORIES = ["Miền Nam", "Miền Bắc", "Miền Trung"]
TERR_MAP = {"TP. Hồ Chí Minh": "Miền Nam", "Hà Nội": "Miền Bắc", "Đà Nẵng": "Miền Trung"}

LOST_REASONS = ["Giá cao hơn đối thủ", "Hết hàng/Giao chậm", "Khách đổi ý",
                "Không liên lạc được", "Chọn thương hiệu khác"]

PHONE_PREFIXES = ["090", "091", "093", "098", "035", "038", "070", "083", "086"]

# 6 tháng liên tiếp gần nhất (2026-06 -> 2026-11) với trọng số tăng trưởng tự nhiên
MONTHS_6 = [
    (2026, 6, 12),
    (2026, 7, 15),
    (2026, 8, 17),
    (2026, 9, 19),
    (2026, 10, 22),
    (2026, 11, 28),
]


def log(msg):
    print(f"[P2] {msg}", flush=True)


def make_vn_phone(idx):
    p = PHONE_PREFIXES[idx % len(PHONE_PREFIXES)]
    return f"{p}{1000000 + (idx * 7919) % 8999999}"


def pick_month_dt(idx, total):
    """Phân bổ ngày tạo tự nhiên trên 6 tháng liên tiếp (2026-06 đến 2026-11)."""
    weights = [m[2] for m in MONTHS_6]
    s = sum(weights)
    pos = (idx / max(total, 1)) * s
    acc = 0
    y, m = 2026, 11
    for yr, mo, w in MONTHS_6:
        acc += w
        if pos <= acc:
            y, m = yr, mo
            break
    day = 1 + (idx * 7) % 27
    hour = 8 + (idx * 3) % 12
    minute = (idx * 17) % 60
    return datetime(y, m, day, hour, minute, 0)


# ---------------------------------------------------------------- 1. Custom Fields A4.5 (ABC / CLV / Sales Team)
def setup_abc_custom_fields():
    log("Tạo Custom Fields ABC / CLV / Sales Team trên CRM Lead & CRM Deal")
    fields = [
        {"fieldname": "custom_sales_team", "label": "Đội Kinh doanh (Sales Team)", "fieldtype": "Data",
         "insert_after": "source", "in_list_view": 0, "read_only": 0},
        {"fieldname": "custom_dmx_abc_section", "label": "Quản trị Chi phí ABC & CLV (DMX)",
         "fieldtype": "Section Break", "insert_after": "custom_vip_tier", "collapsible": 0},
        {"fieldname": "custom_marketing_cost", "label": "Chi phí Marketing / CAC (VNĐ)",
         "fieldtype": "Currency", "insert_after": "custom_dmx_abc_section"},
        {"fieldname": "custom_sales_consult_cost", "label": "Chi phí Tư vấn & Cuộc gọi Sales (VNĐ)",
         "fieldtype": "Currency", "insert_after": "custom_marketing_cost"},
        {"fieldname": "custom_install_warranty_cost", "label": "Chi phí Giao lắp & Bảo hành (VNĐ)",
         "fieldtype": "Currency", "insert_after": "custom_sales_consult_cost"},
        {"fieldname": "custom_abc_col_break", "fieldtype": "Column Break",
         "insert_after": "custom_install_warranty_cost"},
        {"fieldname": "custom_total_abc_cost", "label": "Tổng chi phí ABC (VNĐ)",
         "fieldtype": "Currency", "insert_after": "custom_abc_col_break", "read_only": 1},
        {"fieldname": "custom_estimated_clv", "label": "Giá trị vòng đời KH - CLV (VNĐ)",
         "fieldtype": "Currency", "insert_after": "custom_total_abc_cost"},
        {"fieldname": "custom_net_profit", "label": "Lợi nhuận ròng ước tính (VNĐ)",
         "fieldtype": "Currency", "insert_after": "custom_estimated_clv", "read_only": 1},
    ]
    create_custom_fields({"CRM Lead": fields, "CRM Deal": fields}, update=True)


# ---------------------------------------------------------------- 2. Đồng bộ CRM Sales Hierarchy
def sync_sales_hierarchy():
    log("Cập nhật CRM Sales Hierarchy cho toàn bộ nhân sự @dmx.vn")
    if not frappe.db.exists("DocType", "CRM Sales Hierarchy"):
        return
    # Đảm bảo manager.sales là group để nhân viên report lên
    mgr = frappe.db.get_value("CRM Sales Hierarchy", {"user": "manager.sales@dmx.vn"}, "name")
    if mgr:
        frappe.db.set_value("CRM Sales Hierarchy", mgr, "is_group", 1)
    for email in ["sales01@dmx.vn", "sales02@dmx.vn", "sales03@dmx.vn", "sales04@dmx.vn", "cskh02@dmx.vn"]:
        if frappe.db.exists("CRM Sales Hierarchy", {"user": email}):
            continue
        full = frappe.db.get_value("User", email, "full_name") or email
        doc = frappe.get_doc({
            "doctype": "CRM Sales Hierarchy",
            "user": email,
            "full_name": full,
            "reports_to": mgr,
            "is_group": 0,
        })
        doc.insert(ignore_permissions=True)


# ---------------------------------------------------------------- 3. Chuẩn hóa Item (Giá bán + Giá vốn COGS) & Xuất CSV WooCommerce
def standardize_items_and_export_woo():
    log("Chuẩn hóa valuation_rate (COGS) cho toàn bộ Item & xuất CSV WooCommerce")
    if frappe.db.exists("Item", "LVS-001"):
        sr = frappe.db.get_value("Item", "LVS-001", "standard_rate") or 0
        if sr <= 0:
            frappe.db.set_value("Item", "LVS-001", {
                "item_name": "Lò vi sóng Sharp 20 lít R-205VN(S)",
                "standard_rate": 1_890_000,
                "valuation_rate": 1_360_000,
            })

    items = frappe.get_all("Item", filters={"disabled": 0},
                           fields=["name", "item_code", "item_name", "item_group", "standard_rate", "valuation_rate"])
    updated = 0
    for it in items:
        sr = float(it.standard_rate or 0)
        if sr <= 0:
            sr = 2_490_000.0
        ratio = 0.50 if str(it.item_code).startswith("DV-") else (0.74 if it.item_group == "Điện tử - Điện máy" else 0.70)
        vr = round((sr * ratio) / 10_000) * 10_000
        if float(it.valuation_rate or 0) <= 0 or float(it.standard_rate or 0) <= 0:
            frappe.db.set_value("Item", it.name, {"standard_rate": sr, "valuation_rate": vr})
            updated += 1

    # Xuất 20 sản phẩm tiêu biểu (không tính dịch vụ) sang CSV chuẩn WooCommerce Product Importer
    item_fields = ["item_code", "item_name", "item_group", "standard_rate", "valuation_rate", "description"]
    photo_items = frappe.get_all("Item", filters={"disabled": 0, "item_code": ["in", PHOTO_SKUS]}, fields=item_fields)
    photo_items.sort(key=lambda r: PHOTO_SKUS.index(r.item_code))
    others = frappe.get_all(
        "Item",
        filters={"disabled": 0, "item_code": ["not in", PHOTO_SKUS + ["DV-LAPDAT"]]},
        fields=item_fields,
        order_by="standard_rate desc",
        limit=20,
    )
    others = [r for r in others if not str(r.item_code).startswith("DV-")]
    core_items = (photo_items + others)[:20]
    out_csv = os.path.join(REPO, "wordpress", "woocommerce_dmx_products.csv")
    with open(out_csv, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(["Type", "SKU", "Name", "Published", "Is featured?", "Visibility in catalog",
                    "Short description", "Regular price", "Categories", "In stock?", "Stock", "Meta: _dmx_cogs_vnd"])
        for it in core_items:
            w.writerow([
                "simple", it.item_code, it.item_name, 1, 1, "visible",
                f"Sản phẩm chính hãng Điện Máy Xanh - Bảo hành 24 tháng - Miễn phí lắp đặt",
                int(it.standard_rate), it.item_group, 1, 50, int(it.valuation_rate),
            ])
    log(f"Đã cập nhật COGS cho {updated} Item và xuất {len(core_items)} SKU -> wordpress/woocommerce_dmx_products.csv")
    return [int(it.standard_rate) for it in core_items]


# ---------------------------------------------------------------- 4. Làm sạch & Rải 6 tháng cho CRM Lead + CRM Deal
def clean_leads_and_deals(price_pool):
    log("Làm sạch & rải ngày 6 tháng cho CRM Lead, CRM Deal, Organization, Contact")
    lead_sla = "SLA Phản hồi Lead đầu tiên - DMX (30 phút)"
    deal_sla = "SLA Phản hồi Deal đầu tiên - DMX (2 giờ)"

    # 4a. CRM Lead
    leads = frappe.get_all(
        "CRM Lead",
        fields=["name", "first_name", "lead_name", "mobile_no", "email", "source", "territory",
                "lead_owner", "annual_revenue", "status"],
        order_by="name asc",
    )
    for idx, ld in enumerate(leads):
        if is_protected("CRM Lead", {"name": ld.name}):
            continue
        src = SOURCE_MAP.get(ld.source, ld.source)
        if src not in STD_SOURCES:
            src = STD_SOURCES[idx % len(STD_SOURCES)]
        terr = TERR_MAP.get(ld.territory, ld.territory)
        if terr not in TERRITORIES:
            terr = TERRITORIES[idx % len(TERRITORIES)]
        owner = ONLINE_OWNERS[idx % len(ONLINE_OWNERS)] if src in ONLINE_SOURCES else STORE_OWNERS[idx % len(STORE_OWNERS)]
        team = OWNER_TEAM[owner]
        mobile = ld.mobile_no if (ld.mobile_no and len(str(ld.mobile_no).strip()) >= 10) else make_vn_phone(idx + 10)
        email = ld.email if (ld.email and "@" in ld.email) else f"khachhang.l{idx+1:03d}@example.com"
        rev = float(ld.annual_revenue or 0)
        if rev <= 0:
            rev = float(price_pool[idx % len(price_pool)])

        # Chi phí ABC & CLV
        mkt_cost = SOURCE_CAC.get(src, 150_000)
        consult_cost = 80_000 * (1 + (idx % 3))  # 1-3h tư vấn @ 80k/h
        install_cost = 180_000 if ld.status in ("Qualified", "Đang chăm sóc") else 0
        total_abc = mkt_cost + consult_cost + install_cost
        est_clv = round((rev * 1.35) / 10_000) * 10_000
        gross_margin = rev * 0.26
        net_profit = round(gross_margin - total_abc)

        dt = pick_month_dt(idx, len(leads))
        sla_ok = (idx % 10 != 9)  # 90% đạt SLA
        sla_status = "Fulfilled" if sla_ok else "Failed"
        resp_secs = 420 + (idx * 73) % 1200 if sla_ok else 2400 + (idx * 61) % 1800

        frappe.db.sql("""
            UPDATE `tabCRM Lead`
            SET source=%s, territory=%s, lead_owner=%s, custom_sales_team=%s,
                mobile_no=%s, email=%s, annual_revenue=%s,
                custom_marketing_cost=%s, custom_sales_consult_cost=%s,
                custom_install_warranty_cost=%s, custom_total_abc_cost=%s,
                custom_estimated_clv=%s, custom_net_profit=%s,
                sla=%s, sla_status=%s, first_response_time=%s,
                creation=%s
            WHERE name=%s
        """, (src, terr, owner, team, mobile, email, rev,
              mkt_cost, consult_cost, install_cost, total_abc, est_clv, net_profit,
              lead_sla, sla_status, resp_secs, dt.strftime("%Y-%m-%d %H:%M:%S"), ld.name))
    log(f"Đã chuẩn hóa {len(leads)} CRM Lead trên 6 tháng (2026-06 -> 2026-11)")

    # 4b. CRM Deal
    orgs = frappe.get_all("CRM Organization", pluck="name")
    deals = frappe.get_all(
        "CRM Deal",
        fields=["name", "organization", "source", "territory", "deal_owner",
                "annual_revenue", "deal_value", "status", "lost_reason", "mobile_no", "email"],
        order_by="name asc",
    )
    for idx, dl in enumerate(deals):
        if is_protected("CRM Deal", {"name": dl.name, "custom_product_interest": frappe.db.get_value("CRM Deal", dl.name, "custom_product_interest")}):
            continue
        src = SOURCE_MAP.get(dl.source, dl.source)
        if src not in STD_SOURCES:
            src = STD_SOURCES[idx % len(STD_SOURCES)]
        terr = TERR_MAP.get(dl.territory, dl.territory)
        if terr not in TERRITORIES:
            terr = TERRITORIES[idx % len(TERRITORIES)]
        owner = ONLINE_OWNERS[idx % len(ONLINE_OWNERS)] if src in ONLINE_SOURCES else STORE_OWNERS[idx % len(STORE_OWNERS)]
        team = OWNER_TEAM[owner]
        org = dl.organization or (orgs[idx % len(orgs)] if orgs else None)
        mobile = dl.mobile_no if (dl.mobile_no and len(str(dl.mobile_no).strip()) >= 10) else make_vn_phone(idx + 500)
        email = dl.email if (dl.email and "@" in dl.email) else f"khachhang.d{idx+1:03d}@example.com"
        val = float(dl.deal_value or dl.annual_revenue or 0)
        if val <= 0:
            val = float(price_pool[idx % len(price_pool)])
        lost_reason = dl.lost_reason
        if dl.status == "Thất bại" and (not lost_reason or lost_reason not in LOST_REASONS):
            lost_reason = LOST_REASONS[idx % len(LOST_REASONS)]

        # Chi phí ABC & CLV
        mkt_cost = SOURCE_CAC.get(src, 150_000)
        consult_cost = 80_000 * (2 + (idx % 3))  # 2-4h tư vấn
        install_cost = (180_000 + 160_000) if dl.status in ("Hoàn tất", "Chốt đơn & Giao lắp") else 150_000
        total_abc = mkt_cost + consult_cost + install_cost
        est_clv = round((val * (1.8 if dl.status == "Hoàn tất" else 1.25)) / 10_000) * 10_000
        cogs = val * 0.73
        net_profit = round((val - cogs) - total_abc) if dl.status in ("Hoàn tất", "Chốt đơn & Giao lắp") else -total_abc

        dt = pick_month_dt(idx, len(deals))
        exp_close = (dt + timedelta(days=10 + (idx % 12))).strftime("%Y-%m-%d")
        closed_dt = (dt + timedelta(days=7 + (idx % 10))).strftime("%Y-%m-%d") if dl.status in ("Hoàn tất", "Thất bại") else None
        sla_ok = (idx % 11 != 10)  # ~91% đạt SLA
        sla_status = "Fulfilled" if sla_ok else "Failed"
        resp_secs = 900 + (idx * 137) % 5400 if sla_ok else 8400 + (idx * 97) % 3600

        frappe.db.sql("""
            UPDATE `tabCRM Deal`
            SET organization=%s, source=%s, territory=%s, deal_owner=%s, custom_sales_team=%s,
                mobile_no=%s, email=%s, currency='VND', exchange_rate=1,
                annual_revenue=%s, deal_value=%s, expected_deal_value=%s,
                lost_reason=%s, expected_closure_date=%s, closed_date=%s,
                custom_marketing_cost=%s, custom_sales_consult_cost=%s,
                custom_install_warranty_cost=%s, custom_total_abc_cost=%s,
                custom_estimated_clv=%s, custom_net_profit=%s,
                sla=%s, sla_status=%s, first_response_time=%s,
                creation=%s
            WHERE name=%s
        """, (org, src, terr, owner, team, mobile, email,
              val, val, val, lost_reason, exp_close, closed_dt,
              mkt_cost, consult_cost, install_cost, total_abc, est_clv, net_profit,
              deal_sla, sla_status, resp_secs, dt.strftime("%Y-%m-%d %H:%M:%S"), dl.name))
    log(f"Đã chuẩn hóa {len(deals)} CRM Deal trên 6 tháng (2026-06 -> 2026-11)")

    # 4c. Đảm bảo CRM Organization đủ trường territory/annual_revenue
    for idx, org in enumerate(orgs):
        row = frappe.db.get_value("CRM Organization", org, ["territory", "annual_revenue", "industry"], as_dict=True)
        upd = {}
        if not row.territory or row.territory not in TERRITORIES:
            upd["territory"] = TERR_MAP.get(row.territory, TERRITORIES[idx % len(TERRITORIES)])
        if not row.annual_revenue or float(row.annual_revenue) <= 0:
            upd["annual_revenue"] = float(price_pool[idx % len(price_pool)]) * 2
        if not row.industry:
            upd["industry"] = "Bán lẻ điện máy"
        if upd:
            frappe.db.set_value("CRM Organization", org, upd)


# ---------------------------------------------------------------- 5. Seed Lịch sử tương tác (FCRM Note + CRM Task)
def seed_notes_and_tasks():
    log("Tạo lịch sử tương tác CRM Note & CRM Task gắn vào Lead/Deal")
    leads = frappe.get_all("CRM Lead", fields=["name", "lead_name", "lead_owner", "source", "creation"], limit=30)
    deals = frappe.get_all("CRM Deal", fields=["name", "organization", "deal_owner", "status", "creation"], limit=30)

    note_templates = [
        ("Tư vấn cấu hình & giá bán", "Đã liên hệ khách hàng tư vấn dòng Inverter tiết kiệm điện, gửi bảng báo giá VNĐ kèm ưu đãi trả góp 0%."),
        ("Xác nhận nhu cầu giao lắp", "Khách hàng yêu cầu giao hàng cuối tuần và khảo sát vị trí lắp đặt ống đồng tiêu chuẩn."),
        ("Ghi nhận phản hồi sau tư vấn", "Khách hàng hài lòng với chính sách bảo hành 24 tháng và đổi mới 30 ngày của Điện Máy Xanh."),
    ]
    task_templates = [
        ("Gọi xác nhận báo giá & lịch giao", "Medium", "Done"),
        ("Gửi thông tin khuyến mãi qua Zalo OA", "Low", "In Progress"),
        ("Phối hợp đội giao lắp Tận Tâm kiểm tra lịch", "High", "Todo"),
    ]

    notes_added = 0
    for idx, ld in enumerate(leads):
        title = f"[DMX] {note_templates[idx % len(note_templates)][0]} - {ld.name}"
        if not frappe.db.exists("FCRM Note", {"title": title}):
            frappe.get_doc({
                "doctype": "FCRM Note",
                "title": title,
                "content": f"<p>{note_templates[idx % len(note_templates)][1]} (Nguồn: {ld.source})</p>",
                "reference_doctype": "CRM Lead",
                "reference_docname": ld.name,
            }).insert(ignore_permissions=True)
            notes_added += 1

    for idx, dl in enumerate(deals[:20]):
        title = f"[DMX] Theo dõi cơ hội {dl.status} - {dl.name}"
        if not frappe.db.exists("FCRM Note", {"title": title}):
            frappe.get_doc({
                "doctype": "FCRM Note",
                "title": title,
                "content": f"<p>Cập nhật tiến độ Deal cho {dl.organization or dl.name}: trạng thái hiện tại <b>{dl.status}</b>.</p>",
                "reference_doctype": "CRM Deal",
                "reference_docname": dl.name,
            }).insert(ignore_permissions=True)
            notes_added += 1

    tasks_added = 0
    for idx, dl in enumerate(deals):
        t_title, prio, st = task_templates[idx % len(task_templates)]
        full_title = f"[DMX] {t_title} ({dl.name})"
        if not frappe.db.exists("CRM Task", {"title": full_title}):
            due = (datetime.strptime(str(dl.creation)[:19], "%Y-%m-%d %H:%M:%S") + timedelta(days=3)).strftime("%Y-%m-%d %H:%M:%S")
            frappe.get_doc({
                "doctype": "CRM Task",
                "title": full_title,
                "priority": prio,
                "status": "Done" if dl.status == "Hoàn tất" else st,
                "assigned_to": dl.deal_owner or "sales01@dmx.vn",
                "due_date": due,
                "reference_doctype": "CRM Deal",
                "reference_docname": dl.name,
                "description": f"<p>Công việc chăm sóc Deal {dl.name} ({dl.organization or 'Khách lẻ'}).</p>",
            }).insert(ignore_permissions=True)
            tasks_added += 1

    for idx, ld in enumerate(leads[:15]):
        full_title = f"[DMX] Liên hệ lại Lead trong SLA ({ld.name})"
        if not frappe.db.exists("CRM Task", {"title": full_title}):
            due = (datetime.strptime(str(ld.creation)[:19], "%Y-%m-%d %H:%M:%S") + timedelta(hours=2)).strftime("%Y-%m-%d %H:%M:%S")
            frappe.get_doc({
                "doctype": "CRM Task",
                "title": full_title,
                "priority": "High",
                "status": "Done",
                "assigned_to": ld.lead_owner or "sales01@dmx.vn",
                "due_date": due,
                "reference_doctype": "CRM Lead",
                "reference_docname": ld.name,
                "description": f"<p>Gọi phản hồi đầu tiên cho {ld.lead_name} theo SLA 30 phút.</p>",
            }).insert(ignore_permissions=True)
            tasks_added += 1

    log(f"Đã tạo mới {notes_added} FCRM Note và {tasks_added} CRM Task")


def main():
    os.chdir("/home/frappe/frappe-bench/sites")
    frappe.init(site=SITE)
    frappe.connect()
    frappe.set_user("Administrator")
    try:
        setup_abc_custom_fields()
        frappe.db.commit()
        sync_sales_hierarchy()
        price_pool = standardize_items_and_export_woo()
        clean_leads_and_deals(price_pool)
        seed_notes_and_tasks()
        frappe.db.commit()
        frappe.clear_cache()
        log("HOÀN TẤT PHẦN 2!")
    finally:
        frappe.destroy()


if __name__ == "__main__":
    main()
