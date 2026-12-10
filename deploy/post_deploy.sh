#!/usr/bin/env bash
# Hoàn thiện cấu hình site sau khi stack deploy đã dựng xong (idempotent, chạy lại an toàn).
# Chạy TRONG container frappe của stack deploy:
#   docker compose -f docker-compose.deploy.yml --env-file .env.deploy exec frappe bash /workspace/deploy/post_deploy.sh
# Tuỳ chọn:
#   --keep-developer-mode   không tắt developer_mode (mặc định: tắt)
# Việc làm:
#   1. host_name = https://<DMX_DOMAIN>[:cổng]  (link trong email/PDF/đặt lại mật khẩu)
#   2. webserver_host = 127.0.0.1 (server realtime xác thực socket qua đường nội bộ, không vòng ra Internet)
#   3. developer_mode = 0
#   4. mute_emails = 1 (khi MUTE_EMAILS != 0), tắt incoming/outgoing của mọi Email Account
#   5. Tắt user @gmail.com cũ (khi DISABLE_LEGACY_GMAIL_USERS=1), trừ OWNER_EMAIL/TEACHER_EMAIL
#   6. Bật scheduler, xoá cache
# Sau khi chạy lần đầu: restart container frappe để tiến trình realtime đọc webserver_host.
set -euo pipefail

SITE="${SITE_NAME:-dmx.localhost}"
BENCH=/home/frappe/frappe-bench
KEEP_DEV=0
for a in "$@"; do
  case "$a" in
    --keep-developer-mode) KEEP_DEV=1 ;;
    *) echo "[post_deploy] Tham số không hợp lệ: $a" >&2; exit 2 ;;
  esac
done

log() { echo "[post_deploy] $*"; }

[ -n "${DMX_DOMAIN:-}" ] || { log "LỖI: thiếu DMX_DOMAIN"; exit 1; }
[ -f "$BENCH/.dmx_ready" ] || { log "LỖI: bench chưa dựng xong (chưa có .dmx_ready) – chờ init.sh chạy xong"; exit 1; }
cd "$BENCH"

PORT="${DMX_PUBLIC_PORT:-443}"
if [ "$PORT" = "443" ]; then HOST_URL="https://$DMX_DOMAIN"; else HOST_URL="https://$DMX_DOMAIN:$PORT"; fi

log "1/6 host_name = $HOST_URL"
bench --site "$SITE" set-config host_name "$HOST_URL"

log "2/6 webserver_host = 127.0.0.1 (realtime)"
bench set-config -g webserver_host 127.0.0.1

if [ "$KEEP_DEV" -eq 1 ]; then
  log "3/6 Giữ developer_mode (theo tham số)"
else
  log "3/6 developer_mode = 0"
  bench --site "$SITE" set-config developer_mode 0
fi

log "4-5/6 Email & user Gmail cũ"
if [ "${MUTE_EMAILS:-1}" != "0" ]; then
  bench --site "$SITE" set-config mute_emails 1
fi
(cd sites && "$BENCH/env/bin/python" - "$SITE" <<'PY'
import os
import sys

import frappe

site = sys.argv[1]
frappe.init(site=site, sites_path=".")
frappe.connect()
frappe.set_user("Administrator")
try:
    for name in frappe.get_all("Email Account", pluck="name"):
        frappe.db.set_value("Email Account", name, {
            "enable_incoming": 0, "default_incoming": 0,
            "enable_outgoing": 0, "default_outgoing": 0,
        })
    if os.environ.get("DISABLE_LEGACY_GMAIL_USERS", "").strip() == "1":
        keep = {(os.environ.get(k) or "").strip().lower() for k in ("OWNER_EMAIL", "TEACHER_EMAIL")} - {""}
        users = frappe.get_all("User", filters={"enabled": 1, "name": ["like", "%@gmail.com"]}, pluck="name")
        for u in users:
            if u.lower() in keep:
                print(f"[post_deploy]   giữ nguyên {u[:3]}***@gmail.com (OWNER/TEACHER)")
                continue
            frappe.db.set_value("User", u, "enabled", 0)
            print(f"[post_deploy]   đã tắt {u[:3]}***@gmail.com")
        if not users:
            print("[post_deploy]   không còn user @gmail.com nào bật")
    frappe.db.commit()
finally:
    frappe.destroy()
PY
)

log "6/6 Bật scheduler + xoá cache"
bench --site "$SITE" enable-scheduler
bench --site "$SITE" clear-cache

log "HOÀN TẤT. Lần đầu chạy: restart frappe để realtime nhận cấu hình mới:"
log "  docker compose -f docker-compose.deploy.yml --env-file .env.deploy restart frappe"
