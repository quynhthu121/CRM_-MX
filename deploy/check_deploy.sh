#!/usr/bin/env bash
# =============================================================================
# Smoke test tự động sau khi triển khai (chạy được cả trên VPS lẫn máy test local).
#
# Cách dùng:
#   bash deploy/check_deploy.sh
#   bash deploy/check_deploy.sh --env-file .env.deploy
#
# Các hạng mục kiểm tra:
#   1. HTTPS 200 cho / và /crm trên DMX_DOMAIN
#   2. Chứng chỉ TLS hợp lệ (bỏ qua ở local vì Caddy dùng CA nội bộ)
#   3. API /api/method/ping trả về pong qua HTTPS
#   4. Realtime /socket.io/?EIO=4&transport=polling trả 200 và có sid
#   5. n8n HTTPS 200 (/healthz) & gọi ngược http://frappe:8000 với Host: SITE_NAME
#   6. Kiểm cổng host: chỉ caddy xuất bản cổng (3306/6379/8000/9000/5678 đóng)
#   7. Frappe config: mute_emails=1, Email Account incoming/outgoing=0, scheduler bật, developer_mode=0
#   8. Tài nguyên: swap trên VPS (bỏ qua trên local), docker stats
#   9. Đăng nhập tài khoản thầy qua HTTPS (nếu có deploy/secrets/teacher_credentials.txt)
# =============================================================================
set -euo pipefail

REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
ENV_FILE="$REPO/.env.deploy"

while [ "$#" -gt 0 ]; do
  case "$1" in
    --env-file)
      [ "$#" -ge 2 ] || { echo "[check] Thiếu đường dẫn sau --env-file" >&2; exit 2; }
      ENV_FILE="$2"
      shift 2
      ;;
    -h|--help)
      sed -n '2,18p' "$0"
      exit 0
      ;;
    *)
      echo "[check] Tham số không hợp lệ: $1" >&2
      exit 2
      ;;
  esac
done

[ -f "$ENV_FILE" ] || { echo "[check] LỖI: không tìm thấy $ENV_FILE" >&2; exit 1; }

read_env_var() {
  local key="$1"
  awk -v k="$key" '
    { sub(/\r$/, "") }
    /^[[:space:]]*#/ || /^[[:space:]]*$/ { next }
    index($0, k "=") == 1 {
      v = substr($0, length(k) + 2)
      gsub(/^[[:space:]]+|[[:space:]]+$/, "", v)
      if ((v ~ /^".*"$/) || (v ~ /^\x27.*\x27$/)) v = substr(v, 2, length(v) - 2)
      print v
    }
  ' "$ENV_FILE" | tail -n 1
}

SITE_NAME="$(read_env_var SITE_NAME)"; SITE_NAME="${SITE_NAME:-dmx.localhost}"
DMX_DOMAIN="$(read_env_var DMX_DOMAIN)"
N8N_DOMAIN="$(read_env_var N8N_DOMAIN)"
CADDY_HTTP_PORT="$(read_env_var CADDY_HTTP_PORT)"; CADDY_HTTP_PORT="${CADDY_HTTP_PORT:-80}"
CADDY_HTTPS_PORT="$(read_env_var CADDY_HTTPS_PORT)"; CADDY_HTTPS_PORT="${CADDY_HTTPS_PORT:-443}"

[ -n "$DMX_DOMAIN" ] || { echo "[check] LỖI: DMX_DOMAIN trống trong $ENV_FILE" >&2; exit 1; }
[ -n "$N8N_DOMAIN" ] || { echo "[check] LỖI: N8N_DOMAIN trống trong $ENV_FILE" >&2; exit 1; }

IS_LOCAL=0
if [ "$DMX_DOMAIN" = "localhost" ] || [[ "$DMX_DOMAIN" == *.localhost ]]; then
  IS_LOCAL=1
fi

if [ "$CADDY_HTTPS_PORT" = "443" ]; then PORT_SUFFIX=""; else PORT_SUFFIX=":$CADDY_HTTPS_PORT"; fi
DMX_BASE="https://${DMX_DOMAIN}${PORT_SUFFIX}"
N8N_BASE="https://${N8N_DOMAIN}${PORT_SUFFIX}"

