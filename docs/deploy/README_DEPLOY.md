# Hướng dẫn triển khai CRM & SRM Điện Máy Xanh lên VPS (Docker + Caddy SSL + n8n)

Tài liệu này hướng dẫn từng bước đưa hệ thống Frappe CRM + ERPNext v15 + `dmx_crm_custom` + n8n lên 1 VPS Ubuntu (8 GB RAM + 4 GB swap) với chứng chỉ HTTPS tự động qua Caddy.

> [!NOTE]
> - Stack deploy dùng file riêng [`docker-compose.deploy.yml`](../../docker-compose.deploy.yml) (`name: crm-dmx-deploy`), volume riêng và mạng riêng — không dùng `docker-compose.yml` của môi trường dev.
> - Tên site Frappe **giữ nguyên `dmx.localhost`** (khớp với dữ liệu backup); Caddy tự ép header `Host: dmx.localhost` khi proxy từ tên miền công khai.
> - Tài liệu chi tiết thiết lập cron sao lưu hằng đêm xem thêm tại [`deploy/backup-cron.md`](../../deploy/backup-cron.md).

---

## 1. Thuê VPS cần chọn cấu hình gì?

| Thành phần | Yêu cầu tối thiểu / khuyến nghị | Ghi chú |
|---|---|---|
| Hệ điều hành | **Ubuntu 22.04 LTS** hoặc **Ubuntu 24.04 LTS** (x86_64) | Script `vps-bootstrap.sh` hỗ trợ trực tiếp |
| RAM | **8 GB RAM** | Kết hợp thêm **4 GB swap** (tạo tự động bằng script) |
| CPU | **4 vCPU** (tối thiểu 2 vCPU) | Lần đầu `bench build` biên dịch JS/CSS cần nhiều CPU & RAM |
| Ổ cứng | **50 GB SSD/NVMe** trở lên | Bench (~2,5 GB) + Docker images (~3–4 GB) + DB + backup |
| Mạng / Firewall nhà cung cấp | Mở **TCP 22** (SSH), **TCP 80** (HTTP/ACME), **TCP 443** (HTTPS) | **Không mở** 3306, 6379, 8000, 9000, 5678 ra ngoài |

---

## 2. Trỏ tên miền (DuckDNS hoặc tên miền riêng) và kiểm tra DNS

Hệ thống cần **2 tên miền** (hoặc 2 subdomain) trỏ cùng về IP public của VPS:
1. Tên miền cho CRM/ERPNext (ví dụ: `dmx-uit.duckdns.org` hoặc `crm.tenmien.xyz`)
2. Tên miền cho n8n (ví dụ: `dmx-uit-n8n.duckdns.org` hoặc `n8n.tenmien.xyz`)

### Nếu dùng DuckDNS (0đ)
1. Đăng nhập https://www.duckdns.org bằng tài khoản Google/GitHub.
2. Tạo 2 subdomain (ví dụ `dmx-uit` và `dmx-uit-n8n`), điền IP public của VPS vào cả 2 dòng, bấm **update ip**.
3. Ghi lại **token** hiển thị trên trang chủ DuckDNS để điền vào `DUCKDNS_TOKEN` trong `.env.deploy`.

### Nếu dùng tên miền `.xyz` / `.click` / tên miền riêng
Tạo **2 bản ghi `A`** trong DNS của nhà cung cấp:
- `crm` (hoặc `@`) → `<IP_VPS>`
- `n8n` → `<IP_VPS>`

### Kiểm tra DNS đã lan chưa (BẮT BUỘC làm trước khi bật Caddy)

> [!WARNING]
> **Không chạy `docker compose ... up -d` khi DNS chưa trỏ đúng IP VPS.** Nếu tên miền chưa phân giải về VPS, Caddy sẽ thử xin chứng chỉ Let's Encrypt liên tục và có thể bị giới hạn (rate limit).

Kiểm tra trên máy cá nhân hoặc trực tiếp trên VPS:

```bash
dig +short dmx-uit.duckdns.org
dig +short dmx-uit-n8n.duckdns.org
```

Trên Windows PowerShell:

```powershell
Resolve-DnsName dmx-uit.duckdns.org -Type A
Resolve-DnsName dmx-uit-n8n.duckdns.org -Type A
```

