"""
API tính KPI động cho Number Cards trên Dashboard tổng hợp Điện Máy Xanh (A4.6 & A4.9.2).
Quy ước: Deal thắng = trạng thái "Hoàn tất" (khớp api.py và Profitability Report).
"""
import frappe
from frappe.utils import flt

WON = "Hoàn tất"
DEAL_VAL = "COALESCE(NULLIF(deal_value, 0), NULLIF(expected_deal_value, 0), annual_revenue, 0)"


@frappe.whitelist()
def kpi_conversion_rate():
    total_leads = frappe.db.count("CRM Lead") or 0
    converted = frappe.db.sql(
        "SELECT COUNT(DISTINCT name) FROM `tabCRM Lead` "
        "WHERE status = 'Qualified' OR IFNULL(converted, 0) = 1 "
        "OR name IN (SELECT DISTINCT lead FROM `tabCRM Deal` WHERE IFNULL(lead, '') != '')"
    )[0][0] or 0
    pct = min(100.0, round((converted / total_leads) * 100.0, 1)) if total_leads else 0.0
    return {
        "value": pct,
        "fieldtype": "Percent",
        "route_options": {},
        "route": ["List", "CRM Deal"],
    }


@frappe.whitelist()
def kpi_sla_rate():
    lead_total = frappe.db.sql("SELECT COUNT(*) FROM `tabCRM Lead` WHERE IFNULL(sla_status,'') != ''")[0][0]
    lead_ok = frappe.db.sql("SELECT COUNT(*) FROM `tabCRM Lead` WHERE sla_status = 'Fulfilled'")[0][0]
    deal_total = frappe.db.sql("SELECT COUNT(*) FROM `tabCRM Deal` WHERE IFNULL(sla_status,'') != ''")[0][0]
    deal_ok = frappe.db.sql("SELECT COUNT(*) FROM `tabCRM Deal` WHERE sla_status = 'Fulfilled'")[0][0]
    total = (lead_total or 0) + (deal_total or 0)
    ok = (lead_ok or 0) + (deal_ok or 0)
    pct = round((ok / total) * 100.0, 1) if total else 0.0
    return {
        "value": pct,
        "fieldtype": "Percent",
        "route_options": {},
        "route": ["List", "CRM Lead"],
    }


@frappe.whitelist()
def kpi_won_revenue():
    val = frappe.db.sql(
        f"SELECT COALESCE(SUM({DEAL_VAL}), 0) FROM `tabCRM Deal` WHERE status = %s", (WON,)
    )[0][0]
    return {
        "value": flt(val),
        "fieldtype": "Currency",
        "route_options": {"status": WON},
        "route": ["List", "CRM Deal"],
    }


@frappe.whitelist()
def kpi_aov():
    val = frappe.db.sql(
        f"SELECT COALESCE(AVG({DEAL_VAL}), 0) FROM `tabCRM Deal` WHERE status = %s AND {DEAL_VAL} > 0", (WON,)
    )[0][0]
    return {
        "value": round(flt(val)),
        "fieldtype": "Currency",
        "route_options": {"status": WON},
        "route": ["List", "CRM Deal"],
    }