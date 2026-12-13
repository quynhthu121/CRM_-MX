"""
Giai đoạn 1 - Tạo Master Data mở rộng, danh mục SRM, 42 khách hàng hư cấu (CSV cố định),
gói trả góp, bảng giá thu cũ, quy tắc bán chéo và tồn kho đầu kỳ (không âm kho).

Chạy thử (không ghi DB):
    docker compose exec -w /home/frappe/frappe-bench/sites frappe ../env/bin/python /workspace/scripts/seed_ext/10_master.py dmx.localhost --dry-run
Chạy thật:
    docker compose exec -w /home/frappe/frappe-bench/sites frappe ../env/bin/python /workspace/scripts/seed_ext/10_master.py dmx.localhost
"""
import argparse
import csv
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import frappe
from frappe.utils import flt

from common import (
    ABBR,
    BATCH_ID,
    COMPANY,
    CSV_EXT_DIR,
    CURRENCY,
    PRICE_LIST,
    WH_MAIN,
    WH_RECYCLE,
    WH_REFURB,
    WH_WARRANTY,
    create_stock_entry,
    ensure_marker_fields,
    ensure_org_and_contact,
    init_frappe,
    log,
    set_marker,
)

NEW_WAREHOUSES = [
    "Kho máy cũ - tân trang",
    "Kho thu hồi - tái chế",
    "Kho bảo hành - chờ hãng",
]

NEW_LOST_REASONS = [
    "Hồ sơ trả góp không được duyệt",
    "Giá thu cũ thấp / không đồng ý",
    "Máy cũ không đủ điều kiện thu",
    "Khách từ chối báo giá trade-in",
    "Khách hủy sau khi được duyệt",
    "Khách chọn nơi bán khác",
]

NEW_ISSUE_TYPES = [
    ("Lỗi lắp đặt", "Sự cố kỹ thuật phát sinh sau lắp đặt"),
    ("Giao sai mẫu", "Giao nhầm model hoặc thiếu phụ kiện"),
    ("Lỗi sản phẩm", "Sản phẩm phát sinh lỗi kỹ thuật"),
    ("Bảo hành", "Yêu cầu bảo hành chính hãng hoặc gói mở rộng"),
    ("Đổi trả", "Yêu cầu đổi mới hoặc hoàn tiền theo chính sách"),
    ("Dịch vụ & thái độ", "Phản ánh về thái độ phục vụ hoặc quy trình"),
    ("Trả góp / Tài chính", "Khiếu nại liên quan đến hợp đồng trả góp, phí thu hộ"),
    ("Giao hàng trễ", "Giao hàng hoặc lắp đặt trễ khung giờ cam kết"),
    ("Giá & khuyến mãi", "Chênh lệch giá niêm yết, bảo giá hoặc thiếu quà tặng"),
    ("Bồi thường thiệt hại", "Yêu cầu bồi thường hư hại tài sản khi thi công lắp đặt"),
]

NEW_MODES_OF_PAYMENT = [
    ("Tiền mặt (DMX)", "Cash"),
    ("Chuyển khoản / QR", "Bank"),
    ("Thẻ tín dụng / POS", "Bank"),
    ("Trả góp – Home Credit", "Bank"),
    ("Trả góp – Kredivo", "Bank"),
    ("Trả góp – Thẻ tín dụng", "Bank"),
    ("Ví trả sau – MWG Paylater", "Bank"),
    ("Ví trả sau – MoMo", "Bank"),
]

SUPPLIER_GROUPS_AND_SUPPLIERS = {
    "Đối tác tài chính": [
        "Home Credit Việt Nam",
        "Kredivo Việt Nam",
        "MWG Paylater",
        "MoMo Ví Trả Sau",
        "Ngân hàng ACB (Minh họa)",
        "Ngân hàng Techcombank (Minh họa)",
        "Ngân hàng VPBank (Minh họa)",
    ],
    "Hãng & Trung tâm bảo hành": [
        "TTBH Chính hãng Samsung",
        "TTBH Chính hãng LG",
        "TTBH Chính hãng Daikin",
        "TTBH Chính hãng Panasonic",
        "TTBH Chính hãng Apple TopCare",
    ],
    "Đối tác tái chế thu cũ": [
        "Công ty Tái chế Điện tử Xanh Việt",
        "HTX Thu hồi Linh kiện Sài Gòn",
    ],
    "Nhà cung cấp phụ kiện – vật tư": [
        "Công ty Vật tư Điện lạnh Minh Phát",
        "Công ty Phụ kiện Số An Khang",
    ],
}

