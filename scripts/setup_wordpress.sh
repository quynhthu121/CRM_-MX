#!/bin/bash
# Tự động cài đặt & cấu hình WordPress + WooCommerce + DMX Storefront + DMX Lead Form + Webhooks (A4.8).
# Chạy từ thư mục gốc repo (trên host):
#     docker compose -p crm-dmx-wp -f docker-compose.wordpress.yml up -d
#     bash scripts/setup_wordpress.sh
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_DIR="$(cd "$SCRIPT_DIR/.." && pwd)"
COMPOSE_FILE="$REPO_DIR/docker-compose.wordpress.yml"
PROJECT_NAME="${WP_COMPOSE_PROJECT:-crm-dmx-wp}"

# Nạp .env nếu có
if [ -f "$REPO_DIR/.env" ]; then
  set -a
  # shellcheck disable=SC1091
  source <(tr -d '\r' < "$REPO_DIR/.env")
  set +a
fi

SITE_HOST="${SITE_NAME:-dmx.localhost}"
WP_URL="${WP_URL:-http://localhost:8085}"
WP_ADMIN_USER="${WP_ADMIN_USER:-admin}"
WP_ADMIN_PASSWORD="${WP_ADMIN_PASSWORD:-admin123}"
WP_ADMIN_EMAIL="${WP_ADMIN_EMAIL:-admin.dmx@dmx.vn}"
WP_DB_USER="${WP_DB_USER:-wp_user}"
WP_DB_PASSWORD="${WP_DB_PASSWORD:-wp_password_2026}"
WP_DB_NAME="${WP_DB_NAME:-wordpress}"
DMX_WEBHOOK_SECRET="${DMX_WEBHOOK_SECRET:-}"

log() { echo -e "\n========== [DMX-WP] $* =========="; }

WP_CID="$(docker compose -p "$PROJECT_NAME" -f "$COMPOSE_FILE" ps -q wordpress)"
if [ -z "$WP_CID" ]; then
  log "Khởi động stack WordPress ($PROJECT_NAME)..."
  docker compose -p "$PROJECT_NAME" -f "$COMPOSE_FILE" up -d
  WP_CID="$(docker compose -p "$PROJECT_NAME" -f "$COMPOSE_FILE" ps -q wordpress)"
fi

wp_cli() {
  docker run --rm --network crm-dmx-net \
    --volumes-from "$WP_CID" \
    -e WORDPRESS_DB_HOST=wp-db:3306 \
    -e WORDPRESS_DB_USER="$WP_DB_USER" \
    -e WORDPRESS_DB_PASSWORD="$WP_DB_PASSWORD" \
    -e WORDPRESS_DB_NAME="$WP_DB_NAME" \
    wordpress:cli --allow-root --path=/var/www/html "$@"
}

log "1/6 Chờ MariaDB (wp-db) sẵn sàng..."
for i in $(seq 1 30); do
  if wp_cli db check >/dev/null 2>&1; then
    break
  fi
  [ "$i" -eq 30 ] && { echo "wp-db chưa sẵn sàng sau 60s"; exit 1; }
  sleep 2
done

log "2/6 Cài đặt WordPress ($WP_URL)..."
if ! wp_cli core is-installed >/dev/null 2>&1; then
  wp_cli core install \
    --url="$WP_URL" \
    --title="Điện Máy Xanh — Nhóm 12 Store" \
    --admin_user="$WP_ADMIN_USER" \
    --admin_password="$WP_ADMIN_PASSWORD" \
    --admin_email="$WP_ADMIN_EMAIL" \
    --skip-email
fi
wp_cli option update home "$WP_URL"
wp_cli option update siteurl "$WP_URL"
wp_cli option update timezone_string "Asia/Ho_Chi_Minh"
wp_cli language core install vi || true
wp_cli site switch-language vi || true
wp_cli rewrite structure '/%postname%/' --hard || true

log "3/6 Cài & kích hoạt Storefront, WooCommerce, dmx-storefront, dmx-lead-form..."
wp_cli theme is-installed storefront >/dev/null 2>&1 || wp_cli theme install storefront
wp_cli plugin is-installed woocommerce >/dev/null 2>&1 || wp_cli plugin install woocommerce
wp_cli theme activate dmx-storefront
wp_cli plugin activate woocommerce
wp_cli plugin activate dmx-lead-form
wp_cli language plugin install woocommerce vi || true

# Ép trang Giỏ hàng & Thanh toán dùng Classic Shortcode để hiển thị đầy đủ giao diện 2 cột ĐMX
wp_cli eval '
if (function_exists("wc_get_page_id")) {
    foreach (array("cart" => "[woocommerce_cart]", "checkout" => "[woocommerce_checkout]") as $slug => $sc) {
        $pid = wc_get_page_id($slug);
        if ($pid > 0) {
            wp_update_post(array("ID" => $pid, "post_content" => $sc));
        }
    }
}
'

