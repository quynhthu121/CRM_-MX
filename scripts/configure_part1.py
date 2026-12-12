"""
Phần 1 - Chuẩn hoá cấu hình hệ thống (A4.2.1). Idempotent, chạy lại nhiều lần không tạo trùng.

    cd ~/frappe-bench/sites && ../env/bin/python /workspace/scripts/configure_part1.py dmx.localhost

Bao gồm: Territory 3 miền, Department, nhân viên @dmx.vn + Sales Team, Lead Source, Lost Reason,
bỏ quyền xoá của vai trò nhân viên trên dữ liệu lõi, Assignment Rule (round robin), SLA (CRM + ERPNext),
tạo/làm mới Print Format Báo giá / Hóa đơn, Number Card + Dashboard cho 4 KPI mục B1.
"""
import os
import sys

import frappe
from frappe.utils import nowdate

SITE = sys.argv[1] if len(sys.argv) > 1 else "dmx.localhost"
REPO = os.environ.get("REPO_DIR", os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
PASSWORD = os.environ.get("ADMIN_PASSWORD", "admin123")
COMPANY = "Công ty CP Thế Giới Di Động - Điện Máy Xanh"
ABBR = "DMX"

DEPARTMENTS = ["Phòng Kinh doanh Online", "Phòng Kinh doanh Cửa hàng",
               "Phòng Chăm sóc Khách hàng & Bảo hành", "Phòng Marketing"]
# Sales Team (Sales Person dạng group) tương ứng từng phòng
TEAMS = {
    "Phòng Kinh doanh Online": "Đội Kinh doanh Online",
    "Phòng Kinh doanh Cửa hàng": "Đội Kinh doanh Cửa hàng",
    "Phòng Chăm sóc Khách hàng & Bảo hành": "Đội CSKH & Bảo hành",
    "Phòng Marketing": "Đội Marketing",
}
# email, họ tên, phòng, chức danh, roles
NEW_STAFF = [
    ("sales01@dmx.vn", "Nguyễn Minh Khôi", "Phòng Kinh doanh Online", "Nhân viên Kinh doanh Online", ["Sales User"]),
    ("sales02@dmx.vn", "Trần Thị Bảo Ngọc", "Phòng Kinh doanh Online", "Nhân viên Kinh doanh Online", ["Sales User"]),
    ("sales03@dmx.vn", "Lê Quốc Huy", "Phòng Kinh doanh Cửa hàng", "Nhân viên Kinh doanh Cửa hàng", ["Sales User"]),
    ("sales04@dmx.vn", "Phạm Thu Hà", "Phòng Kinh doanh Cửa hàng", "Nhân viên Kinh doanh Cửa hàng", ["Sales User"]),
    ("cskh02@dmx.vn", "Võ Thị Mỹ Linh", "Phòng Chăm sóc Khách hàng & Bảo hành", "Nhân viên CSKH & Bảo hành",
     ["Sales User", "Support Team"]),
]
# Nhân viên nhóm (4 thành viên @gm.uit.edu.vn) -> phòng + đội
EXISTING_PLACEMENT = {
    "24521756@gm.uit.edu.vn": ("Phòng Kinh doanh Online", "Đội Kinh doanh Online"),
    "24521415@gm.uit.edu.vn": ("Phòng Kinh doanh Online", "Đội Kinh doanh Online"),
    "24521724@gm.uit.edu.vn": ("Phòng Kinh doanh Cửa hàng", "Đội Kinh doanh Cửa hàng"),
    "24520449@gm.uit.edu.vn": ("Phòng Kinh doanh Cửa hàng", "Đội Kinh doanh Cửa hàng"),
}
LEAD_SOURCES = ["Website WooCommerce", "Lead Form WordPress", "Facebook", "Hotline DMX",
                "Cửa hàng trực tiếp", "Zalo OA"]
LOST_REASONS = ["Giá cao hơn đối thủ", "Hết hàng/Giao chậm", "Khách đổi ý", "Không liên lạc được",
                "Chọn thương hiệu khác"]
STAFF_ROLES = ("Sales User", "Support Team", "Marketing User")
CORE_DOCTYPES = ["CRM Lead", "CRM Deal", "CRM Organization", "Contact", "Address", "Customer", "Item",
                 "Quotation", "Sales Order", "Sales Invoice"]


def log(msg):
    print(f"[P1] {msg}", flush=True)


def ensure(doctype, name, values=None, name_field=None):
    if frappe.db.exists(doctype, name):
        return frappe.get_doc(doctype, name)
    doc = frappe.get_doc({"doctype": doctype, **(values or {})})
    doc.insert(ignore_permissions=True)
    return doc


# ---------------------------------------------------------------- 1. Địa bàn, nguồn, lý do thất bại
def setup_meta():
    log("Territory 3 miền, Lead Source, Lost Reason")
    regions = {"Miền Bắc": ["Hà Nội"], "Miền Trung": ["Đà Nẵng"], "Miền Nam": ["TP. Hồ Chí Minh"]}
    for region, cities in regions.items():
        ensure("Territory", region, {"territory_name": region, "parent_territory": "Việt Nam", "is_group": 1})
        ensure("CRM Territory", region, {"territory_name": region})
        for city in cities:
            if frappe.db.exists("Territory", city) and frappe.db.get_value("Territory", city, "parent_territory") != region:
                t = frappe.get_doc("Territory", city)
                t.parent_territory = region
                t.save(ignore_permissions=True)
    for s in LEAD_SOURCES:
        ensure("CRM Lead Source", s, {"source_name": s})
        ensure("Lead Source", s, {"source_name": s})
    for r in LOST_REASONS:
        ensure("CRM Lost Reason", r, {"lost_reason": r})
        ensure("Opportunity Lost Reason", r, {"lost_reason": r})


# ---------------------------------------------------------------- 2. Phòng ban, nhân viên, Sales Team
def setup_org():
    log("Department, Sales Team, tài khoản @dmx.vn")
    from frappe.utils.password import update_password
    for d in DEPARTMENTS:
        ensure("Department", f"{d} - {ABBR}", {"department_name": d, "company": COMPANY,
                                              "parent_department": "All Departments"})
    for team in TEAMS.values():
        ensure("Sales Person", team, {"sales_person_name": team, "is_group": 1, "parent_sales_person": "Sales Team"})

    for email, full, dept, desig, roles in NEW_STAFF:
        ensure("Designation", desig, {"designation_name": desig})
        if frappe.db.exists("User", email):
            user = frappe.get_doc("User", email)
        else:
            user = frappe.new_doc("User")
            user.email = email
        user.first_name, user.last_name = full, ""
        user.language, user.time_zone = "vi", "Asia/Ho_Chi_Minh"
        user.send_welcome_email = 0
        user.user_type, user.enabled = "System User", 1
        user.save(ignore_permissions=True)
        user.add_roles(*roles)
        update_password(email, PASSWORD)
        emp = frappe.db.get_value("Employee", {"user_id": email})
        if not emp:
            emp = frappe.get_doc({
                "doctype": "Employee", "first_name": full, "company": COMPANY,
                "department": f"{dept} - {ABBR}", "designation": desig, "user_id": email,
                "prefered_email": email, "gender": "Prefer not to say", "date_of_birth": "2003-06-15",
                "date_of_joining": "2026-01-05", "status": "Active", "create_user_permission": 0,
            }).insert(ignore_permissions=True).name
        ensure("Sales Person", full, {"sales_person_name": full, "parent_sales_person": TEAMS[dept],
                                      "employee": emp, "enabled": 1})

    for email, (dept, team) in EXISTING_PLACEMENT.items():
        emp = frappe.db.get_value("Employee", {"user_id": email})
        if not emp:
            continue
        frappe.db.set_value("Employee", emp, "department", f"{dept} - {ABBR}")
        sp = frappe.db.get_value("Sales Person", {"employee": emp})
        if sp and frappe.db.get_value("Sales Person", sp, "parent_sales_person") != team:
            doc = frappe.get_doc("Sales Person", sp)
            doc.parent_sales_person = team
            doc.save(ignore_permissions=True)


# ---------------------------------------------------------------- 3. Phân quyền
def setup_permissions():
    log("Gỡ quyền xoá của vai trò nhân viên trên dữ liệu lõi")
    from frappe.permissions import update_permission_property
    for dt in CORE_DOCTYPES:
        if not frappe.db.exists("DocType", dt):
            continue
        for role in STAFF_ROLES:
            has = frappe.db.exists("DocPerm", {"parent": dt, "role": role}) or \
                frappe.db.exists("Custom DocPerm", {"parent": dt, "role": role})
            if has:
                update_permission_property(dt, role, 0, "delete", 0)
    # Nhân viên chỉ thấy Lead/Deal được giao: xem permissions.py (permission_query_conditions)


# ---------------------------------------------------------------- 4. Assignment Rule
def upsert_rule(name, description, condition, users, priority):
    days = [{"day": d} for d in ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday")]
    values = {"document_type": "CRM Lead", "description": description, "assign_condition": condition,
              "rule": "Round Robin", "priority": priority, "disabled": 0,
              "assignment_days": days, "users": [{"user": u} for u in users]}
    if frappe.db.exists("Assignment Rule", name):
        doc = frappe.get_doc("Assignment Rule", name)
        doc.update({k: v for k, v in values.items() if k not in ("assignment_days", "users")})
        doc.set("users", [{"user": u} for u in users])
        doc.save(ignore_permissions=True)
    else:
        doc = frappe.get_doc({"doctype": "Assignment Rule", **values})
        doc.name = name
        doc.flags.name_set = True
        doc.insert(ignore_permissions=True)


def setup_assignment_rules():
    log("Assignment Rule (Round Robin)")
    upsert_rule("DMX - Chia Lead Online", "Chia Lead kênh online (WooCommerce, Lead Form, Facebook, Zalo) cho đội Kinh doanh Online theo vòng tròn",
                'source in ("Website WooCommerce", "Lead Form WordPress", "Facebook", "Zalo OA")',
                ["sales01@dmx.vn", "sales02@dmx.vn"], 2)
    upsert_rule("DMX - Chia Lead Cửa hàng & Hotline", "Chia Lead cửa hàng trực tiếp và Hotline cho đội Kinh doanh Cửa hàng theo vòng tròn",
                'source in ("Cửa hàng trực tiếp", "Hotline DMX")',
                ["sales03@dmx.vn", "sales04@dmx.vn"], 1)


# ---------------------------------------------------------------- 5. SLA
def setup_sla():
    log("SLA (CRM Service Level Agreement + Service Level Agreement)")
    days = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
    hours = [{"workday": d, "start_time": "07:30:00", "end_time": "22:00:00"} for d in days]
    for name, apply_on, secs in (("SLA Phản hồi Lead đầu tiên - DMX (30 phút)", "CRM Lead", 1800),
                                 ("SLA Phản hồi Deal đầu tiên - DMX (2 giờ)", "CRM Deal", 7200)):
        if frappe.db.exists("CRM Service Level Agreement", name):
            continue
        frappe.get_doc({
            "doctype": "CRM Service Level Agreement", "sla_name": name, "apply_on": apply_on, "enabled": 1,
            "default": 1, "start_date": "2026-01-01",
            "priorities": [{"priority": "Open", "default_priority": 1, "first_response_time": secs}],
            "working_hours": hours,
        }).insert(ignore_permissions=True)

    # SLA khiếu nại / bảo hành trên Issue (ERPNext): phải bật theo dõi SLA trước
    frappe.db.set_single_value("Support Settings", "track_service_level_agreement", 1)
    if not frappe.db.exists("Holiday List", "Lịch làm việc DMX 2026"):
        frappe.get_doc({"doctype": "Holiday List", "holiday_list_name": "Lịch làm việc DMX 2026",
                        "from_date": "2026-01-01", "to_date": "2026-12-31"}).insert(ignore_permissions=True)
    sched = [{"workday": d, "start_time": "07:30:00", "end_time": "22:00:00"} for d in days]
    for name, cond, default, resp, resol in (
        ("SLA Khiếu nại & Bảo hành - DMX", None, 1, 4 * 3600, 3 * 86400),
        ("SLA Đổi trả hàng - DMX", 'doc.issue_type == "Giao sai mẫu"', 0, 2 * 3600, 2 * 86400),
    ):
        if frappe.db.exists("Service Level Agreement", name):
            continue
        frappe.get_doc({
            "doctype": "Service Level Agreement", "service_level": name, "document_type": "Issue",
            "enabled": 1, "default_service_level_agreement": default, "default_priority": "Medium",
            "condition": cond, "start_date": "2026-01-01", "apply_sla_for_resolution": 1,
            "holiday_list": "Lịch làm việc DMX 2026",
            "priorities": [{"priority": "Medium", "default_priority": 1, "response_time": resp, "resolution_time": resol},
                           {"priority": "High", "response_time": resp // 2, "resolution_time": resol // 2}],
            "sla_fulfilled_on": [{"status": "Resolved"}, {"status": "Closed"}],
            "support_and_resolution": sched,
        }).insert(ignore_permissions=True)


# ---------------------------------------------------------------- 6. Print Format (thêm điều khoản bảo hành)
WARRANTY = """  <div class="dmx-terms"><b>Chính sách bảo hành:</b> Bảo hành chính hãng 12–24 tháng tuỳ sản phẩm; đổi mới trong 30 ngày nếu lỗi nhà sản xuất; lắp đặt miễn phí trong bán kính 20 km. Tổng đài bảo hành 1800.1065.</div>
"""


def setup_print_formats():
    """Tạo mới Print Format nếu chưa có, ngược lại cập nhật HTML. Chỉ đọc file trong repo, không ghi."""
    log("Print Format Báo giá / Hóa đơn: tạo/cập nhật, có điều khoản bảo hành")
    for fname, pf, doc_type, module in (
        ("print_format_bao_gia.html", "Báo giá Điện Máy Xanh", "Quotation", "Selling"),
        ("print_format_hoa_don.html", "Hóa đơn Điện Máy Xanh", "Sales Invoice", "Accounts"),
    ):
        with open(os.path.join(REPO, "scripts", fname), encoding="utf-8") as f:
            html = f.read()
        if "Chính sách bảo hành" not in html:  # chèn trên bản trong bộ nhớ
            marker = '  <table class="dmx-sign-tbl">'
            html = html.replace(marker, WARRANTY + "\n" + marker, 1) if marker in html else html + "\n" + WARRANTY
        if frappe.db.exists("Print Format", pf):
            frappe.db.set_value("Print Format", pf, "html", html)
            continue
        frappe.get_doc({
            "doctype": "Print Format", "name": pf, "doc_type": doc_type, "module": module,
            "custom_format": 1, "standard": "No", "print_format_type": "Jinja", "html": html,
            "font_size": 12, "disabled": 0, "margin_top": 10, "margin_bottom": 10,
            "margin_left": 10, "margin_right": 10,
        }).insert(ignore_permissions=True)


# ---------------------------------------------------------------- 7. Number Card + Dashboard cho 4 KPI mục B1
KPI_DASHBOARD = "DMX KPI Mục tiêu B1"
# label, method trong api_dashboard, DocType dùng để phân quyền xem card, là tỷ lệ/số (không phải tiền)
KPI_CARDS = [
    ("DMX - B1 P1 Thời gian phản hồi Lead (phút)", "kpi_lead_response_minutes", "CRM Lead"),
    ("DMX - B1 P1 Chuyển đổi Lead sang Deal (%)", "kpi_conversion_rate", "CRM Lead"),
    ("DMX - B1 P2 Win Rate (%)", "kpi_win_rate", "CRM Deal"),
    ("DMX - B1 P3 Khách quay lại bảo dưỡng (%)", "kpi_maintenance_return_rate", "DMX Customer Appliance"),
    ("DMX - B1 P4 Tương tác khẩn đúng SLA 2 giờ (%)", "kpi_urgent_sla_rate", "DMX Social Interaction"),
]
KPI_CHARTS = [("DMX - B1 Lead theo Trạng thái", "CRM Lead"), ("DMX - B1 Deal theo Trạng thái", "CRM Deal")]


def setup_kpi_dashboard():
    log("Number Card + Dashboard Chart cho 4 KPI mục B1 (lọc theo thời gian & sales team)")
    teams = "\n".join([""] + list(TEAMS.values()))
    filters_config = frappe.as_json([
        {"fieldname": "from_date", "label": "Từ ngày", "fieldtype": "Date"},
        {"fieldname": "to_date", "label": "Đến ngày", "fieldtype": "Date"},
        {"fieldname": "sales_team", "label": "Sales Team", "fieldtype": "Select", "options": teams},
    ])
    cards = []
    for label, method, doctype in KPI_CARDS:
        if not frappe.db.exists("DocType", doctype):
            log(f"  Bỏ qua '{label}': chưa có DocType {doctype} (chạy bench migrate trước)")
            continue
        values = {
            "label": label, "type": "Custom", "method": f"dmx_crm_custom.api_dashboard.{method}",
            "document_type": doctype, "filters_config": filters_config, "is_public": 1,
            "show_percentage_stats": 0, "module": "DMX CRM Custom",
        }
        if frappe.db.exists("Number Card", label):
            card = frappe.get_doc("Number Card", label)
            card.update(values)  # giữ filters_json người dùng đã chọn
            card.save(ignore_permissions=True)
        else:
            card = frappe.get_doc({"doctype": "Number Card", "filters_json": "{}", **values})
            card.insert(ignore_permissions=True)
        frappe.db.set_value("Number Card", card.name, "currency", "")
        cards.append(card.name)

    charts = []
    for name, doctype in KPI_CHARTS:
        if not frappe.db.exists("Dashboard Chart", name):
            frappe.get_doc({
                "doctype": "Dashboard Chart", "chart_name": name, "chart_type": "Group By",
                "document_type": doctype, "group_by_type": "Count", "group_by_based_on": "status",
                "number_of_groups": 10, "type": "Bar", "filters_json": "[]", "is_public": 1,
                "module": "DMX CRM Custom",
            }).insert(ignore_permissions=True)
        charts.append(name)

    if frappe.db.exists("Dashboard", KPI_DASHBOARD):
        dash = frappe.get_doc("Dashboard", KPI_DASHBOARD)
    else:
        dash = frappe.get_doc({"doctype": "Dashboard", "dashboard_name": KPI_DASHBOARD, "module": "DMX CRM Custom"})
    dash.set("cards", [{"card": c} for c in cards])
    dash.set("charts", [{"chart": c, "width": "Half"} for c in charts])
    dash.save(ignore_permissions=True)


def main():
    os.chdir("/home/frappe/frappe-bench/sites")
    frappe.init(site=SITE)
    frappe.connect()
    frappe.set_user("Administrator")
    try:
        for step in (setup_meta, setup_org, setup_permissions, setup_assignment_rules, setup_sla, setup_print_formats,
                     setup_kpi_dashboard):
            step()
            frappe.db.commit()
        frappe.clear_cache()
    finally:
        frappe.destroy()


if __name__ == "__main__":
    main()