# (item_code, item_name, item_group, is_stock_item, standard_rate, valuation_rate, warranty_days, description)
NEW_ITEMS = [
    # Điện thoại & Laptop (cho trade-in & bảo hiểm rơi vỡ)
    ("EXT-IP16-128", "Điện thoại iPhone 16 128GB Chính hãng", "Điện thoại & Tablet", 1, 20990000, 17500000, 365, "Điện thoại iPhone đời mới, hỗ trợ thu cũ đổi mới & bảo hiểm rơi vỡ."),
    ("EXT-IP13-OLD", "Điện thoại iPhone 13 128GB (Máy thu cũ)", "Điện thoại & Tablet", 1, 8500000, 6500000, 180, "Model thu cũ đổi mới / tân trang bán lại."),
    ("EXT-SS-A55", "Điện thoại Samsung Galaxy A55 5G 128GB", "Điện thoại & Tablet", 1, 9990000, 7800000, 365, "Smartphone tầm trung Samsung, hỗ trợ trả góp 0% và ví trả sau."),
    ("EXT-LT-ASUS15", "Laptop ASUS Vivobook 15 i5 16GB/512GB", "Laptop & Thiết bị văn phòng", 1, 15490000, 12800000, 730, "Laptop văn phòng bảo hành chính hãng 24 tháng."),
    # Phụ kiện (stock)
    ("EXT-PK-GIATREO", "Giá treo Tivi nghiêng đa năng 43-75 inch", "Phụ kiện & Vật tư lắp đặt", 1, 450000, 240000, 180, "Phụ kiện treo tường chịu lực cho tivi 43-75 inch."),
    ("EXT-PK-LOATHANH", "Loa thanh Soundbar Samsung 2.1CH 300W", "Điện tử - Nghe nhìn", 1, 3490000, 2450000, 365, "Loa thanh kết nối Bluetooth/HDMI ARC đi kèm tivi."),
    ("EXT-PK-OCAM", "Ổ cắm điện chống sét Lioa 6 lỗ 3m", "Phụ kiện & Vật tư lắp đặt", 1, 290000, 165000, 365, "Ổ cắm bảo vệ quá áp cho thiết bị điện máy."),
    ("EXT-PK-OPLUNG", "Ốp lưng chống sốc MagSafe iPhone", "Phụ kiện & Vật tư lắp đặt", 1, 250000, 110000, 90, "Phụ kiện ốp lưng bảo vệ điện thoại."),
    ("EXT-PK-CUONGLUC", "Kính cường lực full màn hình 9H", "Phụ kiện & Vật tư lắp đặt", 1, 190000, 75000, 30, "Kính cường lực chống trầy xước màn hình."),
    ("EXT-PK-SACDP", "Pin sạc dự phòng 10.000mAh sạc nhanh 20W", "Phụ kiện & Vật tư lắp đặt", 1, 690000, 420000, 365, "Sạc dự phòng chính hãng kèm cáp USB-C."),
    ("EXT-PK-ONGTHOAT", "Bộ ống cấp & thoát nước máy giặt 2.5m", "Phụ kiện & Vật tư lắp đặt", 1, 150000, 80000, 90, "Phụ kiện lắp đặt máy giặt."),
    # Vật tư lắp đặt (stock)
    ("EXT-VT-ONGDONG", "Ống đồng máy lạnh Thái Lan (tính theo mét)", "Phụ kiện & Vật tư lắp đặt", 1, 180000, 115000, 0, "Vật tư ống đồng + bảo ôn lắp đặt máy lạnh."),
    ("EXT-VT-DAYDIEN", "Dây điện Cadivi 2x2.5mm (tính theo mét)", "Phụ kiện & Vật tư lắp đặt", 1, 35000, 20000, 0, "Vật tư dây nguồn lắp đặt điện lạnh."),
    ("EXT-VT-CB", "CB chống giật Panasonic 20A", "Phụ kiện & Vật tư lắp đặt", 1, 120000, 70000, 180, "Thiết bị đóng ngắt an toàn cho máy lạnh."),
    ("EXT-VT-GIADO", "Cặp giá đỡ dàn nóng máy lạnh sơn tĩnh điện", "Phụ kiện & Vật tư lắp đặt", 1, 180000, 95000, 180, "Giá đỡ thép chữ L cho dàn nóng 1-2 HP."),
    # Dịch vụ (non-stock: phân biệt dịch vụ miễn phí 0đ và dịch vụ tính phí)
    ("EXT-DV-BHMR12", "Gói bảo hành mở rộng 12 tháng", "Dịch vụ & Bảo hành Tận Tâm", 0, 590000, 220000, 365, "Gia hạn bảo hành thêm 12 tháng, mua kèm trong 30 ngày."),
    ("EXT-DV-BH1D1", "Gói bảo hành 1 đổi 1 (11 tháng)", "Dịch vụ & Bảo hành Tận Tâm", 0, 790000, 310000, 330, "Kích hoạt sau 30 ngày đầu 1 đổi 1 của ĐMX; mua kèm trong 7 ngày."),
    ("EXT-DV-BHRV6", "Gói bảo hiểm rơi vỡ 6 tháng", "Dịch vụ & Bảo hành Tận Tâm", 0, 690000, 280000, 180, "Bảo hiểm rơi vỡ, vào nước cho điện thoại/laptop (6 tháng)."),
    ("EXT-DV-BHRV12", "Gói bảo hiểm rơi vỡ 12 tháng", "Dịch vụ & Bảo hành Tận Tâm", 0, 1190000, 480000, 365, "Bảo hiểm rơi vỡ, vào nước cho điện thoại/laptop (12 tháng)."),
    ("EXT-DV-VSMG", "Dịch vụ vệ sinh lồng giặt Thợ ĐMX", "Dịch vụ & Bảo hành Tận Tâm", 0, 350000, 150000, 0, "Tháo lồng vệ sinh máy giặt cửa trước/cửa trên tại nhà."),
    ("EXT-DV-LAPML", "Công lắp đặt máy lạnh cơ bản (Kèm máy mới)", "Dịch vụ & Bảo hành Tận Tâm", 0, 0, 0, 90, "Miễn phí công lắp đặt dàn nóng/dàn lạnh chuẩn kỹ thuật ĐMX khi mua máy mới (vật tư ống đồng/dây điện tính riêng)."),
    ("EXT-DV-TREOTV", "Công lắp đặt / treo Tivi tường cơ bản", "Dịch vụ & Bảo hành Tận Tâm", 0, 0, 0, 90, "Miễn phí công khoan bắt giá treo tường và cân chỉnh Tivi khi mua tại ĐMX (giá treo tính riêng)."),
    ("EXT-DV-THAODO", "Dịch vụ tháo dỡ / di dời máy cũ", "Dịch vụ & Bảo hành Tận Tâm", 0, 250000, 110000, 0, "Tháo dỡ, thu hồi gas máy lạnh/máy giặt cũ an toàn trước khi lắp máy mới."),
    ("EXT-DV-THUGOM", "Dịch vụ thu gom thiết bị cũ tái chế", "Dịch vụ & Bảo hành Tận Tâm", 0, 0, 0, 0, "Miễn phí thu gom tận nhà thiết bị điện tử cũ để tái chế hoặc thu cũ đổi mới."),
    ("EXT-DV-SUACHUA", "Dịch vụ sửa chữa ngoài bảo hành (tính phí)", "Dịch vụ & Bảo hành Tận Tâm", 0, 1200000, 650000, 90, "Sửa chữa thay linh kiện cho thiết bị lỗi người dùng hoặc hết hạn BH."),
    ("EXT-TI-TRU-GIA", "Trừ giá trị thu cũ đổi mới (Trade-in)", "Dịch vụ & Bảo hành Tận Tâm", 0, 1, 1, 0, "Dòng bù trừ giá trị thu cũ trên Báo giá / Đơn hàng / Hóa đơn (nhập đơn giá âm)."),
    ("EXT-TI-VOUCHER", "Trợ giá / Voucher thu cũ đổi mới", "Dịch vụ & Bảo hành Tận Tâm", 0, 1, 1, 0, "Dòng trợ giá / voucher khuyến mãi thu cũ đổi mới (nhập đơn giá âm)."),
    ("EXT-COMBO-TV-GIA-DINH", "Combo Gia đình Tivi 55 QLED + Loa thanh + Giá treo", "Điện tử - Nghe nhìn", 0, 17990000, 14500000, 730, "Product Bundle bán chéo dành cho khách hàng thân thiết."),
]

