<?php
/**
 * Plugin Name: DMX Frappe CRM Lead Form
 * Description: Biểu mẫu đăng ký tư vấn Điện Máy Xanh gửi trực tiếp dữ liệu Lead về Frappe CRM và hỗ trợ kết nối Webhook nội bộ Docker (Tiêu chí A4.8).
 * Version: 1.3.0
 * Author: Nhóm 12 - CRM Điện Máy Xanh
 */

if (!defined('ABSPATH')) {
    exit;
}

// 0. Hỗ trợ WordPress / WooCommerce Webhook gọi container nội bộ Docker (http://frappe:8000)
add_filter('http_request_host_is_external', function ($allow, $host, $url) {
    if ($host === 'frappe' || $host === 'dmx.localhost') {
        return true;
    }
    return $allow;
}, 10, 3);

// Bắn Webhook WooCommerce ngay lập tức (realtime) thay vì chờ Action Scheduler khi demo
add_filter('woocommerce_webhook_deliver_async', '__return_false');

// Hỗ trợ gửi Email xác nhận đơn hàng WooCommerce qua SMTP (đọc từ wp_options, không lưu mật khẩu trong code)
add_action('phpmailer_init', function ($phpmailer) {
    $host = trim((string) get_option('dmx_smtp_host', ''));
    $user = trim((string) get_option('dmx_smtp_user', ''));
    $pass = (string) get_option('dmx_smtp_pass', '');
    if ($host === '' || $user === '' || $pass === '') {
        return;
    }
    $port = (int) get_option('dmx_smtp_port', 587);
    $from_name = trim((string) get_option('dmx_smtp_from_name', 'Điện Máy Xanh — Nhóm 12'));

    $phpmailer->isSMTP();
    $phpmailer->Host       = $host;
    $phpmailer->SMTPAuth   = true;
    $phpmailer->Port       = $port ?: 587;
    $phpmailer->Username   = $user;
    $phpmailer->Password   = $pass;
    $phpmailer->SMTPSecure = ($port === 465) ? 'ssl' : 'tls';
    $phpmailer->CharSet    = 'UTF-8';
    try {
        $phpmailer->setFrom($user, $from_name, false);
    } catch (\Exception $e) {
        // Fallback giữ nguyên From mặc định nếu không set được
    }
});

add_filter('wp_mail_from', function ($email) {
    $smtp_user = trim((string) get_option('dmx_smtp_user', ''));
    return $smtp_user !== '' ? $smtp_user : $email;
});

add_filter('wp_mail_from_name', function ($name) {
    $from_name = trim((string) get_option('dmx_smtp_from_name', ''));
    return $from_name !== '' ? $from_name : $name;
});

// Tự động gắn header Host và token xác thực cho các endpoint Frappe DMX
add_filter('http_request_args', function ($args, $url) {
    $parsed_host = wp_parse_url($url, PHP_URL_HOST);
    $is_dmx_api  = (strpos($url, '/api/method/dmx_') !== false);

    if ($parsed_host === 'frappe' || $is_dmx_api) {
        if (!isset($args['headers']) || !is_array($args['headers'])) {
            $args['headers'] = array();
        }
        if ($parsed_host === 'frappe') {
            $frappe_host = trim(get_option('dmx_frappe_host', 'dmx.localhost'));
            if ($frappe_host !== '' && empty($args['headers']['Host']) && empty($args['headers']['host'])) {
                $args['headers']['Host'] = $frappe_host;
            }
            $args['reject_unsafe_urls'] = false;
        }
        if ($is_dmx_api) {
            if (empty($args['headers']['Authorization']) && empty($args['headers']['authorization'])) {
                $api_key = trim(get_option('dmx_frappe_api_key', ''));
                $secret  = trim(get_option('dmx_frappe_api_secret', ''));
                if ($api_key !== '' && $secret !== '') {
                    $args['headers']['Authorization'] = 'token ' . $api_key . ':' . $secret;
                }
            }
            if (empty($args['headers']['X-DMX-Webhook-Token']) && empty($args['headers']['x-dmx-webhook-token'])) {
                $wh_secret = trim((string) get_option('dmx_webhook_secret', ''));
                if ($wh_secret !== '') {
                    $args['headers']['X-DMX-Webhook-Token'] = $wh_secret;
                }
            }
        }
    }
    return $args;
}, 10, 2);