Kết quả cả 2 tên miền đều phải trả về đúng **IP public của VPS**.

---

## 3. Các bước triển khai từ đầu trên VPS

### Bước 3.1: SSH vào VPS và clone mã nguồn

```bash
ssh <USER>@<IP_VPS>
git clone <URL_REPO_CUA_NHOM> /opt/CRM_-MX
cd /opt/CRM_-MX
```

### Bước 3.2: Chốt và đưa bộ backup dữ liệu lên VPS

> [!IMPORTANT]
> Trước khi chạy `up -d`, hãy kiểm tra thư mục `backup/` trên VPS đang có bộ nào:
> - Bộ `20261206_125644` đã được commit sẵn trong Git.
> - Bộ mới hơn (như `20261210_005159` hoặc bản bạn vừa tạo bằng `.\scripts\backup.ps1`) **chưa commit** nên sẽ không có sau `git clone`.
> - `docker/init.sh` tự động chọn file `*-database.sql.gz` **mới nhất theo tên** trong `backup/`. Hãy chốt đúng 1 bộ muốn dùng cho VPS và copy đủ 4 file của bộ đó từ máy cá nhân lên VPS (nếu chưa commit):

```powershell
# Chạy trên Windows PowerShell của máy cá nhân (ví dụ với bộ 20261210_005159):
scp backup/20261210_005159-* <USER>@<IP_VPS>:/opt/CRM_-MX/backup/
```

### Bước 3.3: Chạy script chuẩn bị VPS (swap 4 GB + Docker + UFW)

```bash
cd /opt/CRM_-MX
sudo bash deploy/vps-bootstrap.sh
# (Tuỳ chọn nếu muốn bật thêm fail2ban chặn dò mật khẩu SSH:)
# sudo bash deploy/vps-bootstrap.sh --with-fail2ban
```

Nếu bạn đăng nhập bằng user không phải `root`, hãy **đăng xuất (`exit`) rồi SSH lại** để nhận quyền nhóm `docker`.

### Bước 3.4: Sinh `.env.deploy` và điền thông tin thật

```bash
cd /opt/CRM_-MX
bash deploy/gen_secrets.sh
nano .env.deploy
```

Kiểm tra và **bắt buộc sửa** các dòng sau trong `.env.deploy`:
- `DMX_DOMAIN=...` (tên miền thật cho CRM, **thay** giá trị mẫu `dmx-uit.duckdns.org`)
- `N8N_DOMAIN=...` (tên miền thật cho n8n, **thay** giá trị mẫu `dmx-uit-n8n.duckdns.org`)
- `DMX_ACME_EMAIL=...` (email nhận cảnh báo hết hạn chứng chỉ SSL)
- `TEACHER_EMAIL=...` và `TEACHER_FULL_NAME=...` (email và họ tên giảng viên — **không dùng `@gmail.com`** để đạt kiểm thử P0)
- `DUCKDNS_TOKEN=...` (nếu dùng DuckDNS)
- Kiểm tra `OWNER_EMAIL=admin.dmx@dmx.vn` (không dùng `@gmail.com`), `MUTE_EMAILS=1`, `DISABLE_LEGACY_GMAIL_USERS=1`.

> [!CAUTION]
> **Không xoá hoặc làm mất `.env.deploy`**, đặc biệt là `N8N_ENCRYPTION_KEY`. Mất khoá này sẽ làm mất toàn bộ credential đã lưu trong n8n.

Nếu dùng DuckDNS IP động, cài thêm cron cập nhật IP mỗi 5 phút:

```bash
bash deploy/duckdns-update.sh
(crontab -l 2>/dev/null; echo "*/5 * * * * cd /opt/CRM_-MX && /bin/bash deploy/duckdns-update.sh >> /var/log/dmx-duckdns.log 2>&1") | crontab -
```

### Bước 3.5: Khởi chạy toàn bộ stack và theo dõi log

```bash
cd /opt/CRM_-MX
docker compose -f docker-compose.deploy.yml --env-file .env.deploy up -d
docker compose -f docker-compose.deploy.yml --env-file .env.deploy logs -f frappe
```

Lần đầu tiên sẽ mất khoảng **30–60 phút** trên VPS (tuỳ tốc độ mạng và CPU) để `bench init`, tải ERPNext/Frappe CRM, khôi phục backup, chạy `setup_phase2.sh` và `bench build`. Chờ đến khi log hiện:

`========== [DMX] HOÀN TẤT – mở http://dmx.localhost:8000 ... ==========`

Bấm `Ctrl+C` để thoát màn hình log (container vẫn chạy ngầm). Các lần `down` → `up -d` sau đó chỉ mất vài giây đến ~1–2 phút vì bench đã được lưu bền vững trong volume `frappe-bench`.

---

## 4. Hậu cấu hình, tạo tài khoản cho thầy và kiểm thử (ĐÚNG THỨ TỰ)

Chạy tuần tự **5 bước** dưới đây tại `/opt/CRM_-MX`:

### Bước 4.1: Áp dụng cấu hình deploy (`post_deploy.sh`) & khởi động lại Frappe

Đặt `host_name`, `webserver_host = 127.0.0.1` cho realtime, tắt `developer_mode = 0`, giữ `mute_emails = 1`, tắt user `@gmail.com` cũ (nếu bật `DISABLE_LEGACY_GMAIL_USERS=1`):

```bash
docker compose -f docker-compose.deploy.yml --env-file .env.deploy exec frappe bash /workspace/deploy/post_deploy.sh
docker compose -f docker-compose.deploy.yml --env-file .env.deploy restart frappe
```

Đợi ~20–30 giây cho container `frappe` lên hẳn (`docker compose -f docker-compose.deploy.yml --env-file .env.deploy ps` thấy trạng thái `healthy`).

### Bước 4.2: Chạy bộ kiểm thử hệ thống (`verify_crm_system.py`)

```bash
docker compose -f docker-compose.deploy.yml --env-file .env.deploy exec frappe bash -c \
  "cd ~/frappe-bench/sites && ../env/bin/python /workspace/scripts/verify_crm_system.py dmx.localhost"
```

Kỳ vọng: tất cả các mục đều `[PASS]` (21/21 PASS trên bộ kiểm thử hiện tại).

### Bước 4.3: Tạo tài khoản System Manager cho giảng viên

Đảm bảo đã điền `TEACHER_EMAIL` và `TEACHER_FULL_NAME` trong `.env.deploy`:

```bash
docker compose -f docker-compose.deploy.yml --env-file .env.deploy exec frappe bash -c \
  "cd ~/frappe-bench/sites && ../env/bin/python /workspace/deploy/create_teacher_account.py dmx.localhost"
```

Script tự động kiểm chứng đăng nhập `/app`, `/crm` và đối chiếu số bản ghi `CRM Lead`, `CRM Deal`, `Quotation`, `Sales Order` khớp với `Administrator`.
Thông tin đăng nhập của thầy (URL, email, mật khẩu ngẫu nhiên riêng) được ghi vào **`deploy/secrets/teacher_credentials.txt`** (không in ra màn hình, không commit vào Git). Nhóm gửi file/thông tin này cho thầy qua kênh riêng.

### Bước 4.4: Đổi mật khẩu mạnh cho toàn bộ tài khoản demo (`harden_passwords.py`)

> [!IMPORTANT]
> Chính sách bảo mật nhóm đã chốt: **một mật khẩu mạnh chung** (`ADMIN_PASSWORD` trong `.env.deploy`) cho `Administrator` và toàn bộ tài khoản demo đang bật (kể cả `OWNER_EMAIL`). Tài khoản giảng viên giữ mật khẩu riêng.
> **Lưu ý rủi ro:** nếu để lộ mật khẩu chung này thì mọi tài khoản demo đều bị lộ; không chia sẻ mật khẩu này ra ngoài nhóm.

```bash
docker compose -f docker-compose.deploy.yml --env-file .env.deploy exec frappe bash -c \
  "cd ~/frappe-bench/sites && ../env/bin/python /workspace/deploy/harden_passwords.py dmx.localhost"
```

Danh sách tài khoản + mật khẩu chung được lưu tại `deploy/secrets/demo_accounts.txt` (ngoài Git).

### Bước 4.5: Kiểm thử lại sau khi đổi mật khẩu & chạy smoke test toàn hệ thống

```bash
docker compose -f docker-compose.deploy.yml --env-file .env.deploy exec frappe bash -c \
  "cd ~/frappe-bench/sites && ../env/bin/python /workspace/scripts/verify_crm_system.py dmx.localhost"
bash deploy/check_deploy.sh
```

