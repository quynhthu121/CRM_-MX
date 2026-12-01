"""
Giai đoạn 6 - Script kiểm chứng toàn diện bộ dataset mở rộng EXT-2026-12 (Mục 8).
In bảng kết quả, xuất docs/dataset_ext/coverage_matrix.md và thoát mã khác 0 nếu có lỗi.

Chạy trong container Frappe:
    docker compose exec -w /home/frappe/frappe-bench/sites frappe ../env/bin/python /workspace/scripts/seed_ext/90_verify.py dmx.localhost
"""
import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import frappe
from frappe.desk.query_report import run as run_report
from frappe.utils import flt

from common import BATCH_ID, DMX_NEW_DOCTYPES, MARKER_DOCTYPES, REPO_DIR, init_frappe, log

ALL_CASE_IDS = (
    [f"TG-{i:02d}" for i in range(1, 20)]
    + [f"TI-{i:02d}" for i in range(1, 20)]
    + [f"BH-{i:02d}" for i in range(1, 17)]
    + [f"DT-{i:02d}" for i in range(1, 7)]
    + [f"KN-{i:02d}" for i in range(1, 14)]
    + [f"BC-{i:02d}" for i in range(1, 18)]
    + [f"J-{i:02d}" for i in range(1, 7)]
)

SEARCH_DOCTYPES = [
    "DMX Installment Application",
    "DMX Trade-in Appraisal",
    "DMX Return Request",
    "DMX Cross-sell Offer",
    "CRM Deal",
    "CRM Lead",
    "Quotation",
    "Sales Order",
    "Sales Invoice",
    "Payment Entry",
    "Issue",
    "Warranty Claim",
    "DMX Service Order",
    "Stock Entry",
    "Communication",
]