// 1. Tạo trang cài đặt trong WP Admin (Cài đặt -> DMX Frappe CRM)
add_action('admin_menu', function () {
    add_options_page(
        'DMX Frappe CRM Settings',
        'DMX Frappe CRM',
        'manage_options',
        'dmx-frappe-crm',
        'dmx_frappe_settings_page'
    );
});

add_action('admin_init', function () {
    register_setting('dmx_frappe_options', 'dmx_frappe_endpoint');
    register_setting('dmx_frappe_options', 'dmx_frappe_host');
    register_setting('dmx_frappe_options', 'dmx_frappe_api_key');
    register_setting('dmx_frappe_options', 'dmx_frappe_api_secret');
    register_setting('dmx_frappe_options', 'dmx_webhook_secret');
});

function dmx_frappe_settings_page() {
    $endpoint       = get_option('dmx_frappe_endpoint', 'http://frappe:8000/api/method/dmx_crm_custom.api_webhook.wp_lead_webhook');
    $host           = get_option('dmx_frappe_host', 'dmx.localhost');
    $api_key        = get_option('dmx_frappe_api_key', '');
    $secret         = get_option('dmx_frappe_api_secret', '');
    $webhook_secret = get_option('dmx_webhook_secret', '');
    ?>
    <div class="wrap">
        <h1>Cấu hình kết nối Frappe CRM (Nhóm 12 - Điện Máy Xanh)</h1>
        <form method="post" action="options.php">
            <?php settings_fields('dmx_frappe_options'); ?>
            <table class="form-table">
                <tr>
                    <th scope="row"><label for="dmx_frappe_endpoint">Frappe Endpoint URL</label></th>
                    <td>
                        <input name="dmx_frappe_endpoint" id="dmx_frappe_endpoint" type="text" value="<?php echo esc_attr($endpoint); ?>" class="regular-text" style="width: 480px;" />
                        <p class="description">Mặc định chạy chung Docker: <code>http://frappe:8000/api/method/dmx_crm_custom.api_webhook.wp_lead_webhook</code> hoặc dùng tên miền public.</p>
                    </td>
                </tr>
                <tr>
                    <th scope="row"><label for="dmx_frappe_host">Site Host Header</label></th>
                    <td>
                        <input name="dmx_frappe_host" id="dmx_frappe_host" type="text" value="<?php echo esc_attr($host); ?>" class="regular-text" />
                        <p class="description">Tên site Frappe (mặc định: <code>dmx.localhost</code>).</p>
                    </td>
                </tr>
                <tr>
                    <th scope="row"><label for="dmx_frappe_api_key">API Key (tùy chọn)</label></th>
                    <td><input name="dmx_frappe_api_key" id="dmx_frappe_api_key" type="text" value="<?php echo esc_attr($api_key); ?>" class="regular-text" /></td>
                </tr>
                <tr>
                    <th scope="row"><label for="dmx_frappe_api_secret">API Secret (tùy chọn)</label></th>
                    <td><input name="dmx_frappe_api_secret" id="dmx_frappe_api_secret" type="password" value="<?php echo esc_attr($secret); ?>" class="regular-text" /></td>
                </tr>
                <tr>
                    <th scope="row"><label for="dmx_webhook_secret">Webhook Secret Token (tùy chọn)</label></th>
                    <td>
                        <input name="dmx_webhook_secret" id="dmx_webhook_secret" type="password" value="<?php echo esc_attr($webhook_secret); ?>" class="regular-text" />
                        <p class="description">Gửi qua header <code>X-DMX-Webhook-Token</code> nếu Frappe cấu hình <code>dmx_webhook_secret</code>.</p>
                    </td>
                </tr>
            </table>
            <?php submit_button('Lưu cài đặt'); ?>
        </form>
        <hr />
        <p><strong>Cách hiển thị Form:</strong> Chèn shortcode <code>[dmx_lead_form]</code> vào bất kỳ Trang (Page) hoặc Bài viết nào.</p>
    </div>
    <?php
}

