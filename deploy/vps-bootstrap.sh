#!/usr/bin/env bash
# =============================================================================
# Chuẩn bị VPS Ubuntu 22.04 / 24.04 cho hệ thống CRM & SRM Điện Máy Xanh
#
# Tính năng:
#   - Idempotent (chạy lại nhiều lần an toàn)
#   - Tạo swap 4 GB (/swapfile), cấu hình swappiness=10, vfs_cache_pressure=50
#   - Đặt múi giờ Asia/Ho_Chi_Minh
#   - Cài Docker Engine + Docker Compose plugin từ kho chính thức Docker
#   - Bật tường lửa UFW (allow 22, 80, 443 TRƯỚC khi enable)
#   - Tuỳ chọn: --with-fail2ban (cài fail2ban bảo vệ SSH)
#   - Tuỳ chọn: --dry-run (chỉ in lệnh, không thay đổi hệ thống)
#
# Cách dùng trên VPS:
#   sudo bash deploy/vps-bootstrap.sh
#   sudo bash deploy/vps-bootstrap.sh --with-fail2ban
# Kiểm tra cú pháp / chạy thử không tác động:
#   bash deploy/vps-bootstrap.sh --dry-run
# =============================================================================
set -euo pipefail

DRY_RUN=0
WITH_FAIL2BAN=0

for arg in "$@"; do
  case "$arg" in
    --dry-run) DRY_RUN=1 ;;
    --with-fail2ban) WITH_FAIL2BAN=1 ;;
    -h|--help)
      sed -n '2,20p' "$0"
      exit 0
      ;;
    *)
      echo "[bootstrap] Tham số không hợp lệ: $arg" >&2
      exit 2
      ;;
  esac
done

log() { echo "[bootstrap] $*"; }
warn() { echo "[bootstrap] CẢNH BÁO: $*" >&2; }

run_cmd() {
  if [ "$DRY_RUN" -eq 1 ]; then
    printf '[DRY-RUN]'
    printf ' %q' "$@"
    printf '\n'
  else
    "$@"
  fi
}

# 1. Kiểm tra quyền root & hệ điều hành (bỏ qua ép buộc khi --dry-run)
if [ "$DRY_RUN" -eq 0 ]; then
  if [ "${EUID:-$(id -u)}" -ne 0 ]; then
    echo "[bootstrap] LỖI: cần chạy với sudo hoặc quyền root (vd: sudo bash $0)." >&2
    exit 1
  fi
  if [ -r /etc/os-release ]; then
    # shellcheck disable=SC1091
    . /etc/os-release
    if [ "${ID:-}" != "ubuntu" ]; then
      warn "Hệ điều hành hiện tại là '${ID:-unknown}', script thiết kế cho Ubuntu 22.04/24.04."
    fi
  else
    warn "Không đọc được /etc/os-release."
  fi
else
  log "Chế độ DRY-RUN: chỉ in lệnh, không thay đổi hệ thống."
fi

# 2. Kiểm tra RAM và dung lượng đĩa
log "1/6 Kiểm tra tài nguyên máy chủ"
if command -v free >/dev/null 2>&1; then
  free -h || true
  RAM_MB=$(free -m | awk '/^Mem:/ {print $2}')
  if [ -n "${RAM_MB:-}" ] && [ "$RAM_MB" -lt 7000 ]; then
    warn "RAM hiện có ${RAM_MB} MB (< 7000 MB). Đồ án khuyến nghị VPS 8 GB RAM + 4 GB swap."
  fi
else
  warn "Không có lệnh 'free' trên môi trường này."
fi

if command -v df >/dev/null 2>&1; then
  df -h / || true
  DISK_AVAIL_GB=$(df -BG --output=avail / 2>/dev/null | tail -n1 | tr -dc '0-9' || true)
  if [ -n "${DISK_AVAIL_GB:-}" ] && [ "$DISK_AVAIL_GB" -lt 25 ]; then
    warn "Dung lượng trống phân vùng '/' chỉ còn ${DISK_AVAIL_GB} GB (khuyến nghị >= 25 GB trống)."
  fi
