<?php
/**
 * Front Page Template — DMX Storefront (Chuyển thể từ Google Stitch)
 * Hiển thị Hero Banner, Thống kê nhanh, Danh sách sản phẩm WooCommerce thật ([products])
 * và Khu vực Đăng ký tư vấn thật ([dmx_lead_form]).
 */

get_header();

$selected_cat = isset($_GET['dmx_cat']) ? sanitize_title(wp_unslash($_GET['dmx_cat'])) : '';
$product_count = max(1, (int) (wp_count_posts('product')->publish ?? 0));
$categories   = get_terms(array(
    'taxonomy'   => 'product_cat',
    'hide_empty' => true,
    'exclude'    => array(get_option('default_product_cat')),
));
?>

<main id="main" class="dmx-frontpage" role="main">
    <!-- HERO BANNER SECTION -->
    <section class="dmx-hero">
        <div class="dmx-container dmx-hero__grid">
            <div>
                <div class="dmx-hero__badge">
                    <span class="material-symbols-outlined">verified</span>
                    <span>Hệ Thống Phân Phối Chính Hãng Toàn Quốc</span>
                </div>
                <h1 class="dmx-hero__title">
                    Mua Sắm Điện Máy Chính Hãng <br />
                    <span class="dmx-hero__highlight">Giao Lắp Tận Tâm</span>
                </h1>
                <p class="dmx-hero__desc">
                    Đặt hàng nhanh chóng qua WooCommerce, hỗ trợ trả góp 0%, bảo hành điện tử chính hãng và tự động đồng bộ khách hàng, đơn hàng &amp; lịch bảo dưỡng định kỳ sang Frappe CRM.
                </p>
                <div class="dmx-hero__actions">
                    <a class="dmx-btn dmx-btn--accent" href="#product-catalog">
                        <span>Xem sản phẩm</span>
                        <span class="material-symbols-outlined">arrow_downward</span>
                    </a>
                    <a class="dmx-btn dmx-btn--white" href="#lead-consultation">
                        <span>Đăng ký tư vấn ngay</span>
                        <span class="material-symbols-outlined">support_agent</span>
                    </a>
                </div>
                <div class="dmx-hero__meta">
                    <span><span class="material-symbols-outlined">bolt</span> Lắp đặt trong 2h</span>
                    <span><span class="material-symbols-outlined">verified_user</span> Bảo hành chính hãng</span>
                    <span><span class="material-symbols-outlined">price_check</span> Giá tốt nhất</span>
                </div>
            </div>

            <div class="dmx-trust-grid">
                <div class="dmx-trust-card">
                    <div class="dmx-trust-card__icon dmx-trust-card__icon--yellow">
                        <span class="material-symbols-outlined">verified</span>
                    </div>
                    <h4>100% Chính Hãng</h4>
                    <p>Nhập khẩu trực tiếp, đầy đủ CO/CQ, nguyên đai nguyên kiện.</p>
                </div>
                <div class="dmx-trust-card">
                    <div class="dmx-trust-card__icon dmx-trust-card__icon--white">
                        <span class="material-symbols-outlined">local_shipping</span>
                    </div>
                    <h4>Lắp Đặt 2 Giờ</h4>
                    <p>Đội ngũ kỹ thuật viên Tận Tâm phủ sóng khắp 63 tỉnh thành.</p>
                </div>
                <div class="dmx-trust-card">
                    <div class="dmx-trust-card__icon dmx-trust-card__icon--white">
                        <span class="material-symbols-outlined">percent</span>
                    </div>
                    <h4>Trả Góp 0% Lãi Suất</h4>
                    <p>Xét duyệt online nhanh chóng qua CCCD hoặc thẻ tín dụng.</p>
                </div>
                <div class="dmx-trust-card">
                    <div class="dmx-trust-card__icon dmx-trust-card__icon--yellow">
                        <span class="material-symbols-outlined">switch_account</span>
                    </div>
                    <h4>Bảo Hành Điện Tử</h4>
                    <p>Tự động kích hoạt &amp; nhắc lịch bảo dưỡng định kỳ trên Frappe CRM.</p>
                </div>
            </div>
        </div>
    </section>

    <!-- QUICK STATS RIBBON -->
    <section class="dmx-stats">
        <div class="dmx-container dmx-stats__grid">
            <div class="dmx-stat">
                <span class="material-symbols-outlined">store</span>
                <div><strong>3.000+</strong><span>Siêu thị toàn quốc</span></div>
            </div>
            <div class="dmx-stat">
                <span class="material-symbols-outlined">sync</span>
                <div><strong>1 Đổi 1</strong><span>Trong 30 ngày nếu lỗi</span></div>
            </div>
            <div class="dmx-stat">
                <span class="material-symbols-outlined">support_agent</span>
                <div><strong>1800.1061</strong><span>Tổng đài miễn phí 24/7</span></div>
            </div>
            <div class="dmx-stat">
                <span class="material-symbols-outlined">build</span>
                <div><strong>10.000+</strong><span>Kỹ thuật viên Tận Tâm</span></div>
            </div>
        </div>
    </section>

    <!-- PRODUCT CATALOG SECTION (Real WooCommerce Shortcode) -->
    <section class="dmx-section" id="product-catalog">
        <div class="dmx-container">
            <div class="dmx-section__header">
                <div>
                    <div class="dmx-section__eyebrow">
                        <span class="material-symbols-outlined">local_fire_department</span>
                        <span>Siêu Khuyến Mãi Hôm Nay</span>
                    </div>
                    <h2 class="dmx-section__title">Sản Phẩm Nổi Bật &amp; Bán Chạy</h2>
                    <p class="dmx-section__subtitle">Danh mục <?php echo (int) $product_count; ?> sản phẩm đồng bộ SKU trực tiếp với ERPNext — Bấm "Thêm vào giỏ" để đặt hàng thật.</p>
                </div>

                <div class="dmx-cat-pills">
                    <a class="dmx-cat-pill <?php echo $selected_cat === '' ? 'is-active' : ''; ?>" href="<?php echo esc_url(home_url('/#product-catalog')); ?>">Tất cả (<?php echo (int) $product_count; ?>)</a>
                    <?php if (!empty($categories) && !is_wp_error($categories)) : ?>
                        <?php foreach ($categories as $cat) : ?>
                            <a class="dmx-cat-pill <?php echo $selected_cat === $cat->slug ? 'is-active' : ''; ?>" href="<?php echo esc_url(add_query_arg('dmx_cat', $cat->slug, home_url('/')) . '#product-catalog'); ?>">
                                <?php echo esc_html($cat->name); ?>
                            </a>
                        <?php endforeach; ?>
                    <?php endif; ?>
                </div>
            </div>

            <?php
            if ($selected_cat !== '') {
                echo do_shortcode('[products limit="20" columns="4" category="' . esc_attr($selected_cat) . '"]');
            } else {
                echo do_shortcode('[products limit="20" columns="4"]');
            }
            ?>
        </div>
    </section>

    <!-- MID-PAGE CRM TRUST BANNER -->
    <section class="dmx-crm-banner">
        <div class="dmx-container">
            <div class="dmx-crm-banner__box">
                <div>
                    <span class="dmx-crm-banner__eyebrow">Chính sách đặc quyền</span>
                    <h3>Tích hợp CRM Chăm Sóc Khách Hàng Toàn Diện</h3>
                    <p>Mọi sản phẩm mua tại Điện Máy Xanh được lưu trữ lịch sử bảo hành điện tử. Hệ thống Frappe CRM tự động tạo Sales Order, CRM Deal và nhắc hẹn bảo trì máy lạnh 180 ngày / thay lõi lọc nước 90 ngày.</p>
                </div>
                <div class="dmx-crm-banner__cta">
                    <a class="dmx-btn dmx-btn--accent" href="#lead-consultation">Tư vấn lịch bảo dưỡng</a>
                    <small>Tổng đài CSKH: <strong>1800.1065</strong> (Miễn phí)</small>
                </div>
            </div>
        </div>
    </section>

    <!-- CONSULTATION LEAD FORM SECTION (Real [dmx_lead_form] Shortcode) -->
    <section class="dmx-lead-section" id="lead-consultation">
        <div class="dmx-container">
            <div class="dmx-lead-section__head">
                <span class="dmx-lead-section__pill">Hỗ Trợ Khách Hàng Chuyên Nghiệp</span>
                <h2 class="dmx-section__title">Đăng Ký Tư Vấn &amp; Nhận Ưu Đãi Độc Quyền</h2>
                <p class="dmx-section__subtitle">Để lại thông tin, hồ sơ của bạn sẽ được đồng bộ ngay lập tức về Frappe CRM để chuyên viên liên hệ trong 5 phút.</p>
            </div>

            <div class="dmx-lead-section__grid">
                <div>
                    <div class="dmx-lead-info-card">
                        <div class="dmx-lead-point">
                            <div class="dmx-lead-point__icon"><span class="material-symbols-outlined">support_agent</span></div>
                            <div>
                                <h4>Tư vấn 24/7 tận tâm</h4>
                                <p>Đội ngũ chuyên viên am hiểu kỹ thuật sâu, hỗ trợ chọn đúng công suất và dung tích phù hợp gia đình.</p>
                            </div>
                        </div>
                        <div class="dmx-lead-point">
                            <div class="dmx-lead-point__icon dmx-lead-point__icon--yellow"><span class="material-symbols-outlined">engineering</span></div>
                            <div>
                                <h4>Khảo sát lắp đặt miễn phí</h4>
                                <p>Hỗ trợ đo đạc vị trí lắp đặt máy lạnh, máy giặt, máy lọc nước tận nhà trước khi bàn giao.</p>
                            </div>
                        </div>
                        <div class="dmx-lead-point">
                            <div class="dmx-lead-point__icon"><span class="material-symbols-outlined">event_repeat</span></div>
                            <div>
                                <h4>Bảo dưỡng định kỳ 90/180 ngày</h4>
                                <p>Tự động nhắc lịch bảo trì, vệ sinh màng lọc máy lạnh và thay lõi lọc nước qua hệ thống CRM.</p>
                            </div>
                        </div>
                    </div>

                    <div class="dmx-lead-process">
                        <span class="dmx-lead-process__title">Quy trình xử lý hồ sơ Lead CRM</span>
                        <div class="dmx-lead-process__steps">
                            <div class="dmx-lead-step">
                                <strong>1. Tiếp nhận</strong>
                                <span>Dưới 5 phút</span>
                            </div>
                            <div class="dmx-lead-step dmx-lead-step--yellow">
                                <strong>2. Báo giá</strong>
                                <span>Chiết khấu tối đa</span>
                            </div>
                            <div class="dmx-lead-step">
                                <strong>3. Giao hàng</strong>
                                <span>Trong 2 giờ</span>
                            </div>
                        </div>
                    </div>
                </div>

                <div>
                    <?php echo do_shortcode('[dmx_lead_form]'); ?>
                </div>
            </div>
        </div>
    </section>
</main>

<?php
get_footer();
