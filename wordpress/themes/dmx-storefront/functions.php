<?php
/**
 * DMX Storefront Child Theme Functions
 * Nhóm 12 - Case Study Điện Máy Xanh (Tiêu chí A4.8)
 */

if (!defined('ABSPATH')) {
    exit;
}

// 1. Nạp Google Fonts (Inter + Material Symbols) & Stylesheet (priority 999 + cache-busting bằng filemtime)
add_action('wp_enqueue_scripts', function () {
    wp_enqueue_style(
        'dmx-google-fonts',
        'https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&family=Material+Symbols+Outlined:opsz,wght,FILL,GRAD@20..48,400..700,0..1,0&display=swap',
        array(),
        null
    );
    wp_enqueue_style(
        'storefront-parent-style',
        get_template_directory_uri() . '/style.css',
        array(),
        wp_get_theme('storefront')->get('Version')
    );
    wp_dequeue_style('storefront-child-style');
    wp_deregister_style('storefront-child-style');
    $css_ver = file_exists(get_stylesheet_directory() . '/style.css')
        ? (string) filemtime(get_stylesheet_directory() . '/style.css')
        : '2.0.0';
    wp_enqueue_style(
        'dmx-storefront-style',
        get_stylesheet_uri(),
        array('storefront-parent-style', 'dmx-google-fonts'),
        $css_ver
    );
}, 999);

// 2. Thay thế Header & Footer mặc định của Storefront bằng giao diện Điện Máy Xanh (Stitch)
add_action('init', function () {
    // Gỡ bỏ các khối mặc định của Storefront Header
    remove_all_actions('storefront_header');
    add_action('storefront_header', 'dmx_render_header', 10);

    // Gỡ bỏ footer mặc định của Storefront
    remove_all_actions('storefront_footer');
    add_action('storefront_footer', 'dmx_render_footer', 10);

    // Gỡ bỏ sidebar trên trang chủ & cửa hàng để dùng lưới 4 cột thoáng rộng
    remove_action('storefront_sidebar', 'storefront_get_sidebar', 10);
});

// Gỡ bỏ breadcrumb thừa trên Trang chủ để Hero Banner nối liền mạch với Header
add_action('wp', function () {
    if (is_front_page()) {
        remove_action('storefront_before_content', 'woocommerce_breadcrumb', 10);
    }
});

// Làm full-width layout cho Storefront
add_filter('body_class', function ($classes) {
    $classes[] = 'page-template-template-fullwidth-php';
    return $classes;
});

function dmx_render_header() {
    $home_url    = home_url('/');
    $shop_url    = function_exists('wc_get_page_permalink') ? wc_get_page_permalink('shop') : home_url('/cua-hang/');
    $cart_url    = function_exists('wc_get_cart_url') ? wc_get_cart_url() : home_url('/gio-hang/');
    $lead_page   = get_page_by_path('dang-ky-tu-van');
    $lead_url    = $lead_page ? get_permalink($lead_page) : home_url('/#lead-consultation');
    $cart_count  = (function_exists('WC') && WC()->cart) ? WC()->cart->get_cart_contents_count() : 0;
    $logo_url    = get_stylesheet_directory_uri() . '/assets/logo_dienmayxanh.png';
    ?>
    <div class="dmx-topbar">
        <div class="dmx-container dmx-topbar__inner">
            <div class="dmx-topbar__item">
                <span class="material-symbols-outlined">verified</span>
                <span>Cam kết 100% chính hãng — Giao hàng &amp; lắp đặt tận nơi trong 2 giờ</span>
            </div>
            <div class="dmx-topbar__item dmx-topbar__hotline">
                <span class="material-symbols-outlined">support_agent</span>
                <span>Hotline: <strong>1800.1061</strong> (Miễn phí) | Hệ thống 3.000+ siêu thị toàn quốc</span>
            </div>
        </div>
    </div>
    <div class="dmx-navbar">
        <div class="dmx-container dmx-navbar__inner">
            <a href="<?php echo esc_url($home_url); ?>" class="dmx-brand">
                <img src="<?php echo esc_url($logo_url); ?>" alt="Logo Điện Máy Xanh" class="dmx-brand__logo" width="44" height="44" style="width:44px;height:44px;border-radius:50%;object-fit:cover;flex-shrink:0;" />
                <span class="dmx-brand__text">
                    <span class="dmx-brand__name">Điện Máy Xanh</span>
                    <span class="dmx-brand__sub">Nhóm 12 — Frappe CRM &amp; WooCommerce</span>
                </span>
            </a>

            <div class="dmx-search">
                <form role="search" method="get" class="dmx-search__form" action="<?php echo esc_url($home_url); ?>">
                    <span class="material-symbols-outlined dmx-search__icon">search</span>
                    <input type="search" class="dmx-search__input" placeholder="Tìm kiếm Tivi, Máy lạnh, Tủ lạnh, Máy lọc nước..." value="<?php echo get_search_query(); ?>" name="s" />
                    <input type="hidden" name="post_type" value="product" />
                    <button type="submit" class="dmx-search__btn">Tìm</button>
                </form>
            </div>

            <button type="button" class="dmx-nav-toggle" aria-label="Mở menu" aria-expanded="false" onclick="var n=this.nextElementSibling;var o=n.classList.toggle('is-open');this.setAttribute('aria-expanded',o?'true':'false');">
                <span class="material-symbols-outlined">menu</span>
            </button>
            <nav class="dmx-nav" aria-label="Điều hướng chính">
                <a class="dmx-nav__link <?php echo is_front_page() ? 'is-active' : ''; ?>" href="<?php echo esc_url($home_url); ?>">Trang chủ</a>
                <a class="dmx-nav__link <?php echo (function_exists('is_shop') && is_shop()) ? 'is-active' : ''; ?>" href="<?php echo esc_url($shop_url); ?>">Cửa hàng</a>
                <a class="dmx-nav__link <?php echo is_page('dang-ky-tu-van') ? 'is-active' : ''; ?>" href="<?php echo esc_url($lead_url); ?>">Đăng ký tư vấn</a>
                <a class="dmx-cart-btn" href="<?php echo esc_url($cart_url); ?>" title="Giỏ hàng">
                    <span class="material-symbols-outlined">shopping_cart</span>
                    <span>Giỏ hàng</span>
                    <span class="dmx-cart-btn__count"><?php echo intval($cart_count); ?></span>
                </a>
            </nav>
        </div>
    </div>
    <?php
}