CURL_TLS_ARGS=()
N8N_RESOLVE_ARGS=()
if [ "$IS_LOCAL" -eq 1 ]; then
  CURL_TLS_ARGS=(-k)
  N8N_RESOLVE_ARGS=(--resolve "${N8N_DOMAIN}:${CADDY_HTTPS_PORT}:127.0.0.1")
fi

PASS_CNT=0
FAIL_CNT=0
SKIP_CNT=0

pass() { PASS_CNT=$((PASS_CNT + 1)); echo "[PASS] $1"; }
fail() { FAIL_CNT=$((FAIL_CNT + 1)); echo "[FAIL] $1"; }
skip() { SKIP_CNT=$((SKIP_CNT + 1)); echo "[SKIP] $1"; }

compose() {
  docker compose -f "$REPO/docker-compose.deploy.yml" --env-file "$ENV_FILE" "$@"
}

echo "=== KIỂM TRA TRIỂN KHAI ($([ "$IS_LOCAL" -eq 1 ] && echo "LOCAL: $DMX_BASE" || echo "VPS: $DMX_BASE")) ==="

# 1. HTTPS cho / (200) và /crm (200 hoặc 403 vì Guest bị Frappe CRM chặn khi chưa đăng nhập)
root_code="$(curl "${CURL_TLS_ARGS[@]}" -sS -L -o /dev/null -w '%{http_code}' --max-time 15 "${DMX_BASE}/" || echo "000")"
if [ "$root_code" = "200" ]; then
  pass "HTTPS 200 cho ${DMX_BASE}/"
else
  fail "HTTPS cho ${DMX_BASE}/ trả mã $root_code (kỳ vọng 200)"
fi

crm_code="$(curl "${CURL_TLS_ARGS[@]}" -sS -L -o /dev/null -w '%{http_code}' --max-time 15 "${DMX_BASE}/crm" || echo "000")"
if [ "$crm_code" = "200" ] || [ "$crm_code" = "403" ]; then
  pass "HTTPS tới ${DMX_BASE}/crm phản hồi bình thường (HTTP $crm_code khi chưa đăng nhập)"
else
  fail "HTTPS cho ${DMX_BASE}/crm trả mã $crm_code (kỳ vọng 200 hoặc 403)"
fi

# 2. Chứng chỉ TLS
if [ "$IS_LOCAL" -eq 1 ]; then
  skip "Chứng chỉ TLS hợp lệ (bỏ qua ở local vì Caddy dùng CA nội bộ)"
else
  if curl -fsS --max-time 15 -o /dev/null "${DMX_BASE}/api/method/ping"; then
    expiry=""
    if command -v openssl >/dev/null 2>&1; then
      expiry="$(echo | openssl s_client -servername "$DMX_DOMAIN" -connect "${DMX_DOMAIN}:${CADDY_HTTPS_PORT}" 2>/dev/null | openssl x509 -noout -enddate 2>/dev/null | sed 's/notAfter=//')"
    fi
    pass "Chứng chỉ TLS hợp lệ (${DMX_DOMAIN}${expiry:+, hết hạn: $expiry})"
  else
    fail "Chứng chỉ TLS không hợp lệ hoặc chưa cấp cho $DMX_DOMAIN"
  fi
fi

# 3. Ping API
ping_body="$(curl "${CURL_TLS_ARGS[@]}" -fsS --max-time 15 "${DMX_BASE}/api/method/ping" 2>/dev/null || true)"
if [[ "$ping_body" == *"pong"* ]]; then
  pass "API /api/method/ping trả về pong"
else
  fail "API /api/method/ping thất bại (body: ${ping_body:-trống})"
fi

# 4. Realtime socket.io qua Caddy
sio_resp="$(curl "${CURL_TLS_ARGS[@]}" -sS --max-time 15 -w $'\n%{http_code}' "${DMX_BASE}/socket.io/?EIO=4&transport=polling" 2>/dev/null || true)"
sio_code="$(echo "$sio_resp" | tail -n1)"
sio_body="$(echo "$sio_resp" | sed '$d')"
if [ "$sio_code" = "200" ] && [[ "$sio_body" == *'"sid"'* ]]; then
  pass "Realtime /socket.io/ qua Caddy hoạt động (HTTP 200, có sid)"
else
  fail "Realtime /socket.io/ thất bại (HTTP=${sio_code:-000}, body=${sio_body:0:120})"