log "4/6 Cấu hình tiền tệ VNĐ & phương thức thanh toán COD..."
wp_cli option update woocommerce_currency "VND"
wp_cli option update woocommerce_currency_pos "right"
wp_cli option update woocommerce_price_thousand_sep "."
wp_cli option update woocommerce_price_decimal_sep ","
wp_cli option update woocommerce_price_num_decimals "0"
wp_cli option update woocommerce_default_country "VN"
wp_cli eval '
if (class_exists("WC_Payment_Gateways")) {
    $gws = WC()->payment_gateways->payment_gateways();
    if (isset($gws["cod"])) {
        $gws["cod"]->update_option("enabled", "yes");
        $gws["cod"]->update_option("title", "Thanh toán khi nhận hàng (COD)");
    }
}
'

log "5/6 Import sản phẩm từ /tmp/woocommerce_dmx_products.csv & tạo trang Đăng ký tư vấn..."
wp_cli eval '
$csv = "/tmp/woocommerce_dmx_products.csv";
if (!file_exists($csv)) { echo "Không thấy $csv\n"; exit(1); }
$fh = fopen($csv, "r");
$hdr = fgetcsv($fh);
$cnt = 0;
while (($row = fgetcsv($fh)) !== false) {
    if (count($row) < count($hdr)) continue;
    $d = array_combine($hdr, $row);
    $sku = trim($d["SKU"] ?? "");
    if ($sku === "") continue;
    $pid = wc_get_product_id_by_sku($sku);
    $prod = $pid ? wc_get_product($pid) : new WC_Product_Simple();
    $prod->set_name(trim($d["Name"]));
    $prod->set_sku($sku);
    $prod->set_status((($d["Published"] ?? "1") === "1") ? "publish" : "draft");
    $prod->set_featured(($d["Is featured?"] ?? "0") === "1");
    $prod->set_catalog_visibility($d["Visibility in catalog"] ?? "visible");
    $prod->set_short_description($d["Short description"] ?? "");
    $prod->set_regular_price((string) ($d["Regular price"] ?? "0"));
    $prod->set_manage_stock(true);
    $prod->set_stock_quantity((int) ($d["Stock"] ?? 50));
    $prod->set_stock_status((($d["In stock?"] ?? "1") === "1") ? "instock" : "outofstock");
    $new_id = $prod->save();
    if (!empty($d["Meta: _dmx_cogs_vnd"])) {
        update_post_meta($new_id, "_dmx_cogs_vnd", (string) $d["Meta: _dmx_cogs_vnd"]);
    }
    $cats = array_filter(array_map("trim", explode(",", $d["Categories"] ?? "")));
    if (!empty($cats)) {
        $term_ids = array();
        foreach ($cats as $cname) {
            $term = term_exists($cname, "product_cat");
            if (!$term) { $term = wp_insert_term($cname, "product_cat"); }
            if (!is_wp_error($term)) { $term_ids[] = (int) $term["term_id"]; }
        }
        if ($term_ids) { wp_set_object_terms($new_id, $term_ids, "product_cat"); }
    }
    $cnt++;
}
fclose($fh);
echo "Đã đồng bộ $cnt sản phẩm WooCommerce.\n";
'

if ! wp_cli post list --post_type=page --name=dang-ky-tu-van --field=ID | grep -qE '^[0-9]+$'; then
  wp_cli post create --post_type=page --post_status=publish \
    --post_title="Đăng ký tư vấn" --post_name="dang-ky-tu-van" \
    --post_content="[dmx_lead_form]"
fi

log "6/6 Cấu hình DMX Lead Form & WooCommerce Webhooks -> Frappe CRM..."
wp_cli option update dmx_frappe_endpoint "http://frappe:8000/api/method/dmx_crm_custom.api_webhook.wp_lead_webhook"
wp_cli option update dmx_frappe_host "$SITE_HOST"
if [ -n "$DMX_WEBHOOK_SECRET" ]; then
  wp_cli option update dmx_webhook_secret "$DMX_WEBHOOK_SECRET"
fi

wp_cli eval '
$delivery = "http://frappe:8000/api/method/dmx_crm_custom.api_webhook.woo_order_webhook";
$secret = trim((string) get_option("dmx_webhook_secret", ""));
$store = WC_Data_Store::load("webhook");
$existing_ids = $store->get_webhooks_ids();
$by_topic = array();
foreach ($existing_ids as $wid) {
    $wh = new WC_Webhook($wid);
    if ($wh->get_delivery_url() === $delivery) {
        $by_topic[$wh->get_topic()] = $wh;
    }
}
foreach (array("order.created" => "DMX Frappe Order Created", "order.updated" => "DMX Frappe Order Updated") as $topic => $name) {
    $wh = $by_topic[$topic] ?? new WC_Webhook();
    $wh->set_name($name);
    $wh->set_user_id(1);
    $wh->set_topic($topic);
    $wh->set_delivery_url($delivery);
    $wh->set_status("active");
    $wh->set_api_version("wp_api_v3");
    if ($secret !== "") {
        $wh->set_secret($secret);
    }
    $wh->save();
    echo "Webhook [$topic] -> $delivery (ID=" . $wh->get_id() . ")\n";
}
'

log "HOÀN TẤT – Mở cửa hàng WordPress: $WP_URL"
