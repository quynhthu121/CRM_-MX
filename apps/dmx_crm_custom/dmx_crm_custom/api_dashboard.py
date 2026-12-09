"""
API tính KPI động cho Number Cards trên Dashboard tổng hợp Điện Máy Xanh (A4.6 & A4.9.2).
Quy ước: Deal thắng = trạng thái "Hoàn tất" (khớp api.py và Profitability Report).
Hỗ trợ gọi không tham số (mặc định toàn thời gian) hoặc truyền bộ lọc (from_date, to_date, sales_team).
"""
import json

import frappe
from frappe.utils import flt

from dmx_crm_custom.permissions import deal_query, lead_query

WON = "Hoàn tất"
DEAL_VAL = "COALESCE(NULLIF(deal_value, 0), NULLIF(expected_deal_value, 0), annual_revenue, 0)"


def _parse_filters(filters=None):
    if not filters:
        return {}, [], {}
    if isinstance(filters, str):
        try:
            filters = json.loads(filters)
        except Exception:
            filters = {}
    if not isinstance(filters, dict):
        return {}, [], {}
    conds, params = [], {}
    if filters.get("from_date"):
        conds.append("DATE(creation) >= %(from_date)s")
        params["from_date"] = filters["from_date"]
    if filters.get("to_date"):
        conds.append("DATE(creation) <= %(to_date)s")
        params["to_date"] = filters["to_date"]
    if filters.get("sales_team"):
        conds.append("IFNULL(custom_sales_team, '') = %(sales_team)s")
        params["sales_team"] = filters["sales_team"]
    return filters, conds, params


@frappe.whitelist()
def kpi_conversion_rate(filters=None):
    _, fconds, fparams = _parse_filters(filters)
    lead_cond = " AND ".join([lead_query() or "1=1", *fconds])
    deal_cond = " AND ".join([deal_query() or "1=1", *fconds])
    total_leads = frappe.db.sql(f"SELECT COUNT(*) FROM `tabCRM Lead` WHERE {lead_cond}", fparams)[0][0] or 0
    converted = frappe.db.sql(
        f"SELECT COUNT(DISTINCT name) FROM `tabCRM Lead` "
        f"WHERE ({lead_cond}) AND (status = 'Qualified' OR IFNULL(converted, 0) = 1 "
        f"OR name IN (SELECT DISTINCT lead FROM `tabCRM Deal` WHERE IFNULL(lead, '') != '' AND ({deal_cond})))",
        fparams,
    )[0][0] or 0
    pct = min(100.0, round((converted / total_leads) * 100.0, 1)) if total_leads else 0.0
    return {
        "value": pct,
        "fieldtype": "Percent",
        "route_options": {},
        "route": ["List", "CRM Lead"],
    }


@frappe.whitelist()
def kpi_sla_rate(filters=None):
    _, fconds, fparams = _parse_filters(filters)
    lead_cond = " AND ".join([lead_query() or "1=1", *fconds])
    deal_cond = " AND ".join([deal_query() or "1=1", *fconds])
    lead_total = frappe.db.sql(
        f"SELECT COUNT(*) FROM `tabCRM Lead` WHERE ({lead_cond}) AND IFNULL(sla_status,'') != ''", fparams
    )[0][0]
    lead_ok = frappe.db.sql(
        f"SELECT COUNT(*) FROM `tabCRM Lead` WHERE ({lead_cond}) AND sla_status = 'Fulfilled'", fparams
    )[0][0]
    deal_total = frappe.db.sql(
        f"SELECT COUNT(*) FROM `tabCRM Deal` WHERE ({deal_cond}) AND IFNULL(sla_status,'') != ''", fparams
    )[0][0]
    deal_ok = frappe.db.sql(
        f"SELECT COUNT(*) FROM `tabCRM Deal` WHERE ({deal_cond}) AND sla_status = 'Fulfilled'", fparams
    )[0][0]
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
def kpi_won_revenue(filters=None):
    _, fconds, fparams = _parse_filters(filters)
    deal_cond = " AND ".join([deal_query() or "1=1", *fconds])
    params = {**fparams, "won": WON}
    val = frappe.db.sql(
        f"SELECT COALESCE(SUM({DEAL_VAL}), 0) FROM `tabCRM Deal` WHERE ({deal_cond}) AND status = %(won)s", params
    )[0][0]
    return {
        "value": flt(val),
        "fieldtype": "Currency",
        "route_options": {"status": WON},
        "route": ["List", "CRM Deal"],
    }


@frappe.whitelist()
def kpi_aov(filters=None):
    _, fconds, fparams = _parse_filters(filters)
    deal_cond = " AND ".join([deal_query() or "1=1", *fconds])
    params = {**fparams, "won": WON}
    val = frappe.db.sql(
        f"SELECT COALESCE(AVG({DEAL_VAL}), 0) FROM `tabCRM Deal` WHERE ({deal_cond}) AND status = %(won)s AND {DEAL_VAL} > 0",
        params,
    )[0][0]
    return {
        "value": round(flt(val)),
        "fieldtype": "Currency",
        "route_options": {"status": WON},
        "route": ["List", "CRM Deal"],
    }