fi

# 5. n8n HTTPS + gọi nội bộ tới Frappe
n8n_code="$(curl "${CURL_TLS_ARGS[@]}" "${N8N_RESOLVE_ARGS[@]}" -sS -o /dev/null -w '%{http_code}' --max-time 15 "${N8N_BASE}/healthz" || echo "000")"
if [ "$n8n_code" = "200" ]; then
  pass "n8n HTTPS 200 (${N8N_BASE}/healthz)"
else
  fail "n8n HTTPS thất bại tại ${N8N_BASE}/healthz (HTTP $n8n_code)"
fi

n8n_to_frappe="$(compose exec -T n8n node -e "fetch('http://frappe:8000/api/method/ping',{headers:{Host:'${SITE_NAME}'}}).then(r=>r.text()).then(t=>console.log(t)).catch(()=>process.exit(1))" 2>/dev/null | tr -d '\r' || true)"
if [[ "$n8n_to_frappe" == *"pong"* ]]; then
  pass "n8n gọi nội bộ http://frappe:8000/api/method/ping (Host: $SITE_NAME) -> pong"
else
  fail "n8n không gọi được frappe:8000 nội bộ (${n8n_to_frappe:-lỗi})"
fi

# 6. Cổng host: chỉ caddy xuất bản cổng
bad_ports=()
for svc in mariadb redis frappe n8n; do
  cid="$(compose ps -q "$svc" 2>/dev/null || true)"
  if [ -z "$cid" ]; then
    bad_ports+=("$svc(chưa-chạy)")
    continue
  fi
  pub="$(docker inspect -f '{{range $p, $conf := .NetworkSettings.Ports}}{{if $conf}}{{$p}} {{end}}{{end}}' "$cid" 2>/dev/null || true)"
  if [ -n "${pub// /}" ]; then
    bad_ports+=("$svc($pub)")
  fi
done
caddy_cid="$(compose ps -q caddy 2>/dev/null || true)"
caddy_pub=""
if [ -n "$caddy_cid" ]; then
  caddy_pub="$(docker inspect -f '{{range $p, $conf := .NetworkSettings.Ports}}{{if $conf}}{{$p}}->{{(index $conf 0).HostPort}} {{end}}{{end}}' "$caddy_cid" 2>/dev/null || true)"
fi
if [ "${#bad_ports[@]}" -eq 0 ] && [ -n "${caddy_pub// /}" ]; then
  pass "Cổng đóng an toàn: chỉ caddy mở ($caddy_pub); mariadb/redis/frappe/n8n chỉ nội bộ"
else
  fail "Cổng host bất thường: caddy=[$caddy_pub], service lộ cổng=[${bad_ports[*]:-none}]"
fi

# 7. Cấu hình Frappe trong container (mute_emails, Email Account, scheduler, developer_mode)
frappe_cfg="$(compose exec -T frappe bash -c 'cd /home/frappe/frappe-bench/sites && ../env/bin/python - "$1"' _ "$SITE_NAME" <<'PY' 2>/dev/null || true
import json, sys, frappe
site = sys.argv[1]
frappe.init(site=site, sites_path=".")
frappe.connect()
try:
    c = frappe.get_site_config()
    out = {
        "mute_emails": c.get("mute_emails"),
        "pause_scheduler": c.get("pause_scheduler") or 0,
        "developer_mode": c.get("developer_mode") or 0,
        "outgoing_accounts": frappe.db.count("Email Account", {"enable_outgoing": 1}),
        "incoming_accounts": frappe.db.count("Email Account", {"enable_incoming": 1}),
    }
    print("CHECK_JSON:" + json.dumps(out))
finally:
    frappe.destroy()
PY
)"
cfg_line="$(echo "$frappe_cfg" | grep '^CHECK_JSON:' | tail -n1 | sed 's/^CHECK_JSON://' | tr -d '\r' || true)"
if [ -n "$cfg_line" ] && grep -q '"mute_emails": 1' <<< "$cfg_line" && grep -q '"outgoing_accounts": 0' <<< "$cfg_line" && grep -q '"incoming_accounts": 0' <<< "$cfg_line" && grep -q '"pause_scheduler": 0' <<< "$cfg_line" && grep -q '"developer_mode": 0' <<< "$cfg_line"; then
  pass "Cấu hình Frappe an toàn ($cfg_line)"
