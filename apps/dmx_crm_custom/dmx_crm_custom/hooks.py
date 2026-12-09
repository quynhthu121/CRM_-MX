app_name = "dmx_crm_custom"
app_title = "DMX CRM Custom"
app_publisher = "Nhom CRM DMX UIT"
app_description = "Custom module va bao cao CRM cho Dien May Xanh"
app_email = "24521756@gm.uit.edu.vn"
app_license = "mit"

# Apps
# ------------------

required_apps = ["frappe", "erpnext", "crm"]

# Each item in the list will be shown as an app in the apps page
# add_to_apps_screen = [
# 	{
# 		"name": "dmx_crm_custom",
# 		"logo": "/assets/dmx_crm_custom/logo.png",
# 		"title": "DMX CRM Custom",
# 		"route": "/dmx_crm_custom",
# 		"has_permission": "dmx_crm_custom.api.permission.has_app_permission"
# 	}
# ]

# Includes in <head>
# ------------------

# include js, css files in header of desk.html
# Nhận diện Điện Máy Xanh (đồng bộ Desk) + CSS giao diện Điều phối đơn dịch vụ (scope trong .dmx-sd)
app_include_css = [
	"/assets/dmx_crm_custom/css/dmx_brand.css",
	"/assets/dmx_crm_custom/css/dmx_dispatch.css",
]
# app_include_js = "/assets/dmx_crm_custom/js/dmx_crm_custom.js"
app_include_js = "/assets/dmx_crm_custom/js/dmx_ai_copilot.js"

# include js, css files in header of web template
# Trang đăng nhập / website: màu thương hiệu Điện Máy Xanh
web_include_css = "/assets/dmx_crm_custom/css/dmx_brand.css"
# web_include_js = "/assets/dmx_crm_custom/js/dmx_crm_custom.js"

# include custom scss in every website theme (without file extension ".scss")
# website_theme_scss = "dmx_crm_custom/public/scss/website"

# include js, css files in header of web form
# webform_include_js = {"doctype": "public/js/doctype.js"}
# webform_include_css = {"doctype": "public/css/doctype.css"}

# include js in page
# page_js = {"page" : "public/js/file.js"}

# include js in doctype views
doctype_js = {
	"CRM Lead": "public/js/crm_lead_dmx.js",
	"CRM Deal": "public/js/crm_deal_dmx.js",
}
# doctype_list_js = {"doctype" : "public/js/doctype_list.js"}
# doctype_tree_js = {"doctype" : "public/js/doctype_tree.js"}
# doctype_calendar_js = {"doctype" : "public/js/doctype_calendar.js"}

# Svg Icons
# ------------------
# include app icons in desk
# app_include_icons = "dmx_crm_custom/public/icons.svg"

# Home Pages
# ----------

# application home page (will override Website Settings)
# home_page = "login"

# website user home page (by Role)
# role_home_page = {
# 	"Role": "home_page"
# }

# Generators
# ----------

# automatically create page for each record of this doctype
# website_generators = ["Web Page"]

# Jinja
# ----------

# add methods and filters to jinja environment
# jinja = {
# 	"methods": "dmx_crm_custom.utils.jinja_methods",
# 	"filters": "dmx_crm_custom.utils.jinja_filters"
# }

# Installation
# ------------

# before_install = "dmx_crm_custom.install.before_install"
# after_install = "dmx_crm_custom.install.after_install"

# Uninstallation
# ------------

# before_uninstall = "dmx_crm_custom.uninstall.before_uninstall"
# after_uninstall = "dmx_crm_custom.uninstall.after_uninstall"

# Integration Setup
# ------------------
# To set up dependencies/integrations with other apps
# Name of the app being installed is passed as an argument

# before_app_install = "dmx_crm_custom.utils.before_app_install"
# after_app_install = "dmx_crm_custom.utils.after_app_install"

# Integration Cleanup
# -------------------
# To clean up dependencies/integrations with other apps
# Name of the app being uninstalled is passed as an argument

# before_app_uninstall = "dmx_crm_custom.utils.before_app_uninstall"
# after_app_uninstall = "dmx_crm_custom.utils.after_app_uninstall"

# Build
# ------------------
# To hook into the build process

# after_build = "dmx_crm_custom.build.after_build"

# To hook into the build process of other apps
# The list of apps being built is passed as an argument

# after_app_build = "dmx_crm_custom.build.after_app_build"

# Desk Notifications
# ------------------
# See frappe.core.notifications.get_notification_config