INSTALLMENT_PLANS = [
    ("EXT-PLAN-HC-0-6M", "Home Credit 0% – 6 tháng", "Home Credit Việt Nam", "Công ty tài chính", 6, 0.0, 30, 12000, 3000000, "CCCD gắn chip (chỉ lưu cờ xác thực)"),
    ("EXT-PLAN-HC-18-12M", "Home Credit có lãi 1.8% – 12 tháng", "Home Credit Việt Nam", "Công ty tài chính", 12, 1.8, 20, 12000, 4000000, "CCCD + Chứng minh thu nhập (chỉ lưu cờ)"),
    ("EXT-PLAN-HC-15-24M", "Home Credit 1.5% – 24 tháng (Đơn giá trị cao)", "Home Credit Việt Nam", "Công ty tài chính", 24, 1.5, 30, 12000, 20000000, "CCCD + Sao kê thu nhập + Quản lý duyệt"),
    ("EXT-PLAN-KD-0-4M", "Kredivo 0% – 4 tháng tại cửa hàng", "Kredivo Việt Nam", "Ví trả sau", 4, 0.0, 0, 0, 2000000, "Tài khoản Kredivo đã định danh"),
    ("EXT-PLAN-KD-19-12M", "Kredivo 1.9% – 12 tháng (Nhiều sản phẩm)", "Kredivo Việt Nam", "Công ty tài chính", 12, 1.9, 10, 12000, 5000000, "CCCD + Định danh Kredivo"),
    ("EXT-PLAN-CC-ACB-6M", "Thẻ tín dụng ACB 0% – 6 tháng", "Ngân hàng ACB (Minh họa)", "Thẻ tín dụng", 6, 0.0, 0, 0, 3000000, "Thẻ tín dụng còn hạn mức, cách ngày sao kê > 5 ngày"),
    ("EXT-PLAN-CC-TCB-12M", "Thẻ tín dụng Techcombank 0% – 12 tháng", "Ngân hàng Techcombank (Minh họa)", "Thẻ tín dụng", 12, 0.0, 0, 0, 5000000, "Thẻ tín dụng chính chủ, xác thực chủ thẻ"),
    ("EXT-PLAN-CC-VPB-6M", "Thẻ tín dụng VPBank 0% – 6 tháng", "Ngân hàng VPBank (Minh họa)", "Thẻ tín dụng", 6, 0.0, 10, 0, 3000000, "Trả trước từ 1 triệu + thẻ tín dụng chính chủ"),
    ("EXT-PLAN-MWG-0-4M", "MWG Paylater 0% – 4 tháng", "MWG Paylater", "Ví trả sau", 4, 0.0, 0, 0, 1500000, "Ứng dụng Quà Tặng VIP đã kích hoạt MWG Paylater"),
    ("EXT-PLAN-MOMO-0-4M", "MoMo Ví Trả Sau 0% – 4 tháng", "MoMo Ví Trả Sau", "Ví trả sau", 4, 0.0, 0, 0, 1500000, "Tài khoản MoMo Ví Trả Sau khả dụng"),
]

TRADEIN_BASE = {
    "Tivi": (6000000, 1500000),
    "Tủ lạnh": (5500000, 1500000),
    "Máy lạnh": (4800000, 1500000),
    "Máy giặt": (4500000, 1500000),
    "Điện thoại": (9000000, 3000000),
    "Laptop": (7500000, 2000000),
}
GRADE_FACTORS = [("A", 1.00), ("B", 0.85), ("C", 0.65), ("D", 0.25)]

