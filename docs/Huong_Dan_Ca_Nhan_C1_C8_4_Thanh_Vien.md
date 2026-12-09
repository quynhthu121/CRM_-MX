# Hướng dẫn Thực hiện Phần Cá nhân (C1–C8) — 4 Thành viên Nhóm Điện Máy Xanh (UIT)

> **QUY TẮC SỐNG CÒN:**
> 1. Chỉ bắt đầu bấm tay phần `C1–C8` **SAU KHI** cả nhóm đã dựng xong máy chủ dùng chung (VPS / Tunnel) và chạy xong bước chuẩn hóa `A1–A2`. Không làm rời rạc trên 4 máy `localhost` riêng lẻ.
> 2. **Tự tay thực hiện 100% trên giao diện web** bằng đúng tài khoản `@gm.uit.edu.vn` của mình (tuyệt đối không import CSV hay nhờ làm hộ).
> 3. Mọi bản ghi tạo ra (Công ty, Người liên hệ, Lead, Cơ hội, Ticket, Automation Rule, Favorite) đều phải **kết thúc bằng ` - <MSSV>`** (có dấu cách trước và sau dấu `-`).
> 4. Mọi email khách hàng hư cấu của cá nhân phải dùng tên miền **`@<MSSV>.example.com`**. Không dùng email thật cho khách hàng hư cấu.

---

## Thông tin đăng nhập chung của 4 thành viên
Mật khẩu mặc định ban đầu: **`admin123`** *(đăng nhập vào hệ thống tại `<URL_CHUNG>/app` hoặc `<URL_CHUNG>/crm`)*.

| Thành viên | MSSV | Email đăng nhập (User) | Hậu tố đặt tên bắt buộc | Email khách hàng bắt buộc | Vai trò & Quyền dữ liệu |
|---|---|---|---|---|---|
| **Thạch Thanh Thủy** | `24521756` | `24521756@gm.uit.edu.vn` | ` - 24521756` | `@24521756.example.com` | Quản trị CRM · Đội KD Online (**All Documents**) |
| **Đinh Thị Quỳnh Thư** | `24521724` | `24521724@gm.uit.edu.vn` | ` - 24521724` | `@24521724.example.com` | Quản trị CRM · Đội KD Cửa hàng (**All Documents**) |
| **Ngô Gia Hân** | `24520449` | `24520449@gm.uit.edu.vn` | ` - 24520449` | `@24520449.example.com` | Chuyên viên KD Cửa hàng (**Own Documents Only**) |
| **Nguyễn Châu Hoàng Phương** | `24521415` | `24521415@gm.uit.edu.vn` | ` - 24521415` | `@24521415.example.com` | Chuyên viên CSKH & Online (**Own Documents Only**) |

---

## Checklist 8 Quy trình Tự thao tác tay (C1 → C8)

*(Thay `<MSSV>` bằng mã số của bạn: `24521756`, `24521415`, `24520449`, hoặc `24521724`)*

### C1 · Chuẩn bị hồ sơ & 3 Công ty khách hàng + 6 Người liên hệ
1. Vào góc phải → **My Settings (Thông tin cá nhân)**: kiểm tra **Ảnh đại diện (Avatar)**, **Múi giờ (`Asia/Ho_Chi_Minh`)**, và **Email Signature** đã có đầy đủ họ tên của bạn.
2. Vào **Customer / CRM Organization** → tạo **3 Công ty khách hàng** (`Customer Type = Company`), đặt tên kết thúc bằng ` - <MSSV>` (VD: `Công ty Minh An - <MSSV>`), email `@<MSSV>.example.com`, SĐT hợp lệ, Thành phố.
3. Mở từng Công ty ở bước 2 → tạo **2 Người liên hệ (`Contact`)** gắn link đến Công ty đó, mỗi người đặt tên kết thúc bằng ` - <MSSV>`, email `@<MSSV>.example.com`, SĐT, chức vụ (`Designation`).
4. Chọn người phụ trách (**Account Manager / Salesperson**) là chính bạn.

