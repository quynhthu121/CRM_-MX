"""
Gọn form CRM Lead cho Điện Máy Xanh (idempotent, chạy lại an toàn):
  1. Thêm Custom Field `custom_customer_note` (Ghi chú của khách) để không phải nhét ghi chú vào Bình luận.
  2. Đổi nhãn `first_name` thành "Họ và tên" (tên người Việt lưu 1 ô, không tách Họ/Tên).
  3. Ẩn các trường/tab thừa trên form Desk (/app/crm-lead) bằng Property Setter (hoàn tác được qua Customize Form).
     Form Người dùng (/app/user) cũng được gọn tương tự: giữ "Họ và tên", ẩn Tên đệm / Họ / Tên đầy đủ.
  4. Gỡ các trường thừa khỏi CRM Fields Layout (giao diện /crm: Quick Entry, Side Panel, Data Fields).
  5. (Tuỳ chọn) Chuẩn hoá Lead cũ do form WordPress tạo: gộp Họ+Tên và đưa dữ liệu từ Bình luận vào trường.
     Mặc định chỉ XEM TRƯỚC (không ghi). Thêm --apply để ghi thật.

Chạy trong container frappe (đứng ở frappe-bench/sites):
    ../env/bin/python /workspace/scripts/setup_lead_form.py dmx.localhost
    ../env/bin/python /workspace/scripts/setup_lead_form.py dmx.localhost --fix-existing          # xem trước
    ../env/bin/python /workspace/scripts/setup_lead_form.py dmx.localhost --fix-existing --apply  # ghi thật
"""
import json
import sys

import frappe
from frappe.custom.doctype.custom_field.custom_field import create_custom_fields

ARGS = [a for a in sys.argv[1:] if not a.startswith("--")]
SITE = ARGS[0] if ARGS else "dmx.localhost"
FIX_EXISTING = "--fix-existing" in sys.argv
APPLY = "--apply" in sys.argv

DT = "CRM Lead"

# Trường dữ liệu thừa: ẩn trên form Desk và gỡ khỏi layout /crm.
# `first_name` giữ lại và đổi nhãn thành "Họ và tên"; `lead_name` (Tên đầy đủ) chỉ là bản sao nên ẩn.
HIDE_FIELDS = ["salutation", "middle_name", "last_name", "lead_name"]
STRIP_FROM_LAYOUT = ["salutation", "middle_name", "last_name"]

# Tab thừa trên form Desk: khớp theo nhãn (tiếng Anh gốc hoặc đã dịch), không phân biệt hoa thường.
HIDE_TAB_KEYWORDS = ["sync", "đồng bộ", "lost", "thất bại"]

NOTE_FIELD = "custom_customer_note"
KEEP_FIELDS = {"first_name", "mobile_no", "email", "status", "source", "lead_owner"}


def log(msg):
    print(f"[lead-form] {msg}", flush=True)


def ensure_note_field():
    meta = frappe.get_meta(DT)
    if meta.has_field(NOTE_FIELD):
        log(f"Đã có custom field {NOTE_FIELD}.")
        return
    if not meta.has_field("custom_vip_tier"):
        raise SystemExit("[lead-form] LỖI: chưa có custom_vip_tier. Chạy scripts/setup_custom_fields.py trước.")
    create_custom_fields({
        DT: [{
            "fieldname": NOTE_FIELD,
            "label": "Ghi chú của khách",
            "fieldtype": "Small Text",
            "insert_after": "custom_vip_tier",
        }]
    }, update=True)
    log(f"Đã tạo custom field {NOTE_FIELD}.")


def set_prop(fieldname, prop, value, ptype, dt=DT):
    frappe.make_property_setter({
        "doctype": dt, "fieldname": fieldname, "property": prop,
        "value": value, "property_type": ptype,
    })


