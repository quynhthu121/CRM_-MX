"""Phân quyền theo phạm vi dữ liệu: nhân viên chỉ thấy/sửa Lead & Deal được giao (lead_owner/deal_owner/_assign/owner).
Quản lý (System/Sales Manager/Sales Master Manager) và Administrator thấy tất cả."""
import frappe

FULL_ACCESS_ROLES = {"System Manager", "Sales Manager", "Sales Master Manager"}
OWNER_FIELD = {"CRM Lead": "lead_owner", "CRM Deal": "deal_owner"}


def _full_access(user):
    return user == "Administrator" or bool(FULL_ACCESS_ROLES & set(frappe.get_roles(user)))


def _query(doctype, user):
    user = user or frappe.session.user
    if _full_access(user):
        return ""
    u = frappe.db.escape(user)
    t = f"`tab{doctype}`"
    quoted_user = frappe.db.escape(f'%"{user}"%')
    return (f"({t}.`{OWNER_FIELD[doctype]}` = {u} or {t}.`owner` = {u} "
            f"or {t}.`_assign` like {quoted_user})")


def lead_query(user=None):
    return _query("CRM Lead", user)


def deal_query(user=None):
    return _query("CRM Deal", user)


def has_permission(doc, ptype=None, user=None):
    user = user or frappe.session.user
    if _full_access(user):
        return True
    if ptype == "create" or (doc and doc.is_new()):
        return True
    owner = doc.get(OWNER_FIELD.get(doc.doctype, ""))
    return user in (owner, doc.owner) or f'"{user}"' in (doc.get("_assign") or "")