### C2 · Tiếp nhận & Đánh giá 6 Lead + 1 Lead từ Email
1. Vào **CRM Lead → Thêm mới**, tạo **6 Lead** hoàn toàn bằng tay:
   - Tên nhu cầu kết thúc bằng ` - <MSSV>` (VD: `Cần lắp 5 máy lạnh văn phòng - <MSSV>`).
   - Email `@<MSSV>.example.com`, SĐT, Nguồn (`Source`), gắn `>= 1` **Tag**.
   - Người phụ trách (`Lead Owner`) là **chính bạn**.
2. Từ hộp thư **email thật của bạn** (`<MSSV>@gm.uit.edu.vn` hoặc Gmail cá nhân), gửi **1 email** tới email alias đội bán hàng (VD: `online@...` hoặc `cuahang@...`) với tiêu đề kết thúc bằng ` - <MSSV>`. Khi hệ thống tạo Lead tự động, mở lên gán `Lead Owner` là bạn.
3. Trên **cả 6 Lead** ở bước 1, tạo **1 Activity Call (`CRM Task` / `ToDo`)** hẹn gọi tư vấn.
4. Chuyển **4 Lead** sang **Cơ hội (`CRM Deal`)** (`Convert to Opportunity`): ít nhất 1 cơ hội gắn với Công ty tạo ở C1; 3 cơ hội còn lại gắn khách hàng mới.
5. **2 Lead còn lại**: chuyển trạng thái sang **Không tiềm năng (`Lost`)** kèm **Lý do thất bại (`Lost Reason`)**.

### C3 · Bán hàng thành công (Làm đủ với 2 Cơ hội từ C2)
Trên **2 Cơ hội (`CRM Deal`)** khác nhau có tên kết thúc bằng ` - <MSSV>`:
1. Điền đủ `Expected Deal Value > 0`, `Expected Closure Date` (từ hạn nộp trở về sau), gắn đủ `Deal Owner = bạn` và `Sales Team`.
2. Kéo cơ hội qua **`>= 3` giai đoạn** trên Pipeline (Kanban).
3. Tạo **`>= 1` Cuộc hẹn (`Event / Meeting`)** liên kết cơ hội, có người liên hệ của khách trong danh sách tham gia.
4. Trong khung bình luận/ghi chú của cơ hội: viết **`>= 1` Log Note nội bộ (`FCRM Note`)**, **`>= 1` Tin nhắn/Email gửi khách**, và đánh dấu **`Done`** ít nhất `1` Activity có ghi kết quả thực hiện.
5. Tạo **`Quotation` (Báo giá)** liên kết khách hàng/cơ hội đó gồm **`>= 2` dòng sản phẩm**, ít nhất **`1` dòng có `Discount % > 0`**, bấm **Submit** và gửi qua Email (hoặc đánh dấu đã gửi).
6. Từ Báo giá bấm **Create → Sales Order**, bấm **Submit**. Từ Sales Order bấm **Create → Sales Invoice**, bấm **Submit**.
7. Trên **Sales Invoice**, bấm **Create → Payment Entry**, bấm **Submit** để xác nhận hóa đơn **Paid**.
8. Quay lại 2 `CRM Deal` tương ứng, chuyển trạng thái sang **Hoàn tất (`Won`)** và chọn `Sales Order` vào trường `Đơn bán hàng xác nhận`.

