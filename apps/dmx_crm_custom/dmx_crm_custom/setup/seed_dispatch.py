"""Nạp dữ liệu mẫu cho module "Điều phối đơn dịch vụ" (idempotent – chạy lại nhiều lần an toàn).

    bench --site dmx.localhost execute dmx_crm_custom.setup.seed_dispatch.execute

Dữ liệu mô phỏng đúng các đơn trong thiết kế Stitch (ORD-2026-8801 … 8806); mốc thời gian
tính theo ngày chạy lệnh (hôm nay / ngày mai …) để màn hình luôn có lịch hẹn hợp lý.
"""

import frappe
from frappe.utils import add_days, nowdate

STORE = "ĐMX 3 Tháng 2, Q.10"
KHO, GIAO, KT = "Vận hành cửa hàng / Kho", "Giao nhận", "Kỹ thuật giao lắp & dịch vụ"

RESOURCES = [
	# tên, bộ phận, cửa hàng/khu vực, chi tiết, SĐT, ca trực
	("Kho ĐMX 3 Tháng 2 - Thủ kho Trần Văn Phát", KHO, STORE, "Kho cửa hàng", "0903 112 445", "Đang trực ca sáng"),
	("Kho Trung chuyển CMT8 - Thủ kho Nguyễn Ngọc Ánh", KHO, "Kho CMT8", "Kho trung chuyển", "0903 112 446", "Ca sáng"),
	("Kho ĐMX Lý Thường Kiệt - Thủ kho Đặng Minh Quân", KHO, "ĐMX Lý Thường Kiệt", "Kho cửa hàng", "0903 112 447", "Ca sáng"),
	("Đội xe tải Q.10 - Tài xế Lê Hoàng Long", GIAO, "Quận 10", "Xe tải 1.25T (59C-882.19)", "0918 555 721", "Sẵn sàng"),
	("Đội xe tải Q.3 - Tài xế Đỗ Thành Danh", GIAO, "Quận 3", "Xe tải 1.25T (59C-771.05)", "0918 555 722", "Sẵn sàng"),
	("Đội Cơ động Nhanh - Tài xế Bùi Gia Hưng", GIAO, "Nội thành", "Xe van 750kg", "0918 555 723", "Sẵn sàng"),
	("Đội Vận tải Kho Tổng", GIAO, "Kho Tổng", "Xe tải 2.5T", "0918 555 724", "Sẵn sàng"),
	("Đội Kỹ thuật Q.10 - KTV Nguyễn Văn Hùng & Phạm Đăng", KT, "Quận 10", "Chứng chỉ TV Cao cấp · 2 nhân sự", "0972 889 100", "Ca ngày"),
	("Đội Kỹ thuật Q.3 - KTV Hoàng Quốc Việt & Trần Vũ", KT, "Quận 3", "Chứng chỉ TV Cao cấp · 2 nhân sự", "0972 889 101", "Ca ngày"),
	("Đội Chuyên gia OLED/Audio - KTV Võ Tấn Tài", KT, "Nội thành", "Chuyên gia OLED / Audio", "0972 889 102", "Ca ngày"),
	("Đội Điện lạnh Q.10 - KTV Trương Văn An", KT, "Quận 10", "Điện lạnh · 2 KTV", "0972 889 123", "Ca ngày"),
]


def d(offset, hm):
	return f"{add_days(nowdate(), offset)} {hm}:00"


