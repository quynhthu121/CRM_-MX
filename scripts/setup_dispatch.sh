#!/bin/bash
# Cài giao diện "Điều phối đơn dịch vụ" (Google Stitch -> Frappe Desk Page) vào custom app dmx_crm_custom.
# Chạy TRONG container frappe, idempotent:
#     docker compose exec frappe bash /workspace/scripts/setup_dispatch.sh
# Việc làm: migrate (tạo DocType) -> nạp dữ liệu mẫu -> bench build -> clear-cache.
set -euo pipefail

SITE="${SITE_NAME:-dmx.localhost}"
BENCH=/home/frappe/frappe-bench
log() { echo -e "\n---------- [dispatch] $* ----------"; }

cd "$BENCH"

log "1/4 bench migrate (DocType DMX Service *, Page dmx-dispatch, Workspace Điều phối DMX)"
bench --site "$SITE" migrate

log "2/4 Nạp dữ liệu mẫu điều phối (idempotent)"
bench --site "$SITE" execute dmx_crm_custom.setup.seed_dispatch.execute

log "3/4 bench build"
bench --site "$SITE" build

log "4/4 clear-cache"
bench --site "$SITE" clear-cache

echo "[dispatch] HOÀN TẤT. Mở: http://${SITE}:${HTTP_PORT:-8088}/app/dmx-dispatch   (nếu chưa thấy: docker compose restart frappe)"