### C4 · Cơ hội thất bại & Nuôi dưỡng lại (1 Cơ hội khác C3)
1. Chọn **1 Cơ hội** còn lại từ C2 (khác 2 cơ hội ở C3), tạo và gửi **1 Báo giá (`Quotation`)**.
2. Chuyển cơ hội sang **Thất bại (`Lost`)**, chọn **Lý do thất bại** và ghi chú đóng.
3. Mở lại cơ hội đó, khôi phục về giai đoạn đang chăm sóc (**Restore** — VD: `Tư vấn sản phẩm`).
4. Tạo **1 Activity kế tiếp (`CRM Task` / `ToDo`)** với tiêu đề **`Liên hệ lại - <MSSV>`** có hạn (`Due Date`) **>= 30 ngày sau ngày khôi phục**.

### C5 · Bán thêm (Upsell) cho Khách hàng cũ ở C3
1. Chọn **1 Khách hàng** đã mua đơn hàng ở C3.
2. Tạo **1 Cơ hội mới** cho khách hàng đó tên **`Bán thêm <tên sản phẩm> - <MSSV>`**, gắn tag **`Upsell`**.
3. Tạo **Báo giá (`Quotation`) → Đơn bán (`Sales Order`, Submit)** chứa **`>= 1` sản phẩm mới** chưa có trong đơn ở C3.
4. Chuyển cơ hội sang **Hoàn tất (`Won`)**.

### C6 · Chăm sóc sau bán (Ticket / Issue)
1. Vào **Issue (Hỗ trợ / CSKH)** tạo **1 Ticket** tiêu đề **`<Vấn đề hỗ trợ> - <MSSV>`**, chọn khách hàng đã mua ở C3, gán cho chính bạn.
2. Trả lời khách hàng trong phần **Comment / Email** của Ticket.
3. Chuyển trạng thái Ticket sang **Resolved / Closed**.

### C7 · Tự động hóa không code bằng DMX Automation Rule
1. Vào Workspace **Điều phối DMX → Quy tắc Tự động hóa (`DMX Automation Rule`) → Thêm mới**:
   - **Tên quy tắc (`rule_name`)**: `<Mô tả quy tắc> - <MSSV>` (VD: `Nhắc gọi lead mới - <MSSV>`).
   - **Model (`target_doctype`)**: `CRM Lead` · **Loại Trigger**: `On create`.
   - **Điều kiện lọc (`filter_field`)**: `lead_name` · **Toán tử**: `contains` · **Giá trị**: `<MSSV>`.
   - **Hành động**: thêm 1 dòng `Create Activity`, loại `Call`, Tóm tắt: `Gọi lead mới - <MSSV>`, hạn `1` ngày, giao cho chính bạn.
2. Lưu và bật (`Đang bật = 1`), sau đó tạo **1 Lead mới** có tên kết thúc bằng ` - <MSSV>` để kích hoạt quy tắc — kiểm tra thấy `CRM Task` / `ToDo` `Gọi lead mới - <MSSV>` tự động xuất hiện.

### C8 · Lưu 2 Báo cáo Favorite Cá nhân (KHÔNG chọn Shared)
1. Vào danh sách **CRM Deal**, lọc `Deal Owner = bạn` (My Pipeline), lưu Filter (**Save Filter**) đặt tên **`Pipeline của tôi - <MSSV>`** *(để chế độ cá nhân, không chọn Global/Shared)*.
2. Vào danh sách **Sales Order** hoặc Báo cáo Sales, lọc theo khách hàng/nhân viên của bạn, lưu Filter đặt tên **`Doanh số theo khách hàng - <MSSV>`** *(không chọn Shared)*.

---

## Tự kiểm tra trước khi chốt bài
1. Ở mọi danh sách (**Customer, Contact, CRM Lead, CRM Deal, Issue, DMX Automation Rule, List Filter**), gõ `<MSSV>` vào ô tìm kiếm để đếm xem đã đủ số lượng chưa.
2. Kiểm tra **Pipeline sạch (`A9`)**: toàn bộ `CRM Lead` / `CRM Deal` đang mở của bạn đều phải có Next Activity còn hạn (hoặc `>=` hạn nộp), `Expected Deal Value > 0`, không có Activity nào quá hạn `> 7` ngày.
