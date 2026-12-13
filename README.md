# Frappe CRM – Điện Máy Xanh (Đồ án CRM · UIT)

Hệ thống **Frappe CRM + ERPNext v15** đã được cấu hình sẵn cho doanh nghiệp **Điện Máy Xanh** theo tiêu chí **A4.2.1** (tiền tệ VND, múi giờ, ngôn ngữ, người dùng & phân quyền, avatar, email, sales team, pipeline/lead, nguyên nhân thất bại, mẫu báo giá/hóa đơn).
Toàn bộ dữ liệu nằm trong thư mục `backup/`. Khi bạn chạy Docker lần đầu, script sẽ **tự cài đặt và khôi phục**, không phải cấu hình lại từ đầu.

| Thành viên | MSSV | Email UIT | Phòng ban & Đội | Vai trò |
|---|---|---|---|---|
| Thạch Thanh Thủy | 24521756 | `24521756@gm.uit.edu.vn` | Phòng Marketing · Đội Kinh doanh Online | Quản trị CRM (All Documents), Trưởng nhóm KD Online |
| Đinh Thị Quỳnh Thư | 24521724 | `24521724@gm.uit.edu.vn` | Phòng Kinh doanh Cửa hàng · Đội Kinh doanh Cửa hàng | Quản trị CRM (All Documents), Trưởng nhóm KD Cửa hàng |
| Nguyễn Ngô Gia Hân | 24520449 | `24520449@gm.uit.edu.vn` | Phòng Kinh doanh Cửa hàng · Đội Kinh doanh Cửa hàng | Chuyên viên KD Cửa hàng (Own Documents Only) |
| Nguyễn Châu Hoàng Phương | 24521415 | `24521415@gm.uit.edu.vn` | Phòng CSKH & Bảo hành · Đội Kinh doanh Online | Chuyên viên Tư vấn Online & CSKH (Own Documents Only) |

Nhân sự vận hành bổ sung trong DB: `sales01@dmx.vn`, `sales02@dmx.vn` (`Phòng Kinh doanh Online` — `Sales User`), `sales03@dmx.vn`, `sales04@dmx.vn` (`Phòng Kinh doanh Cửa hàng` — `Sales User`), `cskh02@dmx.vn` (`Phòng Chăm sóc Khách hàng & Bảo hành` — `Sales User, Support Team`).
Mật khẩu mặc định của tất cả tài khoản (kể cả `Administrator`) là **`admin123`**.

---

## 1. Chuẩn bị (làm 1 lần)

1. Cài **Docker Desktop**: <https://www.docker.com/products/docker-desktop/>
   - Windows: bật **WSL 2** khi được hỏi, khởi động lại máy.
   - Mở Docker Desktop → *Settings → Resources*: cấp **RAM ≥ 4 GB** (khuyến nghị 6 GB).
2. Cài **Git**: <https://git-scm.com/downloads>
3. Kiểm tra trong PowerShell:
   ```powershell
   docker --version
   docker compose version
   git --version
   ```

## 2. Tải mã nguồn và chạy (2 lệnh)

```powershell
git clone https://github.com/quynhthu121/CRM_-MX.git
cd CRM_-MX
Copy-Item .env.example .env   # macOS/Linux: cp .env.example .env
```

> **Bắt buộc với phần cá nhân (A4.3.2):** mở file `.env` và sửa 2 dòng sau thành **email và họ tên của chính bạn**:
> ```
> OWNER_EMAIL=email_cua_ban@gmail.com
> OWNER_FULL_NAME=Họ Tên Của Bạn
> ```
> Script sẽ tạo tài khoản quản trị (System Manager) mang email của bạn, mật khẩu `admin123`.

```powershell
docker compose up -d
docker compose logs -f frappe
```

Lần đầu mất khoảng **15–30 phút** để tải Frappe/ERPNext/CRM và khôi phục dữ liệu. Khi log hiện dòng sau là xong (nhấn `Ctrl + C` để thoát xem log, hệ thống vẫn chạy):

```
========== [DMX] HOÀN TẤT – mở http://dmx.localhost:8088 (hoặc http://localhost:8088) ==========
```

Mở trình duyệt:
- **Giao diện CRM:** <http://dmx.localhost:8088/crm>
- **Giao diện quản trị (Desk):** <http://dmx.localhost:8088/app>

Đăng nhập bằng email của bạn (hoặc `admin.dmx@dmx.vn`) với mật khẩu `admin123`.

## 3. Dùng hằng ngày

