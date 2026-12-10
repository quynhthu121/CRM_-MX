#!/bin/bash
# Khởi tạo bench Frappe v15 + ERPNext + CRM trong container và khôi phục dữ liệu Điện Máy Xanh.
# Được gọi tự động bởi docker-compose (service "frappe"). Không cần chạy tay.
set -e

SITE="${SITE_NAME:-dmx.localhost}"
DB_ROOT_PASSWORD="${DB_ROOT_PASSWORD:-dmx@2026}"
ADMIN_PASSWORD="${ADMIN_PASSWORD:-admin123}"
BENCH=/home/frappe/frappe-bench
BACKUP_DIR=/workspace/backup
export REPO_DIR=/workspace

log() { echo -e "\n========== [DMX] $* ==========\n"; }

# Bản deploy gắn volume vào $BENCH: Docker tạo mount point với chủ sở hữu root -> trả lại cho user hiện tại.
# Bản dev (không volume): $BENCH chưa có hoặc đã thuộc frappe -> bỏ qua.
if [ -d "$BENCH" ] && [ "$(stat -c %u "$BENCH")" != "$(id -u)" ]; then
  sudo -n chown "$(id -u):$(id -g)" "$BENCH"
fi

# MariaDB client trong image frappe/bench mặc định đòi SSL, còn server mariadb:10.11
# trong compose không bật TLS -> "ERROR 2026: SSL is required, but the server does not
# support it" khi `bench restore`. Tắt SSL cho client (chỉ dùng trong mạng nội bộ Docker).
cat > /home/frappe/.my.cnf <<'EOF'
[client]
skip-ssl

[mysqldump]
skip-ssl
EOF

# ---------------------------------------------------------------- Lần chạy sau: chỉ start
if [ -f "$BENCH/sites/$SITE/site_config.json" ] && [ -f "$BENCH/.dmx_ready" ]; then
  log "Bench đã sẵn sàng – khởi động server (http://$SITE:${HTTP_PORT:-8088})"
  (cd "$BENCH/sites" && "$BENCH/env/bin/python" /workspace/scripts/set_owner.py "$SITE") || true
  cd "$BENCH"
  # shellcheck disable=SC2086  # BENCH_START_ARGS cố ý tách từ (deploy: --no-dev; dev: rỗng)
  exec bench start ${BENCH_START_ARGS:-}
fi

# ---------------------------------------------------------------- 1. bench init + apps
cd /home/frappe
if [ ! -f "$BENCH/apps/frappe/pyproject.toml" ] && [ ! -f "$BENCH/apps/frappe/setup.py" ]; then
  log "1/5 bench init (Frappe version-15) – mất vài phút"
  # Xoá NỘI DUNG, giữ thư mục: $BENCH có thể là mount point (rm -rf thư mục -> "Device or resource busy").
  # --ignore-exist: thiếu cờ này bench chỉ báo "already exists" rồi bỏ qua -> bench rỗng.
  mkdir -p "$BENCH"
  find "$BENCH" -mindepth 1 -maxdepth 1 -exec rm -rf {} +
  bench init --ignore-exist --skip-redis-config-generation --frappe-branch version-15 frappe-bench
fi
cd "$BENCH"
bench set-mariadb-host mariadb
bench set-redis-cache-host redis://redis:6379
bench set-redis-queue-host redis://redis:6379
bench set-redis-socketio-host redis://redis:6379
sed -i '/redis/d' ./Procfile
sed -i '/watch/d' ./Procfile

if [ ! -d apps/erpnext ]; then
  log "2/5 Tải ERPNext version-15"
  bench get-app erpnext --branch version-15
fi
if [ ! -d apps/crm ]; then
  log "3/5 Tải Frappe CRM version-15"
  bench get-app crm --branch version-15
fi

# Đảm bảo frappe, erpnext & crm đã được cài editable vào env (tránh lỗi rapidfuzz/flit_core/setuptools trên Python 3.14)
for _app in frappe erpnext crm; do
  if [ -d "apps/$_app" ] && ! ./env/bin/python -c "import $_app" >/dev/null 2>&1; then
    log "Cài lại editable package cho $_app"
    ./env/bin/python -m pip install -q setuptools wheel flit_core
    ./env/bin/python -m pip install -q "rapidfuzz>=3.13" pycountry holidays barcodenumber Unidecode python-youtube python-stdnum gocardless-pro "plaid-python~=7.2.1" googlemaps pypng "requests~=2.33.0"
    ./env/bin/python -m pip install -q -e "apps/$_app" --no-build-isolation || ./env/bin/python -m pip install -q -e "apps/$_app" --no-build-isolation --no-deps
  fi