CROSSSELL_RULES = [
    ("EXT-CS-ML-VATTU", "Máy lạnh → Vật tư + Lắp đặt + Vệ sinh", "Máy lạnh", "EXT-DV-LAPML", 1, 30, 0, 0, 5000000, "Kiểm tra công suất HP khớp ống đồng 6/10 hoặc 6/12"),
    ("EXT-CS-TV-PHUKIEN", "Tivi → Giá treo + Loa thanh + Chống sét", "Tivi", "EXT-PK-LOATHANH", 2, 30, 5, 0, 8000000, "Kiểm tra kích thước VESA tivi 43-75 inch"),
    ("EXT-CS-MG-BHMR", "Máy giặt / Tủ lạnh → BH mở rộng giảm 10%", "Máy giặt / Tủ lạnh", "EXT-DV-BHMR12", 1, 30, 10, 0, 6000000, "Mua kèm trong 30 ngày kể từ ngày xuất hóa đơn"),
    ("EXT-CS-DT-BHRV", "Điện thoại / Laptop → Bảo hiểm rơi vỡ 12T", "Điện thoại / Laptop", "EXT-DV-BHRV12", 1, 7, 0, 0, 5000000, "Áp dụng cùng ngày hoặc trong 7 ngày với máy mới"),
    ("EXT-CS-BH1D1", "Thiết bị mới → Bảo hành 1 đổi 1 (11 tháng)", "Điện tử - Điện máy", "EXT-DV-BH1D1", 2, 7, 0, 0, 4000000, "Bắt buộc mua trong 7 ngày kể từ ngày xuất bán"),
    ("EXT-CS-ML-TANG", "Máy lạnh khuyến mãi → Tặng gói BH mở rộng", "Máy lạnh", "EXT-DV-BHMR12", 3, 15, 100, 0, 10000000, "Áp dụng theo chương trình tặng kèm máy lạnh"),
    ("EXT-CS-HAUMAI-VS", "Nhắc bảo dưỡng 180 ngày → Vệ sinh máy lạnh", "Bảo dưỡng định kỳ", "DV-VESINH-ML", 1, 30, 15, 0, 0, "Áp dụng cho DMX Customer Appliance đến hạn 180 ngày"),
    ("EXT-CS-COMBO-GD", "Khách thân thiết → Combo Tivi Gia đình", "Khách thân thiết", "EXT-COMBO-TV-GIA-DINH", 2, 60, 0, 1000000, 15000000, "Khách có thiết bị cũ >= 5 năm"),
    ("EXT-CS-UPSELL-TV", "Up-sell Tivi 55 inch → 65 inch OLED", "Tivi", "TV-LG-65OLED", 3, 14, 0, 0, 14000000, "Phòng khách >= 20m2, khoảng cách xem >= 2.5m"),
    ("EXT-CS-FIN-TG0", "Đơn giá trị lớn → Trả góp 0% đối tác tài chính", "Đơn lớn", "DV-BAOHANH", 2, 14, 0, 0, 15000000, "Áp dụng đơn >= 15 triệu đồng"),
]


