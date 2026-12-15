<?php
/**
 * Customer-facing product detail. Presentation only; no product data writes.
 */
if (!defined('ABSPATH')) {
    exit;
}

function dmx_catalog_detail($sku) {
    static $catalog = null;
    if ($catalog === null) {
        $json = file_get_contents(__DIR__ . '/product-catalog.json');
        $catalog = $json ? json_decode($json, true) : array();
    }
    return $catalog[strtoupper((string) $sku)] ?? array();
}

add_action('wp', function () {
    if (!function_exists('is_product') || !is_product()) {
        return;
    }
    remove_action('woocommerce_after_single_product_summary', 'storefront_single_product_pagination', 30);
    remove_action('woocommerce_single_product_summary', 'woocommerce_template_single_meta', 40);
    remove_action('woocommerce_single_product_summary', 'woocommerce_template_single_excerpt', 20);
    add_action('woocommerce_single_product_summary', 'dmx_pdp_overview', 20);
    add_action('woocommerce_single_product_summary', 'dmx_pdp_support', 40);
    add_filter('woocommerce_get_availability_text', function ($text, $product) {
        return $product->get_sku() === 'DT-IP-18PM' && !$product->is_in_stock() ? 'Chưa mở đặt hàng' : $text;
    }, 10, 2);
    add_action('woocommerce_before_single_product_summary', 'dmx_pdp_open', 1);
    add_action('woocommerce_after_single_product_summary', 'dmx_pdp_close', 1);
    add_action('woocommerce_after_single_product_summary', 'dmx_pdp_details', 5);
    add_filter('woocommerce_product_tabs', function ($tabs) {
        unset($tabs['description']);
        return $tabs;
    }, 20);
});

add_action('wp_enqueue_scripts', function () {
    if (function_exists('is_product') && is_product()) {
        $path = '/assets/product-detail.css';
        wp_enqueue_style('dmx-product-detail', get_stylesheet_directory_uri() . $path, array('dmx-storefront-style'), (string) filemtime(get_stylesheet_directory() . $path));
    }
}, 1000);

function dmx_pdp_open() {
    echo '<div class="dmx-pdp__top">';
}

function dmx_pdp_close() {
    echo '</div>';
}

function dmx_pdp_categories($product) {
    $terms = get_the_terms($product->get_id(), 'product_cat');
    return $terms && !is_wp_error($terms) ? implode(', ', wp_list_pluck($terms, 'name')) : '';
}

function dmx_pdp_overview() {
    global $product;
    if (!$product instanceof WC_Product) {
        return;
    }
    $item = dmx_catalog_detail($product->get_sku());
    $category = dmx_pdp_categories($product);
    if ($category || $product->get_sku()) {
        echo '<p class="dmx-pdp__meta">' . esc_html(implode(' · ', array_filter(array($category, $product->get_sku() ? 'SKU: ' . $product->get_sku() : '')))) . '</p>';
    }
    if ($item) {
        echo '<p class="dmx-pdp__intro">' . esc_html($item['summary']) . '</p>';
        echo '<ul class="dmx-pdp__highlights" aria-label="Đặc điểm nổi bật">';
        foreach (array_slice($item['specs'], 0, 3, true) as $label => $value) {
            echo '<li><span>' . esc_html($label) . '</span><strong>' . esc_html($value) . '</strong></li>';
        }
        echo '</ul>';
    } elseif (trim(wp_strip_all_tags($product->get_short_description())) !== '') {
        woocommerce_template_single_excerpt();
    }

}

function dmx_pdp_support() {
    $lead = get_page_by_path('dang-ky-tu-van');
    $url = $lead ? get_permalink($lead) : home_url('/#lead-consultation');
    echo '<nav class="dmx-pdp__links" aria-label="Thông tin sản phẩm">';
    echo '<a href="#dmx-product-description">Mô tả</a><a href="#dmx-product-specs">Thông số</a>';
    echo '<a href="' . esc_url($url) . '">Cần tư vấn?</a></nav>';
}

function dmx_pdp_details() {
    global $product;
    if (!$product instanceof WC_Product) {
        return;
    }
    $item = dmx_catalog_detail($product->get_sku());
    $body = trim($product->get_description());
    $short = trim(wp_strip_all_tags($product->get_short_description()));
    $specs = $item['specs'] ?? array();
    $category = dmx_pdp_categories($product);
    if ($product->get_sku()) {
        $specs['Mã sản phẩm'] = $product->get_sku();
    }
    if ($category) {
        $specs['Danh mục'] = $category;
    }
    ?>
    <div class="dmx-pdp__details">
        <section class="dmx-pdp__panel" id="dmx-product-description" aria-labelledby="dmx-description-title">
            <h2 id="dmx-description-title">Mô tả sản phẩm</h2>
            <?php if ($item) : ?>
                <p><?php echo esc_html($item['summary']); ?></p>
            <?php elseif (!$body && $short) : ?>
                <p><?php echo esc_html($short); ?></p>
            <?php elseif (!$body) : ?>
                <p>Chưa có mô tả chi tiết cho sản phẩm này.</p>
            <?php endif; ?>
            <?php if ($body) : ?>
                <?php echo wp_kses_post(wpautop($body)); ?>
            <?php endif; ?>
        </section>
        <section class="dmx-pdp__panel" id="dmx-product-specs" aria-labelledby="dmx-specs-title">
            <h2 id="dmx-specs-title">Thông số &amp; thông tin</h2>
            <?php if ($specs) : ?>
                <dl class="dmx-pdp__specs">
                <?php foreach ($specs as $label => $value) : ?>
                    <div><dt><?php echo esc_html($label); ?></dt><dd><?php echo esc_html($value); ?></dd></div>
                <?php endforeach; ?>
                </dl>
            <?php else : ?>
                <p>Chưa có thông số xác minh.</p>
            <?php endif; ?>
            <?php if (!empty($item['source'])) : ?>
                <p class="dmx-pdp__source"><a href="<?php echo esc_url($item['source']); ?>">Nguồn đối chiếu thông số</a></p>
            <?php elseif ($item) : ?>
                <p class="dmx-pdp__source">Thông tin theo danh mục demo. Chi tiết có thể khác tùy model.</p>
            <?php endif; ?>
        </section>
    </div>
    <?php
}
