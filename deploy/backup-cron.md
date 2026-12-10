# Hướng dẫn sao lưu tự động hằng đêm trên VPS (Stack Deploy)

Tài liệu này hướng dẫn thiết lập cron sao lưu định kỳ cho hệ thống chạy bằng `docker-compose.deploy.yml` (project `crm-dmx-deploy`).

> [!IMPORTANT]
> - Trên **máy dev** (stack `crm-dmx`), nhóm dùng `scripts/backup.sh` hoặc `scripts/backup.ps1` (gọi `docker compose exec frappe ...`).
> - Trên **VPS deploy**, bắt buộc chỉ định `-f docker-compose.deploy.yml --env-file .env.deploy` để lệnh chạy đúng vào container của stack deploy.

## 1. Thư mục lưu bản sao lưu ngoài Git

Không nên để cron ghi đè liên tục vào `backup/` của repo Git (sẽ làm `git status` bẩn khi chạy `git pull` cập nhật code). Hãy lưu vào một thư mục riêng trên VPS, ví dụ `/var/backups/crm-dmx`, và chỉ giữ **3 bộ gần nhất** để tránh đầy đĩa.

Tạo thư mục lưu trữ trên VPS (chỉ làm 1 lần):

```bash
sudo mkdir -p /var/backups/crm-dmx
sudo chown "$USER":"$USER" /var/backups/crm-dmx
```

## 2. Lệnh sao lưu thủ công (kiểm tra trước khi đưa vào cron)

Giả sử repo được clone tại `/opt/CRM_-MX`:

```bash
cd /opt/CRM_-MX && \
docker compose -f docker-compose.deploy.yml --env-file .env.deploy exec -T frappe \
  bash -c 'SITE="${SITE_NAME:-dmx.localhost}"; cd ~/frappe-bench && bench --site "$SITE" backup --with-files' && \
docker compose -f docker-compose.deploy.yml --env-file .env.deploy cp \
  frappe:/home/frappe/frappe-bench/sites/dmx.localhost/private/backups/. /var/backups/crm-dmx/
```

Hoặc gọn hơn bằng cách chạy sao lưu và lọc đúng bộ mới nhất vào thư mục tạm `/var/backups/crm-dmx` (bỏ qua file thừa bên trong container sau khi lấy ra).

## 3. Lập lịch cron hằng đêm (02:00 sáng) và giữ 3 bộ gần nhất

Tạo script nhỏ `/opt/CRM_-MX/deploy/secrets/nightly-backup.sh` (hoặc đặt tại `/usr/local/bin/dmx-nightly-backup.sh`, không commit vào Git) hoặc cấu hình trực tiếp trong `crontab -e`:

```bash
sudo tee /usr/local/bin/dmx-nightly-backup.sh >/dev/null <<'EOF'
#!/usr/bin/env bash
set -euo pipefail

REPO_DIR="/opt/CRM_-MX"
BACKUP_OUT="/var/backups/crm-dmx"
SITE="dmx.localhost"

mkdir -p "$BACKUP_OUT"
cd "$REPO_DIR"

# 1. Tạo backup DB + public/private files trong container frappe (không dùng TTY -T để chạy được trong cron)
docker compose -f docker-compose.deploy.yml --env-file .env.deploy exec -T frappe \
  bash -c "cd ~/frappe-bench && bench --site '$SITE' backup --with-files"

# 2. Lấy tên prefix của bộ backup mới nhất trong container
PREFIX="$(docker compose -f docker-compose.deploy.yml --env-file .env.deploy exec -T frappe \
  bash -c "ls -t ~/frappe-bench/sites/$SITE/private/backups/*-database.sql.gz | head -1" | tr -d '\r')"
PREFIX="${PREFIX%-database.sql.gz}"

# 3. Chép đủ 4 file của bộ mới nhất ra VPS host
for ext in database.sql.gz files.tar private-files.tar site_config_backup.json; do
  SRC="${PREFIX}-${ext}"
  if docker compose -f docker-compose.deploy.yml --env-file .env.deploy exec -T frappe test -f "$SRC"; then
    docker compose -f docker-compose.deploy.yml --env-file .env.deploy cp \
      "frappe:${SRC}" "$BACKUP_OUT/"
  fi
done

# 4. Chỉ giữ 3 bộ backup gần nhất trong $BACKUP_OUT (xoá bản cũ hơn)
mapfile -t DB_FILES < <(ls -1t "$BACKUP_OUT"/*-database.sql.gz 2>/dev/null || true)
if [ "${#DB_FILES[@]}" -gt 3 ]; then
  for old_db in "${DB_FILES[@]:3}"; do
    old_prefix="${old_db%-database.sql.gz}"
    rm -f "${old_prefix}-"*
  done
fi

echo "[backup] $(date '+%Y-%m-%d %H:%M:%S') Đã sao lưu vào $BACKUP_OUT (giữ tối đa 3 bộ)."
EOF
sudo chmod +x /usr/local/bin/dmx-nightly-backup.sh
```

Mở crontab của user chạy Docker (`crontab -e`) và thêm dòng:

```cron
0 2 * * * /usr/local/bin/dmx-nightly-backup.sh >> /var/log/dmx-backup.log 2>&1
```

## 4. Chép bản backup ra ngoài VPS (nhóm tự thực hiện)

Sao lưu trên chính ổ đĩa của VPS không bảo vệ được nếu VPS hỏng đĩa hoặc hết hạn thuê. Sau mỗi mốc quan trọng (hoặc trước khi kết thúc môn học), nhóm nên kéo bản mới nhất về máy cá nhân hoặc lưu lên Google Drive/OneDrive:

```powershell
# Chạy trên Windows PowerShell của máy cá nhân (thay <USER> và <VPS_IP>):
scp -r <USER>@<VPS_IP>:/var/backups/crm-dmx C:\Users\ASUS\Backups\crm-dmx-vps\
```

Hoặc dùng `rsync` trên Linux/macOS/WSL:

```bash
rsync -avz <USER>@<VPS_IP>:/var/backups/crm-dmx/ ./vps-backups/
```