else
  fail "Cấu hình Frappe chưa đạt (${cfg_line:-không đọc được})"
fi

# 8. Tài nguyên: Swap (VPS) & docker stats
if [ "$IS_LOCAL" -eq 1 ]; then
  skip "Kiểm tra swap (bỏ qua trên Docker Desktop local)"
else
  swap_lines="$(awk 'NR>1 {c++} END {print c+0}' /proc/swaps 2>/dev/null || echo 0)"
  if [ "$swap_lines" -ge 1 ]; then
    mem_free="$(free -m | awk '/^Mem:/ {print $7}')MB"
    pass "Swap đang bật ($swap_lines thiết bị), RAM khả dụng: $mem_free"
  else
    fail "Chưa bật swap trên VPS (chạy deploy/vps-bootstrap.sh)"
  fi
fi

echo "--- docker stats (stack deploy) ---"
mapfile -t deploy_cids < <(compose ps -q 2>/dev/null || true)
if [ "${#deploy_cids[@]}" -gt 0 ]; then
  docker stats --no-stream --format "table {{.Name}}\t{{.MemUsage}}\t{{.MemPerc}}\t{{.CPUPerc}}" "${deploy_cids[@]}" 2>/dev/null || true
fi

# 9. Tài khoản thầy đăng nhập qua HTTPS (nếu có teacher_credentials.txt)
CRED_FILE="$REPO/deploy/secrets/teacher_credentials.txt"
if [ -f "$CRED_FILE" ]; then
  TEACHER_LINE_EMAIL="$(awk -F': ' '/^Email:/ {print $2}' "$CRED_FILE" | tr -d '\r' | head -n1)"
  TEACHER_LINE_PW="$(awk -F': ' '/^Mật khẩu:/ {print $2}' "$CRED_FILE" | tr -d '\r' | head -n1)"
  if [ -n "$TEACHER_LINE_EMAIL" ] && [ -n "$TEACHER_LINE_PW" ]; then
    cookie_jar="$(mktemp)"
    login_code="$(curl "${CURL_TLS_ARGS[@]}" -sS -o /dev/null -w '%{http_code}' --max-time 15 \
      -c "$cookie_jar" -X POST "${DMX_BASE}/api/method/login" \
      --data-urlencode "usr=${TEACHER_LINE_EMAIL}" \
      --data-urlencode "pwd=${TEACHER_LINE_PW}" || echo "000")"
    if [ "$login_code" = "200" ] && grep -q 'sid' "$cookie_jar"; then
      crm_auth_code="$(curl "${CURL_TLS_ARGS[@]}" -sS -L -o /dev/null -w '%{http_code}' --max-time 15 -b "$cookie_jar" "${DMX_BASE}/crm" || echo "000")"
      app_auth_code="$(curl "${CURL_TLS_ARGS[@]}" -sS -L -o /dev/null -w '%{http_code}' --max-time 15 -b "$cookie_jar" "${DMX_BASE}/app" || echo "000")"
      curl "${CURL_TLS_ARGS[@]}" -sS -o /dev/null -b "$cookie_jar" "${DMX_BASE}/api/method/logout" || true
      if [ "$crm_auth_code" = "200" ] && [ "$app_auth_code" = "200" ]; then
        pass "Tài khoản thầy ($TEACHER_LINE_EMAIL) đăng nhập HTTPS & mở /crm, /app thành công (200)"
      else
        fail "Tài khoản thầy đăng nhập được nhưng /crm=$crm_auth_code, /app=$app_auth_code (kỳ vọng 200)"
      fi
    else
      fail "Tài khoản thầy ($TEACHER_LINE_EMAIL) đăng nhập HTTPS thất bại (HTTP $login_code)"
    fi
    rm -f "$cookie_jar"
  else
    skip "Không đọc được Email/Mật khẩu trong $CRED_FILE"
  fi
else
  skip "Chưa có deploy/secrets/teacher_credentials.txt (bỏ qua kiểm tra đăng nhập tài khoản thầy)"
fi

echo "=== TỔNG KẾT SMOKE TEST: $PASS_CNT PASS, $FAIL_CNT FAIL, $SKIP_CNT SKIP ==="
[ "$FAIL_CNT" -eq 0 ]
