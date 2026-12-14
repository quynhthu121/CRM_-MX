"""
Phần 4 - Đăng ký 2 Script Report mới, 5 Number Cards, 7 Dashboard Charts và Dashboard tổng hợp
'DMX CRM Executive Dashboard' (A4.6 & A4.9.2). Idempotent.

Chạy trong container:
    cd ~/frappe-bench/sites && ../env/bin/python /workspace/scripts/setup_part4_dashboard.py dmx.localhost
"""
import json
import os
import sys

import frappe

SITE = sys.argv[1] if len(sys.argv) > 1 else "dmx.localhost"


def log(msg):
    print(f"[P4] {msg}", flush=True)


def upsert(doctype, name, values):
    if frappe.db.exists(doctype, name):
        doc = frappe.get_doc(doctype, name)
        doc.update(values)
        doc.save(ignore_permissions=True)
    else:
        doc = frappe.get_doc({"doctype": doctype, **values})
        doc.insert(ignore_permissions=True)
    return doc


def register_reports():
    log("Đăng ký 2 Script Report: CLV/ABC & Conversion Funnel")
    for rep_name, ref_dt, add_tot in (
        ("DMX CLV and ABC Costing Report", "CRM Deal", 1),
        ("DMX CRM Conversion Funnel Report", "CRM Lead", 0),
    ):
        upsert("Report", rep_name, {
            "report_name": rep_name,
            "ref_doctype": ref_dt,
            "report_type": "Script Report",
            "is_standard": "Yes",
            "module": "DMX CRM Custom",
            "disabled": 0,
            "add_total_row": add_tot,
            "roles": [
                {"role": "System Manager"}, {"role": "Sales Manager"}, {"role": "Sales User"},
                {"role": "Accounts Manager"}, {"role": "Accounts User"},
                {"role": "Marketing User"}, {"role": "Support Team"},
            ],
        })


def setup_number_cards():
    log("Tạo 5 Number Cards (KPI tổng quan DMX)")
    filters_config = json.dumps([
        {"fieldname": "from_date", "label": "Từ ngày", "fieldtype": "Date"},
        {"fieldname": "to_date", "label": "Đến ngày", "fieldtype": "Date"},
        {
            "fieldname": "sales_team",
            "label": "Sales Team",
            "fieldtype": "Select",
            "options": "\nĐội Kinh doanh Online\nĐội Kinh doanh Cửa hàng\nĐội CSKH & Bảo hành",
        },
    ], ensure_ascii=False)
    cards = [
        {
            "label": "DMX - Tổng số Lead",
            "type": "Document Type",
            "document_type": "CRM Lead",
            "function": "Count",
            "is_public": 1,
            "show_percentage_stats": 1,
            "stats_time_interval": "Monthly",
            "color": "#0066b3",
            "module": "DMX CRM Custom",
        },
        {
            "label": "DMX - Tỷ lệ chuyển đổi Lead sang Deal (%)",
            "type": "Custom",
            "method": "dmx_crm_custom.api_dashboard.kpi_conversion_rate",
            "filters_config": filters_config,
            "is_public": 1,
            "color": "#0ea5e9",
            "module": "DMX CRM Custom",
        },
        {
            "label": "DMX - Doanh thu chốt đơn (VNĐ)",
            "type": "Custom",
            "method": "dmx_crm_custom.api_dashboard.kpi_won_revenue",
            "filters_config": filters_config,
            "is_public": 1,
            "color": "#16a34a",
            "module": "DMX CRM Custom",
        },
        {
            "label": "DMX - Giá trị Deal trung bình AOV (VNĐ)",
            "type": "Custom",
            "method": "dmx_crm_custom.api_dashboard.kpi_aov",
            "filters_config": filters_config,
            "is_public": 1,
            "color": "#f59e0b",
            "module": "DMX CRM Custom",
        },
        {
            "label": "DMX - Tỷ lệ đạt SLA (%)",
            "type": "Custom",
            "method": "dmx_crm_custom.api_dashboard.kpi_sla_rate",
            "filters_config": filters_config,
            "is_public": 1,
            "color": "#8b5cf6",
            "module": "DMX CRM Custom",
        },
    ]
    non_currency_cards = {
        "DMX - Tổng số Lead",
        "DMX - Tỷ lệ chuyển đổi Lead sang Deal (%)",
        "DMX - Tỷ lệ đạt SLA (%)",
    }
    names = []
    for c in cards:
        if not frappe.db.exists("Number Card", c["label"]) and c.get("filters_config"):
            c["filters_json"] = "{}"
        upsert("Number Card", c["label"], c)
        if c["label"] in non_currency_cards:
            frappe.db.set_value("Number Card", c["label"], "currency", "")
        names.append(c["label"])
    return names