| Việc cần làm | Lệnh |
|---|---|
| Tạm dừng (giữ nguyên dữ liệu) | `docker compose stop` |
| Chạy lại | `docker compose start` (chỉ vài giây) |
| Xem log | `docker compose logs -f frappe` |
| Mở terminal bench | `docker compose exec frappe bash` rồi `cd frappe-bench` |
| Sao lưu dữ liệu vào `backup/` | `.\scripts\backup.ps1` (Windows) hoặc `bash scripts/backup.sh` |
| Xoá hết & khôi phục lại từ backup | `.\scripts\reset.ps1` |

> ⚠️ Lệnh `docker compose down` xoá container. Lần `up` sau sẽ **khôi phục lại từ bản backup mới nhất** trong `backup/`. Hãy chạy `backup.ps1` trước nếu muốn giữ dữ liệu mới.

### Chia sẻ dữ liệu mới cho cả nhóm
1. `.\scripts\backup.ps1` → file backup mới xuất hiện trong `backup/` (xoá bản cũ nếu không cần).
2. `git add backup && git commit -m "Cập nhật dữ liệu" && git push`
3. Thành viên khác: `git pull` rồi `.\scripts\reset.ps1`.

## 4. Những gì đã cấu hình (A4.2.1)

| # | Tiêu chí | Vị trí trên hệ thống | Ảnh minh chứng |
|---|---|---|---|
| 1 | Tiền tệ VND, múi giờ Asia/Ho_Chi_Minh, Tiếng Việt + English | `/app/system-settings`, `/app/global-defaults`, `/app/language` | `docs/screenshots/01_cau_hinh_chung.png` |
| 2 | Người dùng, phòng ban, phân quyền | `/app/user`, `/app/employee`, `/app/department` | `02_nguoi_dung_phan_quyen.png` |
| 3 | Avatar tài khoản chính | `/app/user/admin.dmx@dmx.vn` | `03_avatar_admin.png` |
| 4 | Cấu hình mail (Email Domain + Email Account) | `/app/email-account` | `04_cau_hinh_mail.png` |
| 5 | Sales team + chỉ tiêu | `/app/sales-person/view/tree` | `05_sales_teams.png` |
| 6 | Pipeline (Deal stages), Lead status, Lead source | `/crm/deals/view/kanban`, `/app/crm-deal-status` | `06_pipeline_lead.png` |
| 7 | Nguyên nhân thất bại | `/app/crm-lost-reason` | `07_nguyen_nhan_that_bai.png` |
| 8 | Layout báo giá / hóa đơn | Print Format *Báo giá Điện Máy Xanh*, *Hóa đơn Điện Máy Xanh* | `08_layout_tai_lieu.png` |


### Gửi mail thật bằng Gmail
1. Bật xác minh 2 bước cho Gmail → tạo **App Password** tại <https://myaccount.google.com/apppasswords>.
2. Vào `/app/email-account/Điện Máy Xanh CSKH`, sửa *Địa chỉ email* thành Gmail của bạn và dán App Password vào ô *Mật khẩu* → **Lưu**.
3. Bỏ chế độ tắt mail: `docker compose exec frappe bash -c "cd frappe-bench && bench --site dmx.localhost set-config mute_emails 0"`.