fi

# 3. Tạo swap 4 GB (/swapfile)
log "2/6 Kiểm tra và cấu hình Swap 4 GB"
SWAP_MB=0
if [ -r /proc/swaps ]; then
  SWAP_MB=$(awk 'NR>1 {sum+=$3} END {printf "%d", sum/1024}' /proc/swaps)
fi

if [ -f /swapfile ] || [ "${SWAP_MB:-0}" -ge 3500 ]; then
  log "Đã có /swapfile hoặc tổng swap >= 3,5 GB (${SWAP_MB:-0} MB) – bỏ qua tạo swap."
else
  if [ "$DRY_RUN" -eq 1 ]; then
    echo "[DRY-RUN] fallocate -l 4G /swapfile || dd if=/dev/zero of=/swapfile bs=1M count=4096 status=progress"
  else
    if ! fallocate -l 4G /swapfile 2>/dev/null; then
      log "fallocate không được hỗ trợ trên filesystem này, chuyển sang dd (chờ ~10-30s)..."
      dd if=/dev/zero of=/swapfile bs=1M count=4096 status=progress
    fi
  fi
  run_cmd chmod 600 /swapfile
  run_cmd mkswap /swapfile
  run_cmd swapon /swapfile
fi

if [ -f /etc/fstab ] && grep -q '^/swapfile ' /etc/fstab; then
  log "/etc/fstab đã có dòng /swapfile – giữ nguyên."
else
  if [ "$DRY_RUN" -eq 1 ]; then
    echo "[DRY-RUN] echo '/swapfile none swap sw 0 0' >> /etc/fstab"
  else
    echo '/swapfile none swap sw 0 0' >> /etc/fstab
    log "Đã thêm /swapfile vào /etc/fstab."
  fi
fi

# 4. Tinh chỉnh sysctl cho swap
log "3/6 Cấu hình sysctl (vm.swappiness=10, vm.vfs_cache_pressure=50)"
SYSCTL_FILE="/etc/sysctl.d/99-dmx-swap.conf"
if [ "$DRY_RUN" -eq 1 ]; then
  echo "[DRY-RUN] cat > $SYSCTL_FILE <<'EOF' (vm.swappiness=10, vm.vfs_cache_pressure=50)"
  run_cmd sysctl --system
else
  cat > "$SYSCTL_FILE" <<'EOF'
vm.swappiness=10
vm.vfs_cache_pressure=50
EOF
  sysctl --system >/dev/null
  log "Đã áp dụng $SYSCTL_FILE."
fi

# 5. Đặt múi giờ Asia/Ho_Chi_Minh
log "4/6 Đặt múi giờ Asia/Ho_Chi_Minh"
if command -v timedatectl >/dev/null 2>&1 || [ "$DRY_RUN" -eq 1 ]; then
  run_cmd timedatectl set-timezone Asia/Ho_Chi_Minh
else
  warn "Không tìm thấy timedatectl – bỏ qua đặt múi giờ."
fi

# 6. Cài Docker Engine + Compose plugin từ kho chính thức Docker
log "5/6 Cài Docker Engine & Docker Compose plugin"
if command -v docker >/dev/null 2>&1 && docker compose version >/dev/null 2>&1; then
  log "Docker và Docker Compose plugin đã được cài đặt – bỏ qua bước cài."
