"""Keep the display name and Sales Person key consistent for the UIT account."""

GIA_HAN_EMAIL = "24520449@gm.uit.edu.vn"
GIA_HAN_FIRST_NAME = "Nguyễn Ngô Gia"
GIA_HAN_LAST_NAME = "Hân"
GIA_HAN_FULL_NAME = f"{GIA_HAN_FIRST_NAME} {GIA_HAN_LAST_NAME}"
_LEGACY_NAME = "Ngô Gia Hân"


def normalize_gia_han_sales_person(frappe):
    """Rename an existing linked Sales Person in place; never merge records."""
    employees = frappe.get_all(
        "Employee", filters={"user_id": GIA_HAN_EMAIL}, pluck="name", limit_page_length=2
    )
    doctype = "Sales Person"
    canonical = frappe.db.get_value(
        doctype, GIA_HAN_FULL_NAME, ["employee", "sales_person_name"], as_dict=True
    )
    legacy = frappe.db.get_value(
        doctype, _LEGACY_NAME, ["employee", "sales_person_name"], as_dict=True
    )
    if not canonical and not legacy:
        return
    if len(employees) != 1:
        frappe.throw("Không xác định duy nhất hồ sơ nhân viên Nguyễn Ngô Gia Hân.")
    employee = employees[0]
    if canonical and canonical.employee != employee:
        frappe.throw("Tên Nguyễn Ngô Gia Hân đang gắn với hồ sơ bán hàng khác.")
    if legacy and legacy.employee != employee:
        if canonical:
            return
        frappe.throw("Tên cũ đang gắn với hồ sơ bán hàng khác; không tự đổi tên.")
    if canonical and legacy:
        frappe.throw("Có hai hồ sơ bán hàng cùng nhân viên; không tự gộp.")

    if legacy:
        frappe.rename_doc(doctype, _LEGACY_NAME, GIA_HAN_FULL_NAME, merge=False)
    if legacy or canonical.sales_person_name != GIA_HAN_FULL_NAME:
        frappe.db.set_value(doctype, GIA_HAN_FULL_NAME, "sales_person_name", GIA_HAN_FULL_NAME)