def tidy_desk_form():
    meta = frappe.get_meta(DT)
    set_prop("first_name", "label", "Họ và tên", "Data")
    log("Nhãn first_name -> 'Họ và tên'.")

    for fn in HIDE_FIELDS:
        df = meta.get_field(fn)
        if not df:
            log(f"  (bỏ qua) {fn}: không có trên {DT}")
            continue
        if fn in KEEP_FIELDS or df.reqd:
            log(f"  (giữ) {fn}: trường bắt buộc/cần thiết")
            continue
        set_prop(fn, "hidden", 1, "Check")
        log(f"  Ẩn trường: {fn} ({df.label})")

    for df in meta.fields:
        if df.fieldtype != "Tab Break":
            continue
        labels = " ".join([(df.label or ""), frappe._(df.label or "")]).lower()
        if any(k in labels for k in HIDE_TAB_KEYWORDS):
            set_prop(df.fieldname, "hidden", 1, "Check")
            log(f"  Ẩn tab: {df.fieldname} ({df.label})")


# Form Người dùng (User): first_name là trường bắt buộc nên không thể bỏ -> đổi nhãn thành "Họ và tên";
# full_name chỉ là bản sao tự tính nên ẩn cùng với Tên đệm / Họ.
USER_HIDE_FIELDS = ["middle_name", "last_name", "full_name"]


def tidy_user_form():
    meta = frappe.get_meta("User")
    set_prop("first_name", "label", "Họ và tên", "Data", dt="User")
    log("User: nhãn first_name -> 'Họ và tên'.")
    for fn in USER_HIDE_FIELDS:
        df = meta.get_field(fn)
        if not df:
            log(f"  (bỏ qua) User.{fn}: không tồn tại")
            continue
        if df.reqd:
            log(f"  (giữ) User.{fn}: bắt buộc")
            continue
        set_prop(fn, "hidden", 1, "Check", dt="User")
        log(f"  User: ẩn trường {fn} ({df.label})")
    frappe.clear_cache(doctype="User")


def strip_fields(node, names):
    """Gỡ trường khỏi layout (dạng tabs/sections/columns/fields), bỏ cột/section rỗng."""
    if isinstance(node, list):
        out = [strip_fields(x, names) for x in node]
        return [x for x in out if x is not None]
    if not isinstance(node, dict):
        return node
    if isinstance(node.get("fields"), list):
        node["fields"] = [
            f for f in node["fields"]
            if (f if isinstance(f, str) else (f or {}).get("fieldname")) not in names
        ]
        if not node["fields"] and "name" in node:
            return None
    for key in ("columns", "sections"):
        if isinstance(node.get(key), list):
            node[key] = strip_fields(node[key], names)
            if not node[key] and key == "columns":
                return None
    return node


def add_note_to_dmx_section(node):
    """Thêm custom_customer_note vào cột cuối của section dmx_custom_section (nếu chưa có)."""
    if isinstance(node, list):
        for x in node:
            add_note_to_dmx_section(x)
    elif isinstance(node, dict):
        if node.get("name") == "dmx_custom_section" and node.get("columns"):
            if NOTE_FIELD not in json.dumps(node):
                node["columns"][-1]["fields"].append(NOTE_FIELD)
        for key in ("columns", "sections"):
            if isinstance(node.get(key), list):
                add_note_to_dmx_section(node[key])


def tidy_layouts():
    if not frappe.db.exists("DocType", "CRM Fields Layout"):
        log("Không có CRM Fields Layout – bỏ qua.")
        return
    for row in frappe.get_all("CRM Fields Layout", filters={"dt": DT}, fields=["name", "type", "layout"]):
        try:
            data = json.loads(row.layout or "[]")
        except Exception:
            continue
        data = strip_fields(data, set(STRIP_FROM_LAYOUT))
        add_note_to_dmx_section(data)
        frappe.db.set_value("CRM Fields Layout", row.name, "layout", json.dumps(data, ensure_ascii=False))
        log(f"Đã gọn layout '{row.name}' ({row.type}).")


