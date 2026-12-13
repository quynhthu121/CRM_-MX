"""
Sinh trọn bộ 9 file CSV chuẩn (UTF-8 with BOM / utf-8-sig) cho Tiêu chí A4.2.2
tại thư mục `data/csv_a422/`, khớp 100% khóa ngoại với:
  - scripts/configure_a421.py
  - scripts/configure_abc_costing.py
  - wordpress/woocommerce_10_products.csv

Chạy độc lập bằng Python 3 (không cần Frappe):
    python scripts/generate_a422_csv.py
"""
import csv
import os
import random
from datetime import date, timedelta

from staff_identity import GIA_HAN_EMAIL, GIA_HAN_FULL_NAME

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT_DIR = os.path.join(REPO, "data", "csv_a422")
WOO_CSV = os.path.join(REPO, "wordpress", "woocommerce_10_products.csv")

random.seed(20261127)

COMPANY = "Công ty CP Thế Giới Di Động - Điện Máy Xanh"
ABBR = "DMX"

MEMBERS = [
    ("24521756@gm.uit.edu.vn", "Thạch Thanh Thủy"),
    ("24521724@gm.uit.edu.vn", "Đinh Thị Quỳnh Thư"),
    (GIA_HAN_EMAIL, GIA_HAN_FULL_NAME),
    ("24521415@gm.uit.edu.vn", "Nguyễn Châu Hoàng Phương"),
]
OWNER_EMAILS = [m[0] for m in MEMBERS]

TERRITORIES = ["TP. Hồ Chí Minh", "Hà Nội", "Đà Nẵng"]
LEAD_STATUSES = ["Mới", "Đã liên hệ", "Đang chăm sóc", "Qualified", "Không tiềm năng"]
LEAD_SOURCES = [
    "Website Điện Máy Xanh",
    "Tổng đài 1800.1061",
    "Zalo OA",
    "Cửa hàng trực tiếp",
    "Facebook Fanpage",
    "Khách hàng giới thiệu",
]
DEAL_STAGES = [
    ("Tiếp nhận nhu cầu", 10),
    ("Tư vấn sản phẩm", 30),
    ("Gửi báo giá", 50),
    ("Chốt đơn & Giao lắp", 80),
    ("Hoàn tất", 100),
    ("Thất bại", 0),
]
LOST_REASONS = [
    "Giá cao hơn đối thủ (Nguyễn Kim/Chợ Lớn)",
    "Hết hàng/Không có sẵn model",
    "Khách thay đổi nhu cầu",
    "Thời gian giao lắp chậm",
    "Không liên lạc được khách",
    "Chính sách trả góp không phù hợp",
]

PAYMENT_METHODS = [
    "Tiền mặt (COD)",
    "Chuyển khoản / QR",
    "Thẻ tín dụng",
    "Trả góp 0% (Đối tác tài chính)",
    "Công nợ B2B",
]
SURVEY_NEEDS = [
    "Không cần lắp đặt (Chỉ giao hàng)",
    "Nhận tại siêu thị",
    "Cần lắp đặt cơ bản",
    "Cần khảo sát lắp đặt phức tạp",
]
VIP_TIERS = [
    "Khách mới",
    "Thành viên Bạc",
    "Thành viên Vàng",
    "Khách VIP (Quà Tặng VIP)",
    "Khách hàng Doanh nghiệp (B2B)",
]

# Khớp 100% scripts/configure_abc_costing.py
COST_CENTERS = {
    "Tư vấn bán hàng": f"Trung tâm Chi phí Kinh doanh & Tư vấn - {ABBR}",
    "Khảo sát lắp đặt": f"Trung tâm Chi phí Giao lắp Tận Tâm - {ABBR}",
    "Giao hàng & Lắp đặt Tận Tâm": f"Trung tâm Chi phí Giao lắp Tận Tâm - {ABBR}",
    "Bảo hành & Hỗ trợ kỹ thuật": f"Trung tâm Chi phí Chăm sóc Khách hàng & Bảo hành - {ABBR}",
}
ACTIVITY_RATES = {
    "Tư vấn bán hàng": 80000,
    "Khảo sát lắp đặt": 150000,
    "Giao hàng & Lắp đặt Tận Tâm": 180000,
    "Bảo hành & Hỗ trợ kỹ thuật": 160000,
}


