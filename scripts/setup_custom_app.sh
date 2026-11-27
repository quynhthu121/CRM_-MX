#!/bin/bash
# Tạo / liên kết / cài Custom App dmx_crm_custom (phục vụ tiêu chí A4.9 & A4.10).
# Mã nguồn app nằm trong repo (apps/dmx_crm_custom) để cả nhóm dùng chung qua git.
# Chạy TRONG container frappe, idempotent:
#     docker compose exec frappe bash /workspace/scripts/setup_custom_app.sh [link|install|all]
#   link    : tạo app nếu chưa có, symlink vào bench/apps, pip install -e, ghi apps.txt
#   install : bench install-app lên site (bỏ qua nếu đã cài)
#   all     : link + install (mặc định)
set -euo pipefail

MODE="${1:-all}"
SITE="${SITE_NAME:-dmx.localhost}"
BENCH=/home/frappe/frappe-bench
APP=dmx_crm_custom
SRC=/workspace/apps/$APP

log() { echo "[custom-app] $*"; }

link_app() {
  cd "$BENCH"
  if [ ! -f "$SRC/pyproject.toml" ] && [ ! -f "$SRC/setup.py" ]; then
    # Chưa có mã nguồn trong repo -> sinh mới bằng bench new-app (trả lời prompt tự động)
    if [ ! -d "apps/$APP" ] || [ -L "apps/$APP" ]; then
      log "bench new-app $APP"
      { printf '%s\n' "DMX CRM Custom" \
          "Custom module va bao cao CRM cho Dien May Xanh" \
          "Nhom CRM DMX UIT" \
          "quynhthu3677@gmail.com" \
          "" "" "MIT"; yes '' ; } | bench new-app "$APP" || true
    fi
    [ -f "apps/$APP/pyproject.toml" ] || [ -f "apps/$APP/setup.py" ] || { log "LỖI: bench new-app không tạo được app"; exit 1; }
    rm -rf "apps/$APP/.git"          # tránh repo git lồng nhau trong repo của nhóm
    mkdir -p /workspace/apps
    rm -rf "$SRC"
    mv "apps/$APP" "$SRC"
    log "Đã chuyển mã nguồn app về $SRC (nhớ git add apps/)"
  fi

  # symlink bench/apps/dmx_crm_custom -> /workspace/apps/dmx_crm_custom
  if [ ! -L "apps/$APP" ]; then
    rm -rf "apps/$APP"
    ln -sfn "$SRC" "apps/$APP"
  fi

  # cài editable nếu chưa import được
  if ! ./env/bin/python -c "import $APP" >/dev/null 2>&1; then
    log "pip install -e apps/$APP"
    if ./env/bin/python -m pip --version >/dev/null 2>&1; then
      ./env/bin/python -m pip install -q -e "apps/$APP"
    else
      uv pip install -q --python ./env/bin/python -e "apps/$APP"
    fi
  fi

  # đảm bảo có trong sites/apps.txt
  python3 - "$APP" <<'PY'
import os, sys
app = sys.argv[1]
p = "sites/apps.txt"
os.makedirs("sites", exist_ok=True)
lines = [l.strip() for l in open(p, encoding="utf-8").read().splitlines() if l.strip()] if os.path.exists(p) else ["frappe", "erpnext", "crm"]
if app not in lines:
    lines.append(app)
    open(p, "w", encoding="utf-8").write("\n".join(lines) + "\n")
    print(f"[custom-app] đã thêm {app} vào {p}")
PY
}

install_app() {
  cd "$BENCH"
  local apps
  apps="$(bench --site "$SITE" list-apps 2>/dev/null || true)"
  if echo "$apps" | awk '{print $1}' | grep -qx "$APP"; then
    log "$APP đã được cài trên $SITE – bỏ qua"
  else
    log "bench --site $SITE install-app $APP"
    bench --site "$SITE" install-app "$APP"
  fi
}

case "$MODE" in
  link) link_app ;;
  install) install_app ;;
  all) link_app; install_app ;;
  *) echo "Cách dùng: $0 [link|install|all]"; exit 2 ;;
esac