### Chạy thêm WordPress + WooCommerce (tiêu chí A4.8)
```powershell
docker compose -p crm-dmx-wp -f docker-compose.wordpress.yml up -d
bash scripts/setup_wordpress.sh
```
- Cửa hàng WordPress: <http://localhost:8085> (cùng mạng Docker `crm-dmx-net` với Frappe nên gọi được `http://frappe:8000`).
- Cổng Frappe lấy từ biến `HTTP_PORT` trong `.env` (mặc định `8088` → <http://dmx.localhost:8088> hoặc <http://localhost:8088>).
- Xác thực webhook (**bắt buộc** với request chưa đăng nhập): đặt cùng một secret ở Frappe (`bench --site dmx.localhost set-config dmx_webhook_secret "<secret>"`) và WordPress (biến môi trường `DMX_WEBHOOK_SECRET` khi chạy `scripts/setup_wordpress.sh`). Request phải gửi header `X-DMX-Webhook-Token` hoặc chữ ký `X-WC-Webhook-Signature`; chưa cấu hình secret thì bị từ chối (401).

## 5. Tự động hoá (thư mục `scripts/`)

| File | Chức năng |
|---|---|
| `configure_a421.py` | Cấu hình toàn bộ 8 mục A4.2.1 bằng Frappe API (dùng khi không có backup). Chạy lại nhiều lần vẫn an toàn. |
| `set_owner.py` | Tạo/cập nhật tài khoản quản trị cá nhân & Employee theo `OWNER_EMAIL` trong `.env`. |
| `setup_rbac_permissions.py` | Chuẩn hoá phân quyền RBAC theo phòng ban/vai trò và kiểm tra truy cập thực tế. |
| `setup_wordpress.sh` | Tự động cài WordPress, WooCommerce, theme `dmx-storefront`, plugin `dmx-lead-form`, import sản phẩm & tạo webhook. |
| `verify_crm_system.py` | Kiểm thử tự động đầu-cuối hệ thống CRM, webhook, báo cáo & dashboard. |
| `take_screenshots.py` | Dùng Playwright đăng nhập và chụp 8 ảnh minh chứng vào `docs/screenshots/` (tự đọc `HTTP_PORT` từ `.env`, mặc định `8088`). |
| `build_report.py` | Sinh báo cáo Word từ file Markdown và chèn ảnh minh chứng (báo cáo chỉ lưu trên máy, không đưa lên GitHub). |
| `print_format_*.html` | Mẫu in Báo giá / Hóa đơn nhận diện Điện Máy Xanh (Jinja, layout `<table>` tương thích `wkhtmltopdf`). |
| `backup.ps1`, `backup.sh`, `reset.ps1` | Sao lưu / khôi phục bản backup mới nhất. |

Chụp lại ảnh minh chứng trên máy bạn (sau khi hệ thống đã chạy):

```powershell
pip install playwright pillow python-docx
python -m playwright install chromium
python scripts\take_screenshots.py --base http://dmx.localhost:8088 --user email_cua_ban@gmail.com --password admin123
python scripts\build_report.py
```

## 6. Xử lý sự cố

| Hiện tượng | Cách xử lý |
|---|---|
| `port is already allocated` | Đổi `HTTP_PORT=8080` trong `.env`, chạy lại `docker compose up -d`, truy cập `http://localhost:8080`. |
| Không mở được `dmx.localhost` | Dùng `http://localhost:8088`. |
| Log báo `$'\r': command not found` | Git đã đổi kết thúc dòng. Chạy `git config --global core.autocrlf input`, xoá thư mục và `git clone` lại. |
| Cài đặt bị gián đoạn (mất mạng, tắt máy) | `docker compose down` rồi `docker compose up -d` để chạy lại từ đầu. |
| Quên mật khẩu | `docker compose exec frappe bash -c "cd frappe-bench && bench --site dmx.localhost set-password email@gmail.com admin123"` |
| Máy chậm / build lỗi do thiếu RAM | Tăng RAM cho Docker Desktop (≥ 4 GB) rồi `docker compose restart frappe`. |

---
*Phiên bản đã kiểm thử: Frappe 15.126.1 · ERPNext 15.125.0 · Frappe CRM 15.0.1 (nhánh `version-15`) · MariaDB 10.11.*

## 7. Giai đoạn 2 – Custom App `dmx_crm_custom` & Costing ABC

Mã nguồn app nằm ở `apps/dmx_crm_custom/` (đã mount vào container, được symlink vào bench). Khi dựng container mới,
`docker/init.sh` tự liên kết app, bật `developer_mode`, cài app, bật Bidirectional Product Sync và tạo Cost Center + Activity Type.

| Việc | Lệnh |
|---|---|
| Chạy lại toàn bộ cấu hình Giai đoạn 2 (idempotent) | `docker compose exec frappe bash /workspace/scripts/setup_phase2.sh` |
| Chỉ Cost Center + Activity Type | `docker compose exec frappe bash -c 'cd ~/frappe-bench/sites && ../env/bin/python /workspace/scripts/configure_abc_costing.py $SITE_NAME'` |
| Chụp ảnh minh chứng vào `screenshots/` | `python scripts/take_screenshots_abc.py --user email_cua_ban@gmail.com --password admin123` |

Thành viên khác: `git pull`, rồi hoặc chạy `docker compose exec frappe bash /workspace/scripts/setup_phase2.sh` (giữ nguyên container đang chạy), hoặc `.\scripts\reset.ps1` (dựng lại từ backup mới). Nếu app chưa hiện trên web: `docker compose restart frappe`.

## 8. Giao diện "Điều phối đơn dịch vụ" (thiết kế Google Stitch → Frappe Desk Page)

Chuyển 8 màn hình thiết kế Stitch (danh sách, chi tiết đơn, đề xuất lịch mới, phân công giao nhận & lắp đặt, nhận hàng tại cửa hàng,
đối soát & hoàn thành, tiếp nhận sau bán, khảo sát hiện trường) thành giao diện chạy thật trên `dmx.localhost`, dữ liệu lấy trực tiếp từ database.

| Thành phần | Vị trí trong `apps/dmx_crm_custom/dmx_crm_custom/` |
|---|---|
| Desk Page `dmx-dispatch` (9 màn hình, JS thuần + `frappe.call`) | `dmx_crm_custom/page/dmx_dispatch/` |
| DocType: `DMX Service Order` (+ child `DMX Service Batch`, `DMX Service Log`), `DMX Service Resource`, `DMX Service Survey` (+ `DMX Survey Material`) | `dmx_crm_custom/doctype/` |
| API whitelisted (`dmx_crm_custom.api.*`): KPI Lead/Deal/doanh thu so với chỉ tiêu, danh sách/lọc, đề xuất & chốt lịch, phân công, bàn giao, đối soát, sau bán, khảo sát | `api.py` |
| CSS: `dmx_brand.css` (nhận diện xanh `#0066b3` / vàng `#fff200`), `dmx_dispatch.css` (scope `.dmx-sd`) – nạp qua `hooks.py` | `public/css/` |
| Workspace "Điều phối DMX" | `dmx_crm_custom/workspace/` |
| Dữ liệu mẫu (đơn ORD-2026-8801…8806, nguồn lực kho/giao nhận/kỹ thuật) | `setup/seed_dispatch.py` |

Cài đặt (sau `git pull`, trong container đang chạy):

```powershell
docker compose exec frappe bash /workspace/scripts/setup_dispatch.sh
```

Lệnh trên chạy `bench migrate` → nạp dữ liệu mẫu → `bench --site dmx.localhost build` → `bench --site dmx.localhost clear-cache`. (Dựng container mới cũng tự chạy qua `setup_phase2.sh`.)

| Màn hình | Địa chỉ |
|---|---|
| Danh sách điều phối | <http://dmx.localhost:8088/app/dmx-dispatch> |
| Tổng quan CRM (Lead, Deal theo giai đoạn, doanh thu / chỉ tiêu) | <http://dmx.localhost:8088/app/dmx-dispatch/overview> |
| Chi tiết đơn | `/app/dmx-dispatch/order/ORD-2026-8801` |
| Đề xuất lịch mới | `/app/dmx-dispatch/reschedule/ORD-2026-8801/2` |
| Phân công giao nhận & lắp đặt | `/app/dmx-dispatch/assign/ORD-2026-8802/1` |
| Nhận hàng tại cửa hàng | `/app/dmx-dispatch/handover/ORD-2026-8806/1` |
| Đối soát & hoàn thành | `/app/dmx-dispatch/reconcile/ORD-2026-8803` |
| Sau bán / CSKH | `/app/dmx-dispatch/aftersales/ORD-2026-8803` |
| Khảo sát hiện trường | `/app/dmx-dispatch/survey/ORD-2026-8805/1` |

Chụp ảnh minh chứng A4.9 / A4.10 (lưu vào `screenshots/`):

```powershell
python scripts\take_screenshots_dispatch.py --user email_cua_ban@gmail.com --password admin123
```

Sao lưu dữ liệu mới vào `backup/` rồi đẩy lên Git: `.\scripts\backup.ps1`, sau đó `git add -A && git commit -m "Giao diện Điều phối đơn dịch vụ" && git push`.

## 9. Dataset Mở rộng 4 Quy trình Điện Máy Xanh (`EXT-2026-12`)

Bộ dataset bổ sung (additive, không sửa/xoá dữ liệu cũ) phủ 96 tình huống thuộc 4 quy trình: **Trả góp (`TG-01..19`)**, **Thu cũ Đổi mới (`TI-01..19`)**, **Khiếu nại – Bảo hành – Đổi trả (`BH/DT/KN`)**, **Bán chéo (`BC-01..17`)** và **6 hành trình E2E (`J-01..06`)**, kèm 7 DocType mới trong `dmx_crm_custom`.

| Việc | Lệnh (Windows PowerShell tại thư mục gốc repo) |
|---|---|
| Chạy thử (`--dry-run`, không ghi DB) | `docker compose exec frappe bash /workspace/scripts/setup_dataset_ext.sh --dry-run` |
| Nạp toàn bộ dataset (idempotent) | `docker compose exec frappe bash /workspace/scripts/setup_dataset_ext.sh` |
| Kiểm chứng độ phủ & toàn vẹn | `docker compose exec -w /home/frappe/frappe-bench/sites frappe ../env/bin/python /workspace/scripts/seed_ext/90_verify.py dmx.localhost` |
| Gỡ bỏ có kiểm soát (`--dry-run` mặc định) | `docker compose exec -w /home/frappe/frappe-bench/sites frappe ../env/bin/python /workspace/scripts/seed_ext/99_unseed.py dmx.localhost` |

Xem chi tiết tại `docs/dataset_ext/README.md`, `docs/dataset_ext/coverage_matrix.md` và `docs/dataset_ext/data_dictionary.md`.