done

# Custom App của nhóm (mã nguồn nằm trong repo: apps/dmx_crm_custom) – phải liên kết TRƯỚC khi restore/migrate
bash /workspace/scripts/setup_custom_app.sh link

# ---------------------------------------------------------------- 2. tạo site
log "4/5 Tạo site $SITE"
bench new-site "$SITE" --force \
  --mariadb-root-password "$DB_ROOT_PASSWORD" \
  --admin-password "$ADMIN_PASSWORD" \
  --mariadb-user-host-login-scope='%'

# ---------------------------------------------------------------- 3. khôi phục backup (hoặc cấu hình mới)
DB_BACKUP=$(ls "$BACKUP_DIR"/*-database.sql.gz 2>/dev/null | sort | tail -1 || true)
if [ -n "$DB_BACKUP" ]; then
  P="${DB_BACKUP%-database.sql.gz}"
  log "5/5 Khôi phục dữ liệu từ $(basename "$DB_BACKUP")"
  RESTORE_ARGS=("$DB_BACKUP" --db-root-password "$DB_ROOT_PASSWORD" --admin-password "$ADMIN_PASSWORD" --force)
  [ -f "$P-files.tar" ] && RESTORE_ARGS+=(--with-public-files "$P-files.tar")
  [ -f "$P-private-files.tar" ] && RESTORE_ARGS+=(--with-private-files "$P-private-files.tar")
  bench --site "$SITE" restore "${RESTORE_ARGS[@]}"
  if [ -f "$P-site_config_backup.json" ]; then
    KEY=$(python3 -c "import json,sys;print(json.load(open(sys.argv[1])).get('encryption_key',''))" "$P-site_config_backup.json")
    [ -n "$KEY" ] && bench --site "$SITE" set-config encryption_key "$KEY"
  fi
  bench --site "$SITE" migrate
else
  log "5/5 Không có backup – cài app và chạy script cấu hình A4.2.1"
  bench --site "$SITE" install-app erpnext
  bench --site "$SITE" install-app crm
  (cd sites && $BENCH/env/bin/python /workspace/scripts/configure_a421.py "$SITE")
fi

# Giai đoạn 2: developer_mode, dmx_crm_custom, Product Sync, Cost Center & Activity Type (idempotent)
bash /workspace/scripts/setup_phase2.sh

if [ "${MUTE_EMAILS:-1}" = "0" ] && [ -n "${GMAIL_APP_PASSWORD:-}" ]; then
  bench --site "$SITE" set-config mute_emails 0
else
  bench --site "$SITE" set-config mute_emails 1
fi
bench set-config -g server_script_enabled 1
bench --site "$SITE" set-config server_script_enabled 1
bench --site "$SITE" enable-scheduler
bench use "$SITE"

# Build đầy đủ frontend assets cho ERPNext (/app) và Frappe CRM (/crm) nếu chưa có
if [ ! -d "$BENCH/apps/erpnext/node_modules" ]; then
  log "Cài node_modules cho ERPNext"
  (cd "$BENCH/apps/erpnext" && yarn install --check-files)
fi
if [ ! -d "$BENCH/apps/crm/frontend/node_modules" ]; then
  log "Cài node_modules cho Frappe CRM"
  (cd "$BENCH/apps/crm" && yarn install --check-files)
fi
if [ ! -f "$BENCH/apps/crm/crm/www/crm.html" ] || ! compgen -G "$BENCH/sites/assets/erpnext/dist/js/erpnext.bundle.*" >/dev/null; then
  log "Build frontend assets cho ERPNext & Frappe CRM"
  NODE_OPTIONS="--max-old-space-size=3072" bench build --app frappe
  NODE_OPTIONS="--max-old-space-size=3072" bench build --app erpnext
  NODE_OPTIONS="--max-old-space-size=3072" bench build --app crm
fi

# Tài khoản quản trị cá nhân (OWNER_EMAIL trong .env)
(cd sites && $BENCH/env/bin/python /workspace/scripts/set_owner.py "$SITE") || true

touch "$BENCH/.dmx_ready"
log "HOÀN TẤT – mở http://$SITE:${HTTP_PORT:-8088} (hoặc http://localhost:${HTTP_PORT:-8088})"
# shellcheck disable=SC2086
exec bench start ${BENCH_START_ARGS:-}
