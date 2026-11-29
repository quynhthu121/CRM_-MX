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
                    <li><a href="#">Chính sách đổi trả trong 30 ngày</a></li>
                    <li><a href="#">Chính sách bảo hành điện tử tận nhà</a></li>
                    <li><a href="#">Giao hàng &amp; lắp đặt Tận Tâm 2 giờ</a></li>
                    <li><a href="#">Trả góp 0% lãi suất qua công ty tài chính</a></li>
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
    $skus = array('TV-SS-55QLED', 'ML-DK-1HP', 'ML-PN-15HP', 'TL-PN-322L', 'MG-LG-10KG', 'MLN-KR-10LOI', 'NCKD-PL-6L2', 'NCD-SH-1L8', 'LVS-SS-23L', 'DV-LAPDAT');
    $sku = strtoupper(trim($product->get_sku()));
    if (!in_array($sku, $skus, true)) {
        return '';
    }
        foreach (array('jpg', 'jpeg', 'png', 'webp', 'avif', 'svg') as $extension) {
        $path = '/assets/products/' . strtolower($sku) . '.' . $extension;
        if (file_exists(get_stylesheet_directory() . $path)) {
            return get_stylesheet_directory_uri() . $path;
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
    $terms = get_the_terms($product->get_id(), 'product_cat');
    $cat   = ($terms && !is_wp_error($terms)) ? $terms[0]->name : 'Điện máy';

    echo '<div class="dmx-product-thumb">';
    echo '<span class="dmx-product-badge-left">Trả góp 0%</span>';
    echo '<span class="dmx-product-badge-right">' . esc_html($cat) . '</span>';
    if (has_post_thumbnail($product->get_id())) {
        echo get_the_post_thumbnail($product->get_id(), 'woocommerce_thumbnail');
    } elseif ($illustration = dmx_product_illustration_url($product)) {
        echo '<img src="' . esc_url($illustration) . '" alt="' . esc_attr($product->get_name()) . ' — hình minh họa" width="480" height="400" loading="lazy" decoding="async" />';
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

// Đổi chữ nút Thêm vào giỏ sang tiếng Việt thân thiện
add_filter('woocommerce_product_add_to_cart_text', function ($text) {
    return 'Thêm vào giỏ';
});
