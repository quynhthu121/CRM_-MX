"""
API tính KPI động cho Number Cards trên Dashboard tổng hợp Điện Máy Xanh (A4.6 & A4.9.2).
"""
import frappe
from frappe.utils import flt


@frappe.whitelist()
def kpi_conversion_rate():
    total_leads = frappe.db.count("CRM Lead") or 0
    total_deals = frappe.db.count("CRM Deal") or 0
    pct = round((total_deals / total_leads) * 100.0, 1) if total_leads else 0.0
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
        "SELECT COALESCE(SUM(COALESCE(NULLIF(deal_value,0), annual_revenue, 0)), 0) "
        "FROM `tabCRM Deal` WHERE status IN ('Hoàn tất', 'Chốt đơn & Giao lắp')"
    )[0][0]
    return {
        "value": flt(val),
        "fieldtype": "Currency",
        "route_options": {"status": ["in", ["Hoàn tất", "Chốt đơn & Giao lắp"]]},
        "route": ["List", "CRM Deal"],
    }


@frappe.whitelist()
def kpi_aov():
    val = frappe.db.sql(
        "SELECT COALESCE(AVG(COALESCE(NULLIF(deal_value,0), annual_revenue, 0)), 0) "
        "FROM `tabCRM Deal` WHERE COALESCE(NULLIF(deal_value,0), annual_revenue, 0) > 0"
    )[0][0]
    return {
        "value": round(flt(val)),
        "fieldtype": "Currency",
        "route_options": {},
        "route": ["List", "CRM Deal"],
    }