def map_payment(text):
    t = (text or "").lower()
    if "trả góp" in t:
        return "Trả góp 0% (Đối tác tài chính)"
    if "chuyển khoản" in t or "thẻ" in t:
        return "Chuyển khoản / QR"
    return "Tiền mặt (COD)"


def parse_wp_comment(html):
    out = {}
    for part in (html or "").replace("<br>", "\n").split("\n"):
        for prefix, key in (("Sản phẩm quan tâm:", "product"), ("Thanh toán dự kiến:", "payment"),
                            ("Ghi chú khách hàng:", "note")):
            if part.strip().startswith(prefix):
                out[key] = part.strip()[len(prefix):].strip()
    return out


def fix_existing():
    comments = frappe.get_all(
        "Comment",
        filters={"reference_doctype": DT, "comment_type": "Comment", "content": ["like", "%Sản phẩm quan tâm:%"]},
        fields=["reference_name", "content"],
    )
    todo = []
    for c in comments:
        lead = frappe.db.get_value(DT, c.reference_name,
                                   ["name", "first_name", "last_name", "custom_product_interest",
                                    "custom_payment_method", NOTE_FIELD], as_dict=True)
        if not lead:
            continue
        parsed = parse_wp_comment(c.content)
        full = " ".join(((lead.first_name or "") + " " + (lead.last_name or "")).split())
        changes = {}
        if lead.last_name:
            changes.update(first_name=full, last_name="", lead_name=full)
        if parsed.get("product") and not lead.custom_product_interest:
            changes["custom_product_interest"] = parsed["product"]
        if parsed.get("payment") and not lead.custom_payment_method:
            changes["custom_payment_method"] = map_payment(parsed["payment"])
        if parsed.get("note") and not lead.get(NOTE_FIELD):
            changes[NOTE_FIELD] = parsed["note"]
        if changes:
            todo.append((lead.name, lead.first_name, lead.last_name, changes))

    # Lead do webhook WooCommerce/Shopee tạo cũng bị tách Họ/Tên -> gộp lại.
    seen = {t[0] for t in todo}
    for lead in frappe.get_all(DT, filters={"last_name": ["not in", ["", None]]},
                               fields=["name", "first_name", "last_name"]):
        if lead.name in seen:
            continue
        full = " ".join(((lead.first_name or "") + " " + (lead.last_name or "")).split())
        todo.append((lead.name, lead.first_name, lead.last_name,
                     {"first_name": full, "last_name": "", "lead_name": full}))

    print(f"\n[lead-form] Lead cũ từ form WordPress cần chuẩn hoá: {len(todo)}")
    for name, fn, ln, ch in todo[:10]:
        print(f"  {name}: '{fn}' + '{ln}' -> {ch}")
    if not APPLY:
        print("[lead-form] Chế độ XEM TRƯỚC – chưa ghi gì. Thêm --apply để ghi thật.")
        return
    for name, _fn, _ln, ch in todo:
        frappe.db.set_value(DT, name, ch, update_modified=False)
    log(f"Đã cập nhật {len(todo)} Lead.")


def main():
    frappe.init(site=SITE, sites_path=".")
    frappe.connect()
    frappe.set_user("Administrator")
    try:
        ensure_note_field()
        tidy_desk_form()
        tidy_user_form()
        tidy_layouts()
        if FIX_EXISTING:
            fix_existing()
        frappe.db.commit()
        frappe.clear_cache(doctype=DT)
        print("\n[lead-form] ===== CÁC TRƯỜNG HIỆN CÒN HIỂN THỊ TRÊN CRM LEAD (form Desk) =====")
        for df in frappe.get_meta(DT).fields:
            if df.fieldtype in ("Section Break", "Column Break"):
                continue
            print(f"  {'[ẨN]' if df.hidden else '     '} {df.fieldname:32s} {df.fieldtype:14s} {df.label or ''}")
        print("[lead-form] Hoàn tất. Chạy 'bench --site dmx.localhost clear-cache' rồi F5 trình duyệt.")
    finally:
        frappe.destroy()


if __name__ == "__main__":
    main()