// Cập nhật số lượng giỏ hàng realtime qua AJAX fragment của WooCommerce
add_filter('woocommerce_add_to_cart_fragments', function ($fragments) {
    $count = (function_exists('WC') && WC()->cart) ? WC()->cart->get_cart_contents_count() : 0;
    $fragments['span.dmx-cart-btn__count'] = '<span class="dmx-cart-btn__count">' . intval($count) . '</span>';
    return $fragments;
});

function dmx_render_footer() {
    $logo_url = get_stylesheet_directory_uri() . '/assets/logo_dienmayxanh.png';
    ?>
    <div class="dmx-container">
        <div class="dmx-footer__grid">
            <div class="dmx-footer__col">
                <div class="dmx-footer__brand">
                    <img src="<?php echo esc_url($logo_url); ?>" alt="Logo Điện Máy Xanh" class="dmx-footer__logo" width="36" height="36" style="width:36px;height:36px;border-radius:50%;object-fit:cover;flex-shrink:0;" />
                    <h4>Điện Máy Xanh — Nhóm 12</h4>
                </div>
                <p>Hệ thống siêu thị điện máy, đồ gia dụng hàng đầu Việt Nam tích hợp Frappe CRM &amp; ERPNext giúp quản lý Lead, Đơn hàng và lịch bảo dưỡng định kỳ tự động.</p>
            </div>
            <div class="dmx-footer__col">
                <h4>Tổng Đài Hỗ Trợ Khách Hàng</h4>
                <ul class="dmx-footer__list">
                    <li>Tư vấn mua hàng: <strong style="color:#0066CC;">1800.1061</strong> (7:30 - 22:00)</li>
                    <li>Khiếu nại, góp ý: <strong style="color:#E11D48;">1800.1063</strong> (8:00 - 21:30)</li>
                    <li>Bảo hành sản phẩm: <strong>1800.1065</strong> (Miễn phí)</li>
                </ul>
            </div>
            <div class="dmx-footer__col">
                <h4>Chính Sách Bán Hàng</h4>
                <ul class="dmx-footer__list">
                    <li><a href="<?php echo esc_url(home_url('/#product-catalog')); ?>">Chính sách đổi trả trong 30 ngày</a></li>
                    <li><a href="<?php echo esc_url(home_url('/#lead-consultation')); ?>">Chính sách bảo hành điện tử tận nhà</a></li>
                    <li><a href="<?php echo esc_url(home_url('/#product-catalog')); ?>">Giao hàng &amp; lắp đặt Tận Tâm 2 giờ</a></li>
                    <li><a href="<?php echo esc_url(home_url('/#lead-consultation')); ?>">Trả góp 0% lãi suất qua công ty tài chính</a></li>
                </ul>
            </div>
            <div class="dmx-footer__col">
                <h4>Kết Nối Hệ Thống CRM</h4>
                <p>Mọi đơn hàng WooCommerce và yêu cầu tư vấn trên website đều đồng bộ trực tiếp về Frappe CRM (Tiêu chí A4.8).</p>
            </div>
        </div>
        <div class="dmx-footer__bottom">
            <span>© <?php echo date('Y'); ?> Nhóm 12 — Đồ án Quản trị Quan hệ Khách hàng &amp; Nhà cung cấp (Case Study Điện Máy Xanh).</span>
            <span>WordPress + WooCommerce ↔ Frappe CRM v15</span>
        </div>
    </div>
    <?php
}

