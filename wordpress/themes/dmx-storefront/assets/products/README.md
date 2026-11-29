# Minh họa sản phẩm DMX

10 SVG được vẽ riêng cho danh mục `wordpress/woocommerce_10_products.csv`.
Tên file khớp SKU viết thường. Đây là hình minh họa loại sản phẩm, không phải ảnh chụp hoặc cam kết ngoại hình chính xác của model.

Theme dùng ảnh tải lên WordPress trước; khi chưa có ảnh, dùng SVG theo SKU.
Không cần nhập ảnh vào Media hay sửa database. SKU ngoài danh sách vẫn dùng icon dự phòng.

Sau khi pull code vào thư mục Docker đang mount, tải lại trang cửa hàng.
WooCommerce, theme cha Storefront, theme con DMX Storefront và dữ liệu sản phẩm phải được cài sẵn.
