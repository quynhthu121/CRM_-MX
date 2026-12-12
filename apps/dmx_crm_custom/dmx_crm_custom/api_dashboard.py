"""
API tính KPI động cho Number Cards trên Dashboard tổng hợp Điện Máy Xanh (A4.6 & A4.9.2).
Quy ước: Deal thắng = trạng thái "Hoàn tất" (khớp api.py và Profitability Report).
Hỗ trợ gọi không tham số (mặc định toàn thời gian) hoặc truyền bộ lọc (from_date, to_date, sales_team).
"""
import json

import frappe
from frappe.utils import add_to_date, flt, now_datetime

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


def _scope(query_fn, params):
    """Điều kiện phân quyền; nhân đôi '%' (LIKE theo _assign) khi câu SQL có tham số."""
    cond = query_fn() or "1=1"
    return cond.replace("%", "%%") if params else cond


def _percent(part, total):
    return round(flt(part) / flt(total) * 100.0, 1) if total else 0.0


def _kpi(value, fieldtype, doctype):
    return {"value": value, "fieldtype": fieldtype, "route_options": {}, "route": ["List", doctype]}


@frappe.whitelist()
def kpi_conversion_rate(filters=None):
    _, fconds, fparams = _parse_filters(filters)
    lead_cond = " AND ".join([_scope(lead_query, fparams), *fconds])
    deal_cond = " AND ".join([_scope(deal_query, fparams), *fconds])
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
    lead_cond = " AND ".join([_scope(lead_query, fparams), *fconds])
    deal_cond = " AND ".join([_scope(deal_query, fparams), *fconds])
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
    params = {**fparams, "won": WON}
    deal_cond = " AND ".join([_scope(deal_query, params), *fconds])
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
    params = {**fparams, "won": WON}
    deal_cond = " AND ".join([_scope(deal_query, params), *fconds])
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


@frappe.whitelist()
def kpi_lead_response_minutes(filters=None):
    """P1: số phút trung bình từ lúc tạo Lead đến phản hồi đầu tiên (0 = chưa có Lead nào ghi nhận phản hồi)."""
    _, fconds, fparams = _parse_filters(filters)
    cond = " AND ".join([_scope(lead_query, fparams), *fconds])
    val = frappe.db.sql(
        f"SELECT AVG(COALESCE(NULLIF(first_response_time, 0), TIMESTAMPDIFF(SECOND, creation, first_responded_on))) / 60 "
        f"FROM `tabCRM Lead` WHERE ({cond}) AND (first_response_time > 0 OR first_responded_on >= creation)",
        fparams,
    )[0][0]
    return _kpi(round(flt(val), 1), "Float", "CRM Lead")


@frappe.whitelist()
def kpi_win_rate(filters=None):
    """P2: Deal Hoàn tất / (Hoàn tất + Thất bại)."""
    _, fconds, fparams = _parse_filters(filters)
    params = {**fparams, "won": WON, "lost": "Thất bại"}
    cond = " AND ".join([_scope(deal_query, params), *fconds])
    won, closed = frappe.db.sql(
        f"SELECT SUM(status = %(won)s), COUNT(*) FROM `tabCRM Deal` WHERE ({cond}) AND status IN (%(won)s, %(lost)s)",
        params,
    )[0]
    return _kpi(_percent(won, closed), "Percent", "CRM Deal")


@frappe.whitelist()
def kpi_maintenance_return_rate(filters=None):
    """P3: khách đã quay lại bảo dưỡng / khách có thiết bị đã đến hạn (hoặc đã được nhắc). Lọc ngày theo next_due_date."""
    f = _parse_filters(filters)[0]
    if not frappe.has_permission("DMX Customer Appliance", "read"):
        return _kpi(0.0, "Percent", "DMX Customer Appliance")
    params = {"today": now_datetime().date(), "won": WON, "reminded": "Đã tạo Deal & Gửi mail",
              "done": "Đã hoàn tất", "recalled": "Đã thu hồi / Đổi trả"}
    conds = ["IFNULL(a.reminder_status, '') != %(recalled)s",
             "(a.next_due_date <= %(today)s OR a.reminder_status IN (%(reminded)s, %(done)s))"]
    if f.get("from_date"):
        conds.append("a.next_due_date >= %(from_date)s")
        params["from_date"] = f["from_date"]
    if f.get("to_date"):
        conds.append("a.next_due_date <= %(to_date)s")
        params["to_date"] = f["to_date"]
    if f.get("sales_team"):
        conds.append("EXISTS (SELECT 1 FROM `tabCRM Deal` t WHERE t.erpnext_customer = a.customer "
                     "AND t.custom_sales_team = %(sales_team)s)")
        params["sales_team"] = f["sales_team"]
    due, returned = frappe.db.sql(
        "SELECT COUNT(DISTINCT a.customer), COUNT(DISTINCT CASE WHEN a.reminder_status = %(done)s OR d.status = %(won)s "
        "THEN a.customer END) FROM `tabDMX Customer Appliance` a LEFT JOIN `tabCRM Deal` d ON d.name = a.linked_deal "
        f"WHERE {' AND '.join(conds)}",
        params,
    )[0]
    return _kpi(_percent(returned, due), "Percent", "DMX Customer Appliance")


@frappe.whitelist()
def kpi_urgent_sla_rate(filters=None):
    """P4: tương tác khẩn cấp được giải quyết trong 2 giờ. DocType chưa có giờ giải quyết nên dùng tạm `modified`."""
    f = _parse_filters(filters)[0]
    if not frappe.has_permission("DMX Social Interaction", "read"):
        return _kpi(0.0, "Percent", "DMX Social Interaction")
    params = {"urgent": "Khẩn cấp", "done": "Đã giải quyết", "deadline": add_to_date(now_datetime(), hours=-2)}
    conds = ["s.urgency = %(urgent)s", "(s.status = %(done)s OR s.interaction_time <= %(deadline)s)"]
    if f.get("from_date"):
        conds.append("DATE(s.interaction_time) >= %(from_date)s")
        params["from_date"] = f["from_date"]
    if f.get("to_date"):
        conds.append("DATE(s.interaction_time) <= %(to_date)s")
        params["to_date"] = f["to_date"]
    if f.get("sales_team"):
        conds.append("COALESCE(NULLIF(d.custom_sales_team, ''), l.custom_sales_team) = %(sales_team)s")
        params["sales_team"] = f["sales_team"]
    total, ok = frappe.db.sql(
        "SELECT COUNT(*), SUM(s.status = %(done)s AND TIMESTAMPDIFF(MINUTE, s.interaction_time, s.modified) <= 120) "
        "FROM `tabDMX Social Interaction` s LEFT JOIN `tabCRM Deal` d ON d.name = s.crm_deal "
        f"LEFT JOIN `tabCRM Lead` l ON l.name = s.crm_lead WHERE {' AND '.join(conds)}",
        params,
    )[0]
    return _kpi(_percent(ok, total), "Percent", "DMX Social Interaction")
