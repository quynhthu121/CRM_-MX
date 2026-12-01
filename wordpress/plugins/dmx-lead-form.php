<?php
/**
 * Plugin Name: DMX Frappe CRM Lead Form
 * Description: Biểu mẫu đăng ký tư vấn Điện Máy Xanh gửi trực tiếp dữ liệu Lead về Frappe CRM và hỗ trợ kết nối Webhook nội bộ Docker (Tiêu chí A4.8).
 * Version: 1.2.0
 * Author: Nhóm 12 - CRM Điện Máy Xanh
 */

if (!defined('ABSPATH')) {
    exit;
}

// 0. Hỗ trợ WordPress / WooCommerce Webhook gọi container nội bộ Docker (http://frappe:8000)
// Cho phép wp_safe_remote_post() gửi request tới hostname nội bộ `frappe`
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

// Tự động gắn header Host: dmx.localhost (cho mạng nội bộ Docker) và Authorization token (nếu có) cho các endpoint Frappe DMX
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
        if ($is_dmx_api && empty($args['headers']['Authorization']) && empty($args['headers']['authorization'])) {
            $api_key = trim(get_option('dmx_frappe_api_key', ''));
            $secret  = trim(get_option('dmx_frappe_api_secret', ''));
            if ($api_key !== '' && $secret !== '') {
                $args['headers']['Authorization'] = 'token ' . $api_key . ':' . $secret;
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
});

function dmx_frappe_settings_page() {
    $endpoint = get_option('dmx_frappe_endpoint', 'http://frappe:8000/api/method/dmx_crm_custom.api_webhook.wp_lead_webhook');
    $host     = get_option('dmx_frappe_host', 'dmx.localhost');
    $api_key  = get_option('dmx_frappe_api_key', '');
    $secret   = get_option('dmx_frappe_api_secret', '');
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
                        <p class="description">Mặc định chạy chung Docker: <code>http://frappe:8000/api/method/dmx_crm_custom.api_webhook.wp_lead_webhook</code> hoặc dùng link ngrok.</p>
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
            </table>
            <?php submit_button('Lưu cài đặt'); ?>
        </form>
        <hr />
        <p><strong>Cách hiển thị Form:</strong> Chèn shortcode <code>[dmx_lead_form]</code> vào bất kỳ Trang (Page) hoặc Bài viết nào.</p>
    </div>
    <?php
}