// 3. Tùy biến thẻ sản phẩm WooCommerce khớp giao diện Stitch (SKU, Category Badge, SVG minh họa khi chưa có ảnh)
remove_action('woocommerce_before_shop_loop_item_title', 'woocommerce_template_loop_product_thumbnail', 10);
add_action('woocommerce_before_shop_loop_item_title', 'dmx_product_card_thumbnail', 10);

function dmx_get_svg_for_sku($sku) {
    $sku = strtoupper((string) $sku);
    if (strpos($sku, 'TV-') === 0) {
        return '<svg viewBox="0 0 100 100" fill="none" stroke="#0066CC" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"><rect x="8" y="14" width="84" height="54" rx="4" fill="#FFFFFF"/><line x1="8" y1="56" x2="92" y2="56" stroke="#93C5FD"/><path d="M42 68 L36 82 M58 68 L64 82 M30 82 L70 82"/><circle cx="50" cy="36" r="12" stroke="#FFD400" fill="#FEF9C3"/><polygon points="47,30 56,36 47,42" fill="#0066CC" stroke="none"/></svg>';
    }
    if (strpos($sku, 'ML-') === 0) {
        return '<svg viewBox="0 0 100 100" fill="none" stroke="#0066CC" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"><rect x="6" y="24" width="88" height="34" rx="4" fill="#FFFFFF"/><line x1="12" y1="46" x2="88" y2="46" stroke="#93C5FD"/><circle cx="80" cy="34" r="3" fill="#FFD400" stroke="none"/><path d="M26 68 C30 76,36 76,40 84 M46 68 C50 76,56 76,60 84 M66 68 C70 76,76 76,80 84" stroke="#60A5FA"/></svg>';
    }
    if (strpos($sku, 'TL-') === 0) {
        return '<svg viewBox="0 0 100 100" fill="none" stroke="#0066CC" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"><rect x="24" y="10" width="52" height="80" rx="5" fill="#FFFFFF"/><line x1="24" y1="42" x2="76" y2="42" stroke="#93C5FD"/><line x1="32" y1="24" x2="32" y2="34"/><line x1="32" y1="52" x2="32" y2="68"/><circle cx="66" cy="24" r="2.5" fill="#FFD400" stroke="none"/></svg>';
    }
    if (strpos($sku, 'MG-') === 0) {
        return '<svg viewBox="0 0 100 100" fill="none" stroke="#0066CC" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"><rect x="20" y="10" width="60" height="80" rx="6" fill="#FFFFFF"/><circle cx="50" cy="54" r="22" fill="#EFF6FF"/><circle cx="50" cy="54" r="13" stroke="#60A5FA" stroke-dasharray="4 3"/><line x1="28" y1="22" x2="46" y2="22"/><circle cx="68" cy="22" r="3" fill="#FFD400" stroke="none"/></svg>';
    }
    if (strpos($sku, 'MLN-') === 0) {
        return '<svg viewBox="0 0 100 100" fill="none" stroke="#0066CC" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"><rect x="30" y="18" width="40" height="68" rx="4" fill="#FFFFFF"/><path d="M50 10 L50 18 M50 10 C44 10,44 6,40 6"/><circle cx="50" cy="40" r="10" fill="#EFF6FF"/><path d="M50 35 C46 41,54 41,50 45"/><line x1="38" y1="62" x2="62" y2="62" stroke="#FFD400"/></svg>';
    }
    if (strpos($sku, 'DV-') === 0) {
        return '<svg viewBox="0 0 100 100" fill="none" stroke="#0066CC" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"><circle cx="50" cy="50" r="38" fill="#FFFFFF" stroke="#93C5FD" stroke-dasharray="5 4"/><path d="M32 54 L45 66 L70 36" stroke="#0066CC" stroke-width="4"/><circle cx="72" cy="28" r="7" fill="#FFD400" stroke="none"/></svg>';
    }
    return '<svg viewBox="0 0 100 100" fill="none" stroke="#0066CC" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"><rect x="18" y="24" width="64" height="52" rx="8" fill="#FFFFFF"/><rect x="26" y="34" width="34" height="32" rx="3" fill="#EFF6FF"/><circle cx="70" cy="42" r="4" fill="#FFD400" stroke="none"/><circle cx="70" cy="56" r="4"/></svg>';
}