---

### Bảng phân bổ RAM (`mem_limit`) và đánh giá `bench start`

| Service | Mặc định VPS (8 GB + 4 GB swap) | Lý do & cách chỉnh trong `.env.deploy` |
|---|---|---|
| `mariadb` | `1.5g` (`innodb_buffer_pool=768M`) | DB khi giải nén vài trăm MB; buffer pool 768M đủ giữ index trong RAM |
| `frappe` | `3.5g` | Đỉnh cao nhất khi cài app & `bench build` (đo thực tế chạm ~3,0 GiB; khi nhàn rỗi ~550–690 MiB). **Sau khi dựng xong**, nếu muốn dư RAM hơn có thể hạ `FRAPPE_MEM_LIMIT=2g` trong `.env.deploy` rồi chạy `up -d` lại |
| `redis` | `256m` (`maxmemory 192mb`) | Dùng chung cache + queue + socketio (đo thực tế ~13–16 MiB); dùng chính sách `allkeys-lru` |
| `n8n` | `768m` (`NODE_OPTIONS=512`) | SQLite, chạy các workflow tích hợp webhook (đo thực tế ~360–410 MiB khi nhàn rỗi) |
| `caddy` | `128m` | Reverse proxy + quản lý chứng chỉ ACME (đo thực tế ~12–18 MiB) |
| **Tổng giới hạn** | **≈ 6,15 GB** | Chừa **~1,85 GB** cho nhân Linux + Docker daemon + OS page cache |

**Đánh giá việc giữ `bench start --no-dev`:**
- Trong container `frappe`, `bench start --no-dev` chạy 1 tiến trình web (`bench serve` trên Werkzeug, cổng 8000) cùng `socketio` (9000), `worker` và `schedule`.
- `--no-dev` tắt cờ `DEV_SERVER` nên trình duyệt kết nối `/socket.io/` qua cổng HTTPS `443` của Caddy và Frappe ẩn traceback lỗi chi tiết (lưu ý `bench serve` vẫn chạy Werkzeug debugger/reloader nội bộ trên cổng `8000`, nên bắt buộc **không** mở cổng `8000` ra ngoài Docker như đã cấu hình trong `docker-compose.deploy.yml`).
- **Mức đáp ứng:** Phù hợp cho **buổi demo và giảng viên chấm điểm** (2–5 người dùng đồng thời). Nếu cần chạy cho nhiều người dùng cùng lúc hoặc môi trường vận hành dài hạn, nên chuyển sang kiến trúc production với `gunicorn` nhiều worker + nginx/caddy phục vụ tĩnh `/assets/` riêng.

---

## 5. Cập nhật khi có code mới từ Git

```bash
cd /opt/CRM_-MX
git pull

# Cập nhật DB/DocType nếu dmx_crm_custom có thay đổi:
docker compose -f docker-compose.deploy.yml --env-file .env.deploy exec frappe bash -c \
  "cd ~/frappe-bench && bench --site dmx.localhost migrate && bench --site dmx.localhost clear-cache"

# Nếu có sửa CSS/JS trong dmx_crm_custom hoặc app:
docker compose -f docker-compose.deploy.yml --env-file .env.deploy exec frappe bash -c \
  "cd ~/frappe-bench && NODE_OPTIONS='--max-old-space-size=2048' bench build --app dmx_crm_custom"

# Khởi động lại để nạp code Python mới:
docker compose -f docker-compose.deploy.yml --env-file .env.deploy restart frappe
```

---

## 6. Sao lưu và khôi phục dữ liệu

- Thiết lập cron sao lưu hằng đêm: xem [`deploy/backup-cron.md`](../../deploy/backup-cron.md).
- **Khôi phục một bộ backup cụ thể trên stack deploy** (ví dụ file nằm ở `/var/backups/crm-dmx/<PREFIX>-*`):