# notification_config = "dmx_crm_custom.notifications.get_notification_config"

# Awesome Bar
# -----------
# Extra search results: list of dicts with label, description, route, index.
# route: ["List", "ToDo"], "/desk/docs/some/page", or "https://example.com"
# awesomebar_search = ["dmx_crm_custom.search.awesomebar_results"]

# Permissions
# -----------
# Permissions evaluated in scripted ways

# permission_query_conditions = {
# 	"Event": "frappe.desk.doctype.event.event.get_permission_query_conditions",
# }
#
# has_permission = {
# 	"Event": "frappe.desk.doctype.event.event.has_permission",
# }

# DocType Class
# ---------------
# Override standard doctype classes

# override_doctype_class = {
# 	"ToDo": "custom_app.overrides.CustomToDo"
# }

# Document Events
# ---------------
# Hook on document methods and events

# Phân quyền theo phạm vi: nhân viên chỉ thấy Lead/Deal được giao (xem permissions.py)
permission_query_conditions = {
	"CRM Lead": "dmx_crm_custom.permissions.lead_query",
	"CRM Deal": "dmx_crm_custom.permissions.deal_query",
}
has_permission = {
	"CRM Lead": "dmx_crm_custom.permissions.has_permission",
	"CRM Deal": "dmx_crm_custom.permissions.has_permission",
}
doc_events = {
	"Sales Invoice": {
		"on_submit": "dmx_crm_custom.api_a49.on_sales_invoice_submit",
		"on_cancel": "dmx_crm_custom.api_a49.on_sales_invoice_cancel",
	},
	"CRM Lead": {
		"after_insert": "dmx_crm_custom.automation_engine.on_doc_create",
		"on_update": "dmx_crm_custom.automation_engine.on_doc_update",
	},
	"CRM Deal": {
		"after_insert": "dmx_crm_custom.automation_engine.on_doc_create",
		"on_update": "dmx_crm_custom.automation_engine.on_doc_update",
	},
}

# Scheduled Tasks
# ---------------

scheduler_events = {
	"daily": [
		"dmx_crm_custom.api_a49.run_maintenance_reminder_job",
	],
	"hourly": [
		"dmx_crm_custom.automation_engine.run_timed_automation_rules",
	],
}

# Testing
# -------

# before_tests = "dmx_crm_custom.install.before_tests"

# Overriding Methods
# ------------------------------
#
# override_whitelisted_methods = {
# 	"frappe.desk.doctype.event.event.get_events": "dmx_crm_custom.event.get_events"
# }
#
# each overriding function accepts a `data` argument;
# generated from the base implementation of the doctype dashboard,
# along with any modifications made in other Frappe apps
# override_doctype_dashboards = {
# 	"Task": "dmx_crm_custom.task.get_dashboard_data"
# }

# exempt linked doctypes from being automatically cancelled
#
# auto_cancel_exempted_doctypes = ["Auto Repeat"]

# Ignore links to specified DocTypes when deleting documents
# -----------------------------------------------------------

# ignore_links_on_delete = ["Communication", "ToDo"]

# Request Events
# ----------------
# before_request = ["dmx_crm_custom.utils.before_request"]
# after_request = ["dmx_crm_custom.utils.after_request"]

# Job Events
# ----------
# before_job = ["dmx_crm_custom.utils.before_job"]
# after_job = ["dmx_crm_custom.utils.after_job"]

# User Data Protection
# --------------------

# user_data_fields = [
# 	{
# 		"doctype": "{doctype_1}",
# 		"filter_by": "{filter_by}",
# 		"redact_fields": ["{field_1}", "{field_2}"],
# 		"partial": 1,
# 	},
# 	{
# 		"doctype": "{doctype_2}",
# 		"filter_by": "{filter_by}",
# 		"partial": 1,
# 	},
# 	{
# 		"doctype": "{doctype_3}",
# 		"strict": False,
# 	},
# 	{
# 		"doctype": "{doctype_4}"
# 	}
# ]

# Authentication and authorization
# --------------------------------

# auth_hooks = [
# 	"dmx_crm_custom.auth.validate"
# ]

# Automatically update python controller files with type annotations for this app.
# export_python_type_annotations = True

# default_log_clearing_doctypes = {
# 	"Logging DocType Name": 30  # days to retain logs
# }

# Translation
# ------------
# List of apps whose translatable strings should be excluded from this app's translations.
# ignore_translatable_strings_from = []