// Ảnh minh họa đi cùng theme, dùng chung theo SKU mà không cần import Media.
function dmx_product_illustration_url($product) {
    if (!$product || !is_a($product, 'WC_Product')) {
        return '';
    }
    $sku = strtoupper(trim($product->get_sku()));
    if ($sku === '' || !preg_match('/^[A-Z0-9-]+$/', $sku)) {
        return '';
    }
    foreach (array('jpg', 'jpeg', 'png', 'webp', 'avif', 'svg') as $extension) {
        $path = '/assets/products/' . strtolower($sku) . '.' . $extension;
        if (file_exists(get_stylesheet_directory() . $path)) {
            return get_stylesheet_directory_uri() . $path;
        }
    }
    // Fallback theo tiền tố SKU để toàn bộ 21 sản phẩm đều có hình minh họa sắc nét
    $prefix_map = array(
        'TV-'   => 'tv-ss-55qled.svg',
        'MLN-'  => 'mln-kr-10loi.svg',
        'ML-'   => 'ml-dk-1hp.svg',
        'TL-'   => 'tl-pn-322l.svg',
        'MG-'   => 'mg-lg-10kg.svg',
        'MS-'   => 'mg-lg-10kg.svg',
        'NCD-'  => 'ncd-sh-1l8.svg',
        'LVS-'  => 'lvs-ss-23l.svg',
        'NCKD-' => 'nckd-pl-6l2.svg',
        'MRB-'  => 'mrb-bs-13bo.svg',
        'BT-'   => 'bt-sn-doi.svg',
        'MS-'   => 'ms-lg-9kghp.svg',
        'QT-'   => 'nckd-pl-6l2.svg',
        'DV-'   => 'dv-lapdat.svg',
    );
    foreach ($prefix_map as $prefix => $svg_file) {
        if (strpos($sku, $prefix) === 0 && file_exists(get_stylesheet_directory() . '/assets/products/' . $svg_file)) {
            return get_stylesheet_directory_uri() . '/assets/products/' . $svg_file;
        }
    }
    return '';
}
// WooCommerce dùng cùng minh họa ở trang chi tiết khi chưa có ảnh tải lên.
add_filter('woocommerce_placeholder_img_src', function ($src) {
    global $product;
    $illustration = dmx_product_illustration_url($product);
    return $illustration ?: $src;
});

function dmx_product_card_thumbnail() {
    global $product;
    if (!$product) {
        return;
    }
    $sku   = $product->get_sku();
    $price = (float) $product->get_price();
    $terms = get_the_terms($product->get_id(), 'product_cat');
    $cat   = ($terms && !is_wp_error($terms)) ? $terms[0]->name : 'Điện máy';
    $left_badge = (strpos(strtoupper((string) $sku), 'DV-') === 0 || ($price > 0 && $price < 2000000))
        ? 'Dịch vụ Tận Tâm'
        : 'Trả góp 0%';

    echo '<div class="dmx-product-thumb">';
    echo '<span class="dmx-product-badge-left">' . esc_html($left_badge) . '</span>';
    echo '<span class="dmx-product-badge-right">' . esc_html($cat) . '</span>';
    if (has_post_thumbnail($product->get_id())) {
        echo get_the_post_thumbnail($product->get_id(), 'woocommerce_thumbnail');
    } elseif ($illustration = dmx_product_illustration_url($product)) {
        $alt = $product->get_name();
        if (substr($illustration, -4) === '.svg') {
            $alt .= ' — hình minh họa';
        }
        echo '<img src="' . esc_url($illustration) . '" alt="' . esc_attr($alt) . '" width="480" height="400" loading="lazy" decoding="async" />';
    } else {
        echo dmx_get_svg_for_sku($sku);
    }
    echo '</div>';

    echo '<div class="dmx-product-meta">';
    echo '<span>SKU: ' . esc_html($sku ?: 'DMX') . '</span>';
    echo '<span class="dmx-product-rating"><span class="material-symbols-outlined">star</span> 4.9</span>';
    echo '</div>';
}

add_action('woocommerce_after_shop_loop_item_title', function () {
    echo '<span class="dmx-installment-chip">Chính hãng • Giao lắp 2h</span>';
}, 5);

// =========================================================================
// 4. TÙY BIẾN ĐỒNG BỘ 3 TRANG: GIỎ HÀNG (CART) → THANH TOÁN (CHECKOUT) → HOÀN TẤT (THANK YOU)
// =========================================================================

// 4.1. Ẩn tùy chọn "Giao đến địa chỉ khác" cho gọn khi demo
add_filter('woocommerce_cart_needs_shipping_address', '__return_false');

