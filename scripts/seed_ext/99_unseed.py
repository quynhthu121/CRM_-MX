"""
Script gỡ bỏ có kiểm soát bộ dataset mở rộng EXT-2026-12 (Mục 9).
MẶC ĐỊNH chạy ở chế độ --dry-run (CHỈ IN số lượng + 10 dòng mẫu, KHÔNG XOÁ).
Chỉ xoá khi truyền rõ cờ --confirm-delete. Tuyệt đối KHÔNG chạm bản ghi không có marker EXT-2026-12.

Chạy thử (mặc định):
    docker compose exec -w /home/frappe/frappe-bench/sites frappe ../env/bin/python /workspace/scripts/seed_ext/99_unseed.py dmx.localhost
Xoá thật (chỉ sau khi đã xem dry-run và xác nhận):
    docker compose exec -w /home/frappe/frappe-bench/sites frappe ../env/bin/python /workspace/scripts/seed_ext/99_unseed.py dmx.localhost --confirm-delete
"""
import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import frappe

from common import BATCH_ID, init_frappe, log

# Thứ tự xoá theo phụ thuộc khóa ngoại (con trước, cha sau)
DELETE_ORDER = [
    "DMX Cross-sell Offer",
    "DMX Return Request",
    "DMX Trade-in Appraisal",
    "DMX Installment Application",
    "DMX Social Interaction",
    "DMX Customer Appliance",
    "DMX Service Order",
    "Communication",
    "ToDo",
    "Timesheet",
    "Warranty Claim",
    "Issue",
    "Journal Entry",
    "Payment Entry",
    "Sales Invoice",
    "Delivery Note",
    "Sales Order",
    "Quotation",
    "Stock Entry",
    "Serial No",
    "CRM Deal",
    "CRM Lead",
    "Coupon Code",
    "Pricing Rule",
    "Product Bundle",
    "DMX Cross-sell Rule",
    "DMX Trade-in Price Table",
    "DMX Installment Plan",
    "Contact",
    "CRM Organization",
    "Customer",
    "Item",
    "Supplier",
]


def run_unseed(site, confirm_delete=False):
    init_frappe(site)
    try:
        total_records = 0
        samples = []
        plan = []

        for dt in DELETE_ORDER:
            if not frappe.db.exists("DocType", dt):
                continue
            meta = frappe.get_meta(dt)
            if not meta.has_field("dmx_seed_batch"):
                continue
            rows = frappe.get_all(
                dt,
                filters={"dmx_seed_batch": BATCH_ID},
                fields=["name", "dmx_case_id", "docstatus"] if meta.is_submittable else ["name", "dmx_case_id"],
                order_by="creation desc",
                limit_page_length=2000,
            )
            if rows:
                plan.append((dt, rows))
                total_records += len(rows)
                for r in rows:
                    if len(samples) < 10:
                        samples.append((dt, r.name, r.get("dmx_case_id") or ""))

        print(f"=== KẾ HOẠCH GỠ BỎ DATASET MARKER '{BATCH_ID}' ===", flush=True)
        print(f"Tổng số bản ghi thuộc lô '{BATCH_ID}': {total_records}", flush=True)
        for dt, rows in plan:
            print(f"  - {dt}: {len(rows)}", flush=True)
        print("\n10 dòng mẫu sẽ bị xoá:", flush=True)
        for idx, (dt, nm, cid) in enumerate(samples, start=1):
            print(f"  {idx:2d}. [{dt}] {nm} (case={cid})", flush=True)

        if not confirm_delete:
            print("\n[DRY-RUN] Chưa xoá bản ghi nào. Thêm cờ --confirm-delete để thực thi xoá.", flush=True)
            return

        deleted = 0
        for dt, rows in plan:
            for r in rows:
                try:
                    doc = frappe.get_doc(dt, r.name)
                    if doc.docstatus == 1:
                        doc.cancel()
                    frappe.delete_doc(dt, r.name, force=1, ignore_permissions=True)
                    deleted += 1
                except Exception as exc:
                    log("99_unseed", f"Cảnh báo không xoá được {dt} {r.name}: {exc}")
        frappe.db.commit()
        log("99_unseed", f"HOÀN TẤT GỠ BỎ: Đã xoá {deleted}/{total_records} bản ghi mang marker '{BATCH_ID}'.")
    finally:
        frappe.destroy()


def main():
    parser = argparse.ArgumentParser(description="Gỡ bỏ có kiểm soát dataset EXT-2026-12 (mặc định --dry-run)")
    parser.add_argument("site", nargs="?", default="dmx.localhost")
    parser.add_argument("--confirm-delete", action="store_true", help="Xác nhận xoá thật các bản ghi mang marker EXT-2026-12")
    args = parser.parse_args()
    run_unseed(args.site, confirm_delete=args.confirm_delete)


if __name__ == "__main__":
    main()