// 2. Helper xử lý chung cho cả AJAX và POST fallback (không lặp logic)
function dmx_process_lead_submission($raw_post) {
    $phone_digits = preg_replace('/\D+/', '', (string) ($raw_post['dmx_phone'] ?? ''));
    if (strpos($phone_digits, '84') === 0 && strlen($phone_digits) === 11) {
        $phone_digits = '0' . substr($phone_digits, 2);
    }

    if (!empty($raw_post['dmx_website'])) {
        return array('ok' => true, 'bot' => true, 'message' => '');
    }

    $full_name = sanitize_text_field($raw_post['dmx_full_name'] ?? '');
    if ($full_name === '') {
        return array('ok' => false, 'message' => 'Vui lòng nhập Họ và tên của bạn.');
    }
    if (strlen($phone_digits) !== 10 || $phone_digits[0] !== '0') {
        return array('ok' => false, 'message' => 'Số điện thoại chưa đúng. Vui lòng nhập đủ 10 chữ số, bắt đầu bằng 0 (hoặc +84).');
    }

    $payload = array(
        'full_name'        => $full_name,
        'phone'            => $phone_digits,
        'email'            => sanitize_email($raw_post['dmx_email'] ?? ''),
        'product_interest' => sanitize_text_field($raw_post['dmx_product'] ?? ''),
        'payment_method'   => sanitize_text_field($raw_post['dmx_payment'] ?? ''),
        'note'             => sanitize_textarea_field($raw_post['dmx_note'] ?? ''),
        'source'           => 'Website WordPress',
    );

    $endpoint       = get_option('dmx_frappe_endpoint', 'http://frappe:8000/api/method/dmx_crm_custom.api_webhook.wp_lead_webhook');
    $host           = get_option('dmx_frappe_host', 'dmx.localhost');
    $api_key        = trim(get_option('dmx_frappe_api_key', ''));
    $secret         = trim(get_option('dmx_frappe_api_secret', ''));
    $webhook_secret = trim((string) get_option('dmx_webhook_secret', ''));

    $headers = array(
        'Content-Type' => 'application/json; charset=utf-8',
        'Host'         => $host,
    );
    if ($api_key !== '' && $secret !== '') {
        $headers['Authorization'] = 'token ' . $api_key . ':' . $secret;
    }
    if ($webhook_secret !== '') {
        $headers['X-DMX-Webhook-Token'] = $webhook_secret;
    }

    $response = wp_remote_post($endpoint, array(
        'headers' => $headers,
        'body'    => wp_json_encode($payload),
        'timeout' => 15,
    ));

    if (is_wp_error($response)) {
        $detail = (defined('WP_DEBUG') && WP_DEBUG) ? ' (' . esc_html($response->get_error_message()) . ')' : '';
        return array('ok' => false, 'message' => 'Chưa gửi được yêu cầu, vui lòng thử lại hoặc gọi 1800.1061.' . $detail);
    }

    $code = wp_remote_retrieve_response_code($response);
    $body = wp_remote_retrieve_body($response);
    if ($code >= 200 && $code < 300) {
        $decoded   = json_decode($body, true);
        $lead_code = $decoded['message']['lead'] ?? $decoded['message']['lead_name'] ?? '';
        return array('ok' => true, 'lead_code' => $lead_code, 'message' => 'Đăng ký thành công!');
    }

    $detail = (defined('WP_DEBUG') && WP_DEBUG) ? ' (HTTP ' . intval($code) . ')' : '';
    return array('ok' => false, 'message' => 'Chưa gửi được yêu cầu, vui lòng kiểm tra lại thông tin hoặc gọi 1800.1061.' . $detail);
}

// AJAX endpoint cho cả khách vãng lai và user đã đăng nhập
function dmx_ajax_submit_lead_handler() {
    if (!check_ajax_referer('dmx_submit_lead', 'dmx_lead_nonce', false)) {
        wp_send_json_error(array('message' => 'Phiên biểu mẫu đã hết hạn, vui lòng tải lại trang.'), 403);
    }
    $res = dmx_process_lead_submission(wp_unslash($_POST));
    if (!empty($res['ok'])) {
        wp_send_json_success($res);
    }
    wp_send_json_error($res, 400);
}
add_action('wp_ajax_dmx_submit_lead', 'dmx_ajax_submit_lead_handler');
add_action('wp_ajax_nopriv_dmx_submit_lead', 'dmx_ajax_submit_lead_handler');