// 4.2. Việt hóa default address fields để JS wc-address-i18n không ghi đè lại sang tiếng Anh
add_filter('woocommerce_default_address_fields', function ($fields) {
    if (isset($fields['first_name'])) {
        $fields['first_name']['label']       = 'Họ và tên người nhận';
        $fields['first_name']['placeholder'] = 'Ví dụ: Nguyễn Văn An';
    }
    if (isset($fields['address_1'])) {
        $fields['address_1']['label']       = 'Địa chỉ giao hàng & lắp đặt';
        $fields['address_1']['placeholder'] = 'Số nhà, tên đường, phường/xã';
    }
    if (isset($fields['city'])) {
        $fields['city']['label']       = 'Quận/Huyện, Tỉnh/Thành phố';
        $fields['city']['placeholder'] = 'Ví dụ: TP. Thủ Đức, TP. Hồ Chí Minh';
    }
    return $fields;
}, 20);

// 4.3. Tinh gọn trường thông tin thanh toán (giữ đúng field chuẩn cho Frappe Webhook)
add_filter('woocommerce_checkout_fields', function ($fields) {
    unset(
        $fields['billing']['billing_last_name'],
        $fields['billing']['billing_company'],
        $fields['billing']['billing_address_2'],
        $fields['billing']['billing_postcode'],
        $fields['billing']['billing_state']
    );

    if (isset($fields['billing']['billing_country'])) {
        $fields['billing']['billing_country']['default']  = 'VN';
        $fields['billing']['billing_country']['class']    = array('dmx-hidden-field');
        $fields['billing']['billing_country']['required'] = false;
    }

    if (isset($fields['billing']['billing_first_name'])) {
        $fields['billing']['billing_first_name']['label']       = 'Họ và tên người nhận';
        $fields['billing']['billing_first_name']['placeholder'] = 'Ví dụ: Nguyễn Văn An';
        $fields['billing']['billing_first_name']['priority']    = 10;
        $fields['billing']['billing_first_name']['class']       = array('form-row-wide');
        $fields['billing']['billing_first_name']['required']    = true;
    }

    if (isset($fields['billing']['billing_phone'])) {
        $fields['billing']['billing_phone']['label']       = 'Số điện thoại liên hệ';
        $fields['billing']['billing_phone']['placeholder'] = '0909 123 456';
        $fields['billing']['billing_phone']['priority']    = 20;
        $fields['billing']['billing_phone']['class']       = array('form-row-first');
        $fields['billing']['billing_phone']['required']    = true;
    }

    if (isset($fields['billing']['billing_email'])) {
        $fields['billing']['billing_email']['label']       = 'Email nhận xác nhận đơn hàng';
        $fields['billing']['billing_email']['placeholder'] = 'khachhang@gmail.com';
        $fields['billing']['billing_email']['priority']    = 30;
        $fields['billing']['billing_email']['class']       = array('form-row-last');
        $fields['billing']['billing_email']['required']    = true;
    }

    if (isset($fields['billing']['billing_address_1'])) {
        $fields['billing']['billing_address_1']['label']       = 'Địa chỉ giao hàng & lắp đặt';
        $fields['billing']['billing_address_1']['placeholder'] = 'Số nhà, tên đường, phường/xã';
        $fields['billing']['billing_address_1']['priority']    = 40;
        $fields['billing']['billing_address_1']['class']       = array('form-row-wide');
        $fields['billing']['billing_address_1']['required']    = true;
    }

    if (isset($fields['billing']['billing_city'])) {
        $fields['billing']['billing_city']['label']       = 'Quận/Huyện, Tỉnh/Thành phố';
        $fields['billing']['billing_city']['placeholder'] = 'Ví dụ: TP. Thủ Đức, TP. Hồ Chí Minh';
        $fields['billing']['billing_city']['priority']    = 50;
        $fields['billing']['billing_city']['class']       = array('form-row-wide');
        $fields['billing']['billing_city']['required']    = true;
    }

    if (isset($fields['order']['order_comments'])) {
        $fields['order']['order_comments']['label']       = 'Ghi chú giao hàng & lắp đặt (không bắt buộc)';
        $fields['order']['order_comments']['placeholder'] = 'Ví dụ: Giao sau 17h00, hỗ trợ lắp đặt máy lạnh tại tầng 2...';
    }

    return $fields;
}, 20);

add_filter('default_checkout_billing_country', function () {
    return 'VN';
});