def generate_customers_csv():
    """Sinh cố định 42 khách hàng hư cấu bằng random.Random(20261201) -> data/csv_ext/customers_ext.csv."""
    os.makedirs(CSV_EXT_DIR, exist_ok=True)
    path = os.path.join(CSV_EXT_DIR, "customers_ext.csv")

    rng = random.Random(20261201)
    ho = ["Nguyễn", "Trần", "Lê", "Phạm", "Hoàng", "Huỳnh", "Phan", "Vũ", "Võ", "Đặng", "Bùi", "Đỗ", "Hồ", "Ngô", "Dương"]
    dem_nam = ["Văn", "Minh", "Quốc", "Anh", "Hoàng", "Đức", "Thanh", "Tuấn", "Hữu", "Gia"]
    ten_nam = ["Khang", "Bảo", "Nam", "Huy", "Khoa", "Long", "Phúc", "Thịnh", "Tài", "Dũng", "Sơn", "Hải"]
    dem_nu = ["Thị", "Ngọc", "Minh", "Thanh", "Phương", "Thu", "Kim", "Hoài", "Bích", "Thảo"]
    ten_nu = ["Lan", "Hoa", "Mai", "Linh", "Trang", "Hương", "Ngân", "Vy", "Nhi", "Oanh", "Yến", "Tâm"]
    district_streets = [
        ("Quận 1", ["Đường Nguyễn Huệ", "Đường Lê Lợi", "Đường Trần Hưng Đạo"]),
        ("Quận 3", ["Đường Cách Mạng Tháng 8", "Đường Nguyễn Đình Chiểu", "Đường Võ Văn Tần"]),
        ("Quận 7", ["Đường Nguyễn Thị Thập", "Đường Nguyễn Văn Linh", "Đường Huỳnh Tấn Phát"]),
        ("Quận Tân Bình", ["Đường Cộng Hòa", "Đường Hoàng Văn Thụ", "Đường Trường Chinh"]),
        ("TP. Thủ Đức", ["Đường Võ Văn Ngân", "Đường Phạm Văn Đồng", "Đường Lê Văn Việt"]),
        ("Quận Gò Vấp", ["Đường Quang Trung", "Đường Phan Văn Trị", "Đường Nguyễn Oanh"]),
        ("Quận Bình Thạnh", ["Đường Điện Biên Phủ", "Đường Xô Viết Nghệ Tĩnh", "Đường Phan Đăng Lưu"]),
        ("Quận 12", ["Đường Tô Ký", "Đường Nguyễn Ảnh Thủ", "Đường Trường Chinh"]),
        ("Quận Phú Nhuận", ["Đường Phan Xích Long", "Đường Nguyễn Văn Trỗi", "Đường Phan Đăng Lưu"]),
    ]

    # Phân khúc đúng mục 4.4 (42 khách = 16 cá nhân + 6 thân thiết + 4 HKD + 4 cao tuổi + 3 trẻ + 3 tiền sử từ chối + 2 MXH + 2 mua hộ + 2 dự phòng)
    profiles = (
        [("Cá nhân mới", "Individual", "Khách lẻ", "Khách mới")] * 16
        + [("Khách thân thiết", "Individual", "Khách VIP", "Thành viên Vàng")] * 6
        + [("Hộ kinh doanh nhỏ", "Company", "Doanh nghiệp B2B", "Khách hàng Doanh nghiệp (B2B)")] * 4
        + [("Khách cao tuổi", "Individual", "Khách lẻ", "Thành viên Bạc")] * 4
        + [("Khách trẻ 18-22", "Individual", "Khách nhạy giá", "Khách mới")] * 3
        + [("Tiền sử từ chối TC", "Individual", "Khách nhạy giá", "Khách mới")] * 3
        + [("Nhạy cảm MXH / VIP", "Individual", "Khách VIP", "Khách VIP (Quà Tặng VIP)")] * 2
        + [("Mua hộ / Tặng", "Individual", "Khách lẻ", "Thành viên Bạc")] * 2
        + [("Cá nhân bổ sung", "Individual", "Khách lẻ", "Khách mới")] * 2
    )

    hkd_names = [
        "Hộ KD Cà phê Sân Vườn An Nhiên",
        "Hộ KD Tiệm Tóc Gia Bảo",
        "Hộ KD Quán Ăn Gia Đình Bến Xưa",
        "Hộ KD Studio Áo Cưới Minh Châu",
    ]
    hkd_idx = 0
    used_names = set()
    rows = []

    for i, (segment, ctype, cgroup, vip_tier) in enumerate(profiles, start=1):
        code = f"EXT-KH-{i:02d}"
        phone = f"090{((i - 1) % 9) + 1}00{i:04d}"  # 0901..0909 hợp lệ, 0 trùng lặp
        email = f"khach.ext{i:02d}@example.com"
        dist, dist_streets = district_streets[(i - 1) % len(district_streets)]
        street = dist_streets[rng.randrange(len(dist_streets))]
        house_no = 10 + (i * 13) % 280
        address = f"Số {house_no} {street}, {dist}, TP. Hồ Chí Minh"

        if ctype == "Company":
            cname = hkd_names[hkd_idx]
            hkd_idx += 1
            org_name = cname
            tax_id = f"03990000{i:02d}"
        else:
            while True:
                if i % 2 == 1:
                    cname = f"{rng.choice(ho)} {rng.choice(dem_nam)} {rng.choice(ten_nam)}"
                else:
                    cname = f"{rng.choice(ho)} {rng.choice(dem_nu)} {rng.choice(ten_nu)}"
                if cname not in used_names:
                    used_names.add(cname)
                    break
            org_name = f"Gia đình {cname}"
            tax_id = ""

        rows.append({
            "cust_code": code,
            "customer_name": cname,
            "org_name": org_name,
            "customer_type": ctype,
            "customer_group": cgroup,
            "vip_tier": vip_tier,
            "segment": segment,
            "mobile_no": phone,
            "email_id": email,
            "territory": "TP. Hồ Chí Minh",
            "district": dist,
            "address": address,
            "tax_id": tax_id,
        })

    with open(path, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)
    return path, rows


def write_master_csvs():
    os.makedirs(CSV_EXT_DIR, exist_ok=True)
    # 1. Installment plans CSV
    with open(os.path.join(CSV_EXT_DIR, "installment_plans.csv"), "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(["plan_code", "plan_name", "partner", "installment_type", "term_months",
                    "interest_rate_monthly", "min_down_payment_pct", "collection_fee_monthly",
                    "min_order_value", "required_documents"])
        for row in INSTALLMENT_PLANS:
            w.writerow(row)

    # 2. Trade-in price table CSV
    with open(os.path.join(CSV_EXT_DIR, "tradein_price_table.csv"), "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(["rule_code", "category", "grade", "base_price", "condition_factor", "max_subsidy", "notes"])
        for cat, (base, max_sub) in TRADEIN_BASE.items():
            slug = cat.upper().replace(" ", "").replace("Ủ", "U").replace("Ạ", "A").replace("Á", "A").replace("Ặ", "A").replace("Ệ", "E").replace("Ạ", "A")
            slug_map = {"Tivi": "TV", "Tủ lạnh": "TL", "Máy lạnh": "ML", "Máy giặt": "MG", "Điện thoại": "DT", "Laptop": "LT"}
            for grade, factor in GRADE_FACTORS:
                sub = max_sub if grade in ("A", "B", "C") else 0
                note = "Chỉ thu tái chế, không trợ giá" if grade == "D" else f"Hạng {grade} (hệ số {factor})"
                w.writerow([f"EXT-TI-{slug_map[cat]}-{grade}", cat, grade, base, factor, sub, note])

    # 3. Cross-sell rules CSV
    with open(os.path.join(CSV_EXT_DIR, "crosssell_rules.csv"), "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(["rule_code", "rule_name", "source_category", "target_item_code", "priority",
                    "offer_window_days", "discount_percent", "discount_amount", "min_order_value", "compatibility_check"])
        for row in CROSSSELL_RULES:
            w.writerow(row)