else
  run_cmd apt-get update
  run_cmd apt-get install -y ca-certificates curl gnupg lsb-release
  run_cmd install -m 0755 -d /etc/apt/keyrings
  if [ "$DRY_RUN" -eq 1 ]; then
    echo "[DRY-RUN] curl -fsSL https://download.docker.com/linux/ubuntu/gpg | gpg --dearmor --yes -o /etc/apt/keyrings/docker.gpg"
    echo "[DRY-RUN] chmod a+r /etc/apt/keyrings/docker.gpg"
    echo "[DRY-RUN] ghi /etc/apt/sources.list.d/docker.list cho Ubuntu $(lsb_release -cs 2>/dev/null || echo '<codename>')"
  else
    curl -fsSL https://download.docker.com/linux/ubuntu/gpg | gpg --dearmor --yes -o /etc/apt/keyrings/docker.gpg
    chmod a+r /etc/apt/keyrings/docker.gpg
    ARCH="$(dpkg --print-architecture)"
    CODENAME="$(. /etc/os-release && echo "${VERSION_CODENAME:-$(lsb_release -cs)}")"
    echo "deb [arch=${ARCH} signed-by=/etc/apt/keyrings/docker.gpg] https://download.docker.com/linux/ubuntu ${CODENAME} stable" > /etc/apt/sources.list.d/docker.list
  fi
  run_cmd apt-get update
  run_cmd apt-get install -y docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin
  run_cmd systemctl enable --now docker
fi

TARGET_USER="${SUDO_USER:-}"
if [ -n "$TARGET_USER" ] && [ "$TARGET_USER" != "root" ]; then
  run_cmd usermod -aG docker "$TARGET_USER"
fi

# 7. Tường lửa UFW – BẮT BUỘC mở 22/tcp TRƯỚC KHI bật ufw để không tự khoá SSH!
log "6/6 Cấu hình tường lửa UFW"
if ! command -v ufw >/dev/null 2>&1 && [ "$DRY_RUN" -eq 0 ]; then
  apt-get update && apt-get install -y ufw
fi
run_cmd ufw default deny incoming
run_cmd ufw default allow outgoing
# CẢNH BÁO: Luôn allow 22/tcp trước lệnh enable, nếu không sẽ mất kết nối SSH ngay lập tức!
run_cmd ufw allow 22/tcp
run_cmd ufw allow 80/tcp
run_cmd ufw allow 443/tcp
run_cmd ufw --force enable
if [ "$DRY_RUN" -eq 0 ]; then
  ufw status verbose
fi

# 8. Tuỳ chọn fail2ban cho SSH
if [ "$WITH_FAIL2BAN" -eq 1 ]; then
  log "Cài đặt và bật fail2ban bảo vệ SSH"
  run_cmd apt-get update
  run_cmd apt-get install -y fail2ban
  if [ "$DRY_RUN" -eq 1 ]; then
    echo "[DRY-RUN] ghi /etc/fail2ban/jail.d/sshd.local (enabled = true, maxretry = 5, bantime = 1h)"
  else
    mkdir -p /etc/fail2ban/jail.d
    cat > /etc/fail2ban/jail.d/sshd.local <<'EOF'
[sshd]
enabled = true
port = ssh
maxretry = 5
bantime = 1h
EOF
  fi
  run_cmd systemctl enable --now fail2ban
fi

echo ""
log "==================== HOÀN TẤT BOOTSTRAP ===================="
if [ -n "$TARGET_USER" ] && [ "$TARGET_USER" != "root" ]; then
  echo "  1. User '$TARGET_USER' đã được thêm vào nhóm 'docker'. Hãy đăng xuất và SSH lại để dùng docker không cần sudo."
fi
echo "  2. KHUYẾN NGHỊ BẢO MẬT (tự làm thủ công, script không tự sửa sshd_config):"
echo "     Sau khi đã thêm SSH key vào ~/.ssh/authorized_keys và kiểm tra đăng nhập bằng key thành công,"
echo "     nên tắt đăng nhập bằng mật khẩu / root password trong /etc/ssh/sshd_config:"
echo "       PermitRootLogin prohibit-password"
echo "       PasswordAuthentication no"
echo "     rồi chạy: sudo systemctl reload ssh"