// 4.4. Việt hóa chuỗi giao diện WooCommerce trên Cart, Checkout & Thank You
add_filter('gettext', function ($translated, $text, $domain) {
    if ($domain !== 'woocommerce' && $domain !== 'storefront') {
        return $translated;
    }
    static $map = array(
        'Billing details'                         => 'Thông tin giao hàng & lắp đặt',
        'Additional information'                  => 'Ghi chú giao lắp',
        'Product'                                 => 'Sản phẩm',
        'Price'                                   => 'Đơn giá',
        'Quantity'                                => 'Số lượng',
        'Subtotal'                                => 'Tạm tính',
        'Subtotal:'                               => 'Tạm tính:',
        'Total'                                   => 'Tổng thanh toán',
        'Total:'                                  => 'Tổng thanh toán:',
        'Cart totals'                             => 'Tóm tắt giỏ hàng',
        'Proceed to checkout'                     => 'Tiến hành thanh toán',
        'Update cart'                             => 'Cập nhật giỏ hàng',
        'Return to shop'                          => 'Quay lại cửa hàng',
        'Your cart is currently empty.'           => 'Giỏ hàng của bạn hiện đang trống.',
        'Order details'                           => 'Chi tiết đơn hàng',
        'Billing address'                         => 'Thông tin người nhận & giao hàng',
        'Order number:'                           => 'Mã đơn hàng',
        'Date:'                                   => 'Ngày đặt hàng',
        'Email:'                                  => 'Email nhận hóa đơn',
        'Payment method:'                         => 'Phương thức thanh toán',
        'Note:'                                   => 'Ghi chú giao lắp:',
        'Thank you. Your order has been received.' => 'Cảm ơn quý khách! Đơn hàng của bạn đã được tiếp nhận thành công.',
        'optional'                                => 'không bắt buộc',
    );
    return isset($map[$text]) ? $map[$text] : $translated;
}, 20, 3);

add_filter('woocommerce_get_privacy_policy_text', function () {
    return 'Thông tin của quý khách chỉ dùng để xác nhận đơn hàng qua email, giao lắp sản phẩm và đồng bộ quản lý bảo hành trên hệ thống Frappe CRM của Điện Máy Xanh.';
});

// 4.5. Thanh tiến trình 3 bước đồng bộ trên Cart, Checkout & Thank You
add_action('woocommerce_before_cart', 'dmx_render_checkout_stepper', 5);
add_action('woocommerce_before_checkout_form', 'dmx_render_checkout_stepper', 5);
add_action('woocommerce_before_thankyou', 'dmx_render_checkout_stepper', 5);

function dmx_render_checkout_stepper() {
    static $rendered = false;
    if ($rendered) {
        return;
    }
    $rendered = true;

    $is_cart     = function_exists('is_cart') && is_cart();
    $is_thankyou = function_exists('is_wc_endpoint_url') && is_wc_endpoint_url('order-received');
    $is_checkout = !$is_cart && !$is_thankyou;
    $cart_url    = function_exists('wc_get_cart_url') ? wc_get_cart_url() : home_url('/?page_id=6');

    if ($is_cart) {
        $title = 'Giỏ hàng của bạn';
        $sub   = 'Kiểm tra lại sản phẩm, số lượng và tiến hành đặt hàng giao lắp tận nơi trong 2 giờ.';
        $badge = '100% Chính hãng';
        $icon  = 'shopping_bag';
    } elseif ($is_thankyou) {
        $title = 'Đặt hàng thành công!';
        $sub   = 'Email xác nhận đã được gửi tự động và đơn hàng đã đồng bộ sang hệ thống Frappe CRM.';
        $badge = 'Đã đồng bộ CRM';
        $icon  = 'check_circle';
    } else {
        $title = 'Thanh toán &amp; Giao lắp tận nơi';
        $sub   = 'Điền thông tin nhận hàng để nhận email xác nhận và đồng bộ trực tiếp sang Frappe CRM.';
        $badge = 'Bảo mật &amp; Đồng bộ CRM';
        $icon  = 'verified_user';
    }
    ?>
    <div class="dmx-checkout-hero">
        <div class="dmx-checkout-hero__top">
            <div>
                <h2 class="dmx-checkout-hero__title"><?php echo $title; ?></h2>
                <p class="dmx-checkout-hero__sub"><?php echo $sub; ?></p>
            </div>
            <div class="dmx-checkout-hero__badge">
                <span class="material-symbols-outlined"><?php echo esc_html($icon); ?></span>
                <span><?php echo $badge; ?></span>
            </div>
        </div>
        <ol class="dmx-stepper" aria-label="Tiến trình đặt hàng">
            <li class="dmx-stepper__step <?php echo $is_cart ? 'is-active' : 'is-done'; ?>">
                <a href="<?php echo esc_url($cart_url); ?>">
                    <span class="dmx-stepper__num">
                        <?php echo $is_cart ? '1' : '<span class="material-symbols-outlined">check</span>'; ?>
                    </span>
                    <span class="dmx-stepper__label">1. Giỏ hàng</span>
                </a>
            </li>
            <li class="dmx-stepper__line <?php echo $is_cart ? '' : 'is-done'; ?>"></li>
            <li class="dmx-stepper__step <?php echo $is_thankyou ? 'is-done' : ($is_checkout ? 'is-active' : ''); ?>">
                <span class="dmx-stepper__num">
                    <?php echo $is_thankyou ? '<span class="material-symbols-outlined">check</span>' : '2'; ?>
                </span>
                <span class="dmx-stepper__label">2. Thông tin &amp; Thanh toán</span>
            </li>
            <li class="dmx-stepper__line <?php echo $is_thankyou ? 'is-done' : ''; ?>"></li>
            <li class="dmx-stepper__step <?php echo $is_thankyou ? 'is-active' : ''; ?>">
                <span class="dmx-stepper__num">3</span>
                <span class="dmx-stepper__label">3. Hoàn tất &amp; Đồng bộ CRM</span>
            </li>
        </ol>
    </div>
    <?php
}