// Lấy toàn bộ danh sách sản phẩm WooCommerce nhóm theo danh mục (fallback nếu chưa có WC)
function dmx_lead_product_groups() {
    $groups = array();
    if (function_exists('wc_get_products')) {
        $wc_prods = wc_get_products(array('status' => 'publish', 'limit' => -1, 'orderby' => 'menu_order', 'order' => 'ASC'));
        foreach ($wc_prods as $prod) {
            $sku   = trim((string) $prod->get_sku());
            $label = $sku !== '' ? ($sku . ' - ' . $prod->get_name()) : $prod->get_name();
            $terms = get_the_terms($prod->get_id(), 'product_cat');
            $cat   = ($terms && !is_wp_error($terms)) ? $terms[0]->name : 'Sản phẩm khác';
            $groups[$cat][] = array('sku' => $sku, 'value' => $label, 'label' => $label);
        }
    }
    if (empty($groups)) {
        $fallback = array(
            'TV-SS-55QLED - Smart Tivi Samsung QLED 4K 55 inch',
            'ML-DK-1HP - Máy lạnh Daikin Inverter 1 HP',
            'ML-PN-15HP - Máy lạnh Panasonic Inverter 1.5 HP',
            'TL-PN-322L - Tủ lạnh Panasonic Inverter 322 lít',
            'MG-LG-10KG - Máy giặt LG Inverter 10 kg',
            'MLN-KR-10LOI - Máy lọc nước RO Karofi 10 lõi',
            'NCKD-PL-6L2 - Nồi chiên không dầu Philips 6.2 lít',
            'NCD-SH-1L8 - Nồi cơm điện tử Sharp 1.8 lít',
            'LVS-SS-23L - Lò vi sóng Samsung 23 lít',
            'DV-LAPDAT - Dịch vụ giao hàng & lắp đặt Tận Tâm',
        );
        foreach ($fallback as $item) {
            $sku = trim(explode(' - ', $item)[0]);
            $groups['Sản phẩm nổi bật'][] = array('sku' => $sku, 'value' => $item, 'label' => $item);
        }
    }
    return $groups;
}

