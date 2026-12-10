#!/usr/bin/env bash
# =============================================================================
# Cập nhật IP động lên DuckDNS cho các tên miền DMX_DOMAIN và N8N_DOMAIN.
#
# Đọc DUCKDNS_TOKEN, DMX_DOMAIN, N8N_DOMAIN từ .env.deploy (mặc định ở thư mục gốc repo).
# Không in token ra màn hình hoặc log; truyền URL qua stdin của curl (-K -) để ẩn khỏi `ps`.
#
# Cách dùng:
#   bash deploy/duckdns-update.sh
#   bash deploy/duckdns-update.sh --env-file /path/to/.env.deploy
#   bash deploy/duckdns-update.sh --dry-run
#
# Cron mẫu (chạy mỗi 5 phút, ghi log vào /var/log/dmx-duckdns.log):
#   */5 * * * * cd /opt/CRM_-MX && /bin/bash deploy/duckdns-update.sh >> /var/log/dmx-duckdns.log 2>&1
# =============================================================================
set -euo pipefail

REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
ENV_FILE="$REPO/.env.deploy"
DRY_RUN=0

while [ "$#" -gt 0 ]; do
  case "$1" in
    --env-file)
      [ "$#" -ge 2 ] || { echo "[duckdns] Thiếu đường dẫn sau --env-file" >&2; exit 2; }
      ENV_FILE="$2"
      shift 2
      ;;
    --dry-run)
      DRY_RUN=1
      shift
      ;;
    -h|--help)
      sed -n '2,15p' "$0"
      exit 0
      ;;
    *)
      echo "[duckdns] Tham số không hợp lệ: $1" >&2
      exit 2
      ;;
  esac
done

[ -f "$ENV_FILE" ] || { echo "[duckdns] Không tìm thấy file cấu hình: $ENV_FILE" >&2; exit 1; }

# Đọc giá trị từ file .env an toàn (không execute code shell, loại bỏ \r và dấu nháy ngoài nếu có)
read_env_var() {
  local key="$1"
  local val
  val="$(awk -v k="$key" '
    { sub(/\r$/, "") }
    /^[[:space:]]*#/ || /^[[:space:]]*$/ { next }
    index($0, k "=") == 1 {
      v = substr($0, length(k) + 2)
      gsub(/^[[:space:]]+|[[:space:]]+$/, "", v)
      if ((v ~ /^".*"$/) || (v ~ /^\x27.*\x27$/)) {
        v = substr(v, 2, length(v) - 2)
      }
      print v
    }
  ' "$ENV_FILE" | tail -n 1)"
  printf '%s' "$val"
}

DUCKDNS_TOKEN="$(read_env_var DUCKDNS_TOKEN)"
DMX_DOMAIN="$(read_env_var DMX_DOMAIN)"
N8N_DOMAIN="$(read_env_var N8N_DOMAIN)"

if [ -z "$DUCKDNS_TOKEN" ]; then
  echo "[duckdns] DUCKDNS_TOKEN đang trống trong $(basename "$ENV_FILE") – bỏ qua cập nhật."
  exit 0
fi

# Rút gọn các tên miền *.duckdns.org thành danh sách subdomain cách nhau bằng dấu phẩy, loại trùng
SUBDOMAINS=()
for dom in "$DMX_DOMAIN" "$N8N_DOMAIN"; do
  [ -n "$dom" ] || continue
  if [[ "$dom" == *.duckdns.org ]]; then
    sub="${dom%.duckdns.org}"
    # Loại trùng
    seen=0
    for s in "${SUBDOMAINS[@]:-}"; do
      [ "$s" = "$sub" ] && seen=1 && break
    done
    [ "$seen" -eq 0 ] && SUBDOMAINS+=("$sub")
  fi
done

if [ "${#SUBDOMAINS[@]}" -eq 0 ]; then
  echo "[duckdns] Không có tên miền *.duckdns.org nào trong DMX_DOMAIN/N8N_DOMAIN – bỏ qua."
  exit 0
fi

DOMAINS_CSV="$(IFS=,; echo "${SUBDOMAINS[*]}")"

if [ "$DRY_RUN" -eq 1 ]; then
  echo "[DRY-RUN] Sẽ cập nhật DuckDNS cho subdomain: $DOMAINS_CSV (token: ***đã ẩn***)"
  exit 0
fi

# Truyền url qua stdin (-K -) để token không xuất hiện trong danh sách tiến trình (ps) hay log lỗi
RESP="$(printf 'url = "https://www.duckdns.org/update?domains=%s&token=%s&ip="\n' "$DOMAINS_CSV" "$DUCKDNS_TOKEN" | curl -fsS -K -)"

if [ "$RESP" = "OK" ]; then
  echo "[duckdns] $(date '+%Y-%m-%d %H:%M:%S') Cập nhật thành công ($DOMAINS_CSV) -> OK"
else
  echo "[duckdns] $(date '+%Y-%m-%d %H:%M:%S') LỖI cập nhật ($DOMAINS_CSV) -> phản hồi: $RESP" >&2
  exit 1
fi