// 4.6. Hiển thị ảnh sản phẩm thật trên bảng Giỏ hàng (Cart)
add_filter('woocommerce_cart_item_thumbnail', function ($thumbnail, $cart_item, $cart_item_key) {
    $product = isset($cart_item['data']) ? $cart_item['data'] : null;
    if (!$product) {
        return $thumbnail;
    }
    if (!has_post_thumbnail($product->get_id())) {
        $illustration = dmx_product_illustration_url($product);
        if ($illustration) {
            return '<img src="' . esc_url($illustration) . '" alt="' . esc_attr($product->get_name()) . '" class="dmx-cart-item-thumb" width="72" height="72" />';
        }
    }
    return $thumbnail;
}, 10, 3);

// 4.7. Bổ sung khối cam kết ngay dưới nút Tiến hành thanh toán ở trang Cart
add_action('woocommerce_after_cart_totals', function () {
    ?>
    <div class="dmx-checkout-trust">
        <div class="dmx-checkout-trust__item">
            <span class="material-symbols-outlined">local_shipping</span>
            <span>Miễn phí giao hàng &amp; lắp đặt Tận Tâm trong 2 giờ</span>
        </div>
        <div class="dmx-checkout-trust__item">
            <span class="material-symbols-outlined">verified</span>
            <span>Cam kết 100% hàng chính hãng • Đổi mới trong 30 ngày</span>
        </div>
        <div class="dmx-checkout-trust__item">
            <span class="material-symbols-outlined">sync</span>
            <span>Đơn hàng đồng bộ trực tiếp về hệ thống Frappe CRM</span>
        </div>
    </div>
    <?php
});

// 4.8. Việt hóa nút Đặt hàng & bổ sung khối cam kết dưới nút Đặt hàng ở trang Checkout
add_filter('woocommerce_order_button_text', function () {
    return 'Xác nhận đặt hàng';
});

add_action('woocommerce_review_order_after_submit', function () {
    ?>
    <div class="dmx-checkout-trust">
        <div class="dmx-checkout-trust__item">
            <span class="material-symbols-outlined">mail</span>
            <span>Gửi <strong>email xác nhận đơn hàng</strong> tự động ngay khi đặt</span>
        </div>
        <div class="dmx-checkout-trust__item">
            <span class="material-symbols-outlined">sync</span>
            <span>Tự động tạo <strong>Sales Order &amp; CRM Deal</strong> trên Frappe CRM</span>
        </div>
        <div class="dmx-checkout-trust__item">
            <span class="material-symbols-outlined">local_shipping</span>
            <span>Miễn phí giao lắp 2h • Đổi mới trong 30 ngày nếu lỗi</span>
        </div>
    </div>
    <?php
});

// 4.9. Hiển thị ảnh sản phẩm nhỏ ngay trong bảng tóm tắt đơn hàng trên Checkout
add_filter('woocommerce_cart_item_name', function ($name, $cart_item, $cart_item_key) {
    if (!function_exists('is_checkout') || !is_checkout()) {
        return $name;
    }
    $product = isset($cart_item['data']) ? $cart_item['data'] : null;
    if (!$product) {
        return $name;
    }
    $thumb_url = has_post_thumbnail($product->get_id())
        ? get_the_post_thumbnail_url($product->get_id(), 'thumbnail')
        : dmx_product_illustration_url($product);
    $img_html = $thumb_url
        ? '<img class="dmx-checkout-item-thumb" src="' . esc_url($thumb_url) . '" alt="' . esc_attr($product->get_name()) . '" width="52" height="52" />'
        : '';
    return '<div class="dmx-checkout-item-wrap">' . $img_html . '<div class="dmx-checkout-item-info">' . $name . '</div></div>';
}, 10, 3);

