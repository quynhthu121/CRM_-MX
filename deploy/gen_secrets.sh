#!/usr/bin/env bash
# Sinh .env.deploy từ .env.deploy.example với mật khẩu/khoá ngẫu nhiên mạnh (VPS Ubuntu / Linux).
#   bash deploy/gen_secrets.sh            # cấu hình VPS (sau đó sửa tên miền/email trong .env.deploy)
#   bash deploy/gen_secrets.sh --local    # test local (localhost, cổng 8081/8444, RAM hạ thấp)
#   bash deploy/gen_secrets.sh --force    # ghi đè .env.deploy đã có (CẨN THẬN: mất N8N_ENCRYPTION_KEY cũ)
# Không in mật khẩu ra màn hình; file tạo với quyền 600.
set -euo pipefail

REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
EXAMPLE="$REPO/.env.deploy.example"
TARGET="$REPO/.env.deploy"
LOCAL=0
FORCE=0
for a in "$@"; do
  case "$a" in
    --local) LOCAL=1 ;;
    --force) FORCE=1 ;;
    -h|--help) sed -n '2,7p' "$0"; exit 0 ;;
    *) echo "[gen_secrets] Tham số không hợp lệ: $a" >&2; exit 2 ;;
  esac
done

if [ -e "$TARGET" ] && [ "$FORCE" -ne 1 ]; then
  echo "[gen_secrets] Đã có .env.deploy – không ghi đè (thêm --force nếu thật sự muốn tạo lại)." >&2
  exit 1
fi

# Chuỗi chữ+số ngẫu nhiên từ /dev/urandom (tránh ký tự đặc biệt làm hỏng lệnh shell/bench).
rand_alnum() { LC_ALL=C tr -dc 'ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz23456789' </dev/urandom | head -c "$1" || true; }
rand_hex() { LC_ALL=C tr -dc '0-9a-f' </dev/urandom | head -c "$1" || true; }

umask 077
TMP="$(mktemp "$REPO/.env.deploy.XXXXXX")"
trap 'rm -f "$TMP"' EXIT

while IFS= read -r line || [ -n "$line" ]; do
  line="${line%$'\r'}"
  key="${line%%=*}"
  if [[ "$line" =~ ^N8N_ENCRYPTION_KEY=CHANGE_ME ]]; then
    line="N8N_ENCRYPTION_KEY=$(rand_hex 48)"
  elif [[ "$line" =~ ^[A-Z0-9_]+=CHANGE_ME ]]; then
    line="$key=$(rand_alnum 32)"
  elif [ "$LOCAL" -eq 1 ]; then
    case "$key" in
      DMX_DOMAIN) line="DMX_DOMAIN=localhost" ;;
      N8N_DOMAIN) line="N8N_DOMAIN=n8n.localhost" ;;
      DMX_ACME_EMAIL) line="DMX_ACME_EMAIL=test@example.com" ;;
      CADDY_HTTP_PORT) line="CADDY_HTTP_PORT=8081" ;;
      CADDY_HTTPS_PORT) line="CADDY_HTTPS_PORT=8444" ;;
      N8N_PUBLIC_PORT_SUFFIX) line="N8N_PUBLIC_PORT_SUFFIX=:8444" ;;
      MARIADB_MEM_LIMIT) line="MARIADB_MEM_LIMIT=1g" ;;
      MARIADB_INNODB_BUFFER_POOL) line="MARIADB_INNODB_BUFFER_POOL=512M" ;;
      FRAPPE_MEM_LIMIT) line="FRAPPE_MEM_LIMIT=3g" ;;
      N8N_MEM_LIMIT) line="N8N_MEM_LIMIT=512m" ;;
      N8N_NODE_MAX_OLD_SPACE) line="N8N_NODE_MAX_OLD_SPACE=384" ;;
    esac
  fi
  printf '%s\n' "$line"
done <"$EXAMPLE" >"$TMP"

chmod 600 "$TMP"
mv "$TMP" "$TARGET"
trap - EXIT
mkdir -p "$REPO/deploy/secrets"
chmod 700 "$REPO/deploy/secrets"

echo "[gen_secrets] Đã tạo $TARGET (quyền 600, mật khẩu không hiển thị)."
if [ "$LOCAL" -ne 1 ]; then
  echo "[gen_secrets] Nhớ sửa DMX_DOMAIN, N8N_DOMAIN, DMX_ACME_EMAIL, DUCKDNS_TOKEN, TEACHER_* trong .env.deploy."
fi
