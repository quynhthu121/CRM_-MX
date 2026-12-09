#!/bin/bash
# Sao lưu toàn bộ dữ liệu site (DB + file) vào thư mục backup/ của repo (macOS/Linux/Git Bash).
docker compose exec frappe bash -c 'SITE="${SITE_NAME:-dmx.localhost}"; cd ~/frappe-bench && bench --site "$SITE" backup --with-files && cd "sites/$SITE/private/backups" && DB=$(ls -t *-database.sql.gz | head -1) && P="${DB%-database.sql.gz}" && for f in "${P}-"*; do [ -f "$f" ] && cp "$f" /workspace/backup/; done && ls -la /workspace/backup'
echo "Đã sao lưu vào backup/. Xoá các bản cũ nếu không cần, rồi commit + push để cả nhóm dùng chung."