// 4.10. Khối trạng thái đồng bộ & nút điều hướng trên trang Thank You (Order Received)
add_action('woocommerce_thankyou', function ($order_id) {
    if (!$order_id) {
        return;
    }
    $order    = wc_get_order($order_id);
    $email    = $order ? $order->get_billing_email() : '';
    $home_url = home_url('/');
    $shop_url = function_exists('wc_get_page_permalink') ? wc_get_page_permalink('shop') : home_url('/?page_id=5');
    ?>
    <div class="dmx-thankyou-sync-bar">
        <div class="dmx-thankyou-sync-item">
            <span class="material-symbols-outlined">mark_email_read</span>
            <div>
                <strong>Email xác nhận đã được gửi</strong>
                <span>Tới hộp thư <?php echo esc_html($email ?: 'khách hàng'); ?></span>
            </div>
        </div>
        <div class="dmx-thankyou-sync-item">
            <span class="material-symbols-outlined">cloud_done</span>
            <div>
                <strong>Đã đồng bộ Frappe CRM</strong>
                <span>Tự động khởi tạo Customer, Sales Order (Mã tham chiếu: WOO-<?php echo intval($order_id); ?>) &amp; CRM Deal</span>
            </div>
        </div>
        <div class="dmx-thankyou-sync-item">
            <span class="material-symbols-outlined">support_agent</span>
            <div>
                <strong>Hỗ trợ giao lắp Tận Tâm</strong>
                <span>Tổng đài miễn phí 1800.1061 xác nhận trong 5 phút</span>
            </div>
        </div>
    </div>
    <div class="dmx-thankyou-actions">
        <a class="dmx-btn dmx-btn--primary" href="<?php echo esc_url($shop_url); ?>">
            <span class="material-symbols-outlined">storefront</span>
            Tiếp tục mua sắm
        </a>
        <a class="dmx-btn dmx-btn--outline" href="<?php echo esc_url($home_url); ?>">
            <span class="material-symbols-outlined">home</span>
            Về trang chủ Điện Máy Xanh
        </a>
    </div>
    <?php
}, 30);

// Đổi chữ nút Thêm vào giỏ sang tiếng Việt thân thiện
add_filter('woocommerce_product_add_to_cart_text', function ($text) {
    return 'Thêm vào giỏ';
});
add_filter('woocommerce_product_single_add_to_cart_text', function () {
    return 'Thêm vào giỏ hàng';
});

// Hiển thị 3 sản phẩm liên quan trên 3 cột cân đối (tránh chừa ô trống thứ 4)
add_filter('woocommerce_output_related_products_args', function ($args) {
    $args['posts_per_page'] = 3;
    $args['columns']        = 3;
    return $args;
}, 20);

// Trang riêng /dang-ky-tu-van/ giữ nguyên bố cục 2 cột (Thông tin cam kết + Form)
add_filter('the_content', function ($content) {
    if (is_page('dang-ky-tu-van') && in_the_loop() && is_main_query()) {
        ob_start();
        ?>
        <div class="dmx-lead-section__grid dmx-lead-standalone">
            <div>
                <div class="dmx-lead-info-card">
                    <div class="dmx-lead-point">
                        <div class="dmx-lead-point__icon"><span class="material-symbols-outlined">support_agent</span></div>
                        <div><h4>Tư vấn 24/7 tận tâm</h4><p>Chuyên viên hỗ trợ chọn đúng công suất, dung tích và ưu đãi tốt nhất cho gia đình.</p></div>
                    </div>
                    <div class="dmx-lead-point">
                        <div class="dmx-lead-point__icon dmx-lead-point__icon--yellow"><span class="material-symbols-outlined">engineering</span></div>
                        <div><h4>Khảo sát lắp đặt miễn phí</h4><p>Hỗ trợ khảo sát vị trí treo máy lạnh, máy giặt, máy lọc nước tận nhà trước khi bàn giao.</p></div>
                    </div>
                    <div class="dmx-lead-point">
                        <div class="dmx-lead-point__icon"><span class="material-symbols-outlined">event_repeat</span></div>
                        <div><h4>Bảo dưỡng định kỳ 90/180 ngày</h4><p>Tự động nhắc lịch bảo trì vệ sinh máy lạnh &amp; thay lõi lọc nước trên hệ thống CRM.</p></div>
                    </div>
                </div>
            </div>
            <div><?php echo $content; ?></div>
        </div>
        <?php
        return ob_get_clean();
    }
    return $content;
}, 20);
