#!/bin/bash
# Giai đoạn 2: Developer Mode + Custom App dmx_crm_custom + Product Sync + Costing ABC.
# Chạy TRONG container frappe (idempotent, chạy lại nhiều lần an toàn):
#     docker compose exec frappe bash /workspace/scripts/setup_phase2.sh
# Cũng được docker/init.sh gọi tự động khi dựng container mới.
set -euo pipefail

SITE="${SITE_NAME:-dmx.localhost}"
BENCH=/home/frappe/frappe-bench
SCRIPTS=/workspace/scripts
export REPO_DIR=/workspace

log() { echo -e "\n---------- [phase2] $* ----------"; }

cd "$BENCH"

log "1/5 Bật developer_mode"
bench --site "$SITE" set-config developer_mode 1
bench --site "$SITE" clear-cache

log "2/5 Custom App dmx_crm_custom"
bash "$SCRIPTS/setup_custom_app.sh" all

log "3/5 Bidirectional Product Sync"
(cd sites && $BENCH/env/bin/python "$SCRIPTS/configure_product_sync.py" "$SITE") \
  || echo "[phase2] CẢNH BÁO: chưa bật được Product Sync (xem log phía trên)"

log "4/5 Cost Center + Activity Type (Costing ABC)"
(cd sites && $BENCH/env/bin/python "$SCRIPTS/configure_abc_costing.py" "$SITE")

log "5/6 Giao diện Điều phối đơn dịch vụ (migrate + dữ liệu mẫu + build)"
bash "$SCRIPTS/setup_dispatch.sh" \
  || echo "[phase2] CẢNH BÁO: chưa cài được giao diện Điều phối (xem log phía trên)"

log "5.5/6 Custom Fields + Dữ liệu mẫu A4.2.2 + Webhook A4.8 (idempotent)"
(cd sites && "$BENCH/env/bin/python" "$SCRIPTS/setup_custom_fields.py" "$SITE") || echo "[phase2] CẢNH BÁO: setup_custom_fields.py lỗi"
(cd sites && "$BENCH/env/bin/python" "$SCRIPTS/setup_lead_form.py" "$SITE") || echo "[phase2] CẢNH BÁO: setup_lead_form.py lỗi"
(cd sites && "$BENCH/env/bin/python" "$SCRIPTS/import_a422_csv.py" "$SITE") || echo "[phase2] CẢNH BÁO: import_a422_csv.py lỗi"
(cd sites && "$BENCH/env/bin/python" "$SCRIPTS/setup_part4_dashboard.py" "$SITE") || echo "[phase2] CẢNH BÁO: setup_part4_dashboard.py lỗi"
bench --site "$SITE" execute dmx_crm_custom.api_a49.seed_a49_a410_demo_data || echo "[phase2] CẢNH BÁO: seed_a49_a410_demo_data lỗi"
# Đảm bảo 2 Server Script cũ đã tắt để không xung đột với dmx_crm_custom.api_webhook
(cd sites && "$BENCH/env/bin/python" -c 'import frappe; frappe.init(site="'"$SITE"'", sites_path="."); frappe.connect(); frappe.set_user("Administrator"); [frappe.db.set_value("Server Script", n, "disabled", 1) for n in ("DMX WordPress Lead Webhook", "DMX WooCommerce Order Webhook") if frappe.db.exists("Server Script", n)]; frappe.db.commit(); frappe.destroy()') || true

log "5.8/6 Chuẩn hóa Rubric 2026 (4 thành viên @gm.uit.edu.vn, Automation Rules, AI Agent, Pipeline sạch)"
(cd sites && "$BENCH/env/bin/python" "$SCRIPTS/standardize_rubric_2026.py" "$SITE") || echo "[phase2] CẢNH BÁO: standardize_rubric_2026.py lỗi"
(cd sites && "$BENCH/env/bin/python" "$SCRIPTS/setup_rbac_permissions.py" "$SITE") || echo "[phase2] CẢNH BÁO: setup_rbac_permissions.py lỗi"

log "6/6 Xoá cache"
bench --site "$SITE" clear-cache
echo "[phase2] HOÀN TẤT. Nếu app mới chưa hiện trên web: docker compose restart frappe"
