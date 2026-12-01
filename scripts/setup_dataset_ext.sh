#!/bin/bash
# Runner nạp bộ dataset mở rộng 4 quy trình Điện Máy Xanh (EXT-2026-12)
# Idempotent: chạy lại nhiều lần không tạo bản ghi trùng lặp.
#
# Cách chạy từ Windows PowerShell tại thư mục gốc repo:
#   docker compose exec frappe bash /workspace/scripts/setup_dataset_ext.sh
# Hoặc chạy thử (--dry-run):
#   docker compose exec frappe bash /workspace/scripts/setup_dataset_ext.sh --dry-run
set -euo pipefail

SITE="${SITE_NAME:-dmx.localhost}"
BENCH=/home/frappe/frappe-bench
SEED_DIR=/workspace/scripts/seed_ext
DRY_RUN="${1:-}"

log() { echo -e "\n========== [dataset_ext] $* =========="; }

cd "$BENCH"

if [ "$DRY_RUN" != "--dry-run" ]; then
  log "0/6 Đảm bảo chế độ an toàn email & migrate 7 DocType mới"
  bench --site "$SITE" set-config mute_emails 1
  bench --site "$SITE" set-config pause_scheduler 1
  bench --site "$SITE" migrate
  bench --site "$SITE" clear-cache
fi

run_py() {
  local script="$1"
  log "Chạy $script $DRY_RUN"
  (cd "$BENCH/sites" && "$BENCH/env/bin/python" "$SEED_DIR/$script" "$SITE" $DRY_RUN)
}

run_py "10_master.py"
run_py "20_installment.py"
run_py "30_tradein.py"
run_py "40_aftersales.py"
run_py "50_crosssell.py"
run_py "60_journeys.py"

if [ "$DRY_RUN" != "--dry-run" ]; then
  log "6/6 Kiểm chứng toàn diện (90_verify.py)"
  (cd "$BENCH/sites" && "$BENCH/env/bin/python" "$SEED_DIR/90_verify.py" "$SITE")
fi

log "HOÀN TẤT RUNNER DATASET MỞ RỘNG (EXT-2026-12)."