def execute():
	for name, dept, store, detail, phone, shift in RESOURCES:
		if not frappe.db.exists("DMX Service Resource", name):
			frappe.get_doc({"doctype": "DMX Service Resource", "resource_name": name, "department": dept, "store": store,
							"detail": detail, "phone": phone, "shift_note": shift, "capacity": 1, "is_active": 1}).insert(ignore_permissions=True)

	hung_kho = RESOURCES[0][0]

	orders = [
		dict(order_code="ORD-2026-8801", customer_name="Gia đình anh Huỳnh Thanh Tâm", phone="0966888999", store=STORE,
			 store_code="KHO-HCM-03T2", address="412/12 Cách Mạng Tháng 8, P.11, Q.3, TP.HCM", creator_name="Trần Văn Cường (Kinh doanh)",
			 status="Đang xử lý",
			 batches=[
				 dict(batch_type="Nhận tại cửa hàng", items_desc="Phụ kiện HDMI và loa soundbar", batch_status="Hoàn tất",
					  requested_at=d(-1, "10:00"), confirmed_at=d(-1, "10:15"), confirmed_end=d(-1, "11:00"), handover_at=d(-1, "10:15"),
					  department=KHO, assignee="Kho cửa hàng (Kho NV. Tuấn)", handover_doc="BG-SHOP-8801", store_check="Có hàng",
					  result_note="Khách đã nhận hàng, ký biên bản bàn giao"),
				 dict(batch_type="Giao kèm lắp", items_desc="Smart Tivi OLED Sony 4K 65 inch (XR-65A80L) và giá treo nghiêng",
					  batch_status="Kỹ thuật hết khung giờ", requested_at=d(0, "15:00"), department=KT,
					  blocker_dept="Đội Kỹ thuật Quận 10", blocker_reason="Kỹ thuật hết khung giờ chiều", next_owner="Kinh doanh",
					  store_check="Có hàng", store_note="Đã chuẩn bị sẵn tại kho cửa hàng ĐMX 3 Tháng 2, Q.10.",
					  transport_note="Tuyến xe giao nhận Quận 10 đáp ứng khung giờ yêu cầu.",
					  tech_note="Đội Kỹ thuật Quận 10 đã kín lịch phục vụ trong khung giờ chiều."),
			 ], log="Đơn giao kèm lắp bị nghẽn lịch kỹ thuật ngày hẹn – Kinh doanh cần đề xuất lịch mới"),
		dict(order_code="ORD-2026-8802", customer_name="Công ty TNHH Nội Thất Mai Trang", phone="0944555666", email="mai.bui@example.com",
			 store="ĐMX Cộng Hòa, Tân Bình", store_code="KHO-HCM-CH", address="Cộng Hòa, Tân Bình, TP.HCM", creator_name="Võ Hoàng Anh (Kinh doanh)",
			 status="Đang xử lý",
			 batches=[dict(batch_type="Chỉ giao tận nơi", items_desc="5 Tủ lạnh mini Aqua 90L", batch_status="Đang điều phối",
						   requested_at=d(1, "09:00"), confirmed_at=d(1, "09:30"), confirmed_end=d(1, "11:00"), department=GIAO,
						   assignee="Đội Vận tải Kho Tổng", store_check="Có hàng")], log="Tạo đơn giao tận nơi 5 tủ lạnh mini"),
		dict(order_code="ORD-2026-8803", customer_name="Chị Đỗ Ngọc Ánh", phone="0977111222", store="ĐMX Xô Viết Nghệ Tĩnh",
			 store_code="KHO-HCM-XVNT", address="Bình Thạnh, TP.HCM", creator_name="Trần Văn Cường (Kinh doanh)", status="Hoàn thành",
			 aftersales_status="CSKH đã tiếp nhận", aftersales_owner="Nguyễn Ngô Gia Hân", reconcile_note="Khách hài lòng, máy lạnh sạch, chạy êm.",
			 batches=[dict(batch_type="Chỉ dịch vụ tại nhà", items_desc="Vệ sinh 3 máy lạnh Inverter Daikin", batch_status="Hoàn tất",
						   requested_at=d(-2, "16:00"), confirmed_at=d(-2, "16:30"), confirmed_end=d(-2, "18:30"), handover_at=d(-2, "18:10"),
						   department=KT, assignee="KTV Nguyễn Văn Thắng (Khu vực Bình Thạnh)", result_note="Biên bản nghiệm thu đã ký")],
			 log="Hoàn tất vệ sinh máy lạnh tại nhà"),
		dict(order_code="ORD-2026-8804", customer_name="Khách sạn Hoa Sen", phone="0903222333", store=STORE, store_code="KHO-HCM-03T2",
			 address="Khách sạn Hoa Sen, Q.10, TP.HCM", creator_name="Trần Minh Triết (KD Siêu thị 3/2)", status="Đang xử lý",
			 batches=[
				 dict(batch_type="Chỉ giao tận nơi", items_desc="20 Smart Tivi Samsung 43 inch", batch_status="Hoàn tất", requested_at=d(-3, "09:00"),
					  confirmed_at=d(-3, "09:00"), confirmed_end=d(-3, "11:00"), handover_at=d(-3, "10:20"), department=GIAO, assignee="Đội Vận tải Kho Tổng"),
				 dict(batch_type="Giao kèm lắp", items_desc="10 Máy lạnh Daikin Inverter 1.5 HP", batch_status="Hoàn tất", requested_at=d(-1, "09:00"),
					  confirmed_at=d(-1, "09:00"), confirmed_end=d(-1, "12:00"), handover_at=d(-1, "11:40"), department=KT, assignee="Đội Điện lạnh Q.10 - KTV Trương Văn An"),
				 dict(batch_type="Giao kèm lắp", items_desc="Hệ thống loa & giá treo phòng hội nghị (chuẩn bị vật tư lắp đặt)", batch_status="Đã phân công",
					  requested_at=d(0, "16:30"), confirmed_at=d(0, "16:30"), confirmed_end=d(0, "18:30"), department=KT,
					  assign_store=hung_kho, assign_transport=RESOURCES[3][0], assign_tech=RESOURCES[7][0],
					  assignee=f"{hung_kho} → {RESOURCES[3][0]} → {RESOURCES[7][0]}", next_owner="Kho bàn giao", store_check="Có hàng"),
			 ], log="Đơn dự án 3 đợt cho khách sạn"),
		dict(order_code="ORD-2026-8805", customer_name="Chị Lê Thu Thảo", phone="0918345678", store=STORE, store_code="KHO-HCM-03T2",
			 address="Căn hộ 14.08, Tháp Sapphire 1, Saigon Pearl, P.22, Q. Bình Thạnh, TP.HCM", creator_name="Võ Hoàng Anh (Kinh doanh ĐMX Q.10)",
			 status="Chờ điều phối",
			 batches=[dict(batch_type="Giao kèm lắp", items_desc="Máy lạnh Daikin Inverter 1.5 HP FTKF35XVMV", batch_status="Chờ chốt lịch",
						   requested_at=d(2, "14:00"), department=KT, next_owner="Kinh doanh", store_check="Có hàng",
						   store_note="Tồn kho tại ĐMX 3 Tháng 2: 14 bộ. Đã giữ trước serial máy #FTKF35-8921.",
						   transport_note="Xe tải 1.25T Tuyến Bình Thạnh – khung giờ trống 13:45 – 16:30.",
						   tech_note="02 KTV Điện lạnh (Trương Văn An + Trần Hữu Nam), đầy đủ bảo hộ & giấy phép tòa nhà.")],
			 log="Cần khảo sát hiện trường trước khi chốt lịch"),
		dict(order_code="ORD-2026-8806", customer_name="Gia đình anh Huỳnh Thanh Tâm", phone="0966888999", store=STORE, store_code="KHO-HCM-03T2",
			 address="C/c Hado Centrosa, Iris 2, Q.10, TP.HCM", creator_name="Trần Văn Cường (Kinh doanh)", status="Đang xử lý",
			 batches=[dict(batch_type="Nhận tại cửa hàng", items_desc="Phụ kiện HDMI & Loa soundbar", batch_status="Đang chuẩn bị",
						   requested_at=d(2, "10:00"), confirmed_at=d(2, "10:00"), confirmed_end=d(2, "11:00"), department=KHO,
						   assignee="Kho ĐMX 3 Tháng 2 (Thủ kho: Trần Văn Phát)", assign_store=hung_kho, next_owner="Kho cửa hàng")],
			 log="Đơn nhận tại cửa hàng – Kho đang soạn phụ kiện loa & HDMI"),
	]

	created = 0
	for o in orders:
		if frappe.db.exists("DMX Service Order", o["order_code"]):
			# Đơn cũ tạo khi bảng con lỗi (chưa có đợt phục vụ) -> xoá để tạo lại
			if frappe.db.count("DMX Service Batch", {"parent": o["order_code"]}):
				continue
			frappe.delete_doc("DMX Service Order", o["order_code"], force=1, ignore_permissions=True)
		logs = [{"doctype": "DMX Service Log", "log_at": d(-1, "09:00"), "kind": "Hệ thống", "content": o.pop("log"), "by_user": "Hệ thống"}]
		batches = o.pop("batches")
		doc = frappe.get_doc({"doctype": "DMX Service Order", **o, "batches": batches, "logs": logs})
		if doc.status == "Hoàn thành":
			doc.completed_on = d(-2, "18:30")
		doc.insert(ignore_permissions=True)
		created += 1

	# Biên bản khảo sát mẫu của đơn 8805 (màn hình "Khảo sát trước khi chốt lịch")
	if not frappe.db.exists("DMX Service Survey", {"order": "ORD-2026-8805"}):
		frappe.get_doc({
			"doctype": "DMX Service Survey", "order": "ORD-2026-8805", "batch_no": 1, "status": "Đã khảo sát", "survey_at": d(0, "10:15"),
			"technician": "Trương Văn An (Đội Điện lạnh Q.10 - 0972 889 123)", "project": "Máy lạnh Daikin Inverter 1.5 HP FTKF35XVMV — Khu căn hộ cao cấp Saigon Pearl",
			"building_type": "Chung cư cao tầng",
			"survey_reason": "Cần kiểm tra vị trí dàn nóng (chung cư yêu cầu thang dây / giàn giáo hoặc ban công hẹp) và đo chính xác chiều dài đường ống gas > 7m.",
			"indoor_pos": "Tường bê tông chịu lực, cần mũi khoan rút lõi chống bụi chuyên dụng.",
			"outdoor_pos": "Vị trí thông thoáng, bắt e-ke đỡ rung chấn cách mặt sàn 1.2m.",
			"pipe_length": 9.5, "pipe_standard": 5,
			"building_rules": "Thi công trong khung giờ 08:30 - 11:30 hoặc 13:30 - 16:30. Đăng ký danh sách nhân sự trước tối thiểu 2 tiếng qua sảnh lễ tân tầng G.",
			"height_method": "Thang gấp nhôm 2m tại ban công, không cần thang dây",
			"drilling_plan": "Khoan rút lõi 1 lỗ D60 dẫn thoát nước thải & đường ống bảo ôn; gắn túi hút bụi.",
			"materials": [
				{"item": "Ống đồng Thái Lan", "spec": "Dày 0.81mm cách nhiệt Superlon kép", "qty": "9.5 mét", "supply": "Theo xe lắp đặt", "extra_cost": "Vượt định mức +4.5m"},
				{"item": "Dây điện nguồn liên kết", "spec": "Cadivi 2x2.5mm ruột đồng bọc PVC", "qty": "12 mét", "supply": "Sẵn kho Q10", "extra_cost": "Kèm combo"},
				{"item": "Ống xả ruột gà mềm", "spec": "Dẫn thoát nước dàn lạnh chống tắc", "qty": "8 mét", "supply": "Sẵn kho Q10", "extra_cost": "Kèm combo"},
				{"item": "E-ke treo dàn nóng + Đệm rung", "spec": "Thép sơn tĩnh điện chống rỉ + cao su chấn", "qty": "01 bộ", "supply": "Sẵn kho Q10", "extra_cost": "Tiêu chuẩn hãng"},
			],
			"tech_note": "Đã liên hệ chị Thảo và khảo sát trực tiếp. Chủ nhà đồng ý đi ống nổi có máng nẹp thẩm mỹ thêm 4m trong phòng. Đề xuất chốt lịch ca chiều sau 14h để kịp thủ tục tòa nhà.",
			"customer_signed": 1, "readiness": 60,
		}).insert(ignore_permissions=True)

	frappe.db.commit()
	print(f"[DMX] Điều phối: {len(RESOURCES)} nguồn lực, {created} đơn mới, tổng {frappe.db.count('DMX Service Order')} đơn.")