// 2. Shortcode [dmx_lead_form] hiển thị form chuẩn giao diện Stitch và gửi dữ liệu sang Frappe
add_shortcode('dmx_lead_form', function () {
    $notice = '';

    if ($_SERVER['REQUEST_METHOD'] === 'POST' && isset($_POST['dmx_lead_nonce']) && wp_verify_nonce($_POST['dmx_lead_nonce'], 'dmx_submit_lead')) {
        // Chuẩn hóa SĐT Việt Nam (chỉ giữ chữ số, +84/84 -> 0) và chống bot bằng ô ẩn dmx_website
        $phone_digits = preg_replace('/\D+/', '', (string) wp_unslash($_POST['dmx_phone'] ?? ''));
        if (strpos($phone_digits, '84') === 0 && strlen($phone_digits) === 11) {
            $phone_digits = '0' . substr($phone_digits, 2);
        }
        $is_bot        = !empty($_POST['dmx_website']);
        $phone_invalid = (strlen($phone_digits) !== 10 || $phone_digits[0] !== '0');

        $payload = array(
            'full_name'        => sanitize_text_field(wp_unslash($_POST['dmx_full_name'] ?? '')),
            'phone'            => $phone_digits,
            'email'            => sanitize_email(wp_unslash($_POST['dmx_email'] ?? '')),
            'product_interest' => sanitize_text_field(wp_unslash($_POST['dmx_product'] ?? '')),
            'payment_method'   => sanitize_text_field(wp_unslash($_POST['dmx_payment'] ?? '')),
            'note'             => sanitize_textarea_field(wp_unslash($_POST['dmx_note'] ?? '')),
            'source'           => 'Lead Form WordPress',
        );

        $endpoint = get_option('dmx_frappe_endpoint', 'http://frappe:8000/api/method/dmx_crm_custom.api_webhook.wp_lead_webhook');
        $host     = get_option('dmx_frappe_host', 'dmx.localhost');
        $api_key  = trim(get_option('dmx_frappe_api_key', ''));
        $secret   = trim(get_option('dmx_frappe_api_secret', ''));

        $headers = array(
            'Content-Type' => 'application/json; charset=utf-8',
            'Host'         => $host,
        );
        if ($api_key !== '' && $secret !== '') {
            $headers['Authorization'] = 'token ' . $api_key . ':' . $secret;
        }

        if ($is_bot) {
            $response = new WP_Error('dmx_bot', 'blocked');
        } elseif ($phone_invalid) {
            $response = new WP_Error('dmx_phone', 'Số điện thoại chưa đúng. Vui lòng nhập 10 số, bắt đầu bằng 0.');
        } else {
            $response = wp_remote_post($endpoint, array(
                'headers' => $headers,
                'body'    => wp_json_encode($payload),
                'timeout' => 15,
            ));
        }

        if (is_wp_error($response)) {
            if ($response->get_error_code() === 'dmx_bot') {
                $notice = '';
            } elseif ($response->get_error_code() === 'dmx_phone') {
                $notice = '<div class="dmx-lead-notice dmx-lead-notice--error"><span class="material-symbols-outlined">error</span><div>' . esc_html($response->get_error_message()) . '</div></div>';
            } else {
                $detail = (defined('WP_DEBUG') && WP_DEBUG) ? ' (' . esc_html($response->get_error_message()) . ')' : '';
                $notice = '<div class="dmx-lead-notice dmx-lead-notice--error"><span class="material-symbols-outlined">error</span><div>Chưa gửi được yêu cầu, vui lòng thử lại hoặc gọi 1800.1061.' . $detail . '</div></div>';
            }
        } else {
            $code = wp_remote_retrieve_response_code($response);
            $body = wp_remote_retrieve_body($response);
            if ($code >= 200 && $code < 300) {
                $decoded = json_decode($body, true);
                $lead_id = isset($decoded['message']['lead_name']) ? ' (Mã hồ sơ: <strong>' . esc_html($decoded['message']['lead_name']) . '</strong>)' : '';
                $notice  = '<div class="dmx-lead-notice dmx-lead-notice--success"><span class="material-symbols-outlined">task_alt</span><div><strong>Đăng ký thành công!</strong> Tư vấn viên Điện Máy Xanh đã tiếp nhận thông tin của bạn trên hệ thống Frappe CRM' . $lead_id . '.</div></div>';
            } else {
                $detail = (defined('WP_DEBUG') && WP_DEBUG) ? ' (HTTP ' . intval($code) . ': ' . esc_html($body) . ')' : '';
                $notice = '<div class="dmx-lead-notice dmx-lead-notice--error"><span class="material-symbols-outlined">error</span><div>Chưa gửi được yêu cầu, vui lòng kiểm tra lại thông tin hoặc gọi 1800.1061.' . $detail . '</div></div>';
            }
        }
    }

    $products = array(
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

        <?php echo $notice; ?>

        <form method="post" class="dmx-lead-form">
            <?php wp_nonce_field('dmx_submit_lead', 'dmx_lead_nonce'); ?>
            <div style="position:absolute;left:-9999px;" aria-hidden="true"><input type="text" name="dmx_website" tabindex="-1" autocomplete="off" /></div>
            <div class="dmx-lead-grid">
                <div class="dmx-lead-field">
                    <label for="dmx_full_name">Họ và tên <span class="dmx-required">*</span></label>
                    <input id="dmx_full_name" type="text" name="dmx_full_name" required maxlength="80" autocomplete="name" placeholder="Ví dụ: Nguyễn Văn An" />
                </div>
                <div class="dmx-lead-field">
                    <label for="dmx_phone">Số điện thoại <span class="dmx-required">*</span></label>
                    <input id="dmx_phone" type="tel" name="dmx_phone" required inputmode="tel" autocomplete="tel" maxlength="16" pattern="[0-9+\s.\-]{9,16}" title="Nhập số điện thoại 10 số, bắt đầu bằng 0" placeholder="Ví dụ: 0909 123 456" />
                </div>
            </div>

            <div class="dmx-lead-field">
                <label for="dmx_email">Email</label>
                <input id="dmx_email" type="email" name="dmx_email" autocomplete="email" placeholder="Ví dụ: khachhang@gmail.com" />
            </div>

            <div class="dmx-lead-field">
                <label for="dmx_product">Sản phẩm quan tâm</label>
                <select id="dmx_product" name="dmx_product">
                    <option value="">-- Chọn sản phẩm --</option>
                    <?php foreach ($products as $p): ?>
                        <option value="<?php echo esc_attr($p); ?>"><?php echo esc_html($p); ?></option>
                    <?php endforeach; ?>
                </select>
            </div>

            <div class="dmx-lead-field">
                <label>Hình thức thanh toán dự kiến</label>
                <div class="dmx-lead-radios">
                    <label class="dmx-lead-radio">
                        <input type="radio" name="dmx_payment" value="Thanh toán khi nhận hàng (COD)" checked />
                        <span>COD (Khi nhận)</span>
                    </label>
                    <label class="dmx-lead-radio">
                        <input type="radio" name="dmx_payment" value="Trả góp 0% qua công ty tài chính" />
                        <span>Trả góp 0%</span>
                    </label>
                    <label class="dmx-lead-radio">
                        <input type="radio" name="dmx_payment" value="Chuyển khoản / Thẻ tín dụng" />
                        <span>Chuyển khoản / Thẻ</span>
                    </label>
                </div>
            </div>

            <div class="dmx-lead-field">
                <label for="dmx_note">Ghi chú (địa chỉ giao hàng, nhu cầu lắp đặt)</label>
                <textarea id="dmx_note" name="dmx_note" rows="3" maxlength="500" placeholder="Ví dụ: Giao quận 10, cần thợ lắp đặt cuối tuần..."></textarea>
            </div>

            <button type="submit" class="dmx-lead-submit">
                <span class="material-symbols-outlined" aria-hidden="true">send</span>
                <span>Gửi yêu cầu tư vấn</span>
            </button>

            <div class="dmx-lead-reassurance">
                <span class="material-symbols-outlined" aria-hidden="true">alarm_on</span>
                <span>Chuyên viên sẽ liên hệ lại ngay trong giờ làm việc (8:00 - 21:30).</span>
            </div>
        </form>
    </div>
    <?php
    return ob_get_clean();
});