// 3. Shortcode [dmx_lead_form] hiển thị form chuẩn Stitch, AJAX mượt + giữ lại dữ liệu khi lỗi
add_shortcode('dmx_lead_form', function () {
    $notice = '';
    $vals = array(
        'dmx_full_name' => '',
        'dmx_phone'     => '',
        'dmx_email'     => '',
        'dmx_product'   => '',
        'dmx_payment'   => 'Tiền mặt (COD)',
        'dmx_note'      => '',
    );

    if (!empty($_GET['product'])) {
        $req_sku = strtoupper(sanitize_text_field(wp_unslash($_GET['product'])));
        foreach (dmx_lead_product_groups() as $items) {
            foreach ($items as $it) {
                if (strtoupper($it['sku']) === $req_sku || $it['value'] === $req_sku) {
                    $vals['dmx_product'] = $it['value'];
                    break 2;
                }
            }
        }
    }

    if ($_SERVER['REQUEST_METHOD'] === 'POST' && isset($_POST['dmx_lead_nonce']) && wp_verify_nonce($_POST['dmx_lead_nonce'], 'dmx_submit_lead')) {
        $post_raw = wp_unslash($_POST);
        $res = dmx_process_lead_submission($post_raw);
        if (!empty($res['bot'])) {
            $notice = '';
        } elseif (!empty($res['ok'])) {
            $lead_id = !empty($res['lead_code']) ? ' (Mã hồ sơ: <strong>' . esc_html($res['lead_code']) . '</strong>)' : '';
            $notice  = '<div class="dmx-lead-notice dmx-lead-notice--success" role="alert"><span class="material-symbols-outlined" aria-hidden="true">task_alt</span><div><strong>Đăng ký thành công!</strong> Tư vấn viên Điện Máy Xanh đã tiếp nhận thông tin của bạn trên hệ thống CRM' . $lead_id . '.</div></div>';
        } else {
            $vals['dmx_full_name'] = sanitize_text_field($post_raw['dmx_full_name'] ?? '');
            $vals['dmx_phone']     = sanitize_text_field($post_raw['dmx_phone'] ?? '');
            $vals['dmx_email']     = sanitize_email($post_raw['dmx_email'] ?? '');
            $vals['dmx_product']   = sanitize_text_field($post_raw['dmx_product'] ?? '');
            $vals['dmx_payment']   = sanitize_text_field($post_raw['dmx_payment'] ?? 'Tiền mặt (COD)');
            $vals['dmx_note']      = sanitize_textarea_field($post_raw['dmx_note'] ?? '');
            $notice = '<div class="dmx-lead-notice dmx-lead-notice--error" role="alert"><span class="material-symbols-outlined" aria-hidden="true">error</span><div>' . esc_html($res['message']) . '</div></div>';
        }
    }

    $groups   = dmx_lead_product_groups();
    $ajax_url = admin_url('admin-ajax.php');

    ob_start();
    ?>
    <div class="dmx-lead-card">
        <div class="dmx-lead-card__header">
            <div>
                <h3 class="dmx-lead-card__title">Thông Tin Đăng Ký Tư Vấn</h3>
                <p class="dmx-lead-card__subtitle">Điền thông tin để nhận cuộc gọi tư vấn, báo giá và giữ ưu đãi đặc biệt hôm nay.</p>
            </div>
            <span class="material-symbols-outlined dmx-lead-card__icon" aria-hidden="true">contact_phone</span>
        </div>

        <div class="dmx-lead-notice-slot"><?php echo $notice; ?></div>

        <form method="post" action="#lead-consultation" class="dmx-lead-form" data-ajax-url="<?php echo esc_url($ajax_url); ?>">
            <?php wp_nonce_field('dmx_submit_lead', 'dmx_lead_nonce'); ?>
            <div style="position:absolute;left:-9999px;" aria-hidden="true">
                <input type="text" name="dmx_website" tabindex="-1" autocomplete="off" aria-label="Website" />
            </div>
            <div class="dmx-lead-grid">
                <div class="dmx-lead-field">
                    <label for="dmx_full_name">Họ và tên <span class="dmx-required">*</span></label>
                    <input id="dmx_full_name" type="text" name="dmx_full_name" required maxlength="80" autocomplete="name" value="<?php echo esc_attr($vals['dmx_full_name']); ?>" placeholder="Ví dụ: Nguyễn Văn An" />
                </div>
                <div class="dmx-lead-field">
                    <label for="dmx_phone">Số điện thoại <span class="dmx-required">*</span></label>
                    <input id="dmx_phone" type="tel" name="dmx_phone" required inputmode="tel" autocomplete="tel" maxlength="16" pattern="(0|\+?84)[\s.\-\d]{8,14}" title="Nhập số điện thoại 10 số bắt đầu bằng 0 hoặc +84" value="<?php echo esc_attr($vals['dmx_phone']); ?>" placeholder="Ví dụ: 0909 123 456" />
                </div>
            </div>

            <div class="dmx-lead-field">
                <label for="dmx_email">Email</label>
                <input id="dmx_email" type="email" name="dmx_email" autocomplete="email" value="<?php echo esc_attr($vals['dmx_email']); ?>" placeholder="Ví dụ: khachhang@gmail.com" />
            </div>

            <div class="dmx-lead-field">
                <label for="dmx_product">Sản phẩm quan tâm</label>
                <select id="dmx_product" name="dmx_product">
                    <option value="">-- Chọn sản phẩm cần tư vấn --</option>
                    <?php foreach ($groups as $cat_name => $items): ?>
                        <optgroup label="<?php echo esc_attr($cat_name); ?>">
                            <?php foreach ($items as $it): ?>
                                <option value="<?php echo esc_attr($it['value']); ?>" <?php selected($vals['dmx_product'], $it['value']); ?>>
                                    <?php echo esc_html($it['label']); ?>
                                </option>
                            <?php endforeach; ?>
                        </optgroup>
                    <?php endforeach; ?>
                </select>
            </div>

            <fieldset class="dmx-lead-field" style="border:0;padding:0;margin:0;">
                <legend style="font-size:13.5px;font-weight:600;color:var(--dmx-text);margin-bottom:6px;padding:0;">Hình thức thanh toán dự kiến</legend>
                <div class="dmx-lead-radios">
                    <label class="dmx-lead-radio">
                        <input type="radio" name="dmx_payment" value="Tiền mặt (COD)" <?php checked($vals['dmx_payment'], 'Tiền mặt (COD)'); ?> />
                        <span>COD (Khi nhận)</span>
                    </label>
                    <label class="dmx-lead-radio">
                        <input type="radio" name="dmx_payment" value="Trả góp 0% (Đối tác tài chính)" <?php checked($vals['dmx_payment'], 'Trả góp 0% (Đối tác tài chính)'); ?> />
                        <span>Trả góp 0%</span>
                    </label>
                    <label class="dmx-lead-radio">
                        <input type="radio" name="dmx_payment" value="Chuyển khoản / QR" <?php checked($vals['dmx_payment'], 'Chuyển khoản / QR'); ?> />
                        <span>Chuyển khoản / Thẻ</span>
                    </label>
                </div>
            </fieldset>

            <div class="dmx-lead-field">
                <label for="dmx_note">Ghi chú (địa chỉ giao hàng, nhu cầu lắp đặt)</label>
                <textarea id="dmx_note" name="dmx_note" rows="3" maxlength="500" placeholder="Ví dụ: Giao quận 10, cần thợ lắp đặt cuối tuần..."><?php echo esc_textarea($vals['dmx_note']); ?></textarea>
            </div>

            <button type="submit" class="dmx-lead-submit">
                <span class="material-symbols-outlined dmx-lead-submit__ico" aria-hidden="true">send</span>
                <span class="dmx-lead-submit__txt">Gửi yêu cầu tư vấn</span>
            </button>

            <div class="dmx-lead-reassurance">
                <span class="material-symbols-outlined" aria-hidden="true">alarm_on</span>
                <span>Chuyên viên sẽ liên hệ lại ngay trong giờ làm việc (8:00 - 21:30).</span>
            </div>
        </form>
    </div>
    <script>
    (function () {
        document.querySelectorAll('.dmx-lead-form').forEach(function (form) {
            if (form.dataset.dmxBound) return;
            form.dataset.dmxBound = '1';
            form.addEventListener('submit', function (e) {
                var ajaxUrl = form.getAttribute('data-ajax-url');
                if (!ajaxUrl || !window.fetch) return;
                e.preventDefault();
                var card = form.closest('.dmx-lead-card');
                var slot = card ? card.querySelector('.dmx-lead-notice-slot') : null;
                var btn = form.querySelector('.dmx-lead-submit');
                var ico = btn ? btn.querySelector('.dmx-lead-submit__ico') : null;
                var txt = btn ? btn.querySelector('.dmx-lead-submit__txt') : null;
                var origTxt = txt ? txt.textContent : '';
                if (btn) { btn.disabled = true; btn.classList.add('is-loading'); }
                if (ico) { ico.textContent = 'progress_activity'; ico.classList.add('dmx-spin'); }
                if (txt) { txt.textContent = 'Đang gửi yêu cầu...'; }

                var fd = new FormData(form);
                fd.append('action', 'dmx_submit_lead');

                fetch(ajaxUrl, { method: 'POST', body: fd, credentials: 'same-origin' })
                    .then(function (r) { return r.json(); })
                    .then(function (res) {
                        var data = (res && res.data) || {};
                        if (res && res.success) {
                            var leadTag = data.lead_code ? ' (Mã hồ sơ: <strong>' + String(data.lead_code).replace(/</g, '&lt;') + '</strong>)' : '';
                            if (slot) slot.innerHTML = '<div class="dmx-lead-notice dmx-lead-notice--success" role="alert"><span class="material-symbols-outlined" aria-hidden="true">task_alt</span><div><strong>Đăng ký thành công!</strong> Tư vấn viên Điện Máy Xanh đã tiếp nhận thông tin của bạn trên hệ thống CRM' + leadTag + '.</div></div>';
                            form.reset();
                        } else {
                            var err = data.message || 'Chưa gửi được yêu cầu, vui lòng kiểm tra lại thông tin.';
                            if (slot) slot.innerHTML = '<div class="dmx-lead-notice dmx-lead-notice--error" role="alert"><span class="material-symbols-outlined" aria-hidden="true">error</span><div>' + String(err).replace(/</g, '&lt;') + '</div></div>';
                        }
                        if (slot) slot.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
                    })
                    .catch(function () {
                        if (slot) slot.innerHTML = '<div class="dmx-lead-notice dmx-lead-notice--error" role="alert"><span class="material-symbols-outlined" aria-hidden="true">error</span><div>Mất kết nối máy chủ, vui lòng thử lại hoặc gọi 1800.1061.</div></div>';
                    })
                    .finally(function () {
                        if (btn) { btn.disabled = false; btn.classList.remove('is-loading'); }
                        if (ico) { ico.textContent = 'send'; ico.classList.remove('dmx-spin'); }
                        if (txt) { txt.textContent = origTxt || 'Gửi yêu cầu tư vấn'; }
                    });
            });
        });
    })();
    </script>
    <?php
    return ob_get_clean();
});
