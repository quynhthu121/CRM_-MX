# Sao lưu toàn bộ dữ liệu site (DB + file) vào thư mục backup/ của repo.
# Chạy trong PowerShell tại thư mục gốc repo:   .\scripts\backup.ps1
docker compose exec frappe bash -c 'SITE="${SITE_NAME:-dmx.localhost}"; cd ~/frappe-bench && bench --site "$SITE" backup --with-files && cd "sites/$SITE/private/backups" && DB=$(ls -t *-database.sql.gz | head -1) && P="${DB%-database.sql.gz}" && for f in "${P}-"*; do [ -f "$f" ] && cp "$f" /workspace/backup/; done && ls -la /workspace/backup'
Write-Host "Da sao luu vao thu muc backup\. Xoa cac file backup cu neu khong can, roi commit + push de ca nhom dung chung." -ForegroundColor Green