```bash
cd /opt/CRM_-MX
# Chép file backup vào container (hoặc dùng trực tiếp đường dẫn nếu đặt trong /workspace/backup/)
docker compose -f docker-compose.deploy.yml --env-file .env.deploy cp \
  /var/backups/crm-dmx/<PREFIX>-database.sql.gz frappe:/tmp/restore-db.sql.gz

# Chạy restore (đọc DB_ROOT_PASSWORD và ADMIN_PASSWORD từ môi trường container frappe)
docker compose -f docker-compose.deploy.yml --env-file .env.deploy exec frappe bash -c '
  cd ~/frappe-bench &&
  bench --site dmx.localhost restore /tmp/restore-db.sql.gz \
    --db-root-password "$DB_ROOT_PASSWORD" \
    --admin-password "$ADMIN_PASSWORD" --force &&
  bench --site dmx.localhost migrate &&
  rm -f /tmp/restore-db.sql.gz
'
docker compose -f docker-compose.deploy.yml --env-file .env.deploy exec frappe bash /workspace/deploy/post_deploy.sh
docker compose -f docker-compose.deploy.yml --env-file .env.deploy restart frappe
```

*(Nếu có kèm file public/private, copy thêm `-files.tar` và `-private-files.tar` rồi truyền `--with-public-files` và `--with-private-files` tương tự `docker/init.sh`.)*

---

## 7. Khắc phục sự cố thường gặp

| Sự cố | Nguyên nhân phổ biến | Cách kiểm tra & xử lý |
|---|---|---|
| **Caddy không cấp được chứng chỉ SSL** | DNS chưa trỏ về VPS; cổng 80/443 bị firewall nhà cung cấp hoặc `ufw` chặn; hoặc quá rate limit Let's Encrypt | Xem log: `docker compose -f docker-compose.deploy.yml --env-file .env.deploy logs -n 100 caddy`. Kiểm `dig +short <DMX_DOMAIN>`, kiểm `sudo ufw status`, kiểm Security Group/Firewall trên trang quản trị VPS. |
| **502 Bad Gateway từ Caddy** | Container `frappe` vẫn đang chạy `bench init` / `migrate` / `bench build` ở lần đầu, hoặc `frappe` vừa restart | Kiểm tiến độ: `docker compose -f docker-compose.deploy.yml --env-file .env.deploy logs -f frappe`. Đợi thấy `HOÀN TẤT` hoặc `Listening at: http://0.0.0.0:8000`. |
| **Hết RAM / Container bị OOM-kill** | VPS chưa có swap 4 GB hoặc nhiều tiến trình nặng chạy cùng lúc | Kiểm `docker inspect -f '{{.Name}} OOMKilled={{.State.OOMKilled}}' $(docker compose -f docker-compose.deploy.yml --env-file .env.deploy ps -q)` và `free -h`. Đảm bảo đã chạy `vps-bootstrap.sh` (có `/swapfile` 4 GB). Nếu vừa dựng xong, hạ `FRAPPE_MEM_LIMIT=2g` trong `.env.deploy` rồi `up -d`. |
| **Quên mật khẩu `Administrator` / tài khoản demo** | Chưa mở file secrets hoặc cần đặt lại | Xem `deploy/secrets/demo_accounts.txt` hoặc `.env.deploy` (`ADMIN_PASSWORD`). Nếu cần đổi mật khẩu riêng 1 user: `docker compose -f docker-compose.deploy.yml --env-file .env.deploy exec frappe bash -c "cd ~/frappe-bench && bench --site dmx.localhost set-password <EMAIL> '<MAT_KHAU_MOI>'"` (tránh đổi khác `ADMIN_PASSWORD` cho `OWNER_EMAIL` vì `set_owner.py` sẽ đồng bộ lại mỗi lần restart). |
| **DuckDNS đổi IP (site mất truy cập)** | VPS khởi động lại bị đổi IP động hoặc cron chưa chạy | Chạy tay `bash deploy/duckdns-update.sh`, kiểm tra log `/var/log/dmx-duckdns.log` và kiểm tra cron `crontab -l`. |
| **Realtime `/socket.io` báo lỗi hoặc không cập nhật trực tiếp** | Chưa chạy `post_deploy.sh` hoặc chưa restart `frappe` sau khi đặt `webserver_host` | Chạy lại `deploy/post_deploy.sh` và `docker compose -f docker-compose.deploy.yml --env-file .env.deploy restart frappe`. Kiểm `curl -I https://<DMX_DOMAIN>/socket.io/?EIO=4&transport=polling` phải trả `200 OK`. |