def run_master(site, dry_run=False):
    cust_path, cust_rows = generate_customers_csv()
    write_master_csvs()

    if dry_run:
        log("10_master", f"[DRY-RUN] Site={site}, Batch={BATCH_ID}")
        log("10_master", f"  - Sinh CSV: {cust_path} ({len(cust_rows)} khách), installment_plans.csv ({len(INSTALLMENT_PLANS)}), tradein_price_table.csv (24), crosssell_rules.csv ({len(CROSSSELL_RULES)})")
        log("10_master", f"  - Sẽ tạo Custom Field marker trên 27 DocType chuẩn")
        log("10_master", f"  - Sẽ bật Selling Settings.allow_negative_rates_for_items = 1")
        log("10_master", f"  - Sẽ tạo {len(NEW_WAREHOUSES)} Warehouse, {len(NEW_LOST_REASONS)} Lost Reason, {len(NEW_ISSUE_TYPES)} Issue Type, {len(NEW_MODES_OF_PAYMENT)} Mode of Payment")
        log("10_master", f"  - Sẽ tạo {len(SUPPLIER_GROUPS_AND_SUPPLIERS)} Supplier Group + {sum(len(v) for v in SUPPLIER_GROUPS_AND_SUPPLIERS.values())} Supplier")
        log("10_master", f"  - Sẽ tạo {len(NEW_ITEMS)} Item mới + Item Price + 1 Product Bundle + 1 Pricing Rule + 3 Coupon Code")
        log("10_master", f"  - Sẽ tạo {len(cust_rows)} Customer + Contact + CRM Organization + Stock Entry tồn kho đầu kỳ")
        return

    init_frappe(site)
    try:
        # 1. Marker fields
        cf_cnt = ensure_marker_fields()
        log("10_master", f"Custom Field marker dmx_case_id/dmx_seed_batch: đã bổ sung cho {cf_cnt} DocType")

        # 2. Selling Settings: bật allow_negative_rates_for_items = 1 (đã chốt theo BPMN)
        frappe.db.set_single_value("Selling Settings", "allow_negative_rates_for_items", 1)

        # 3. Warehouses
        parent_wh = f"All Warehouses - {ABBR}"
        wh_created = 0
        for wh_name in NEW_WAREHOUSES:
            full_name = f"{wh_name} - {ABBR}"
            if not frappe.db.exists("Warehouse", full_name):
                frappe.get_doc({
                    "doctype": "Warehouse",
                    "warehouse_name": wh_name,
                    "parent_warehouse": parent_wh,
                    "company": COMPANY,
                }).insert(ignore_permissions=True)
                wh_created += 1
        log("10_master", f"Warehouse mới: +{wh_created}")

        # 4. CRM Lost Reason
        lr_created = 0
        for lr in NEW_LOST_REASONS:
            if not frappe.db.exists("CRM Lost Reason", lr):
                frappe.get_doc({"doctype": "CRM Lost Reason", "lost_reason": lr}).insert(ignore_permissions=True)
                lr_created += 1
        log("10_master", f"CRM Lost Reason mới: +{lr_created}")

        # 5. Issue Type
        it_created = 0
        for it_name, it_desc in NEW_ISSUE_TYPES:
            if not frappe.db.exists("Issue Type", it_name):
                frappe.get_doc({"doctype": "Issue Type", "name": it_name, "description": it_desc}).insert(ignore_permissions=True)
                it_created += 1
        log("10_master", f"Issue Type mới: +{it_created}")

        # 6. Mode of Payment (đảm bảo có tài khoản mặc định cho công ty DMX)
        bank_acct = (
            frappe.db.get_value("Account", {"company": COMPANY, "account_type": "Bank", "is_group": 0}, "name")
            or f"Cash - {ABBR}"
        )
        cash_acct = f"Cash - {ABBR}"
        mop_created = 0
        for mop_name, mop_type in NEW_MODES_OF_PAYMENT:
            if not frappe.db.exists("Mode of Payment", mop_name):
                frappe.get_doc({
                    "doctype": "Mode of Payment",
                    "mode_of_payment": mop_name,
                    "type": mop_type,
                    "enabled": 1,
                    "accounts": [{"company": COMPANY, "default_account": cash_acct if mop_type == "Cash" else bank_acct}],
                }).insert(ignore_permissions=True)
                mop_created += 1
        log("10_master", f"Mode of Payment mới: +{mop_created}")

        # 7. Supplier Group & Supplier (SRM)
        root_sg = frappe.db.get_value("Supplier Group", {"is_group": 1}, "name") or "All Supplier Groups"
        sup_created = 0
        for sg_name, sup_list in SUPPLIER_GROUPS_AND_SUPPLIERS.items():
            if not frappe.db.exists("Supplier Group", sg_name):
                frappe.get_doc({
                    "doctype": "Supplier Group",
                    "supplier_group_name": sg_name,
                    "parent_supplier_group": root_sg,
                }).insert(ignore_permissions=True)
            for sup_name in sup_list:
                if not frappe.db.exists("Supplier", sup_name):
                    doc = frappe.get_doc({
                        "doctype": "Supplier",
                        "supplier_name": sup_name,
                        "supplier_group": sg_name,
                        "supplier_type": "Company",
                        "dmx_case_id": "MASTER-SRM",
                        "dmx_seed_batch": BATCH_ID,
                    })
                    doc.insert(ignore_permissions=True)
                    sup_created += 1
        log("10_master", f"Supplier SRM mới: +{sup_created}")

        # 8. Items & Item Price
        root_ig = frappe.db.get_value("Item Group", {"is_group": 1, "parent_item_group": ["in", ["", None]]}, "name") or "All Item Groups"
        for ig in (
            "Điện tử - Nghe nhìn",
            "Điện lạnh & Điều hòa",
            "Gia dụng & Lọc nước",
            "Điện thoại & Tablet",
            "Laptop & Thiết bị văn phòng",
            "Phụ kiện & Vật tư lắp đặt",
            "Dịch vụ & Bảo hành Tận Tâm",
        ):
            if not frappe.db.exists("Item Group", ig):
                frappe.get_doc({"doctype": "Item Group", "item_group_name": ig, "parent_item_group": root_ig}).insert(ignore_permissions=True)

        item_created = 0
        for code, name, ig, is_stock, rate, val_rate, w_days, desc in NEW_ITEMS:
            if not frappe.db.exists("Item", code):
                doc = frappe.get_doc({
                    "doctype": "Item",
                    "item_code": code,
                    "item_name": name,
                    "item_group": ig,
                    "stock_uom": "Nos",
                    "is_stock_item": is_stock,
                    "standard_rate": rate,
                    "valuation_rate": val_rate,
                    "warranty_period": str(w_days) if w_days else "",
                    "description": desc,
                    "dmx_case_id": "MASTER-ITEM",
                    "dmx_seed_batch": BATCH_ID,
                })
                doc.insert(ignore_permissions=True)
                item_created += 1
            else:
                frappe.db.set_value("Item", code, {
                    "item_name": name,
                    "item_group": ig,
                    "standard_rate": rate,
                    "valuation_rate": val_rate,
                    "description": desc,
                })
            ip_name = frappe.db.get_value("Item Price", {"item_code": code, "price_list": PRICE_LIST}, "name")
            if not ip_name:
                frappe.get_doc({
                    "doctype": "Item Price",
                    "item_code": code,
                    "price_list": PRICE_LIST,
                    "currency": CURRENCY,
                    "price_list_rate": rate,
                }).insert(ignore_permissions=True)
            else:
                frappe.db.set_value("Item Price", ip_name, "price_list_rate", rate)
        log("10_master", f"Item mới: +{item_created}")

        # 9. Product Bundle (BC-13), Pricing Rule (BC-03), Coupon Codes (TI-18, TG-19, KN-01)
        if not frappe.db.exists("Product Bundle", "EXT-COMBO-TV-GIA-DINH"):
            pb = frappe.get_doc({
                "doctype": "Product Bundle",
                "new_item_code": "EXT-COMBO-TV-GIA-DINH",
                "description": "Combo Tivi 55 QLED + Loa thanh + Giá treo (BC-13)",
                "items": [
                    {"item_code": "TV-SS-55QLED", "qty": 1},
                    {"item_code": "EXT-PK-LOATHANH", "qty": 1},
                    {"item_code": "EXT-PK-GIATREO", "qty": 1},
                ],
                "dmx_case_id": "BC-13",
                "dmx_seed_batch": BATCH_ID,
            })
            pb.insert(ignore_permissions=True)

        pr_title = "EXT-PR-BHMR-10PCT"
        if not frappe.db.exists("Pricing Rule", {"title": pr_title}):
            pr = frappe.get_doc({
                "doctype": "Pricing Rule",
                "title": pr_title,
                "apply_on": "Item Code",
                "price_or_product_discount": "Price",
                "selling": 1,
                "company": COMPANY,
                "currency": CURRENCY,
                "rate_or_discount": "Discount Percentage",
                "discount_percentage": 10,
                "valid_from": "2026-09-01",
                "valid_upto": "2027-03-31",
                "items": [{"item_code": "EXT-DV-BHMR12"}],
                "dmx_case_id": "BC-03",
                "dmx_seed_batch": BATCH_ID,
            })
            pr.insert(ignore_permissions=True)

        # Pricing Rule cho Coupon Codes
        pr_coupon_title = "EXT-PR-COUPON-DMX"
        pr_coupon_name = frappe.db.get_value("Pricing Rule", {"title": pr_coupon_title}, "name")
        if not pr_coupon_name:
            prc = frappe.get_doc({
                "doctype": "Pricing Rule",
                "title": pr_coupon_title,
                "apply_on": "Transaction",
                "price_or_product_discount": "Price",
                "selling": 1,
                "coupon_code_based": 1,
                "company": COMPANY,
                "currency": CURRENCY,
                "rate_or_discount": "Discount Amount",
                "discount_amount": 100000,
                "valid_from": "2026-09-01",
                "valid_upto": "2027-03-31",
                "dmx_case_id": "MASTER-COUPON",
                "dmx_seed_batch": BATCH_ID,
            })
            prc.insert(ignore_permissions=True)
            pr_coupon_name = prc.name

        for cname, ccode, cid in [
            ("EXT-VOUCHER-RECYCLE-100K", "DMXGREEN100K", "TI-18"),
            ("EXT-VOUCHER-TRAGOP-500K", "DMXTG500K", "TG-19"),
            ("EXT-VOUCHER-XINLOI-SLA", "DMXCSKH100K", "KN-01"),
        ]:
            if not frappe.db.exists("Coupon Code", cname):
                frappe.get_doc({
                    "doctype": "Coupon Code",
                    "coupon_name": cname,
                    "coupon_code": ccode,
                    "coupon_type": "Promotional",
                    "pricing_rule": pr_coupon_name,
                    "maximum_use": 50,
                    "valid_from": "2026-09-01",
                    "valid_upto": "2027-03-31",
                    "dmx_case_id": cid,
                    "dmx_seed_batch": BATCH_ID,
                }).insert(ignore_permissions=True)

        # 10. Danh mục 3 DocType mới: Installment Plan, Trade-in Price Table, Cross-sell Rule
        plan_created = 0
        for p in INSTALLMENT_PLANS:
            if not frappe.db.exists("DMX Installment Plan", p[0]):
                frappe.get_doc({
                    "doctype": "DMX Installment Plan",
                    "plan_code": p[0], "plan_name": p[1], "partner": p[2],
                    "installment_type": p[3], "term_months": p[4],
                    "interest_rate_monthly": p[5], "min_down_payment_pct": p[6],
                    "collection_fee_monthly": p[7], "min_order_value": p[8],
                    "required_documents": p[9], "is_active": 1,
                    "dmx_case_id": "MASTER-PLAN", "dmx_seed_batch": BATCH_ID,
                }).insert(ignore_permissions=True)
                plan_created += 1

        ti_tbl_created = 0
        with open(os.path.join(CSV_EXT_DIR, "tradein_price_table.csv"), "r", encoding="utf-8-sig") as f:
            for r in csv.DictReader(f):
                if not frappe.db.exists("DMX Trade-in Price Table", r["rule_code"]):
                    frappe.get_doc({
                        "doctype": "DMX Trade-in Price Table",
                        "rule_code": r["rule_code"], "category": r["category"], "grade": r["grade"],
                        "base_price": flt(r["base_price"]), "condition_factor": flt(r["condition_factor"]),
                        "max_subsidy": flt(r["max_subsidy"]), "notes": r["notes"],
                        "dmx_case_id": "MASTER-TI-TBL", "dmx_seed_batch": BATCH_ID,
                    }).insert(ignore_permissions=True)
                    ti_tbl_created += 1

        cs_rule_created = 0
        for r in CROSSSELL_RULES:
            if not frappe.db.exists("DMX Cross-sell Rule", r[0]):
                frappe.get_doc({
                    "doctype": "DMX Cross-sell Rule",
                    "rule_code": r[0], "rule_name": r[1], "source_category": r[2],
                    "target_item_code": r[3], "priority": r[4], "offer_window_days": r[5],
                    "discount_percent": r[6], "discount_amount": r[7], "min_order_value": r[8],
                    "compatibility_check": r[9], "is_active": 1,
                    "dmx_case_id": "MASTER-CS-RULE", "dmx_seed_batch": BATCH_ID,
                }).insert(ignore_permissions=True)
                cs_rule_created += 1
        log("10_master", f"Danh mục mới: Plan +{plan_created}, Trade-in Table +{ti_tbl_created}, Cross-sell Rule +{cs_rule_created}")

        # 11. 42 Khách hàng mới + Contact + CRM Organization
        cust_created = 0
        for r in cust_rows:
            cname = r["customer_name"]
            if not frappe.db.exists("Customer", cname):
                doc = frappe.get_doc({
                    "doctype": "Customer",
                    "customer_name": cname,
                    "customer_type": r["customer_type"],
                    "customer_group": r["customer_group"],
                    "territory": r["territory"],
                    "default_currency": CURRENCY,
                    "mobile_no": r["mobile_no"],
                    "email_id": r["email_id"],
                    "tax_id": r["tax_id"] or None,
                    "dmx_case_id": r["cust_code"],
                    "dmx_seed_batch": BATCH_ID,
                })
                doc.insert(ignore_permissions=True)
                cust_created += 1
            org_name, contact_name, _, _ = ensure_org_and_contact(r)
            set_marker("CRM Organization", org_name, r["cust_code"])
            set_marker("Contact", contact_name, r["cust_code"])
        log("10_master", f"Khách hàng mới: +{cust_created} (tổng danh sách CSV={len(cust_rows)})")

        # 12. Nhập tồn kho đầu kỳ (Material Receipt -> Stores - DMX) cho toàn bộ stock item để không âm kho
        stock_items = frappe.get_all(
            "Item",
            filters={"is_stock_item": 1, "disabled": 0},
            fields=["item_code", "valuation_rate", "standard_rate"],
        )
        se_items = [
            {
                "item_code": it.item_code,
                "qty": 60,
                "basic_rate": max(flt(it.valuation_rate) or flt(it.standard_rate) * 0.7, 50000),
                "t_warehouse": WH_MAIN,
            }
            for it in stock_items
        ]
        se_name, se_new = create_stock_entry(
            "MASTER-STOCK-INIT",
            "Material Receipt",
            se_items,
            "2026-01-01",
            remarks="Nhập tồn kho đầu kỳ cho bộ dataset mở rộng EXT-2026-12 (không âm kho)",
        )
        log("10_master", f"Tồn kho đầu kỳ Stock Entry: {se_name} (tạo mới={se_new}, {len(se_items)} SKU x 60)")

        frappe.db.commit()
        log("10_master", "HOÀN TẤT GIAI ĐOẠN 1 (Master Data).")
    finally:
        frappe.destroy()


def main():
    parser = argparse.ArgumentParser(description="Giai đoạn 1 - Seed Master Data mở rộng ĐMX")
    parser.add_argument("site", nargs="?", default="dmx.localhost")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    run_master(args.site, dry_run=args.dry_run)


if __name__ == "__main__":
    main()