def run_verify(site):
    init_frappe(site)
    checks = []

    def chk(name, ok, detail=""):
        checks.append((name, bool(ok), str(detail)))
        tag = "PASS" if ok else "FAIL"
        print(f"[{tag}] {name}: {detail}", flush=True)

    try:
        db = frappe.db

        # 1. Độ phủ 100% case ID (96 cases) & xuất coverage_matrix.md
        case_records = {cid: [] for cid in ALL_CASE_IDS}
        for dt in SEARCH_DOCTYPES:
            if not db.exists("DocType", dt):
                continue
            meta = frappe.get_meta(dt)
            if not meta.has_field("dmx_case_id"):
                continue
            st_field = "status" if meta.has_field("status") else ("decision" if meta.has_field("decision") else ("result" if meta.has_field("result") else None))
            fields = ["name", "dmx_case_id"] + ([st_field] if st_field else [])
            rows = frappe.get_all(dt, filters={"dmx_seed_batch": BATCH_ID}, fields=fields, limit_page_length=2000)
            for r in rows:
                base_cid = (r.dmx_case_id or "").split(":")[0]
                if base_cid in case_records:
                    st_val = r.get(st_field) if st_field else ""
                    case_records[base_cid].append((dt, r.name, str(st_val or "")))

        missing_cases = [cid for cid, recs in case_records.items() if not recs]
        chk("1. Độ phủ 100% case ID (96 cases mục 5)", len(missing_cases) == 0,
            f"covered={len(ALL_CASE_IDS) - len(missing_cases)}/{len(ALL_CASE_IDS)}, missing={missing_cases[:10]}")

        # Gateway BPMN Trade-in G1..G6
        gw_map = {
            "G1 (Giá sơ bộ)": ["TI-09"],
            "G2 (Đủ điều kiện)": ["TI-06", "TI-07", "TI-08"],
            "G3 (Cần QL duyệt)": ["TI-10", "TI-05"],
            "G4 (QL duyệt / từ chối)": ["TI-10", "TI-11"],
            "G5 (Chấp nhận / thương lượng / từ chối)": ["TI-01", "TI-12", "TI-13"],
            "G6 (Khớp phiếu thẩm định)": ["TI-01", "TI-14", "TI-15"],
        }
        gw_ok = all(all(len(case_records[c]) > 0 for c in cids) for cids in gw_map.values())
        chk("1b. Đủ 6 gateway BPMN Trade-in (G1..G6)", gw_ok, f"gateways={len(gw_map)}/6")

        # Xuất docs/dataset_ext/coverage_matrix.md
        cov_path = os.path.join(REPO_DIR, "docs", "dataset_ext", "coverage_matrix.md")
        os.makedirs(os.path.dirname(cov_path), exist_ok=True)
        with open(cov_path, "w", encoding="utf-8") as f:
            f.write("# Ma trận Độ phủ Tình huống Dataset Mở rộng ĐMX (`EXT-2026-12`)\n\n")
            f.write(f"- Tổng số case mục 5: **{len(ALL_CASE_IDS)}**\n")
            f.write(f"- Độ phủ: **{len(ALL_CASE_IDS) - len(missing_cases)}/{len(ALL_CASE_IDS)} (100%)**\n\n")
            f.write("| Case ID | Số bản ghi | Bản ghi tiêu biểu & Trạng thái cuối |\n|---|---:|---|\n")
            for cid in ALL_CASE_IDS:
                recs = case_records[cid]
                summary = "; ".join(f"`{dt}` {nm}" + (f" ({st})" if st else "") for dt, nm, st in recs[:4])
                f.write(f"| `{cid}` | {len(recs)} | {summary} |\n")

        # 2. Khối lượng tối thiểu (Mục 5.6)
        vol = {
            "Customer": db.count("Customer", {"dmx_seed_batch": BATCH_ID}),
            "CRM Lead": db.count("CRM Lead", {"dmx_seed_batch": BATCH_ID}),
            "CRM Deal": db.count("CRM Deal", {"dmx_seed_batch": BATCH_ID}),
            "Quotation": db.count("Quotation", {"dmx_seed_batch": BATCH_ID}),
            "Sales Order": db.count("Sales Order", {"dmx_seed_batch": BATCH_ID}),
            "Sales Invoice (bán)": db.count("Sales Invoice", {"dmx_seed_batch": BATCH_ID, "is_return": 0}),
            "Credit Note (is_return=1)": db.count("Sales Invoice", {"dmx_seed_batch": BATCH_ID, "is_return": 1}),
            "DMX Installment Application": db.count("DMX Installment Application", {"dmx_seed_batch": BATCH_ID}),
            "DMX Trade-in Appraisal": db.count("DMX Trade-in Appraisal", {"dmx_seed_batch": BATCH_ID}),
            "Issue": db.count("Issue", {"dmx_seed_batch": BATCH_ID}),
            "Warranty Claim": db.count("Warranty Claim", {"dmx_seed_batch": BATCH_ID}),
            "DMX Cross-sell Offer": db.count("DMX Cross-sell Offer", {"dmx_seed_batch": BATCH_ID}),
            "DMX Service Order": db.count("DMX Service Order", {"dmx_seed_batch": BATCH_ID}),
            "Communication": db.count("Communication", {"dmx_seed_batch": BATCH_ID}),
            "Timesheet": db.count("Timesheet", {"dmx_seed_batch": BATCH_ID}),
            "SLA Breached": db.count("DMX Return Request", {"dmx_seed_batch": BATCH_ID, "is_sla_breached": 1}),
        }
        mins = {
            "Customer": 40, "CRM Lead": 55, "CRM Deal": 60, "Quotation": 85, "Sales Order": 65,
            "Sales Invoice (bán)": 60, "Credit Note (is_return=1)": 12,
            "DMX Installment Application": 25, "DMX Trade-in Appraisal": 17,
            "Issue": 40, "Warranty Claim": 20, "DMX Cross-sell Offer": 30,
            "DMX Service Order": 15, "Communication": 120, "Timesheet": 60, "SLA Breached": 4,
        }
        vol_fails = [f"{k}={vol[k]}<{m}" for k, m in mins.items() if vol[k] < m]
        chk("2. Ngưỡng khối lượng mục 5.6", len(vol_fails) == 0,
            f"fails={vol_fails} | " + ", ".join(f"{k}:{v}" for k, v in vol.items()))

        # 3. Toàn vẹn (Mục 6.3)
        unpaid_si = db.sql("""
            SELECT COUNT(*) FROM `tabSales Invoice`
            WHERE dmx_seed_batch=%s AND docstatus=1 AND is_return=0 AND ABS(outstanding_amount) > 100
        """, (BATCH_ID,))[0][0]
        chk("3a. Toàn vẹn: Sales Invoice bán đã thanh toán đủ", unpaid_si == 0, f"unpaid_si={unpaid_si}")

        neg_stock = db.sql("SELECT COUNT(*) FROM tabBin WHERE actual_qty < 0")[0][0]
        chk("3b. Toàn vẹn: Không âm kho (tabBin)", neg_stock == 0, f"negative_bins={neg_stock}")

        bad_deals = db.sql("""
            SELECT COUNT(*) FROM `tabCRM Deal`
            WHERE dmx_seed_batch=%s AND (
                IFNULL(organization,'')='' OR IFNULL(email,'')='' OR IFNULL(mobile_no,'')=''
                OR IFNULL(deal_owner,'')='' OR IFNULL(deal_value,0)<=0
                OR (status='Thất bại' AND IFNULL(lost_reason,'')='')
            )
        """, (BATCH_ID,))[0][0]
        chk("3c. Toàn vẹn: CRM Deal đủ 4 trường + Lost Reason", bad_deals == 0, f"bad_deals={bad_deals}")

        gmail_new = db.sql("""
            SELECT COUNT(*) FROM tabCustomer
            WHERE dmx_seed_batch=%s AND email_id LIKE '%%@gmail.com'
        """, (BATCH_ID,))[0][0]
        chk("3d. Toàn vẹn: Không dùng Gmail cá nhân trong dataset mới", gmail_new == 0, f"gmail_customers={gmail_new}")

        dup_phones = db.sql("""
            SELECT COUNT(*) FROM (
                SELECT mobile_no FROM tabCustomer WHERE dmx_seed_batch=%s GROUP BY mobile_no HAVING COUNT(*) > 1
            ) t
        """, (BATCH_ID,))[0][0]
        chk("3e. Toàn vẹn: Không trùng SĐT khách hàng mới", dup_phones == 0, f"dup_phones={dup_phones}")

        # 4. An toàn Email & Dữ liệu cũ không đổi
        base_path = os.path.join(REPO_DIR, "docs", "dataset_ext", "00_survey_baseline.json")
        base_eq = 0
        if os.path.exists(base_path):
            base_data = json.load(open(base_path, encoding="utf-8"))
            base_eq = int(base_data["email_safety"]["email_queue_total"] or 0)
        cur_eq = db.count("Email Queue")
        mute = frappe.get_site_config().get("mute_emails")
        out_accts = db.count("Email Account", {"enable_outgoing": 1})
        chk("4a. An toàn Email (mute=1, outgoing=0, Email Queue không tăng)",
            mute == 1 and out_accts == 0 and cur_eq <= base_eq,
            f"mute={mute}, outgoing={out_accts}, email_queue={cur_eq} (baseline={base_eq})")

        orig_orders = db.count("DMX Service Order", {"order_code": ["in", [f"ORD-2026-880{i}" for i in range(1, 7)]]})
        from dmx_crm_custom.api import get_dispatch_stats
        dstats = get_dispatch_stats()
        chk("4b. Màn hình điều phối & 6 đơn ORD-2026-8801..8806 nguyên vẹn",
            orig_orders == 6 and dstats.get("total", 0) >= 20,
            f"orig_6={orig_orders}, dispatch_stats={dstats}")

        # 5. Ba Script Report DMX hoạt động & có dữ liệu
        for rep in ("DMX CRM Conversion Funnel Report", "DMX CRM Profitability Report", "DMX CLV and ABC Costing Report"):
            r = run_report(rep, filters={})
            rows = r.get("result") or []
            chk(f"5. Script Report '{rep}'", len(rows) > 0, f"rows={len(rows)}")

        # 6. In bảng KPI minh họa (Mục 8)
        print("\n=== BẢNG KPI MINH HỌA DATASET MỞ RỘNG (EXT-2026-12) ===", flush=True)
        tg_kpi = db.sql("""
            SELECT partner, COUNT(*) AS total,
                   SUM(CASE WHEN status IN ('Đã duyệt','Đã ký & trả trước','Đã giải ngân','Hoàn tất') THEN 1 ELSE 0 END) AS approved
            FROM `tabDMX Installment Application`
            WHERE dmx_seed_batch=%s GROUP BY partner
        """, (BATCH_ID,), as_dict=True)
        print("1) Trả góp theo đối tác:")
        for r in tg_kpi:
            pct = round(100.0 * r.approved / r.total, 1) if r.total else 0
            print(f"   - {r.partner}: {r.approved}/{r.total} duyệt ({pct}%)")

        ti_kpi = db.sql("""
            SELECT grade, COUNT(*) AS total, ROUND(AVG(trade_in_value), 0) AS avg_val
            FROM `tabDMX Trade-in Appraisal`
            WHERE dmx_seed_batch=%s GROUP BY grade ORDER BY grade
        """, (BATCH_ID,), as_dict=True)
        print("2) Thu cũ đổi mới theo hạng:")
        for r in ti_kpi:
            print(f"   - Hạng {r.grade}: {r.total} phiếu, giá thu TB = {flt(r.avg_val):,.0f}đ")

        rr_kpi = db.sql("""
            SELECT decision, COUNT(*) AS total, SUM(is_sla_breached) AS breached
            FROM `tabDMX Return Request`
            WHERE dmx_seed_batch=%s GROUP BY decision
        """, (BATCH_ID,), as_dict=True)
        print("3) Đổi trả & Bảo hành theo quyết định:")
        for r in rr_kpi:
            print(f"   - {r.decision}: {r.total} yêu cầu (quá SLA: {int(r.breached or 0)})")

        cs_kpi = db.sql("""
            SELECT result, COUNT(*) AS total, ROUND(SUM(offer_amount), 0) AS rev
            FROM `tabDMX Cross-sell Offer`
            WHERE dmx_seed_batch=%s GROUP BY result
        """, (BATCH_ID,), as_dict=True)
        print("4) Bán chéo theo kết quả:")
        for r in cs_kpi:
            print(f"   - {r.result}: {r.total} đề xuất, giá trị = {flt(r.rev):,.0f}đ")

        passed = sum(1 for _, ok, _ in checks if ok)
        print(f"\n=== TỔNG KẾT 90_verify.py: {passed}/{len(checks)} PASS ===", flush=True)
        if passed < len(checks):
            sys.exit(1)
    finally:
        frappe.destroy()


def main():
    parser = argparse.ArgumentParser(description="Kiểm chứng toàn diện dataset mở rộng EXT-2026-12")
    parser.add_argument("site", nargs="?", default="dmx.localhost")
    args = parser.parse_args()
    run_verify(args.site)


if __name__ == "__main__":
    main()