def write_csv(filename, headers, rows):
    os.makedirs(OUT_DIR, exist_ok=True)
    path = os.path.join(OUT_DIR, filename)
    with open(path, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(headers)
        w.writerows(rows)
    print(f"[CSV] Đã xuất {filename}: {len(rows)} dòng")


def build_items():
    """Danh mục sản phẩm & dịch vụ chuẩn đầy đủ ngành hàng Điện Máy Xanh (có phân biệt dịch vụ 0đ miễn phí và dịch vụ tính phí)."""
    base_10 = [
        ("TV-SS-55QLED", "Smart Tivi Samsung QLED 4K 55 inch", "Điện tử - Nghe nhìn", 14990000, 1, "Màn hình QLED 4K sắc nét, bảo hành chính hãng 24 tháng tại Điện Máy Xanh."),
        ("ML-DK-1HP", "Máy lạnh Daikin Inverter 1 HP", "Điện lạnh & Điều hòa", 10490000, 1, "Công nghệ Inverter tiết kiệm điện, miễn phí công lắp đặt cơ bản Tận Tâm."),
        ("ML-PN-15HP", "Máy lạnh Panasonic Inverter 1.5 HP", "Điện lạnh & Điều hòa", 13490000, 1, "Lọc khí Nanoe-X, bảo dưỡng vệ sinh định kỳ 180 ngày."),
        ("TL-PN-322L", "Tủ lạnh Panasonic Inverter 322 lít", "Điện lạnh & Điều hòa", 11290000, 1, "Ngăn đông mềm Prime Fresh+, tiết kiệm điện năng."),
        ("MG-LG-10KG", "Máy giặt LG Inverter 10 kg", "Điện lạnh & Điều hòa", 9890000, 1, "Động cơ truyền động trực tiếp êm ái, giặt hơi nước diệt khuẩn."),
        ("MLN-KR-10LOI", "Máy lọc nước RO Karofi 10 lõi", "Gia dụng & Lọc nước", 6490000, 1, "Màng RO chuẩn quốc tế, nhắc lịch thay lõi lọc nước định kỳ 90 ngày."),
        ("NCKD-PL-6L2", "Nồi chiên không dầu Philips 6.2 lít", "Gia dụng & Lọc nước", 3290000, 1, "Công nghệ Rapid Air giảm đến 90% dầu mỡ, dung tích lớn cho gia đình."),
        ("NCD-SH-1L8", "Nồi cơm điện tử Sharp 1.8 lít", "Gia dụng & Lọc nước", 1890000, 1, "Lòng nồi chống dính dày, nhiều chế độ nấu tự động."),
        ("LVS-SS-23L", "Lò vi sóng Samsung 23 lít", "Gia dụng & Lọc nước", 2490000, 1, "Khoang lò tráng men Ceramic bền bỉ, rã đông nhanh."),
        ("DV-LAPDAT", "Dịch vụ giao hàng và lắp đặt cơ bản Tận Tâm", "Dịch vụ & Bảo hành Tận Tâm", 0, 0, "Miễn phí công giao hàng & lắp đặt cơ bản khi mua thiết bị tại ĐMX (vật tư phát sinh tính riêng theo bảng giá)."),
    ]
    extra_items = [
        # Điện tử - Nghe nhìn: Tivi & Âm thanh
        ("TV-LG-65OLED", "Smart Tivi OLED LG 4K 65 inch", "Điện tử - Nghe nhìn", 32990000, 1, "Tấm nền OLED evo tự phát sáng, Dolby Vision IQ & Atmos."),
        ("TV-SN-55BRV", "Google Tivi Sony 4K 55 inch Bravia", "Điện tử - Nghe nhìn", 17490000, 1, "Bộ xử lý X1 4K HDR, tìm kiếm giọng nói tiếng Việt rảnh tay."),
        ("TV-SS-75QLED", "Smart Tivi Samsung QLED 4K 75 inch", "Điện tử - Nghe nhìn", 28990000, 1, "Màn hình cực đại 75 inch cho phòng khách & phòng họp B2B."),
        ("TV-TCL-50QLED", "Google Tivi TCL QLED 4K 50 inch", "Điện tử - Nghe nhìn", 9490000, 1, "Tầm giá phổ thông, tần số quét 120Hz DLG mượt mà."),
        ("TV-CS-43FHD", "Smart Tivi Casper Full HD 43 inch", "Điện tử - Nghe nhìn", 5990000, 1, "Thiết kế tràn viền mỏng nhẹ, phù hợp phòng ngủ."),
        ("TV-LG-55QNED", "Smart Tivi QNED LG 4K 55 inch", "Điện tử - Nghe nhìn", 15990000, 1, "Kết hợp Quantum Dot và NanoCell cho màu sắc sống động."),
        ("LOA-SN-HT40R", "Loa thanh Soundbar Sony 5.1ch HT-S40R 600W", "Điện tử - Nghe nhìn", 6490000, 1, "Âm thanh vòm 5.1 kênh thực thụ, kết nối Bluetooth/HDMI ARC."),
        ("LOA-JBL-PB110", "Loa Bluetooth JBL PartyBox Encore Essential", "Điện tử - Nghe nhìn", 7990000, 1, "Công suất 100W mạnh mẽ, đèn LED đồng bộ nhạc, chống nước IPX4."),
        # Điện lạnh & Điều hòa: Máy lạnh, Tủ lạnh, Tủ đông, Máy giặt, Máy sấy
        ("ML-DK-15HP", "Máy lạnh Daikin Inverter 1.5 HP", "Điện lạnh & Điều hòa", 12990000, 1, "Luồng gió Coanda dễ chịu, phin lọc Enzyme Blue khử mùi."),
        ("ML-DK-2HP", "Máy lạnh Daikin Inverter 2 HP", "Điện lạnh & Điều hòa", 19990000, 1, "Công suất lớn cho phòng khách 25-30m2 và văn phòng."),
        ("ML-PN-1HP", "Máy lạnh Panasonic Inverter 1 HP", "Điện lạnh & Điều hòa", 10990000, 1, "Nanoe-G lọc bụi mịn PM2.5, chế độ ECO tích hợp AI."),
        ("ML-LG-15HP", "Máy lạnh LG Inverter 1.5 HP Dual Cool", "Điện lạnh & Điều hòa", 10790000, 1, "Làm lạnh nhanh hơn 40%, điều khiển qua ứng dụng LG ThinQ."),
        ("ML-CS-1HP", "Máy lạnh Casper Inverter 1 HP", "Điện lạnh & Điều hòa", 6990000, 1, "Giá cạnh tranh, tự làm sạch dàn lạnh iClean."),
        ("ML-TS-2HP", "Máy lạnh Toshiba Inverter 2 HP", "Điện lạnh & Điều hòa", 17490000, 1, "Công nghệ chống bám bẩn Magic Coil, vận hành siêu êm."),
        ("TL-SS-635SBS", "Tủ lạnh Samsung Inverter 635 lít Side by Side", "Điện lạnh & Điều hòa", 19990000, 1, "Không gian lưu trữ cực lớn SpaceMax, lấy nước ngoài."),
        ("TL-LG-470MD", "Tủ lạnh LG Inverter 470 lít Multi Door", "Điện lạnh & Điều hòa", 18490000, 1, "4 cửa sang trọng, làm lạnh từ cánh cửa DoorCooling+."),
        ("TL-AQ-312L", "Tủ lạnh Aqua Inverter 312 lít", "Điện lạnh & Điều hòa", 9490000, 1, "Ngăn Magic Room điều chỉnh nhiệt độ linh hoạt."),
        ("TL-SH-401L", "Tủ lạnh Sharp Inverter 401 lít 4 cửa", "Điện lạnh & Điều hòa", 13990000, 1, "Công nghệ khử mùi diệt khuẩn Plasmacluster Ion."),
        ("TL-PN-550MD", "Tủ lạnh Panasonic Inverter 550 lít 4 cửa", "Điện lạnh & Điều hòa", 27990000, 1, "Ngăn đông mềm siêu tốc Prime Fresh, cấp đông Prime Freeze."),
        ("TD-SN-280L", "Tủ đông Sanaky Inverter 280 lít 2 ngăn", "Điện lạnh & Điều hòa", 7290000, 1, "Dàn lạnh đồng nguyên chất, vừa cấp đông vừa làm mát."),
        ("MG-EL-10KG", "Máy giặt Electrolux Inverter 10 kg", "Điện lạnh & Điều hòa", 11490000, 1, "Công nghệ UltraMix hòa tan chất giặt tẩy, giảm phai màu."),
        ("MG-SS-12KG", "Máy giặt Samsung AI Inverter 12 kg", "Điện lạnh & Điều hòa", 12990000, 1, "Tự động phân bổ nước giặt AI Dispenser, bong bóng siêu mịn."),
        ("MG-AQ-9KG", "Máy giặt Aqua Inverter 9 kg", "Điện lạnh & Điều hòa", 7490000, 1, "Lồng giặt lớn 525mm, vòng đệm kháng khuẩn ABT."),
        ("MS-LG-9KGHP", "Máy sấy bơm nhiệt LG Inverter 9 kg", "Điện lạnh & Điều hòa", 16990000, 1, "Công nghệ Heatpump tiết kiệm 50% điện, bảo vệ sợi vải."),
        ("MS-EL-85KG", "Máy sấy thông hơi Electrolux 8.5 kg", "Điện lạnh & Điều hòa", 8990000, 1, "Sấy đảo chiều giảm nhăn 32%, cảm biến thông minh Smart Sensor."),
        # Gia dụng & Lọc nước
        ("MLN-KG-10LOI", "Máy lọc nước RO nóng lạnh Kangaroo 10 lõi", "Gia dụng & Lọc nước", 7990000, 1, "Tạo nước Hydrogen giàu khoáng, nhắc thay lõi 90 ngày."),
        ("MLN-AO-G1", "Máy lọc nước RO A.O.Smith G1", "Gia dụng & Lọc nước", 8490000, 1, "Màng RO-Side Stream bản quyền Mỹ, tuổi thọ lõi 3 năm."),
        ("MLN-SN-10LOI", "Máy lọc nước RO Sunhouse 10 lõi", "Gia dụng & Lọc nước", 5490000, 1, "Tủ kính cường lực tràn viền, tự động sục rửa màng RO."),
        ("MLN-KR-NL11", "Máy lọc nước RO nóng nguội lạnh Karofi 11 lõi", "Gia dụng & Lọc nước", 9490000, 1, "Công nghệ làm lạnh Block sâu, nhắc bảo dưỡng định kỳ 90 ngày."),
        ("NCD-CJ-1L8", "Nồi cơm điện cao tần Cuckoo 1.8 lít", "Gia dụng & Lọc nước", 5490000, 1, "Áp suất cao tần IH Hàn Quốc, cơm chín dẻo giữ nhiệt 24h."),
        ("NCKD-LK-5L5", "Nồi chiên không dầu Lock&Lock 5.5 lít", "Gia dụng & Lọc nước", 2490000, 1, "Bảng điều khiển cảm ứng LED, rổ chiên chống dính dễ vệ sinh."),
        ("LVS-EL-20L", "Lò vi sóng có nướng Electrolux 20 lít", "Gia dụng & Lọc nước", 2290000, 1, "Kết hợp chức năng nướng tiện lợi, 5 mức công suất."),
        ("BT-SN-DOI", "Bếp từ đôi lắp âm Sunhouse Mama", "Gia dụng & Lọc nước", 6990000, 1, "Mặt kính Schott Ceran chịu nhiệt, tự ngắt khi quá tải."),
        ("MRB-BS-13BO", "Máy rửa chén độc lập Bosch 13 bộ", "Gia dụng & Lọc nước", 16490000, 1, "6 chương trình rửa, sấy hé cửa tự động EfficientDry."),
        ("QDH-SH-35W", "Quạt điều hòa Sunhouse SHD7727", "Gia dụng & Lọc nước", 3690000, 1, "Làm mát diện tích 25-30m2, bình nước 40 lít, có điều khiển từ xa."),
        ("RHB-XM-S20", "Robot hút bụi lau nhà Xiaomi Vacuum S20", "Gia dụng & Lọc nước", 4490000, 1, "Lực hút 5000Pa, điều hướng Laser LDS lập bản đồ thông minh."),
        ("MLKK-SS-60M2", "Máy lọc không khí Samsung AX60R5080WD/SV", "Gia dụng & Lọc nước", 5490000, 1, "Lọc bụi siêu mịn PM1.0 cho phòng 60m2, kết nối SmartThings."),
        ("BNN-AR-30L", "Bình nước nóng gián tiếp Ariston 30 lít Slim3", "Gia dụng & Lọc nước", 3490000, 1, "Thanh đốt đồng 100%, cầu dao chống giật ELCB an toàn."),
        ("MX-PL-HR2221", "Máy xay sinh tố đa năng Philips HR2221/00", "Gia dụng & Lọc nước", 1390000, 1, "Công suất 700W, 5 tốc độ xay, cối thủy tinh 2 lít."),
        # Điện thoại & Tablet
        ("DT-IP-16PM", "Điện thoại iPhone 16 Pro Max 256GB", "Điện thoại & Tablet", 32990000, 1, "Chip A18 Pro, màn hình Super Retina XDR 6.9 inch, hỗ trợ trả góp 0%."),
        ("DT-SS-S25U", "Điện thoại Samsung Galaxy S25 Ultra 5G 256GB", "Điện thoại & Tablet", 29990000, 1, "Camera 200MP, bút S-Pen tích hợp, Galaxy AI tiếng Việt."),
        ("DT-OP-R13", "Điện thoại OPPO Reno13 F 5G 256GB", "Điện thoại & Tablet", 9990000, 1, "Kháng nước IP69, pin 5800mAh sạc nhanh SuperVOOC 45W."),
        ("DT-XM-RN14", "Điện thoại Xiaomi Redmi Note 14 128GB", "Điện thoại & Tablet", 4990000, 1, "Màn hình AMOLED 120Hz, camera 108MP, bảo hành chính hãng 18 tháng."),
        ("TB-IP-A16", "Máy tính bảng iPad A16 WiFi 128GB", "Điện thoại & Tablet", 9990000, 1, "Màn hình Liquid Retina 11 inch, chip A16 mạnh mẽ cho học tập & giải trí."),
        # Laptop & Thiết bị văn phòng
        ("LT-AS-VB15", "Laptop Asus Vivobook 15 i5 1235U/16GB/512GB", "Laptop & Thiết bị văn phòng", 13490000, 1, "Màn hình 15.6 inch Full HD, bản lề mở 180 độ, văn phòng mượt mà."),
        ("LT-HP-15FD", "Laptop HP 15 fd0234TU i5 1334U/16GB/512GB", "Laptop & Thiết bị văn phòng", 15490000, 1, "Thiết kế mỏng nhẹ 1.59kg, chip Intel Gen 13 hiệu năng cao."),
        ("LT-AP-MBA13", "Laptop MacBook Air 13 inch M3 16GB/256GB", "Laptop & Thiết bị văn phòng", 27490000, 1, "Chip Apple M3, pin lên đến 18 giờ, màn hình Liquid Retina."),
        ("MH-LG-27FHD", "Màn hình máy tính LG 27 inch Full HD IPS 100Hz", "Laptop & Thiết bị văn phòng", 3290000, 1, "Tấm nền IPS góc nhìn rộng, chống chói bảo vệ mắt."),
        ("MI-CN-2900", "Máy in laser trắng đen Canon LBP2900", "Laptop & Thiết bị văn phòng", 3790000, 1, "Tốc độ in 12 trang/phút, bền bỉ tiêu chuẩn văn phòng."),
        # Phụ kiện & Vật tư lắp đặt
        ("VT-ONGDONG-5M", "Combo vật tư lắp đặt máy lạnh (5m ống đồng + dây điện)", "Phụ kiện & Vật tư lắp đặt", 850000, 1, "Vật tư phát sinh theo bảng giá niêm yết ĐMX (5m ống đồng, dây điện, bảo ôn, ống xả)."),
        # Dịch vụ Tận Tâm & Bảo hành (phân biệt rõ Miễn phí 0đ và Tính phí)
        ("DV-GIAOHANG", "Dịch vụ giao hàng tận nơi (Trong bán kính 20km)", "Dịch vụ & Bảo hành Tận Tâm", 0, 0, "Miễn phí giao hàng tiêu chuẩn trong bán kính quy định của Điện Máy Xanh."),
        ("DV-KHAOSAT", "Dịch vụ khảo sát vị trí lắp đặt tại nhà", "Dịch vụ & Bảo hành Tận Tâm", 0, 0, "Miễn phí 100%: Kỹ thuật viên Tận Tâm khảo sát đường ống, vị trí lắp đặt trước khi thi công."),
        ("DV-VESINH-ML", "Dịch vụ vệ sinh máy lạnh Tận Tâm", "Dịch vụ & Bảo hành Tận Tâm", 200000, 0, "Vệ sinh dàn nóng/lạnh, kiểm tra & châm gas bổ sung nhẹ miễn phí, bảo hành kỹ thuật 60 ngày."),
        ("DV-THAYLOI-LN", "Dịch vụ thay bộ lõi lọc nước RO 1-2-3 (Gồm lõi)", "Dịch vụ & Bảo hành Tận Tâm", 350000, 0, "Miễn phí công thay tận nhà định kỳ 90 ngày; tính phí bộ 3 lõi lọc thô chính hãng."),
        ("DV-BAOHANH", "Gói bảo hành mở rộng 1 đổi 1 (24 tháng)", "Dịch vụ & Bảo hành Tận Tâm", 990000, 0, "Bảo vệ toàn diện sản phẩm điện máy trong 24 tháng."),
    ]
    all_items = base_10 + extra_items
    assert len(all_items) == 65, f"Expected 65 items, got {len(all_items)}"
    headers = ["item_code", "item_name", "item_group", "stock_uom", "standard_rate", "is_stock_item", "description"]
    rows = [[c, n, g, "Nos", p, st, d] for c, n, g, p, st, d in all_items]
    write_csv("01_items.csv", headers, rows)
    return all_items


def build_customers():
    """35 khách hàng chia rõ 4 phân khúc phục vụ A4.5 (CLV 5 năm) & A4.9.2."""
    # (customer_name, customer_type, customer_group, territory, mobile_no, email_id, segment)
    customers = [
        # 3 khách cũ trong configure_a421.py
        ("Nguyễn Minh Khang", "Individual", "Khách VIP", "TP. Hồ Chí Minh", "0909123456", "khang.nguyen@example.com", "Khách VIP (Quà Tặng VIP)"),
        ("Trần Thị Bảo Ngọc", "Individual", "Khách VIP", "TP. Hồ Chí Minh", "0938456789", "ngoc.tran@example.com", "Khách VIP (Quà Tặng VIP)"),
        ("Lê Hoàng Nam", "Individual", "Khách VIP", "TP. Hồ Chí Minh", "0912345678", "nam.le@example.com", "Khách VIP (Quà Tặng VIP)"),
        # Thêm 7 khách VIP / Gia đình (Tổng 10 VIP)
        ("Phạm Thu Hà", "Individual", "Khách VIP", "TP. Hồ Chí Minh", "0987654321", "ha.pham@example.com", "Khách VIP (Quà Tặng VIP)"),
        ("Huỳnh Gia Huy", "Individual", "Khách VIP", "TP. Hồ Chí Minh", "0966888999", "huy.huynh@example.com", "Khách VIP (Quà Tặng VIP)"),
        ("Nguyễn Quang Vinh", "Individual", "Khách VIP", "Hà Nội", "0913456111", "vinh.nguyen@example.com", "Khách VIP (Quà Tặng VIP)"),
        ("Trần Minh Nhật", "Individual", "Khách VIP", "Đà Nẵng", "0905222333", "nhat.tran@example.com", "Khách VIP (Quà Tặng VIP)"),
        ("Đặng Thị Kim Chi", "Individual", "Khách VIP", "TP. Hồ Chí Minh", "0939777888", "chi.dang@example.com", "Khách VIP (Quà Tặng VIP)"),
        ("Lý Hoàng Phúc", "Individual", "Khách VIP", "Hà Nội", "0988111444", "phuc.ly@example.com", "Khách VIP (Quà Tặng VIP)"),
        ("Vũ Thị Lan Hương", "Individual", "Khách VIP", "TP. Hồ Chí Minh", "0908555222", "huong.vu@example.com", "Khách VIP (Quà Tặng VIP)"),
        # 8 Doanh nghiệp B2B
        ("Khách sạn Hoa Sen Quận 1", "Company", "Doanh nghiệp B2B", "TP. Hồ Chí Minh", "0903222333", "hoasen.hotel@b2b.vn", "Khách hàng Doanh nghiệp (B2B)"),
        ("Công ty TNHH Nội thất Minh Phát", "Company", "Doanh nghiệp B2B", "TP. Hồ Chí Minh", "0944555666", "minhphat.interior@b2b.vn", "Khách hàng Doanh nghiệp (B2B)"),
        ("Công ty CP Xây dựng An Gia", "Company", "Doanh nghiệp B2B", "TP. Hồ Chí Minh", "0902999111", "angia.build@b2b.vn", "Khách hàng Doanh nghiệp (B2B)"),
        ("Hệ thống Nhà hàng Phố Biển", "Company", "Doanh nghiệp B2B", "Đà Nẵng", "0905888777", "phobien.res@b2b.vn", "Khách hàng Doanh nghiệp (B2B)"),
        ("Công ty TNHH Công nghệ Sao Việt", "Company", "Doanh nghiệp B2B", "Hà Nội", "0912999888", "saoviet.tech@b2b.vn", "Khách hàng Doanh nghiệp (B2B)"),
        ("Trường Quốc tế Ánh Dương", "Company", "Doanh nghiệp B2B", "TP. Hồ Chí Minh", "0932111999", "anhduong.edu@b2b.vn", "Khách hàng Doanh nghiệp (B2B)"),
        ("Chuỗi Căn hộ Dịch vụ SkyHome", "Company", "Doanh nghiệp B2B", "Hà Nội", "0983444555", "skyhome.apt@b2b.vn", "Khách hàng Doanh nghiệp (B2B)"),
        ("Phòng khám Đa khoa Tâm An", "Company", "Doanh nghiệp B2B", "Đà Nẵng", "0905666444", "taman.clinic@b2b.vn", "Khách hàng Doanh nghiệp (B2B)"),
        # 10 B2C phổ thông
        ("Đỗ Ngọc Anh", "Individual", "Khách lẻ", "TP. Hồ Chí Minh", "0977111222", "anh.do@example.com", "Thành viên Vàng"),
        ("Bùi Thị Mai", "Individual", "Khách lẻ", "TP. Hồ Chí Minh", "0944555667", "mai.bui@example.com", "Thành viên Bạc"),
        ("Ngô Thanh Tùng", "Individual", "Khách lẻ", "Hà Nội", "0914222888", "tung.ngo@example.com", "Thành viên Vàng"),
        ("Hoàng Thị Yến Nhi", "Individual", "Khách lẻ", "Đà Nẵng", "0905333111", "nhi.hoang@example.com", "Thành viên Bạc"),
        ("Phan Văn Đức", "Individual", "Khách lẻ", "TP. Hồ Chí Minh", "0934666777", "duc.phan@example.com", "Thành viên Bạc"),
        ("Trịnh Thị Mỹ Linh", "Individual", "Khách lẻ", "Hà Nội", "0975333222", "linh.trinh@example.com", "Khách mới"),
        ("Mai Quốc Khánh", "Individual", "Khách lẻ", "TP. Hồ Chí Minh", "0906444999", "khanh.mai@example.com", "Thành viên Vàng"),
        ("Cao Thị Thúy Nga", "Individual", "Khách lẻ", "Đà Nẵng", "0905777999", "nga.cao@example.com", "Thành viên Bạc"),
        ("Đoàn Minh Trí", "Individual", "Khách lẻ", "TP. Hồ Chí Minh", "0937888111", "tri.doan@example.com", "Khách mới"),
        ("Lương Thị Thanh Thảo", "Individual", "Khách lẻ", "Hà Nội", "0984222666", "thao.luong@example.com", "Thành viên Bạc"),
        # 7 Khách nhạy giá / hay đổi trả & khiếu nại (nhóm ABC lỗ ròng)
        ("Nguyễn Văn Kiên", "Individual", "Khách nhạy giá", "TP. Hồ Chí Minh", "0901234001", "kien.nhaygia@example.com", "Khách mới"),
        ("Trần Thị Mỹ Hạnh", "Individual", "Khách nhạy giá", "TP. Hồ Chí Minh", "0901234002", "hanh.nhaygia@example.com", "Khách mới"),
        ("Lê Quốc Cường", "Individual", "Khách nhạy giá", "Hà Nội", "0901234003", "cuong.nhaygia@example.com", "Khách mới"),
        ("Phạm Hoài Nam", "Individual", "Khách nhạy giá", "Đà Nẵng", "0901234004", "nam.nhaygia@example.com", "Khách mới"),
        ("Võ Thị Kim Oanh", "Individual", "Khách nhạy giá", "TP. Hồ Chí Minh", "0901234005", "oanh.nhaygia@example.com", "Khách mới"),
        ("Đinh Công Danh", "Individual", "Khách nhạy giá", "Hà Nội", "0901234006", "danh.nhaygia@example.com", "Khách mới"),
        ("Hồ Ngọc Trâm", "Individual", "Khách nhạy giá", "TP. Hồ Chí Minh", "0901234007", "tram.nhaygia@example.com", "Khách mới"),
    ]
    assert len(customers) == 35
    headers = ["customer_name", "customer_type", "customer_group", "territory", "default_currency", "mobile_no", "email_id", "segment_note"]
    rows = [[n, t, g, tr, "VND", ph, em, seg] for n, t, g, tr, ph, em, seg in customers]
    write_csv("02_customers.csv", headers, rows)
    return customers


def build_leads(items):
    """100 CRM Lead rải đều 5 trạng thái, 6 Lead Source, 4 thành viên, đủ 4 Custom Fields."""
    ho = ["Nguyễn", "Trần", "Lê", "Phạm", "Huỳnh", "Hoàng", "Phan", "Vũ", "Võ", "Đặng", "Bùi", "Đỗ", "Hồ", "Ngô", "Dương", "Lý"]
    dem = ["Văn", "Thị", "Minh", "Hoàng", "Ngọc", "Quốc", "Thanh", "Gia", "Bảo", "Hữu", "Thảo", "Đức"]
    ten = ["An", "Bình", "Châu", "Dũng", "Giang", "Hà", "Hải", "Hân", "Huy", "Khánh", "Khoa", "Lan", "Linh", "Long", "Mai", "Nam", "Ngân", "Nhật", "Phúc", "Quân", "Tâm", "Thảo", "Trang", "Trí", "Tú", "Vy"]

    headers = [
        "first_name", "last_name", "mobile_no", "email", "source", "status",
        "territory", "industry", "lead_owner", "organization", "annual_revenue",
        "lost_reason", "custom_product_interest", "custom_payment_method",
        "custom_installation_survey", "custom_vip_tier",
    ]
    rows = []
    for i in range(100):
        fn = ho[i % len(ho)]
        ln = f"{dem[(i * 3) % len(dem)]} {ten[(i * 7) % len(ten)]}"
        phone = f"09{10 + (i % 89):02d}{100000 + i * 7919 % 899999:06d}"
        email = f"lead.dmx{i + 1:03d}@example.com"
        src = LEAD_SOURCES[i % len(LEAD_SOURCES)]
        status = LEAD_STATUSES[i % len(LEAD_STATUSES)]
        terr = TERRITORIES[i % len(TERRITORIES)]
        owner = OWNER_EMAILS[i % len(OWNER_EMAILS)]
        item = items[i % len(items)]
        is_b2b = (i % 7 == 0)
        org = f"Công ty TNHH Thương mại ĐMX-{i + 1:02d}" if is_b2b else ""
        rev = item[3] * (3 if is_b2b else 1)
        lost = LOST_REASONS[i % len(LOST_REASONS)] if status == "Không tiềm năng" else ""
        pm = "Công nợ B2B" if is_b2b else PAYMENT_METHODS[i % 4]
        sv = "Cần khảo sát lắp đặt phức tạp" if is_b2b else SURVEY_NEEDS[i % len(SURVEY_NEEDS)]
        tier = "Khách hàng Doanh nghiệp (B2B)" if is_b2b else VIP_TIERS[i % 4]
        rows.append([
            fn, ln, phone, email, src, status, terr, "Bán lẻ điện máy",
            owner, org, rev, lost, f"{item[0]} - {item[1]}", pm, sv, tier,
        ])
    write_csv("03_crm_leads.csv", headers, rows)
    return rows


def build_deals(customers, items):
    """45 CRM Deal rải 6 giai đoạn, mùa vụ 2026 (Tết T1, Nóng T4-6, Cao điểm T10-11), đủ B2B >= 30M."""
    # Phân bố tháng theo mùa vụ 2026 (45 deals)
    season_months = (
        [1] * 6 + [2] * 2 + [3] * 3 + [4] * 6 + [5] * 7 + [6] * 6
        + [7] * 2 + [8] * 2 + [9] * 2 + [10] * 4 + [11] * 5
    )
    assert len(season_months) == 45

    # Phân bố 6 giai đoạn (tổng 45): 6, 7, 7, 7, 12, 6
    stage_seq = (
        [("Tiếp nhận nhu cầu", 10)] * 6
        + [("Tư vấn sản phẩm", 30)] * 7
        + [("Gửi báo giá", 50)] * 7
        + [("Chốt đơn & Giao lắp", 80)] * 7
        + [("Hoàn tất", 100)] * 12
        + [("Thất bại", 0)] * 6
    )
    assert len(stage_seq) == 45

    headers = [
        "deal_ref", "organization", "customer_name", "mobile_no", "email",
        "status", "probability", "expected_deal_value", "deal_owner",
        "territory", "source", "creation_date", "expected_closure_date",
        "lost_reason", "lost_notes",
        "custom_product_interest", "custom_payment_method",
        "custom_installation_survey", "custom_vip_tier",
    ]
    rows = []
    for i in range(45):
        cust = customers[i % len(customers)]
        cname, ctype, cgroup, terr, phone, email, seg = cust
        stage, prob = stage_seq[i]
        month = season_months[i]
        day = min(25, 3 + (i * 5) % 23)
        cdate = date(2026, month, day)
        edate = cdate + timedelta(days=10)
        if edate > date(2026, 11, 27):
            edate = date(2026, 11, 27) + timedelta(days=(i % 14) + 1)

        item = items[i % 30]
        if cgroup == "Doanh nghiệp B2B":
            qty = 4 + (i % 5)
            val = max(35000000, item[3] * qty)
            org = cname
            pm = "Công nợ B2B"
            sv = "Cần khảo sát lắp đặt phức tạp"
            tier = "Khách hàng Doanh nghiệp (B2B)"
        elif cgroup == "Khách VIP":
            qty = 2 + (i % 2)
            val = item[3] * qty
            org = f"Gia đình {cname}"
            pm = "Thẻ tín dụng" if i % 2 == 0 else "Chuyển khoản / QR"
            sv = "Cần lắp đặt cơ bản"
            tier = "Khách VIP (Quà Tặng VIP)"
        elif cgroup == "Khách nhạy giá":
            val = min(item[3], 6490000)
            org = f"Khách lẻ {cname}"
            pm = "Tiền mặt (COD)"
            sv = "Cần lắp đặt cơ bản"
            tier = "Khách mới"
        else:
            val = item[3]
            org = f"Gia đình {cname}"
            pm = PAYMENT_METHODS[i % 4]
            sv = SURVEY_NEEDS[i % len(SURVEY_NEEDS)]
            tier = seg

        lost = LOST_REASONS[i % len(LOST_REASONS)] if stage == "Thất bại" else ""
        lost_notes = f"Ghi chú lý do thất bại deal #{i + 1}: {lost}" if lost else ""
        owner = OWNER_EMAILS[i % len(OWNER_EMAILS)]
        src = LEAD_SOURCES[i % len(LEAD_SOURCES)]
        ref = f"DEAL-DMX-2026-{i + 1:03d}"

        rows.append([
            ref, org, cname, phone, email, stage, prob, int(val), owner,
            terr, src, cdate.isoformat(), edate.isoformat(), lost, lost_notes,
            f"{item[0]} - {item[1]}", pm, sv, tier,
        ])
    write_csv("04_crm_deals.csv", headers, rows)
    return rows


def build_quotations(customers, items):
    """30 Quotation gắn Customer & Items thực tế, dùng Print Format Báo giá Điện Máy Xanh."""
    headers = [
        "ref_code", "customer_name", "transaction_date", "valid_till",
        "item_code", "qty", "rate", "owner_email", "print_format", "terms",
    ]
    rows = []
    for i in range(30):
        cust = customers[i % len(customers)]
        item = items[i % 35]
        month = 1 + (i % 11)
        tdate = date(2026, month, min(25, 2 + (i * 3) % 24))
        vdate = tdate + timedelta(days=7)
        qty = 3 if cust[2] == "Doanh nghiệp B2B" else (2 if cust[2] == "Khách VIP" else 1)
        rows.append([
            f"QTN-A422-{i + 1:03d}", cust[0], tdate.isoformat(), vdate.isoformat(),
            item[0], qty, item[3], OWNER_EMAILS[i % 4], "Báo giá Điện Máy Xanh",
            "Giá đã bao gồm VAT. Miễn phí giao hàng 20km, 1 đổi 1 trong 30 ngày.",
        ])
    write_csv("05_quotations.csv", headers, rows)
    return rows


def build_sales_orders(customers, items):
    """25 Sales Order năm 2026, gắn Customer & Items thực tế."""
    headers = [
        "po_no", "customer_name", "transaction_date", "delivery_date",
        "item_code", "qty", "rate", "add_install_service",
    ]
    rows = []
    for i in range(25):
        cust = customers[i % len(customers)]
        item = items[i % 30]
        month = 1 + (i % 11)
        tdate = date(2026, month, min(24, 3 + (i * 4) % 22))
        ddate = tdate + timedelta(days=2)
        qty = 3 if cust[2] == "Doanh nghiệp B2B" else (2 if cust[2] == "Khách VIP" else 1)
        add_dv = 1 if item[0].startswith(("ML-", "MLN-", "TV-")) else 0
        rows.append([
            f"SO-A422-{i + 1:03d}", cust[0], tdate.isoformat(), ddate.isoformat(),
            item[0], qty, item[3], add_dv,
        ])
    write_csv("06_sales_orders.csv", headers, rows)
    return rows


def build_sales_invoices(customers, items):
    """
    20 Sales Invoice:
    - 10 hóa đơn Máy lạnh (mốc ~180 ngày trước 27/11/2026 -> tháng 5-6/2026)
      và Máy lọc nước (mốc ~90 ngày trước 27/11/2026 -> tháng 8-9/2026)
      phục vụ A4.10 nhắc bảo dưỡng 90/180 ngày & TV4.
    - 10 hóa đơn điện máy/gia dụng trải đều các tháng 2026.
    """
    ac_skus = ["ML-DK-1HP", "ML-PN-15HP", "ML-DK-15HP", "ML-DK-2HP", "ML-PN-1HP"]
    wf_skus = ["MLN-KR-10LOI", "MLN-KG-10LOI", "MLN-AO-G1", "MLN-SN-10LOI", "MLN-KR-NL11"]
    price_map = {it[0]: it[3] for it in items}

    headers = [
        "po_no", "customer_name", "posting_date", "due_date",
        "item_code", "qty", "rate", "maintenance_cycle_days",
    ]
    rows = []
    # 5 hóa đơn Máy lạnh đúng mốc ~180 ngày trước 2026-11-27 (cuối tháng 5 / đầu tháng 6/2026)
    for i in range(5):
        cust = customers[i]
        sku = ac_skus[i]
        pdate = date(2026, 5, 25) + timedelta(days=i * 3)
        rows.append([
            f"INV-A422-{i + 1:03d}", cust[0], pdate.isoformat(), (pdate + timedelta(days=7)).isoformat(),
            sku, 2 if cust[2] == "Khách VIP" else 1, price_map[sku], 180,
        ])
    # 5 hóa đơn Máy lọc nước đúng mốc ~90 ngày trước 2026-11-27 (cuối tháng 8 / đầu tháng 9/2026)
    for i in range(5):
        cust = customers[5 + i]
        sku = wf_skus[i]
        pdate = date(2026, 8, 25) + timedelta(days=i * 3)
        rows.append([
            f"INV-A422-{6 + i:03d}", cust[0], pdate.isoformat(), (pdate + timedelta(days=7)).isoformat(),
            sku, 1, price_map[sku], 90,
        ])
    # 10 hóa đơn B2B + B2C + nhạy giá
    other_indices = [10, 11, 12, 13, 14, 18, 19, 28, 29, 30]
    for idx, c_idx in enumerate(other_indices):
        cust = customers[c_idx]
        item = items[(idx * 3) % 25]
        # Khách nhạy giá mua sản phẩm giá thấp (nồi cơm/lò vi sóng/máy lọc nước)
        if cust[2] == "Khách nhạy giá":
            sku = ["NCD-SH-1L8", "LVS-SS-23L", "NCKD-PL-6L2"][idx % 3]
            rate = price_map[sku]
            qty = 1
        else:
            sku = item[0]
            rate = item[3]
            qty = 4 if cust[2] == "Doanh nghiệp B2B" else 1
        pdate = date(2026, 1 + (idx % 10), 10 + (idx % 12))
        rows.append([
            f"INV-A422-{11 + idx:03d}", cust[0], pdate.isoformat(), (pdate + timedelta(days=10)).isoformat(),
            sku, qty, rate, 0,
        ])
    assert len(rows) == 20
    write_csv("07_sales_invoices.csv", headers, rows)
    return rows


def build_timesheets(customers, deals):
    """
    50 Timesheet dùng đúng 4 Activity Type & Cost Center từ configure_abc_costing.py,
    gắn Employee, Customer, và CRM Deal reference.
    Phân bổ giờ công:
      - Nhóm Khách nhạy giá (7 khách): nhiều lượt Tư vấn, Giao lắp đi lại, Bảo hành/đổi trả
        -> Chi phí ABC > biên lợi nhuận gộp (lỗ ròng rõ rệt cho A4.5 / A4.9.2).
      - Nhóm VIP & B2B: giờ công hợp lý so với giá trị đơn hàng lớn -> lợi nhuận thực dương cao.
    """
    headers = [
        "ts_ref", "employee_email", "customer_name", "deal_ref", "activity_type",
        "cost_center", "from_date", "hours", "costing_rate", "expected_cost", "note",
    ]
    rows = []
    # Map customer -> deal_ref
    cust_deal = {}
    for d in deals:
        cust_deal.setdefault(d[2], d[0])

    vip_b2b = [c for c in customers if c[2] in ("Khách VIP", "Doanh nghiệp B2B")]
    b2c_std = [c for c in customers if c[2] == "Khách lẻ"]
    price_sens = [c for c in customers if c[2] == "Khách nhạy giá"]

    idx = 0
    # 20 timesheets cho nhóm VIP & B2B (tổng giờ hợp lý 1.5 - 3h/lượt, lợi nhuận ròng cao)
    acts_vip = ["Tư vấn bán hàng", "Khảo sát lắp đặt", "Giao hàng & Lắp đặt Tận Tâm", "Bảo hành & Hỗ trợ kỹ thuật"]
    for i in range(20):
        c = vip_b2b[i % len(vip_b2b)]
        act = acts_vip[i % len(acts_vip)]
        hrs = [1.5, 2.0, 2.5, 1.0][i % 4]
        rate = ACTIVITY_RATES[act]
        d_str = (date(2026, 2, 1) + timedelta(days=i * 12)).isoformat()
        idx += 1
        rows.append([
            f"TS-A422-{idx:03d}", OWNER_EMAILS[i % 4], c[0], cust_deal.get(c[0], deals[i % len(deals)][0]),
            act, COST_CENTERS[act], d_str, hrs, rate, int(hrs * rate),
            f"[{cust_deal.get(c[0], 'DMX')}] {act} cho {c[0]} ({c[2]})",
        ])

    # 12 timesheets cho nhóm B2C phổ thông
    for i in range(12):
        c = b2c_std[i % len(b2c_std)]
        act = acts_vip[i % len(acts_vip)]
        hrs = [1.0, 1.5, 2.0, 1.0][i % 4]
        rate = ACTIVITY_RATES[act]
        d_str = (date(2026, 3, 5) + timedelta(days=i * 18)).isoformat()
        idx += 1
        rows.append([
            f"TS-A422-{idx:03d}", OWNER_EMAILS[(i + 1) % 4], c[0], cust_deal.get(c[0], deals[i % len(deals)][0]),
            act, COST_CENTERS[act], d_str, hrs, rate, int(hrs * rate),
            f"[{cust_deal.get(c[0], 'DMX')}] {act} cho {c[0]} (B2C)",
        ])

    # 18 timesheets cho 7 Khách nhạy giá / hay đổi trả & khiếu nại (giờ công cao 4-6h/lượt -> chi phí ABC cao vượt biên gộp)
    acts_heavy = ["Tư vấn bán hàng", "Giao hàng & Lắp đặt Tận Tâm", "Bảo hành & Hỗ trợ kỹ thuật"]
    for i in range(18):
        c = price_sens[i % len(price_sens)]
        act = acts_heavy[i % len(acts_heavy)]
        hrs = [4.0, 5.0, 6.0][i % 3]
        rate = ACTIVITY_RATES[act]
        d_str = (date(2026, 4, 1) + timedelta(days=i * 11)).isoformat()
        idx += 1
        rows.append([
            f"TS-A422-{idx:03d}", OWNER_EMAILS[(i + 2) % 4], c[0], cust_deal.get(c[0], deals[(28 + i) % len(deals)][0]),
            act, COST_CENTERS[act], d_str, hrs, rate, int(hrs * rate),
            f"[{cust_deal.get(c[0], 'DMX')}] {act} lặp lại / xử lý đổi trả khiếu nại cho {c[0]} (Nhạy giá)",
        ])

    assert len(rows) == 50
    write_csv("08_timesheets.csv", headers, rows)
    return rows


def build_call_logs(customers):
    """35 CRM Call Log (Incoming/Outgoing, thời lượng, trạng thái, gắn SĐT khách)."""
    statuses = ["Completed", "Completed", "Completed", "No Answer", "Busy"]
    call_types = ["Outgoing", "Incoming"]
    headers = [
        "call_id", "type", "status", "from_number", "to_number",
        "duration", "start_time", "customer_name", "note",
    ]
    rows = []
    for i in range(35):
        c = customers[i % len(customers)]
        ctype = call_types[i % 2]
        st = statuses[i % len(statuses)]
        dur = 0 if st in ("No Answer", "Busy") else (90 + (i * 37) % 420)
        hotline = "18001061"
        frm = hotline if ctype == "Outgoing" else c[4]
        to = c[4] if ctype == "Outgoing" else hotline
        dt = date(2026, 1 + (i % 11), min(25, 2 + (i * 2) % 24))
        hh = 8 + (i % 12)
        mm = (i * 7) % 60
        start_time = f"{dt.isoformat()} {hh:02d}:{mm:02d}:00"
        note = f"Cuộc gọi {'tư vấn/CSKH' if ctype == 'Outgoing' else 'khách gọi đến tổng đài'} - {c[0]} ({c[2]})"
        rows.append([f"CALL-DMX-2026-{i + 1:03d}", ctype, st, frm, to, dur, start_time, c[0], note])
    write_csv("09_crm_call_logs.csv", headers, rows)
    return rows


def main():
    items = build_items()
    customers = build_customers()
    build_leads(items)
    deals = build_deals(customers, items)
    build_quotations(customers, items)
    build_sales_orders(customers, items)
    build_sales_invoices(customers, items)
    build_timesheets(customers, deals)
    build_call_logs(customers)
    print(f"\n[CSV] HOÀN TẤT SINH 9 FILE CSV TẠI: {OUT_DIR}")


if __name__ == "__main__":
    main()