def setup_charts():
    log("Tạo 7 Dashboard Charts (đọc trực tiếp DB thật)")
    charts = [
        {
            "chart_name": "DMX - Doanh thu Deal theo Tháng (VNĐ)",
            "chart_type": "Sum",
            "document_type": "CRM Deal",
            "based_on": "creation",
            "value_based_on": "deal_value",
            "filters_json": json.dumps([["CRM Deal", "status", "=", "Hoàn tất", False]]),
            "time_interval": "Monthly",
            "timespan": "Select Date Range",
            "from_date": "2026-06-01",
            "to_date": "2027-03-31",
            "timeseries": 1,
            "type": "Line",
            "color": "#0066b3",
            "is_public": 1,
            "module": "DMX CRM Custom",
        },
        {
            "chart_name": "DMX - Số lượng Lead theo Tháng",
            "chart_type": "Count",
            "document_type": "CRM Lead",
            "based_on": "creation",
            "time_interval": "Monthly",
            "timespan": "Select Date Range",
            "from_date": "2026-01-01",
            "to_date": "2027-03-31",
            "timeseries": 1,
            "type": "Line",
            "color": "#0ea5e9",
            "is_public": 1,
            "module": "DMX CRM Custom",
        },
        {
            "chart_name": "DMX - Doanh thu theo Đội Kinh doanh",
            "chart_type": "Group By",
            "document_type": "CRM Deal",
            "group_by_type": "Sum",
            "filters_json": json.dumps([["CRM Deal", "status", "=", "Hoàn tất", False]]),
            "group_by_based_on": "custom_sales_team",
            "aggregate_function_based_on": "deal_value",
            "number_of_groups": 6,
            "type": "Bar",
            "color": "#16a34a",
            "is_public": 1,
            "module": "DMX CRM Custom",
        },
        {
            "chart_name": "DMX - Hiệu suất Deal theo Nhân viên",
            "chart_type": "Group By",
            "document_type": "CRM Deal",
            "group_by_type": "Sum",
            "filters_json": json.dumps([["CRM Deal", "status", "=", "Hoàn tất", False]]),
            "group_by_based_on": "deal_owner",
            "aggregate_function_based_on": "deal_value",
            "number_of_groups": 10,
            "type": "Bar",
            "color": "#f59e0b",
            "is_public": 1,
            "module": "DMX CRM Custom",
        },
        {
            "chart_name": "DMX - Cơ cấu Nguồn Khách hàng",
            "chart_type": "Group By",
            "document_type": "CRM Lead",
            "group_by_type": "Count",
            "group_by_based_on": "source",
            "number_of_groups": 5,
            "type": "Donut",
            "is_public": 1,
            "module": "DMX CRM Custom",
        },
        {
            "chart_name": "DMX - Nguyên nhân Thất bại Deal",
            "chart_type": "Group By",
            "document_type": "CRM Deal",
            "group_by_type": "Count",
            "group_by_based_on": "lost_reason",
            "filters_json": json.dumps([["CRM Deal", "status", "=", "Thất bại", False]]),
            "number_of_groups": 6,
            "type": "Bar",
            "color": "#dc2626",
            "is_public": 1,
            "module": "DMX CRM Custom",
        },
        {
            "chart_name": "DMX - Phễu chuyển đổi CRM",
            "chart_type": "Report",
            "report_name": "DMX CRM Conversion Funnel Report",
            "use_report_chart": 1,
            "type": "Bar",
            "is_public": 1,
            "module": "DMX CRM Custom",
        },
        {
            "chart_name": "DMX - Phân tích CLV & Chi phí ABC theo Kênh",
            "chart_type": "Report",
            "report_name": "DMX CLV and ABC Costing Report",
            "use_report_chart": 1,
            "type": "Bar",
            "is_public": 1,
            "module": "DMX CRM Custom",
        },
    ]
    names = []
    for ch in charts:
        ch.setdefault("filters_json", "{}" if ch.get("chart_type") == "Report" else "[]")
        upsert("Dashboard Chart", ch["chart_name"], ch)
        names.append(ch["chart_name"])
    return names


def setup_dashboard(card_names, chart_names):
    log("Tạo Dashboard tổng hợp: DMX CRM Executive Dashboard")
    dash_name = "DMX CRM Executive Dashboard"
    full_charts = {
        "DMX - Doanh thu Deal theo Tháng (VNĐ)",
        "DMX - Phân tích CLV & Chi phí ABC theo Kênh",
    }
    values = {
        "dashboard_name": dash_name,
        "module": "DMX CRM Custom",
        "is_standard": 0,
        "cards": [{"card": c} for c in card_names],
        "charts": [{"chart": ch, "width": "Full" if ch in full_charts else "Half"} for ch in chart_names],
    }
    if frappe.db.exists("Dashboard", dash_name):
        doc = frappe.get_doc("Dashboard", dash_name)
        doc.set("cards", values["cards"])
        doc.set("charts", values["charts"])
        doc.save(ignore_permissions=True)
    else:
        frappe.get_doc({"doctype": "Dashboard", **values}).insert(ignore_permissions=True)


def main():
    os.chdir("/home/frappe/frappe-bench/sites")
    frappe.init(site=SITE)
    frappe.connect()
    frappe.set_user("Administrator")
    try:
        register_reports()
        cards = setup_number_cards()
        charts = setup_charts()
        setup_dashboard(cards, charts)
        frappe.db.commit()
        frappe.clear_cache()
        log("HOÀN TẤT PHẦN 4!")
    finally:
        frappe.destroy()


if __name__ == "__main__":
    main()
