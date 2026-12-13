// Copyright (c) 2026, Nhom CRM DMX UIT
// Giao diện "Điều phối đơn dịch vụ" – chuẩn hóa từ Google Stitch sang Frappe Desk Page.
// Dữ liệu thật qua dmx_crm_custom.api.* ; không có dữ liệu cứng trong giao diện.

frappe.pages["dmx-dispatch"].on_page_load = function (wrapper) {
	$(wrapper).addClass("dmx-sd-page");
	if (!document.getElementById("dmx-font-bevietnam")) {
		const fontLink = document.createElement("link");
		fontLink.id = "dmx-font-bevietnam";
		fontLink.rel = "stylesheet";
		fontLink.href = "https://fonts.googleapis.com/css2?family=Be+Vietnam+Pro:wght@400;500;600;700&display=swap";
		document.head.appendChild(fontLink);
	}
	if (!document.getElementById("dmx-dispatch-css-live")) {
		const link = document.createElement("link");
		link.id = "dmx-dispatch-css-live";
		link.rel = "stylesheet";
		link.href = "/assets/dmx_crm_custom/css/dmx_dispatch.css?v=20261213_2";
		document.head.appendChild(link);
	}
	const page = frappe.ui.make_app_page({
		parent: wrapper,
		title: "Điều phối đơn dịch vụ",
		single_column: true,
	});
	wrapper.dmx = new dmx_crm_custom.Dispatch(wrapper, page);
};

frappe.pages["dmx-dispatch"].on_page_show = function (wrapper) {
	if (wrapper.dmx) wrapper.dmx.route();
};

frappe.provide("dmx_crm_custom");

dmx_crm_custom.Dispatch = class Dispatch {
	constructor(wrapper, page) {
		this.wrapper = wrapper;
		this.page = page;
		this.$root = $('<div class="dmx-sd"></div>').appendTo(page.main);
		this.state = {
			search: "",
			store: "",
			order_status: "",
			date_range: "",
			service_type: "",
			batch_status: "",
			page_length: 20,
			start: 0,
			open: {},
			selected: null,
		};
		this.opts = null;
		this.bind();
	}

	/* ---------------------------------------------------------------- tiện ích */
	api(method, args) {
		return Promise.resolve(
			frappe.call({ method: "dmx_crm_custom.api." + method, args: args || {}, freeze: false })
		).then((r) => r.message);
	}
	callWrite(el, method, args) {
		const $btn = el && el.length ? el : null;
		if ($btn && $btn.prop("disabled")) return Promise.reject(new Error("Đang xử lý"));
		const origHtml = $btn ? $btn.html() : "";
		if ($btn) {
			$btn.prop("disabled", true).addClass("is-busy").text("Đang xử lý…");
		}
		return this.api(method, args)
			.catch((e) => {
				const msg = (e && (e.message || (e._server_messages && JSON.parse(e._server_messages)[0]))) || "Thao tác thất bại, vui lòng thử lại.";
				this.toast(msg, "red");
				throw e;
			})
			.finally(() => {
				if ($btn && $btn.closest("body").length) {
					$btn.prop("disabled", false).removeClass("is-busy").html(origHtml);
				}
			});
	}
	esc(v) { return frappe.utils.escape_html(v == null ? "" : String(v)); }
	toast(msg, indicator) { frappe.show_alert({ message: msg, indicator: indicator || "green" }, 6); }
	go(...parts) { frappe.set_route("dmx-dispatch", ...parts.filter((p) => p !== undefined && p !== null && p !== "")); }
	pad(n) { return String(n).padStart(2, "0"); }
	parse(s) {
		if (!s) return null;
		const m = String(s).match(/(\d{4})-(\d{2})-(\d{2})(?:[ T](\d{2}):(\d{2}))?/);
		return m ? new Date(+m[1], +m[2] - 1, +m[3], +(m[4] || 0), +(m[5] || 0)) : null;
	}
	fdate(s) { const d = this.parse(s); return d ? `${this.pad(d.getDate())}/${this.pad(d.getMonth() + 1)}/${d.getFullYear()}` : ""; }
	ftime(s) { const d = this.parse(s); return d ? `${this.pad(d.getHours())}:${this.pad(d.getMinutes())}` : ""; }
	fdt(s) { const d = this.parse(s); return d ? `${this.fdate(s)} · ${this.ftime(s)}` : ""; }
	fslot(a, b) { return a ? `${this.fdate(a)}, ${this.ftime(a)}${b ? " – " + this.ftime(b) : ""}` : ""; }
	rel(s) {
		const d = this.parse(s);
		if (!d) return "";
		const t = new Date(); t.setHours(0, 0, 0, 0);
		const diff = Math.round((new Date(d.getFullYear(), d.getMonth(), d.getDate()) - t) / 86400000);
		const label = diff === 0 ? "Hôm nay" : diff === 1 ? "Ngày mai" : this.fdate(s);
		return `${label}, ${this.ftime(s)}`;
	}
	toInput(s) { const d = this.parse(s) || new Date(); return `${d.getFullYear()}-${this.pad(d.getMonth() + 1)}-${this.pad(d.getDate())}T${this.pad(d.getHours())}:${this.pad(d.getMinutes())}`; }
	fromInput(v) { return v ? v.replace("T", " ") + ":00" : null; }
	money(v) { return format_currency(v || 0, "VND", 0); }
	short(v) {
		v = v || 0;
		if (v >= 1e9) return (v / 1e9).toFixed(2).replace(/\.?0+$/, "").replace(".", ",") + " tỷ";
		if (v >= 1e6) return (v / 1e6).toFixed(1).replace(/\.0$/, "").replace(".", ",") + " triệu";
		return this.money(v);
	}
	initial(name) { return (name || "?").replace(/^(Gia đình|Công ty TNHH|Công ty|Khách sạn|Chị|Anh)\s+(anh|chị)?\s*/i, "").trim().charAt(0).toUpperCase() || "K"; }
	hue(name) { let h = 0; for (const c of name || "") h = (h * 31 + c.charCodeAt(0)) % 360; return h; }
	avatar(name) { return `<span class="sd-avatar" style="background:hsl(${this.hue(name)},70%,92%);color:hsl(${this.hue(name)},55%,32%)">${this.esc(this.initial(name))}</span>`; }

	svg(key, size = 16) {
		const paths = {
			store: '<path d="M3 9l2-5h14l2 5M5 9v11h14V9M9 20v-6h6v6"/>',
			truck: '<rect x="1" y="5" width="14" height="11" rx="1"/><path d="M15 9h4l3 3v4h-7V9z"/><circle cx="6" cy="18" r="2"/><circle cx="18" cy="18" r="2"/>',
			wrench: '<path d="M14.7 6.3a1 1 0 0 0 0 1.4l1.6 1.6a1 1 0 0 0 1.4 0l3.77-3.77a6 6 0 0 1-7.94 7.94l-6.91 6.91a2.12 2.12 0 0 1-3-3l6.91-6.91a6 6 0 0 1 7.94-7.94l-3.76 3.76z"/>',
			home: '<path d="M3 10.5L12 3l9 7.5V20a1 1 0 0 1-1 1h-5v-6H9v6H4a1 1 0 0 1-1-1z"/>',
			box: '<path d="M21 16V8a2 2 0 0 0-1-1.73l-7-4a2 2 0 0 0-2 0l-7 4A2 2 0 0 0 3 8v8a2 2 0 0 0 1 1.73l7 4a2 2 0 0 0 2 0l7-4A2 2 0 0 0 21 16z"/><polyline points="3.27 6.96 12 12.01 20.73 6.96"/><line x1="12" y1="22.08" x2="12" y2="12"/>',
			phone: '<path d="M22 16.92v3a2 2 0 0 1-2.18 2 19.79 19.79 0 0 1-8.63-3.07 19.5 19.5 0 0 1-6-6 19.79 19.79 0 0 1-3.07-8.67A2 2 0 0 1 4.11 2h3a2 2 0 0 1 2 1.72c.13.96.36 1.9.7 2.81a2 2 0 0 1-.45 2.11L8.09 9.91a16 16 0 0 0 6 6l1.27-1.27a2 2 0 0 1 2.11-.45c.91.34 1.85.57 2.81.7A2 2 0 0 1 22 16.92z"/>',
			search: '<circle cx="11" cy="11" r="8"/><line x1="21" y1="21" x2="16.65" y2="16.65"/>',
			refresh: '<polyline points="23 4 23 10 17 10"/><path d="M20.49 15a9 9 0 1 1-2.12-9.36L23 10"/>',
			save: '<path d="M19 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h11l5 5v11a2 2 0 0 1-2 2z"/><polyline points="17 21 17 13 7 13 7 21"/><polyline points="7 3 7 8 15 8"/>',
			alert: '<path d="M10.29 3.86L1.82 18a2 2 0 0 0 1.71 3h16.94a2 2 0 0 0 1.71-3L13.71 3.86a2 2 0 0 0-3.42 0z"/><line x1="12" y1="9" x2="12" y2="13"/><line x1="12" y1="17" x2="12.01" y2="17"/>',
			check: '<polyline points="20 6 9 17 4 12"/>',
			clock: '<circle cx="12" cy="12" r="10"/><polyline points="12 6 12 12 16 14"/>',
			print: '<polyline points="6 9 6 2 18 2 18 9"/><path d="M6 18H4a2 2 0 0 1-2-2v-5a2 2 0 0 1 2-2h16a2 2 0 0 1 2 2v5a2 2 0 0 1-2 2h-2"/><rect x="6" y="14" width="12" height="8"/>',
			code: '<polyline points="16 18 22 12 16 6"/><polyline points="8 6 2 12 8 18"/>',
			close: '<line x1="18" y1="6" x2="6" y2="18"/><line x1="6" y1="6" x2="18" y2="18"/>',
			trash: '<polyline points="3 6 5 6 21 6"/><path d="M19 6l-1 14a2 2 0 0 1-2 2H8a2 2 0 0 1-2-2L5 6"/><path d="M10 11v6"/><path d="M14 11v6"/><path d="M9 6V4a1 1 0 0 1 1-1h4a1 1 0 0 1 1 1v2"/>',
			bell: '<path d="M18 8A6 6 0 0 0 6 8c0 7-3 9-3 9h18s-3-2-3-9"/><path d="M13.73 21a2 2 0 0 1-3.46 0"/>',
			monitor: '<rect x="2" y="3" width="20" height="14" rx="2" ry="2"/><line x1="8" y1="21" x2="16" y2="21"/><line x1="12" y1="17" x2="12" y2="21"/>',
			file_check: '<path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><polyline points="14 2 14 8 20 8"/><path d="M9 15l2 2 4-4"/>',
			check_circle: '<path d="M22 11.08V12a10 10 0 1 1-5.93-9.14"/><polyline points="22 4 12 14.01 9 11.01"/>',
			chevron_right: '<polyline points="9 18 15 12 9 6"/>',
		};
		const d = paths[key] || paths.box;
		return `<svg width="${size}" height="${size}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${d}</svg>`;
	}

	icon(type) {
		const map = {
			"Nhận tại cửa hàng": "store",
			"Chỉ giao tận nơi": "truck",
			"Giao kèm lắp": "wrench",
			"Chỉ dịch vụ tại nhà": "home",
		};
		return this.svg(map[type] || "box", 18);
	}
	badge(status) {
		const m = {
			"Hoàn tất": "green", "Hoàn thành": "green", "Có hàng": "green", "Sẵn sàng để nhận": "green",
			"CSKH đã tiếp nhận": "blue", "Đã chăm sóc xong": "green", "Có yêu cầu hỗ trợ": "red",
			"Chờ CSKH tiếp nhận": "amber", "Chờ khách đến nhận": "blue",
			"Kỹ thuật hết khung giờ": "red", "Đã đóng": "gray", "Đã đóng yêu cầu": "gray",
			"Chờ chốt lịch": "amber", "Đang điều phối": "amber", "Đang xử lý": "amber", "Đang chuẩn bị": "amber",
			"Chờ chuẩn bị hàng": "amber", "Chờ đối soát": "blue", "Đã chốt lịch": "blue",
			"Đã chốt lịch · Chờ phân công": "blue", "Đã phân công": "blue", "Chờ điều phối": "blue",
		};
		return `<span class="sd-badge sd-${m[status] || "gray"}"><i></i>${this.esc(status)}</span>`;
	}
	dot(level, text) {
		const ico = level === "danger" ? this.svg("alert", 14) : "";
		return `<span class="sd-todo sd-todo-${level || "info"}">${ico}<span>${this.esc(text)}</span></span>`;
	}
	loading() { this.$root.html('<div class="sd-loading">Đang tải dữ liệu…</div>'); }
	fail(e) { this.$root.html(`<div class="sd-empty">Không tải được dữ liệu. ${this.esc((e && e.message) || "")}</div>`); }

	crumbs(parts, actions) {
		const c = parts.map((p, i) => (i === parts.length - 1 ? `<b>${this.esc(p.t)}</b>` : `<a role="button" tabindex="0" data-act="go" data-v="${p.v || ""}" data-n="${p.n || ""}">${this.esc(p.t)}</a>`)).join('<span class="sd-sl">/</span>');
		return `<div class="sd-subhead"><div class="sd-crumbs">${c}</div><div class="sd-actions">${actions || ""}</div></div>`;
	}
	tabs(active, pillsHtml, searchHtml, primaryBtnHtml) {
		const bolt = `<svg width="20" height="20" viewBox="0 0 24 24" fill="currentColor"><path d="M13 2L4 14h7l-1 8 9-12h-7l1-8z"/></svg>`;
		return `<div class="sd-topbar">
			<div class="sd-topbar-row1">
				<div class="sd-brand">
					<span class="sd-brand-ico">${bolt}</span>
					<h1 class="sd-brand-title">Điều phối ĐMX</h1>
				</div>
				<div class="sd-kpi-pills">${pillsHtml || ""}</div>
				<div class="sd-topbar-tools">
					${searchHtml || ""}
					${primaryBtnHtml !== undefined ? primaryBtnHtml : `<button class="sd-btn sd-btn-y" data-act="new_order">+ Tạo đơn</button>`}
				</div>
			</div>
			<div class="sd-nav-bar">
				<div class="sd-tabs" role="tablist">
					<a role="tab" tabindex="0" data-act="go" data-v="overview" class="${active === "overview" ? "on" : ""}">Tổng quan CRM</a>
					<a role="tab" tabindex="0" data-act="go" data-v="" class="${active === "list" ? "on" : ""}">Danh sách điều phối</a>
					<a role="tab" tabindex="0" data-act="go" data-v="social" class="${active === "social" ? "on" : ""}">Tương tác MXH</a>
					<a role="tab" tabindex="0" data-act="go" data-v="automation" class="${active === "automation" ? "on" : ""}">Quy tắc tự động</a>
					<a role="tab" tabindex="0" data-act="go" data-v="appliances" class="${active === "appliances" ? "on" : ""}">Thiết bị &amp; Bảo dưỡng</a>
					<a role="tab" tabindex="0" data-act="go" data-v="ai_agent" class="${active === "ai_agent" ? "on" : ""}">AI Agent</a>
				</div>
			</div>
		</div>`;
	}

	autoResizeAreas() {
		this.$root.find("textarea.sd-input").each((_, ta) => {
			ta.style.height = "auto";
			ta.style.height = Math.max(66, Math.min(220, ta.scrollHeight + 4)) + "px";
		});
	}

	/* ---------------------------------------------------------------- định tuyến */
	bind() {
		const me = this;
		this.$root.on("click", "[data-act]", function (e) {
			const el = $(this);
			const act = el.data("act");
			e.stopPropagation();
			if (act === "noop") return;
			if (me.acts[act]) { e.preventDefault(); me.acts[act].call(me, el, e); }
		});
		this.$root.on("keydown", "[data-act]", function (e) {
			if (e.key === "Enter" || e.key === " ") {
				const el = $(this);
				if (el.is("a, span, div, tr")) {
					e.preventDefault();
					el.trigger("click");
				}
			}
		});
		this.$root.on("input change", "[data-live]", function () { me.live && me.live($(this)); });
		this.$root.on("input", "textarea.sd-input", function () {
			this.style.height = "auto";
			this.style.height = Math.max(66, Math.min(220, this.scrollHeight + 4)) + "px";
		});
	}
	route() {
		const r = frappe.get_route();
		const view = r[1] || "list", name = r[2], idx = r[3];
		this.page.clear_primary_action();
		this.page.clear_secondary_action && this.page.clear_secondary_action();
		this.live = null;
		const views = {
			list: () => this.vList(), overview: () => this.vOverview(), order: () => this.vOrder(name),
			reschedule: () => this.vReschedule(name, idx), assign: () => this.vAssign(name, idx),
			handover: () => this.vHandover(name, idx), reconcile: () => this.vReconcile(name),
			aftersales: () => this.vAfterSales(name), survey: () => this.vSurvey(name, idx),
			social: () => this.vSocial(), automation: () => this.vAutomation(name), appliances: () => this.vAppliances(), ai_agent: () => this.vAIAgent(),
		};
		const titles = {
			list: "Điều phối đơn dịch vụ",
			overview: "Tổng quan CRM & Điều phối",
			order: name ? `Chi tiết đơn #${name}` : "Chi tiết đơn điều phối",
			reschedule: "Đề xuất lịch mới",
			assign: "Phân công thực hiện",
			handover: "Bàn giao tại quầy",
			reconcile: "Đối soát & Hoàn thành đơn",
			aftersales: "Chăm sóc sau bán (CSKH)",
			survey: "Khảo sát hiện trường",
			social: "Tương tác Mạng xã hội",
			automation: "Quy tắc Tự động hóa",
			appliances: "Thiết bị & Bảo dưỡng KH",
			ai_agent: "Nhân viên ảo AI Agent",
		};
		this.page.set_title(titles[view] || "Điều phối đơn dịch vụ");
		(views[view] || views.list)();
	}

	/* ---------------------------------------------------------------- hành động (event delegation) */
	get acts() {
		return {
			go: (el) => this.go(el.data("v"), el.data("n"), el.data("i")),
			refresh: () => this.route(),
			filter_open: () => { this.state.order_status = "Đang mở"; this.state.start = 0; this.go(""); },
			clear_filters: () => {
				Object.assign(this.state, { search: "", store: "", order_status: "", date_range: "", service_type: "", batch_status: "", start: 0 });
				this.vList();
			},
			toggle: (el) => { const n = el.data("n"); this.state.open[n] = !this.state.open[n]; this.renderRows(); },
			select: (el) => { this.state.selected = el.data("n"); this.renderRows(); this.renderDrawer(); },
			toggle_card: (el) => el.closest(".sd-bcard").toggleClass("open"),
			copy: (el) => { frappe.utils.copy_to_clipboard(el.data("v")); this.toast("Đã sao chép mã " + el.data("v")); },
			print: () => { this.autoResizeAreas(); window.print(); },
			page_len: (el) => { this.state.page_length = +el.data("v"); this.state.start = 0; this.loadRows(); },
			page_go: (el) => { this.state.start = +el.data("v"); this.loadRows(); },
			new_order: () => this.newOrder(),
			pick_slot: (el) => this.pickSlot(el),
			send_slot: (el) => this.sendSlot(el),
			resp: (el) => this.respond(el.data("r"), el),
			repropose_slot: () => this.reproposeSlot(),
			refuse_save: (el) => this.respond("refuse", el),
			save_assign: (el) => this.saveAssign(el),
			reset_assign: () => this.route(),
			ready: (el) => this.confirmReady(el),
			save_handover: (el) => this.saveHandover(el),
			complete_batch: (el) => this.completeBatch(el.data("n"), el.data("i"), el),
			complete_order: (el) => this.completeOrder(el),
			accept_as: (el) => this.acceptAfterSales(el),
			save_contact: (el) => this.saveContact(el),
			survey_add: () => this.surveyAddRow(),
			survey_del: (el) => el.closest("tr").remove(),
			save_survey: (el) => this.saveSurvey(el),
			block: (el) => this.reportBlocked(el.data("n"), el.data("i")),
			pick_batch: (el) => this.go("reschedule", el.data("n"), el.data("i")),
			social_select: (el) => { this._socSel = el.data("n"); this.renderSocial(); },
			social_status: (el) => this.updateSocialStatus(el.data("n"), el.data("s"), el),
			social_new: () => this.newSocialModal(),
			rule_select: (el) => { this._ruleSel = el.data("n"); this.renderAutomationDetail(); },
			rule_toggle: (el) => this.toggleRule(el.data("n"), +el.data("en"), el),
			rule_new: () => this.newRuleModal(),
			rule_modal_close: () => this.closeModal(),
			rule_modal_toggle: (el) => {
				const on = !el.hasClass("is-on");
				el.toggleClass("is-on", on).attr("aria-checked", on ? "true" : "false").data("enabled", on ? 1 : 0);
			},
			rule_modal_add_act: () => this.addRuleModalActionRow(),
			rule_modal_del_act: (el) => {
				const $tb = el.closest("tbody");
				if ($tb.find("tr").length <= 1) return this.toast("Cần tối thiểu 1 hành động", "orange");
				el.closest("tr").remove();
			},
			rule_modal_save: (el) => this.saveRuleModal(el),
			app_sync: (el) => this.syncAppliances(el),
			app_scan: (el) => this.scanAppliances(el),
			app_new: () => this.newApplianceModal(),
			ai_run_copilot: (el) => this.runAICopilot(0, el),
			ai_apply_copilot: (el) => this.runAICopilot(1, el),
			ai_run_auditor: (el) => this.runAIAuditor(el),
			ai_view_log: (el) => this.viewAILog(el.data("n")),
		};
	}

	/* ================================================================ 1. TỔNG QUAN CRM */
	vOverview() {
		this.loading();
		this.page.set_primary_action("Tạo đơn", () => this.newOrder(), "add");
		this.page.set_secondary_action("Làm mới", () => this.route(), "refresh");
		this.api("get_crm_overview").then((d) => {
			const max = Math.max(1, ...d.stages.map((s) => s.total));
			const pct = Math.min(100, d.revenue_percent);
			const disp = d.dispatch;
			const pctStr = String(d.revenue_percent).replace(".", ",");
			const donutColors = ["#0066B3", "#16A34A", "#F59E0B", "#8B5CF6", "#DC2626", "#64748B"];
			const leadTotal = Math.max(1, d.leads_total || 0);
			let acc = 0;
			const segs = (d.leads_by_status || []).map((x, idx) => {
				const p = (x.total / leadTotal) * 100;
				const dash = `${p.toFixed(2)} ${(100 - p).toFixed(2)}`;
				const offset = (25 - acc).toFixed(2);
				acc += p;
				return { ...x, p: Math.round(p), color: donutColors[idx % donutColors.length], dash, offset };
			});
			const pills = `<span class="sd-kpi-pill is-blue">Đang mở <b>${disp.open || 0}</b></span>
				<span class="sd-kpi-pill is-red">Trễ / Vướng <b>${disp.blocked || 0}</b></span>
				<span class="sd-kpi-pill is-green">Đã xong <b>${disp.done || 0}</b></span>`;
			this.$root.html(`
				${this.tabs("overview", pills, `<span class="sd-kpi-pill is-blue">Năm ${d.year}</span>`)}
				<div class="sd-workspace">
				<div class="sd-kpis sd-kpis-5">
					<div class="sd-kpi">
						<div class="sd-kpi-top"><span>Tổng Lead</span><span class="sd-kpi-ico">${this.svg("user", 15)}</span></div>
						<div class="sd-kpi-bot"><b>${d.leads_total}</b><span class="sd-kpi-tag">${d.leads_by_status.length} trạng thái</span></div>
					</div>
					<div class="sd-kpi">
						<div class="sd-kpi-top"><span>Tổng Deal</span><span class="sd-kpi-ico">${this.svg("box", 15)}</span></div>
						<div class="sd-kpi-bot"><b>${d.deals_total}</b><span class="sd-kpi-tag">${d.deals_won} hoàn tất</span></div>
					</div>
					<div class="sd-kpi">
						<div class="sd-kpi-top"><span>Báo giá / Đơn bán</span><span class="sd-kpi-ico">${this.svg("check", 15)}</span></div>
						<div class="sd-kpi-bot"><b>${d.quotations} / ${d.sales_orders}</b><span class="sd-kpi-tag">Năm ${d.year}</span></div>
					</div>
					<div class="sd-kpi sd-kpi-accent" role="button" tabindex="0" data-act="filter_open" title="Xem đơn đang mở">
						<div class="sd-kpi-top"><span>Đơn đang mở</span><span class="sd-kpi-ico">${this.svg("clock", 15)}</span></div>
						<div class="sd-kpi-bot"><b>${disp.open}</b><span class="sd-kpi-tag">${disp.blocked} vướng →</span></div>
					</div>
					<div class="sd-kpi">
						<div class="sd-kpi-top"><span>Doanh thu ${d.year}</span><span class="sd-kpi-ico">${this.svg("store", 15)}</span></div>
						<div class="sd-kpi-bot"><b>${this.short(d.revenue)}</b><span class="sd-kpi-tag">${pctStr}%</span></div>
					</div>
				</div>
				<div class="sd-grid-6040">
					<div class="sd-card">
						<h3>Deal theo giai đoạn</h3>
						${d.stages.map((s) => `<div class="sd-bar"><div class="sd-bar-l">${this.esc(s.status)}</div>
							<div class="sd-bar-t"><div class="sd-bar-f sd-stage-${this.stageKey(s.status)}" style="width:${(s.total / max) * 100}%"></div></div>
							<div class="sd-bar-v"><b>${s.total}</b><small>${this.short(s.value)}</small></div></div>`).join("")}
					</div>
					<div class="sd-card">
						<h3>Trạng thái Lead</h3>
						<div class="sd-donut-wrap">
							<svg width="132" height="132" viewBox="0 0 42 42" style="flex:none">
								<circle cx="21" cy="21" r="15.915" fill="transparent" stroke="#F1F5F9" stroke-width="5"></circle>
								${segs.map((g) => `<circle cx="21" cy="21" r="15.915" fill="transparent" stroke="${g.color}" stroke-width="5" stroke-dasharray="${g.dash}" stroke-dashoffset="${g.offset}"></circle>`).join("")}
								<text x="21" y="20" text-anchor="middle" font-size="7.5" font-weight="700" fill="#0F172A">${d.leads_total}</text>
								<text x="21" y="26.5" text-anchor="middle" font-size="3.6" fill="#627188">LEAD</text>
							</svg>
							<div class="sd-donut-legend">
								${segs.map((g) => `<div class="sd-donut-item"><span><span class="sd-donut-dot" style="display:inline-block;background:${g.color};margin-right:6px"></span>${this.esc(g.status)}</span><b>${g.p}% <span class="sd-muted">(${g.total})</span></b></div>`).join("") || '<span class="sd-muted">Chưa có Lead</span>'}
							</div>
						</div>
					</div>
				</div>
				<div class="sd-grid2">
					<div class="sd-card">
						<h3>Doanh thu ${d.year} so với chỉ tiêu</h3>
						<div class="sd-rev"><b>${this.money(d.revenue)}</b><span>/ ${this.money(d.target)}</span></div>
						<div class="sd-progress"><div style="width:${pct}%"></div></div>
						<div class="sd-muted">Đạt ${pctStr}% chỉ tiêu · Nguồn: ${this.esc(d.revenue_source)}</div>
					</div>
					<div class="sd-card">
						<h3>Theo nhân viên phụ trách</h3>
						<table class="sd-mini"><thead><tr><th>Nhân viên</th><th class="r">Deal</th><th class="r">Hoàn tất</th><th class="r">Thất bại</th></tr></thead><tbody>
						${d.owners.map((o) => `<tr><td><div class="sd-mini-user">${this.avatar(o.name)}<span>${this.esc(o.name)}</span></div></td><td class="r">${o.total}</td><td class="r">${o.won}</td><td class="r">${o.lost}</td></tr>`).join("") || '<tr><td colspan="4" class="sd-muted">Chưa có Deal</td></tr>'}
						</tbody></table>
					</div>
				</div></div>`);
		}).catch((e) => this.fail(e));
	}
	stageKey(s) { return { "Tiếp nhận nhu cầu": "1", "Tư vấn sản phẩm": "2", "Gửi báo giá": "3", "Chốt đơn & Giao lắp": "4", "Hoàn tất": "5", "Thất bại": "6" }[s] || "1"; }

	/* ================================================================ 2. DANH SÁCH */
	vList() {
		this.page.set_primary_action("Tạo đơn", () => this.newOrder(), "add");
		this.page.set_secondary_action("Làm mới", () => this.route(), "refresh");
		this.api("get_filter_options").then((o) => {
			this.opts = o;
			const st_num = o.stats || {};
			const st = this.state;
			const kpis = `<span class="sd-kpi-pill is-blue">Đang mở <b>${st_num.open || 0}</b></span>
				<span class="sd-kpi-pill is-red">Trễ / Vướng <b>${st_num.blocked || 0}</b></span>
				<span class="sd-kpi-pill is-green">Đã xong <b>${st_num.done || 0}</b></span>`;
			const searchBox = `<div class="sd-search-wrap">
				<span class="sd-search-ico">${this.svg("search", 15)}</span>
				<input class="sd-input sd-search" data-live="search" placeholder="Tìm mã đơn, tên khách hoặc SĐT…" value="${this.esc(st.search)}">
			</div>`;
			const sel = (name, label, list, cur) => `<select data-live="${name}" class="sd-select">
				<option value="">${label}</option>${list.map((x) => `<option ${cur === x ? "selected" : ""}>${this.esc(x)}</option>`).join("")}</select>`;
			this.$root.html(`
				${this.tabs("list", kpis, searchBox)}
				<div class="sd-workspace">
				<div class="sd-filters">
					${sel("order_status", "Trạng thái đơn", o.order_statuses || [], st.order_status)}
					${sel("store", "Cửa hàng", o.stores, st.store)}
					${sel("date_range", "Ngày hẹn", ["Hôm nay", "Quá hạn", "7 ngày tới"], st.date_range)}
					${sel("service_type", "Hình thức", o.service_types, st.service_type)}
					${sel("batch_status", "Trạng thái đợt", o.batch_statuses, st.batch_status)}
					<button class="sd-btn" data-act="clear_filters" title="Xóa toàn bộ bộ lọc">Xóa lọc</button>
					<span class="sd-count" style="margin-left:auto"></span>
				</div>
				<div class="sd-split">
					<div class="sd-table-col">
						<div class="sd-tablewrap"><table class="sd-table"><thead><tr>
							<th>Mã đơn</th><th>Khách hàng</th><th>Cửa hàng</th><th>Lịch hẹn</th><th>Trạng thái</th><th>Thao tác</th>
						</tr></thead><tbody class="sd-rows"></tbody></table></div>
						<div class="sd-pager"></div>
					</div>
					<aside class="sd-drawer"><div class="sd-muted">Chọn một đơn để xem chi tiết</div></aside>
				</div></div>`);
			let t;
			this.live = (el) => {
				this.state[el.data("live")] = el.val();
				this.state.start = 0;
				clearTimeout(t);
				t = setTimeout(() => this.loadRows(), el.is("input") ? 350 : 0);
			};
			this.loadRows(true);
		}).catch((e) => this.fail(e));
	}
	loadRows(first) {
		const st = this.state;
		this.api("get_orders", {
			search: st.search, store: st.store, order_status: st.order_status, date_range: st.date_range,
			service_type: st.service_type, batch_status: st.batch_status, page_length: st.page_length, start: st.start,
		}).then((r) => {
			this.rows = r.rows; this.total = r.total;
			if (!st.selected || !r.rows.some((x) => x.name === st.selected)) {
				const hot = r.rows.find((x) => x.todo_level === "danger") || r.rows.find((x) => x.status !== "Hoàn thành") || r.rows[0];
				st.selected = hot ? hot.name : null;
			}
			this.$root.find(".sd-count").html(`<span>Hiển thị <b>${r.rows.length}</b> / <b>${r.total}</b> đơn điều phối</span>`);
			this.renderRows();
			this.renderDrawer();
			const pages = [20, 50, 100].map((n) => `<a role="button" tabindex="0" data-act="page_len" data-v="${n}" class="${st.page_length === n ? "on" : ""}">${n}</a>`).join("");
			const prev = st.start > 0 ? `<a role="button" tabindex="0" data-act="page_go" data-v="${Math.max(0, st.start - st.page_length)}">‹ Trước</a>` : "";
			const next = st.start + st.page_length < r.total ? `<a role="button" tabindex="0" data-act="page_go" data-v="${st.start + st.page_length}">Sau ›</a>` : "";
			this.$root.find(".sd-pager").html(`<div><span class="sd-muted">Hiển thị:</span> ${pages}</div><div class="sd-muted">${prev} ${r.total ? st.start + 1 : 0}–${Math.min(r.total, st.start + st.page_length)} / ${r.total} ${next}</div>`);
		}).catch((e) => {
			this.$root.find(".sd-rows").html(`<tr><td colspan="8" class="sd-empty">Không tải được danh sách: ${this.esc((e && e.message) || "")}</td></tr>`);
		});
	}
	renderRows() {
		const html = (this.rows || []).map((o) => {
			const sel = this.state.selected === o.name;
			return `<tr class="sd-row ${sel ? "open" : ""}" role="button" tabindex="0" data-act="select" data-n="${o.name}">
				<td class="sd-code"><a role="button" tabindex="0" data-act="go" data-v="order" data-n="${o.name}">#${this.esc(o.order_code)}</a><small>${o.done_count}/${o.total_count} đợt</small></td>
				<td><div class="sd-cust">${this.avatar(o.customer_name)}<div><b>${this.esc(o.customer_name)}</b><small>${this.esc(o.phone)}</small></div></div></td>
				<td>${this.esc(o.store)}</td>
				<td class="sd-nowrap">${o.nearest_at ? this.rel(o.nearest_at) : '<span class="sd-muted">Chưa chốt</span>'}</td>
				<td>${this.badge(o.status)}<div style="margin-top:3px">${this.dot(o.todo_level, o.todo_text)}</div></td>
				<td><button class="sd-btn" data-act="go" data-v="order" data-n="${o.name}">Chi tiết</button></td></tr>`;
		}).join("");
		this.$root.find(".sd-rows").html(html || '<tr><td colspan="6" class="sd-empty">Không có đơn điều phối nào khớp bộ lọc.</td></tr>');
	}
	renderDrawer() {
		const $d = this.$root.find(".sd-drawer");
		const o = (this.rows || []).find((x) => x.name === this.state.selected);
		if (!o) return $d.html('<div class="sd-empty" style="padding:24px">Chưa chọn đơn điều phối.</div>');
		const stepIdx = { "Chờ điều phối": 0, "Đang xử lý": 1, "Đã chốt lịch": 2, "Chờ đối soát": 3, "Hoàn thành": 4, "Đã đóng": 4 }[o.status] ?? 1;
		const steps = ["Tiếp nhận", "Chốt lịch", "Phân công", "Nghiệm thu"];
		$d.html(`
			<div class="sd-drawer-head">
				<div><div class="sd-drawer-code">#${this.esc(o.order_code)}</div><div style="margin-top:4px">${this.badge(o.status)}</div></div>
				<div class="sd-drawer-metric">${o.done_count}/${o.total_count} đợt<small>${this.esc(o.service_type || "Điều phối")}</small></div>
			</div>
			<div class="sd-drawer-box">
				<div><b>${this.esc(o.customer_name)}</b> · <a class="sd-phone" data-act="noop" href="tel:${this.esc(o.phone)}">${this.esc(o.phone)}</a></div>
				<div class="sd-muted" style="margin-top:4px">${this.esc(o.store)}${o.address ? " · " + this.esc(o.address) : ""}</div>
				<div class="sd-muted" style="margin-top:4px">${this.dot(o.todo_level, o.todo_text)}</div>
			</div>
			<div class="sd-stepper">
				${steps.map((s, i) => `<div class="sd-step ${i < stepIdx ? "is-done" : i === stepIdx ? "is-cur" : ""}">
					<div class="sd-step-dot">${i < stepIdx ? "✓" : i + 1}</div><span>${s}</span></div>`).join("")}
			</div>
			<h3 style="margin-bottom:8px">Các đợt phục vụ (${o.batches.length})</h3>
			${o.batches.map((b) => `<div class="sd-drawer-batch ${b.batch_status === "Kỹ thuật hết khung giờ" ? "bad" : ""}">
				<div class="sd-drawer-batch-top"><b>Đợt ${String(b.idx).padStart(2, "0")} · ${this.esc(b.batch_type)}</b>${this.badge(b.batch_status)}</div>
				<div class="sd-muted">${this.esc(b.items_desc)}</div>
				<div class="sd-muted" style="margin-top:3px">Lịch: ${b.confirmed_at ? this.fslot(b.confirmed_at, b.confirmed_end) : this.fslot(b.requested_at) || "Chưa chốt"}</div>
				<div class="sd-muted">Phụ trách: <b>${this.esc(b.assignee || b.next_owner || b.department || "Chưa gán")}</b></div>
				<div class="sd-btns">${this.batchActions(o, b)}</div>
			</div>`).join("")}
			<div class="sd-drawer-foot">
				<button class="sd-btn sd-btn-p" data-act="go" data-v="order" data-n="${o.name}">Mở chi tiết</button>
				${o.status === "Chờ đối soát"
					? `<button class="sd-btn sd-btn-g" data-act="go" data-v="reconcile" data-n="${o.name}">Đối soát</button>`
					: `<a class="sd-btn" data-act="noop" href="tel:${this.esc(o.phone)}">Gọi khách</a>`}
			</div>`);
	}
	batchTable(o) {
		return `<div class="sd-sub"><div class="sd-sub-h">${this.svg("box", 15)}<span>Chi tiết các đợt phục vụ đơn #${this.esc(o.order_code)}</span></div>
			<table class="sd-table sd-inner"><thead><tr><th>Đợt</th><th>Hình thức &amp; Thiết bị</th><th>Lịch khách yêu cầu</th><th>Lịch đã xác nhận</th><th>Bộ phận phụ trách</th><th>Trạng thái đợt</th><th>Thao tác</th></tr></thead><tbody>
			${o.batches.map((b) => `<tr class="${b.batch_status === "Kỹ thuật hết khung giờ" ? "sd-bad" : ""}">
				<td class="sd-nowrap"><b>Đợt ${String(b.idx).padStart(2, "0")}</b></td>
				<td><span class="sd-ico">${this.icon(b.batch_type)}</span> ${this.esc(b.batch_type)} <small>(${this.esc(b.items_desc)})</small></td>
				<td class="sd-nowrap">${this.fslot(b.requested_at) || "—"}</td>
				<td>${b.confirmed_at ? this.fslot(b.confirmed_at, b.confirmed_end) : `<span class="sd-red">Chưa chốt lịch${b.blocker_reason ? " (" + this.esc(b.blocker_reason) + ")" : ""}</span>`}</td>
				<td>${this.esc(b.assignee || b.department || "—")}</td>
				<td>${this.badge(b.batch_status)}</td>
				<td class="sd-nowrap">${this.batchActions(o, b)}</td></tr>`).join("")}
			</tbody></table></div>`;
	}
	batchActions(o, b) {
		const a = (act, v, label, primary) => `<button class="sd-btn ${primary ? "sd-btn-p" : ""}" data-act="go" data-v="${v}" data-n="${o.name}" data-i="${b.idx}">${label}</button>`;
		const s = b.batch_status, out = [];
		if (s === "Kỹ thuật hết khung giờ" || s === "Chờ chốt lịch") out.push(a("go", "reschedule", "Đổi lịch hẹn", true), `<a class="sd-btn" data-act="noop" href="tel:${this.esc(o.phone)}">Gọi khách</a>`);
		else if (b.batch_type === "Nhận tại cửa hàng" && ["Chờ chuẩn bị hàng", "Đang chuẩn bị", "Sẵn sàng để nhận"].includes(s)) out.push(a("go", "handover", "Theo dõi nhận hàng", true));
		else if (["Đã chốt lịch · Chờ phân công", "Đã phân công", "Đang điều phối"].includes(s)) out.push(a("go", "assign", s === "Đã phân công" ? "Xem phân công" : "Gán nhân sự", s !== "Đã phân công"));
		else out.push(a("go", "order", "Xem"));
		return out.join(" ");
	}

	/* ---------------------------------------------------------------- Tạo đơn mới */
	newOrder() {
		const stores = (this.opts && this.opts.stores) || ["ĐMX 3 Tháng 2, Q.10", "ĐMX Cộng Hòa, Tân Bình", "ĐMX Lý Thường Kiệt"];
		const d = new frappe.ui.Dialog({
			title: "Tạo đơn điều phối mới",
			fields: [
				{ fieldname: "customer_name", label: "Khách hàng", fieldtype: "Data", reqd: 1 },
				{ fieldname: "phone", label: "Số điện thoại", fieldtype: "Data", reqd: 1 },
				{ fieldname: "store", label: "Cửa hàng phụ trách", fieldtype: "Select", options: stores.join("\n"), reqd: 1, default: stores[0] || "" },
				{ fieldname: "cb", fieldtype: "Column Break" },
				{ fieldname: "batch_type", label: "Hình thức phục vụ", fieldtype: "Select", options: ["Nhận tại cửa hàng", "Chỉ giao tận nơi", "Giao kèm lắp", "Chỉ dịch vụ tại nhà"].join("\n"), default: "Nhận tại cửa hàng", reqd: 1 },
				{ fieldname: "requested_at", label: "Lịch khách yêu cầu", fieldtype: "Datetime" },
				{ fieldname: "sb", fieldtype: "Section Break" },
				{ fieldname: "items_desc", label: "Thiết bị / Sản phẩm", fieldtype: "Small Text", reqd: 1 },
				{ fieldname: "address", label: "Địa chỉ giao / lắp đặt", fieldtype: "Small Text", depends_on: "eval:doc.batch_type!='Nhận tại cửa hàng'" },
			],
			primary_action_label: "Tạo đơn",
			primary_action: (v) => {
				if (v.batch_type !== "Nhận tại cửa hàng" && !(v.address || "").trim()) {
					frappe.msgprint("Vui lòng nhập Địa chỉ giao / lắp đặt cho đơn phục vụ tận nơi.");
					return;
				}
				this.api("create_order", v).then((r) => { d.hide(); this.toast(r.message); this.go("order", r.name); });
			},
		});
		d.show();
	}

	/* ================================================================ 3. CHI TIẾT ĐƠN */
	vOrder(name) {
		this.loading();
		Promise.all([this.api("get_order", { name }), this.api("get_sibling_orders", { name })]).then(([o, sib]) => {
			this.order = o;
			const pct = o.total_count ? Math.round((o.done_count * 100) / o.total_count) : 0;
			const blocked = o.batches.find((b) => b.batch_status === "Kỹ thuật hết khung giờ");
			const open = o.batches.filter((b) => !["Hoàn tất", "Đã đóng yêu cầu"].includes(b.batch_status));
			const hasAwait = open.find((b) => b.batch_status === "Chờ chốt lịch");
			const acts = `<button class="sd-btn" data-act="refresh" title="Làm mới dữ liệu">${this.svg("refresh", 14)}<span>Làm mới</span></button>
				<button class="sd-btn" data-act="copy" data-v="${this.esc(o.order_code)}">Sao chép mã</button>
				<button class="sd-btn" data-act="print">${this.svg("print", 14)}<span>In phiếu</span></button>
				${!blocked && hasAwait ? `<button class="sd-btn sd-btn-p" data-act="pick_batch" data-n="${o.name}" data-i="${hasAwait.idx}">Đề xuất lịch mới</button>` : ""}`;
			const hasFootBtn = o.status === "Chờ đối soát" || o.status === "Hoàn thành";
			this.$root.html(`
				${this.crumbs([{ t: "Điều phối đơn dịch vụ", v: "" }, { t: "#" + o.order_code }], acts)}
				${sib.length > 1 ? `<div class="sd-strip"><b>Các đơn của khách này:</b> ${sib.map((s) => `<a role="button" tabindex="0" data-act="go" data-v="order" data-n="${s.name}" class="${s.name === o.name ? "on" : ""}">#${this.esc(s.name)} (${this.esc(s.service_type)})</a>`).join("")}</div>` : ""}
				<div class="sd-summary">
					<div><label>Mã đơn &amp; khách hàng</label><div class="sd-big">#${this.esc(o.order_code)} ${this.badge(o.status)}</div>
						<div class="sd-cust">${this.avatar(o.customer_name)}<div><b>${this.esc(o.customer_name)}</b><small>${this.svg("phone", 12)} ${this.esc(o.phone)}</small></div></div></div>
					<div><label>Chi nhánh phụ trách</label><div class="sd-big2">${this.svg("store", 16)} <span>${this.esc(o.store)}</span></div>
						<div class="sd-muted">${this.esc(o.address || "")}</div><div class="sd-muted">Nhân viên tạo đơn: <b>${this.esc(o.creator_name || "")}</b></div></div>
					<div><label>Tiến độ điều phối</label><div class="sd-between"><b>${o.done_count}/${o.total_count} đợt hoàn tất</b><span>${pct}%</span></div>
						<div class="sd-progress"><div style="width:${pct}%"></div></div>
						<div class="sd-muted">${o.batches.map((b) => `Đợt ${String(b.idx).padStart(2, "0")}: <b class="${b.batch_status === "Hoàn tất" ? "sd-green" : b.batch_status === "Kỹ thuật hết khung giờ" ? "sd-red" : ""}">${b.batch_status === "Hoàn tất" ? "Xong" : b.batch_status === "Kỹ thuật hết khung giờ" ? "Nghẽn lịch" : this.esc(b.batch_status)}</b>`).join(" · ")}</div></div>
					<div class="sd-alert sd-alert-${o.todo_level}"><b>${o.todo_level === "danger" ? "Việc cần xử lý ngay" : "Việc cần xử lý"}</b>
						<p>${this.esc(o.todo_text)}${blocked && blocked.blocker_reason ? `.</p><p class="sd-muted">Lý do: ${this.esc(blocked.blocker_reason)}` : ""}</p>
						${blocked ? `<button class="sd-btn sd-btn-danger" data-act="pick_batch" data-n="${o.name}" data-i="${blocked.idx}">Xử lý đổi lịch ngay</button>` : ""}</div>
				</div>
				<div class="sd-sec"><h2>Đợt phục vụ</h2><span class="sd-pill">${o.total_count} đợt</span><span class="sd-muted">Quy trình điều phối dịch vụ ${o.service_type === "Đa chặng" ? "đa chặng" : "một chặng"}</span></div>
				${o.batches.map((b) => this.batchCard(o, b)).join("")}
				${hasFootBtn ? `<div class="sd-foot"><span class="sd-muted">* Chỉ đánh dấu hoàn tất đơn khi cả ${o.total_count}/${o.total_count} đợt dịch vụ đã được nghiệm thu.</span>
					<span>${o.status === "Chờ đối soát" ? `<button class="sd-btn sd-btn-p" data-act="go" data-v="reconcile" data-n="${o.name}">Đối soát &amp; Hoàn thành đơn</button>` : ""}
					${o.status === "Hoàn thành" ? `<button class="sd-btn" data-act="go" data-v="reconcile" data-n="${o.name}">Xem đối soát</button> <button class="sd-btn sd-btn-p" data-act="go" data-v="aftersales" data-n="${o.name}">Sau bán / CSKH</button>` : ""}</span></div>` : ""}
				<div class="sd-sec"><h2>Lịch sử trao đổi &amp; xử lý</h2></div>
				<div class="sd-log">${(o.logs || []).map((l) => `<div class="sd-logi"><time>${this.fdt(l.log_at)}</time><b>${this.esc(l.kind)}</b>${l.batch_no ? ` · Đợt ${String(l.batch_no).padStart(2, "0")}` : ""}${l.outcome ? ` · <i>${this.esc(l.outcome)}</i>` : ""}<p>${this.esc(l.content || "")}</p>${l.by_user && l.by_user !== l.kind ? `<small>${this.esc(l.by_user)}</small>` : ""}</div>`).join("") || '<div class="sd-muted">Chưa có ghi nhận.</div>'}</div>`);
		}).catch((e) => this.fail(e));
	}
	batchCard(o, b) {
		const done = b.batch_status === "Hoàn tất", closed = b.batch_status === "Đã đóng yêu cầu";
		const bad = b.batch_status === "Kỹ thuật hết khung giờ";
		const fe = ((o.feasibility || {})[b.idx] || {}).rows || [];
		const needsTech = ["Giao kèm lắp", "Chỉ dịch vụ tại nhà"].includes(b.batch_type);
		const btns = [];
		if (!done && !closed) {
			if (["Kỹ thuật hết khung giờ", "Chờ chốt lịch"].includes(b.batch_status)) btns.push(`<button class="sd-btn sd-btn-p" data-act="go" data-v="reschedule" data-n="${o.name}" data-i="${b.idx}">Đề xuất lịch mới</button>`);
			if (["Đã chốt lịch · Chờ phân công", "Đã phân công", "Đang điều phối"].includes(b.batch_status)) btns.push(`<button class="sd-btn sd-btn-p" data-act="go" data-v="assign" data-n="${o.name}" data-i="${b.idx}">${b.batch_status === "Đã phân công" ? "Xem phân công" : "Phân công thực hiện"}</button>`);
			if (b.batch_type === "Nhận tại cửa hàng") btns.push(`<button class="sd-btn sd-btn-p" data-act="go" data-v="handover" data-n="${o.name}" data-i="${b.idx}">Theo dõi nhận hàng</button>`);
			if (b.batch_status === "Đã phân công" && b.batch_type !== "Nhận tại cửa hàng") btns.push(`<button class="sd-btn" data-act="complete_batch" data-n="${o.name}" data-i="${b.idx}">Ghi nhận hoàn tất đợt</button>`);
			if (needsTech) btns.push(`<button class="sd-btn" data-act="go" data-v="survey" data-n="${o.name}" data-i="${b.idx}">Khảo sát hiện trường</button>`);
			if (!bad) btns.push(`<button class="sd-btn" data-act="block" data-n="${o.name}" data-i="${b.idx}">Báo vướng lịch</button>`);
			btns.push(`<a class="sd-btn" data-act="noop" href="tel:${this.esc(o.phone)}">Gọi khách: ${this.esc(o.phone)}</a>`);
		}
		return `<div class="sd-bcard ${bad ? "bad" : ""} ${done || closed ? "" : "open"}">
			<div class="sd-bhead" role="button" tabindex="0" data-act="toggle_card"><span class="sd-bico">${this.icon(b.batch_type)}</span>
				<div class="sd-bt"><b>Đợt ${String(b.idx).padStart(2, "0")}: ${this.esc(b.batch_type)}</b> ${this.badge(b.batch_status)}
				${b.next_owner && !done ? `<span class="sd-chip">Xử lý tiếp: <b>${this.esc(b.next_owner)}</b></span>` : ""}
				<div class="sd-muted">Thiết bị: <b>${this.esc(b.items_desc)}</b></div></div>
				<div class="sd-bright">${done ? `Hoàn tất lúc ${this.fdt(b.handover_at)}` : bad ? `<span class="sd-red">Lý do: ${this.esc(b.blocker_reason || "")}</span>` : ""}
				<div class="sd-muted">Lịch hẹn khách: ${this.fslot(b.requested_at) || "—"}</div></div><span class="sd-chev2">⌄</span></div>
			<div class="sd-bbody">
				<div class="sd-4">
					<div><label>Lịch khách yêu cầu</label><b>${this.fdate(b.requested_at) || "—"}</b><div class="sd-muted">Thời gian: <b>${this.ftime(b.requested_at) || "—"}</b></div></div>
					<div><label>Lịch đã xác nhận</label>${b.confirmed_at ? `<b>${this.fdate(b.confirmed_at)}</b><div class="sd-muted">${this.ftime(b.confirmed_at)} – ${this.ftime(b.confirmed_end)}</div>` : `<b class="sd-red">Chưa chốt lịch</b><div class="sd-muted">${b.proposed_slot ? "Đã gửi đề xuất: " + this.esc(b.proposed_slot) : "Đang chờ kinh doanh liên hệ"}</div>`}</div>
					<div><label>Bộ phận báo vướng</label><b class="${bad ? "sd-red" : ""}">${this.esc(b.blocker_dept || "—")}</b><div class="sd-muted">${this.esc(b.blocker_reason || "")}</div></div>
					<div><label>Bộ phận xử lý tiếp theo</label><b class="sd-indigo">${this.esc(b.next_owner || (done ? "Đã xong" : "—"))}</b><div class="sd-muted">${this.esc(b.assignee || "")}</div></div>
				</div>
				${fe.length ? `<div class="sd-sec sd-sec-s"><h3>Kiểm tra khả năng đáp ứng (${fe.length} bộ phận)</h3><span class="sd-muted">(tự động đồng bộ nguồn lực)</span></div>
				<table class="sd-table sd-inner"><thead><tr><th>Bộ phận phụ trách</th><th>Nội dung kiểm tra</th><th>Kết quả kiểm tra</th><th>Ghi chú &amp; khung giờ sẵn sàng</th></tr></thead><tbody>
				${fe.map((r) => `<tr class="${r.ok ? "" : "sd-bad"}"><td><span class="sd-ico">${this.svg(r.icon, 15)}</span>${this.esc(r.dept)}</td><td>${this.esc(r.check)}</td><td><span class="sd-badge sd-${r.ok ? "green" : "red"}"><i></i>${this.esc(r.result)}</span></td><td class="sd-muted">${this.esc(r.note)}</td></tr>`).join("")}</tbody></table>` : ""}
				${done && b.result_note ? `<div class="sd-note">Kết quả: ${this.esc(b.result_note)}</div>` : ""}
				<div class="sd-btns">${btns.join(" ")}</div></div></div>`;
	}
	completeBatch(name, idx, el) {
		frappe.confirm("Xác nhận đợt này đã hoàn tất (khách đã nghiệm thu)?", () => {
			this.callWrite(el, "save_handover", { name, batch_idx: idx, note: "Đã nghiệm thu" }).then(() => {
				this.toast("Đã ghi nhận hoàn tất đợt " + idx);
				this.route();
			});
		});
	}
	reportBlocked(name, idx) {
		const d = new frappe.ui.Dialog({
			title: "Báo vướng lịch – Đợt " + String(idx).padStart(2, "0"),
			fields: [
				{ fieldname: "department", label: "Bộ phận báo vướng", fieldtype: "Select", options: ["Đội Kỹ thuật", "Đội Giao nhận", "Kho cửa hàng"].join("\n"), reqd: 1, default: "Đội Kỹ thuật" },
				{ fieldname: "reason", label: "Lý do", fieldtype: "Small Text", reqd: 1, default: "Hết khung giờ trong ngày khách yêu cầu" },
			],
			primary_action_label: "Báo vướng",
			primary_action: (v) => this.api("report_blocked", { name, batch_idx: idx, ...v }).then(() => { d.hide(); this.toast("Đã chuyển Kinh doanh đề xuất lịch mới", "orange"); this.route(); }),
		});
		d.show();
	}

	/* ================================================================ 4. ĐỀ XUẤT LỊCH MỚI */
	vReschedule(name, idx) {
		this.loading();
		Promise.all([this.api("get_order", { name }), this.api("get_slot_suggestions", { name, batch_idx: idx || 1 })]).then(([o, s]) => {
			const b = o.batches.find((x) => x.idx === +(idx || s.batch.idx)) || o.batches[0];
			this.cur = { name, idx: b.idx, slot: null, o, b, slots: s.slots };
			const head = this.crumbs([{ t: "Điều phối đơn dịch vụ", v: "" }, { t: "#" + o.order_code, v: "order", n: o.name }, { t: "Đề xuất lịch mới" }],
				`<button class="sd-btn" data-act="go" data-v="order" data-n="${o.name}">← Quay lại Chi tiết đơn</button>`);
			const info = `<div class="sd-card sd-4c">
				<div><label>Khách hàng</label><b>${this.esc(o.customer_name)}</b><div class="sd-muted">${this.esc(o.phone)}</div></div>
				<div><label>Đợt ${String(b.idx).padStart(2, "0")} · ${this.esc(b.batch_type)}</label><b>${this.esc(b.items_desc)}</b><div class="sd-muted">${this.esc(o.address || o.store)}</div></div>
				<div><label>Lịch khách yêu cầu</label><b>${this.fslot(b.requested_at) || "Chưa ghi nhận"}</b><div class="sd-muted">${b.blocker_reason ? "Vướng: " + this.esc(b.blocker_reason) : ""}</div></div>
				<div><label>Trạng thái đợt</label>${this.badge(b.batch_status)}</div>
			</div>`;
			if (b.batch_status === "Chờ chốt lịch" && b.proposed_start && !this._repropose) return this.renderAwait(head, info);
			this._repropose = false;
			if (b.batch_status === "Đã chốt lịch · Chờ phân công") {
				return this.$root.html(`${head}${info}<div class="sd-result sd-result-ok"><b>Đã chốt lịch thành công sang: ${this.fslot(b.confirmed_at, b.confirmed_end)}</b>
					<p>Đơn đã chuyển sang trạng thái: <b>Đã chốt lịch · Chờ phân công</b></p>
					<button class="sd-btn sd-btn-p" data-act="go" data-v="assign" data-n="${o.name}" data-i="${b.idx}">Phân công thực hiện</button>
					<button class="sd-btn" data-act="go" data-v="order" data-n="${o.name}">Quay lại Chi tiết đơn</button></div>`);
			}
			if (b.batch_status === "Đã đóng yêu cầu") {
				return this.$root.html(`${head}${info}<div class="sd-result sd-result-bad"><b>Đã ghi nhận khách từ chối và đóng yêu cầu điều phối đợt ${String(b.idx).padStart(2, "0")}</b><p>${this.esc(b.result_note || "")}</p>
					<button class="sd-btn" data-act="go" data-v="order" data-n="${o.name}">Quay lại Chi tiết đơn</button></div>`);
			}
			this.$root.html(`${head}${info}
				<div class="sd-sec"><h2>Phương án thay thế khả dụng</h2><span class="sd-muted">Chọn 1 khung giờ đồng thuận để gửi khách qua CSKH hoặc SMS</span></div>
				<div class="sd-tablewrap"><table class="sd-table"><thead><tr><th style="width:60px">Chọn</th><th>Ngày</th><th>Khung giờ</th><th>Giao nhận</th><th>Kỹ thuật</th><th>Khả năng đáp ứng</th></tr></thead><tbody>
				${s.slots.map((x, i) => `<tr class="sd-slot" role="button" tabindex="0" data-act="pick_slot" data-i="${i}"><td><input class="sd-radio-lg" type="radio" name="slot"></td><td>${this.fdate(x.start)}</td><td><b>${x.label_time}</b></td><td>${this.esc(x.transport.replace(/^Giao nhận:\s*/i, ""))}</td><td>${this.esc(x.tech.replace(/^Kỹ thuật:\s*/i, ""))}</td><td><span class="sd-badge sd-green"><i></i>Đủ điều kiện</span></td></tr>`).join("") || '<tr><td colspan="6" class="sd-empty">Không còn khung giờ khả dụng trong 7 ngày tới – hãy liên hệ khách để chọn thời điểm khác.</td></tr>'}
				</tbody></table></div>
				<div class="sd-card"><label>Nội dung trao đổi với khách hàng</label>
				<textarea class="sd-input sd-ta" name="message" rows="3" placeholder="Chọn một khung giờ ở bảng trên để tự động tạo mẫu tin nhắn trao đổi với khách hàng…"></textarea>
				<div class="sd-muted">Tin nhắn được lưu vào lịch sử đơn #${this.esc(o.order_code)} và gửi qua Zalo ZNS / SMS.</div></div>
				<div class="sd-foot"><span class="sd-sel">Đang chọn: <b>—</b></span><span><button class="sd-btn" data-act="go" data-v="order" data-n="${o.name}">Hủy</button>
				<button class="sd-btn sd-btn-p" data-act="send_slot" disabled>Gửi phương án cho khách</button></span></div>`);
		}).catch((e) => this.fail(e));
	}
	pickSlot(el) {
		const c = this.cur, x = c.slots[+el.data("i")];
		c.slot = x;
		el.closest("tbody").find("tr").removeClass("on").find("input").prop("checked", false);
		el.addClass("on").find("input").prop("checked", true);
		const t = c.b.requested_at ? this.fdate(c.b.requested_at) : "";
		const reason = c.b.blocker_reason ? ` do ${c.b.blocker_reason.toLowerCase()}` : "";
		this.$root.find("[name=message]").val(`ĐMX xin đề xuất đổi lịch ${c.b.batch_type.toLowerCase()} vào ngày ${this.fdate(x.start)} (${x.label_time})${t ? ` thay cho ngày ${t}` : ""}${reason}. Mong anh/chị hỗ trợ sắp xếp nhận hàng.`);
		this.$root.find(".sd-sel").html(`Đang chọn: <b>${this.fdate(x.start)} (${x.label_time.replace("–", "-")})</b>`);
		this.$root.find("[data-act='send_slot']").prop("disabled", false);
	}
	sendSlot(el) {
		const c = this.cur;
		if (!c.slot) return frappe.msgprint("Vui lòng chọn một khung giờ đề xuất.");
		this.callWrite(el, "propose_schedule", { name: c.name, batch_idx: c.idx, start: c.slot.start, end: c.slot.end, message: this.$root.find("[name=message]").val() })
			.then(() => { this.toast(`Đã gửi phương án ${this.fdate(c.slot.start)} (${c.slot.label_time}) tới khách`); this.vReschedule(c.name, c.idx); });
	}
	reproposeSlot() {
		this._repropose = true;
		this.vReschedule(this.cur.name, this.cur.idx);
	}
	renderAwait(head, info) {
		const c = this.cur, b = c.b;
		this.$root.html(`${head}${info}
			<div class="sd-card"><h3>Ghi nhận phản hồi của khách</h3><div class="sd-await"><b>${this.svg("clock", 15)} Chờ khách phản hồi</b>
			<p>Đã gửi đề xuất khung giờ: <b>${this.esc(b.proposed_slot)}</b> tới số điện thoại <b>${this.esc(c.o.phone)}</b> (${this.esc(c.o.customer_name)}).</p>
			<p>Trạng thái đợt: <b>Chờ xác nhận lại</b></p></div>
			<div class="sd-btns">
				<button class="sd-btn" data-act="repropose_slot">Đề xuất khung giờ khác</button>
				<button class="sd-btn" data-act="resp" data-r="pending">Chờ xác nhận lại</button>
				<button class="sd-btn sd-btn-danger" data-act="resp" data-r="refuse_form">Khách từ chối &amp; đóng đợt</button>
				<button class="sd-btn sd-btn-p" data-act="resp" data-r="agree">Khách đồng ý</button>
			</div>
			<div class="sd-refuse" style="display:none;margin-top:12px;"><h3>Ghi nhận khách từ chối lịch</h3>
			<div class="sd-muted">Phương án đã gửi: ${this.esc(b.proposed_slot)} – Đợt ${String(b.idx).padStart(2, "0")} (${this.esc(b.items_desc)})</div>
			<label>Lý do từ chối *</label><textarea class="sd-input" name="reason" rows="2" placeholder="Ví dụ: Khách không có mặt trong khung giờ đề xuất"></textarea>
			<label>Hướng xử lý *</label><textarea class="sd-input" name="action" rows="2">Đóng yêu cầu điều phối đợt ${b.idx} theo trao đổi với khách</textarea>
			<div class="sd-btns"><button class="sd-btn" data-act="go" data-v="order" data-n="${c.name}">Quay lại</button><button class="sd-btn sd-btn-danger" data-act="refuse_save">Lưu phản hồi và đóng yêu cầu</button></div></div></div>`);
	}
	respond(result, el) {
		const c = this.cur;
		if (result === "refuse_form") return this.$root.find(".sd-refuse").slideDown(120);
		const args = { name: c.name, batch_idx: c.idx, result };
		if (result === "refuse") { args.reason = this.$root.find("[name=reason]").val(); args.action = this.$root.find("[name=action]").val(); }
		this.callWrite(el, "respond_schedule", args).then(() => {
			this.toast({ agree: "Đã chốt lịch thành công – chờ phân công", refuse: "Đã ghi nhận khách từ chối và đóng yêu cầu", pending: "Đã ghi nhận: chờ khách xác nhận lại" }[result], result === "refuse" ? "orange" : "green");
			this.vReschedule(c.name, c.idx);
		});
	}

	/* ================================================================ 5. PHÂN CÔNG */
	vAssign(name, idx) {
		this.loading();
		Promise.all([this.api("get_order", { name }), this.api("get_resources")]).then(([o, res]) => {
			const b = o.batches.find((x) => x.idx === +idx) || o.batches.find((x) => ["Đã chốt lịch · Chờ phân công", "Đã phân công"].includes(x.batch_status)) || o.batches[0];
			this.cur = { name, idx: b.idx, o, b, res };
			const need = { "Nhận tại cửa hàng": ["store"], "Chỉ giao tận nơi": ["store", "transport"], "Giao kèm lắp": ["store", "transport", "tech"], "Chỉ dịch vụ tại nhà": ["tech"] }[b.batch_type];
			const roles = { store: ["Bàn giao thiết bị", "Vận hành cửa hàng / Kho", "assign_store"], transport: ["Giao thiết bị", "Giao nhận", "assign_transport"], tech: ["Lắp đặt thiết bị", "Kỹ thuật giao lắp & dịch vụ", "assign_tech"] };
			const st = this.parse(b.confirmed_at), en = this.parse(b.confirmed_end);
			const hm = (d) => `${this.pad(d.getHours())}:${this.pad(d.getMinutes())}`;
			const add = (d, m) => new Date(d.getTime() + m * 60000);
			const allSteps = st ? [["Trước " + hm(add(st, -30)) + " · " + this.fdate(b.confirmed_at), "Bàn giao kho", "Kiểm tra phụ kiện, phiếu bảo hành & ký xuất"],
				[hm(add(st, -15)) + " – " + hm(add(st, 15)), "Vận chuyển đến nơi", "Giao nhận định vị check-in tại nhà khách"],
				[hm(add(st, 15)) + " – " + (en ? hm(en) : "—"), "Lắp đặt & Bàn giao", "KTV thi công, cấu hình & ký nghiệm thu"]] : [];
			const steps = allSteps.filter((_, i) => need.includes(["store", "transport", "tech"][i]));
			const ok = ["Đã chốt lịch · Chờ phân công", "Đã phân công", "Đang điều phối"].includes(b.batch_status);
			const sortByStore = (arr) => [...arr].sort((a, x) => ((x.store === o.store ? 1 : 0) - (a.store === o.store ? 1 : 0)));
			const cStore = (res["Vận hành cửa hàng / Kho"] || []).length;
			const cTrans = (res["Giao nhận"] || []).length;
			const cTech = (res["Kỹ thuật giao lắp & dịch vụ"] || []).length;
			this.$root.html(`
				${this.crumbs([{ t: "Điều phối đơn dịch vụ", v: "" }, { t: "#" + o.order_code, v: "order", n: o.name }, { t: "Phân công thực hiện" }],
					`<button class="sd-btn" data-act="go" data-v="order" data-n="${o.name}">← Quay lại Chi tiết đơn</button>`)}
				<div class="sd-workspace">
				<div class="sd-res-cards">
					<div class="sd-res-card"><div><label style="margin:0">Kho xuất</label><div class="sd-muted">Vận hành cửa hàng / Kho</div></div><b>${cStore}</b></div>
					<div class="sd-res-card"><div><label style="margin:0">Đội Giao nhận</label><div class="sd-muted">Vận chuyển thiết bị</div></div><b>${cTrans}</b></div>
					<div class="sd-res-card"><div><label style="margin:0">KTV Tận Tâm</label><div class="sd-muted">Kỹ thuật giao lắp &amp; dịch vụ</div></div><b>${cTech}</b></div>
				</div>
				<div class="sd-card sd-4c">
					<div><label>Đơn</label><b>#${this.esc(o.order_code)}</b><div class="sd-muted">Đợt ${String(b.idx).padStart(2, "0")} / ${o.batches.length}</div></div>
					<div><label>Khách hàng</label><b>${this.esc(o.customer_name)}</b><div class="sd-muted">${this.esc(o.phone)}</div></div>
					<div><label>Cửa hàng xuất bán / Địa chỉ giao</label><b>${this.esc(o.store)}</b><div class="sd-muted">${this.esc(o.address || "")}</div></div>
					<div><label>Lịch hẹn đã chốt</label><b>${b.confirmed_at ? this.fdate(b.confirmed_at) + " · " + this.ftime(b.confirmed_at) + "–" + this.ftime(b.confirmed_end) : "Chưa chốt"}</b><div class="sd-assign-badge">${this.badge(b.batch_status)}</div></div>
				</div>
				<div class="sd-card"><b>Nội dung đợt ${String(b.idx).padStart(2, "0")}:</b> ${this.esc(b.batch_type)} – ${this.esc(b.items_desc)}</div>
				${steps.length ? `<div class="sd-sec"><h2>Quy trình phối hợp ${steps.length} công đoạn tuần tự</h2></div><div class="sd-steps">${steps.map((s, i) => `<div><span class="sd-n">${i + 1}</span><small>${this.esc(s[0])}</small><b>${this.esc(s[1])}</b><div class="sd-muted">${this.esc(s[2])}</div></div>`).join("")}</div>` : ""}
				<div class="sd-sec"><h2>Công việc của đợt ${String(b.idx).padStart(2, "0")}</h2><span class="sd-pill">${need.length} công đoạn bắt buộc</span></div>
				<div class="sd-tablewrap"><table class="sd-table"><thead><tr><th style="width:40px">#</th><th style="width:180px">Công việc</th><th style="width:200px">Bộ phận</th><th style="width:320px">Người / Đội phụ trách *</th><th>Thông tin chi tiết</th></tr></thead><tbody>
				${need.map((k, i) => {
					const [job, dept, field] = roles[k], list = sortByStore(res[dept] || []);
					return `<tr><td>${i + 1}</td><td><b>${job}</b></td><td>${dept}</td><td>
						<select class="sd-select" name="${field}" data-live="assign" ${ok ? "" : "disabled"}><option value="">— Chọn —</option>
						${list.map((r) => `<option value="${this.esc(r.name)}" ${b[field] === r.name ? "selected" : ""}>${this.esc(r.name)}${r.store ? " (" + this.esc(r.store) + ")" : ""}</option>`).join("")}</select></td>
						<td class="sd-muted sd-info" data-f="${field}"></td></tr>`;
				}).join("")}</tbody></table></div>
				${Object.keys(res).length ? "" : '<div class="sd-note">Chưa có nguồn lực nào. Chạy lệnh seed hoặc thêm bản ghi "DMX Service Resource".</div>'}
				<div class="sd-foot"><span class="sd-muted">Thay đổi sẽ được ghi vào đơn và gửi thông báo đến người phụ trách.</span>
				<span><button class="sd-btn" data-act="reset_assign">Khôi phục đã lưu</button> <button class="sd-btn sd-btn-p" data-act="save_assign" ${ok ? "" : "disabled"}>Lưu phân công</button></span></div></div>`);
			this.cur.need = need;
			this.cur.roles = roles;
			this.cur.canAssign = ok;
			this.live = () => this.showAssignInfo();
			this.showAssignInfo();
		}).catch((e) => this.fail(e));
	}
	showAssignInfo() {
		const c = this.cur;
		this.$root.find(".sd-info").each((_, td) => {
			td = $(td);
			const v = this.$root.find(`[name=${td.data("f")}]`).val();
			const r = Object.values(c.res).flat().find((x) => x.name === v);
			td.html(r ? [r.detail, r.phone ? "SĐT: " + r.phone : "", r.shift_note].filter(Boolean).map((x) => this.esc(x)).join(" · ") : "—");
		});
		const allFilled = (c.need || []).every((k) => !!this.$root.find(`[name=${c.roles[k][2]}]`).val());
		this.$root.find("[data-act='save_assign']").prop("disabled", !(c.canAssign && allFilled));
	}
	saveAssign(el) {
		const c = this.cur, v = (n) => this.$root.find(`[name=${n}]`).val() || null;
		this.callWrite(el, "save_assignment", { name: c.name, batch_idx: c.idx, assign_store: v("assign_store"), assign_transport: v("assign_transport"), assign_tech: v("assign_tech") })
			.then((o) => {
				const b = o.batches.find((x) => x.idx === c.idx);
				const statusMsg = `Đã phân công · ${b.next_owner || "Chờ thực hiện"}`;
				this.toast(`Phân công thành công! ${statusMsg}`);
				this.$root.find(".sd-assign-badge").html(this.badge(b.batch_status));
				this.$root.find(".sd-result").remove();
				this.$root.find(".sd-foot").before(`<div class="sd-result sd-result-ok"><b>Phân công thành công</b><p>Đơn #${this.esc(o.order_code)} chuyển sang trạng thái: <b>${this.esc(statusMsg)}</b></p><p>${this.esc(b.assignee)}</p>
					<button class="sd-btn sd-btn-p" data-act="go" data-v="order" data-n="${c.name}">Về trang Chi tiết đơn</button></div>`);
			});
	}

	/* ================================================================ 6. NHẬN HÀNG / BÀN GIAO */
	vHandover(name, idx) {
		this.loading();
		this.api("get_order", { name }).then((o) => {
			const b = o.batches.find((x) => x.idx === +idx) || o.batches.find((x) => x.batch_type === "Nhận tại cửa hàng") || o.batches[0];
			this.cur = { name, idx: b.idx, o, b };
			const ready = !!b.ready_at, done = b.batch_status === "Hoàn tất";
			this.$root.html(`
				${this.crumbs([{ t: "Điều phối đơn dịch vụ", v: "" }, { t: "#" + o.order_code, v: "order", n: o.name }, { t: "Thực hiện bàn giao" }],
					`<button class="sd-btn" data-act="go" data-v="order" data-n="${o.name}">← Quay lại Chi tiết đơn</button>`)}
				<div class="sd-card sd-4c">
					<div><label>Mã đơn</label><b>#${this.esc(o.order_code)}</b><div class="sd-muted">Đợt ${String(b.idx).padStart(2, "0")} · ${this.esc(b.batch_type)}</div></div>
					<div><label>Khách hàng</label><b>${this.esc(o.customer_name)}</b><div class="sd-muted">${this.esc(o.phone)}</div></div>
					<div><label>Cửa hàng bàn giao</label><b>${this.esc(o.store)}</b><div class="sd-muted">${b.assignee ? "Phụ trách: " + this.esc(b.assignee) : ""}</div></div>
					<div><label>Lịch nhận &amp; Tiến độ</label><b>${this.fslot(b.confirmed_at || b.requested_at, b.confirmed_end) || "—"}</b><div>${this.badge(b.batch_status)}</div></div>
				</div>
				<div class="sd-sec"><h2>Quy trình xử lý tại Kho cửa hàng</h2><span class="sd-pill">2 giai đoạn nhận hàng tại quầy</span></div>
				<div class="sd-tablewrap"><table class="sd-table"><thead><tr><th>#</th><th>Công việc</th><th>Bộ phận &amp; đầu mối</th><th>Trạng thái</th><th>Thời điểm ghi nhận</th><th>Thao tác</th></tr></thead><tbody>
					<tr><td>1</td><td><b>Chuẩn bị hàng</b><div class="sd-muted">Kiểm tra kiện &amp; phụ kiện tại kho</div></td><td>Kho ${this.esc(o.store)}</td>
					<td>${ready || done ? this.badge("Sẵn sàng để nhận") : this.badge("Đang chuẩn bị")}</td><td>${ready ? this.fdt(b.ready_at) : "Chưa ghi nhận"}</td>
					<td>${ready || done ? "" : '<button class="sd-btn sd-btn-p" data-act="ready">Xác nhận sẵn sàng</button>'}</td></tr>
					<tr><td>2</td><td><b>Bàn giao cho khách</b><div class="sd-muted">Khách kiểm tra phụ kiện &amp; ký nhận</div></td><td>Quầy Giao nhận – ${this.esc(o.store)}</td>
					<td>${done ? this.badge("Hoàn tất") : ready ? this.badge("Chờ khách đến nhận") : '<span class="sd-muted">Chờ Bước 1 hoàn thành</span>'}</td><td>${done ? this.fdt(b.handover_at) : "Chưa ghi nhận"}</td><td></td></tr></tbody></table></div>
				<div class="sd-grid2">
					<div class="sd-card"><h3>Xác thực mã nhận hàng</h3>
						<p class="sd-muted">Đối chiếu mã đơn <b>#${this.esc(o.order_code)}</b> hoặc SĐT <b>${this.esc(o.phone)}</b> tại quầy kho trước khi giao.</p>
						${done ? '<div class="sd-green"><b>Đã đối chiếu thông tin nhận hàng</b></div>' : `<label class="sd-check-label"><input type="checkbox" name="verify_id" ${ready ? "checked" : ""}> Đã đối chiếu đúng SĐT / giấy tờ của khách tại quầy</label>`}
					</div>
					<div class="sd-card"><h3>Danh mục kiện hàng</h3><p>${this.esc(b.items_desc)}</p></div>
				</div>
				${done ? `<div class="sd-result sd-result-ok"><b>Đã hoàn tất bàn giao Đợt ${String(b.idx).padStart(2, "0")} (${this.esc(b.batch_type)})</b><p>Biên bản bàn giao số <b>#${this.esc(b.handover_doc)}</b> đã đồng bộ lên hệ thống.</p>
					<button class="sd-btn" data-act="go" data-v="order" data-n="${o.name}">Quay lại Chi tiết đơn</button> ${o.status === "Chờ đối soát" ? `<button class="sd-btn sd-btn-p" data-act="go" data-v="reconcile" data-n="${o.name}">Đối soát &amp; Hoàn thành đơn</button>` : ""}</div>`
				: `<div class="sd-card"><h3>Ghi nhận bàn giao cho khách</h3>
					${ready ? "" : '<div class="sd-note">Vui lòng bấm <b>Xác nhận sẵn sàng</b> ở Bước 1 trước khi ghi nhận bàn giao.</div>'}
					<div class="${ready ? "" : "sd-disabled"}">
						<label>Thời điểm bàn giao</label><input class="sd-input" type="datetime-local" name="handover_at" value="${this.toInput()}">
						<label>Ghi chú bàn giao</label><textarea class="sd-input" name="note" rows="2" placeholder="Khách đã kiểm tra đầy đủ phụ kiện nguyên tem niêm phong, ký nhận biên bản…"></textarea>
					</div>
					<div class="sd-btns"><button class="sd-btn" data-act="go" data-v="order" data-n="${o.name}">Hủy bỏ</button><button class="sd-btn sd-btn-p" data-act="save_handover" ${ready ? "" : "disabled"}>Lưu bàn giao</button></div></div>`}`);
		}).catch((e) => this.fail(e));
	}
	confirmReady(el) { const c = this.cur; this.callWrite(el, "confirm_ready", { name: c.name, batch_idx: c.idx }).then(() => { this.toast("Kho đã xác nhận sẵn sàng"); this.vHandover(c.name, c.idx); }); }
	saveHandover(el) {
		const c = this.cur;
		if (!this.$root.find("[name=verify_id]").is(":checked")) {
			return frappe.msgprint("Vui lòng tích xác nhận đã đối chiếu SĐT / mã nhận hàng của khách tại quầy.");
		}
		this.callWrite(el, "save_handover", { name: c.name, batch_idx: c.idx, handover_at: this.fromInput(this.$root.find("[name=handover_at]").val()), note: this.$root.find("[name=note]").val() })
			.then(() => { this.toast(`Đã hoàn tất bàn giao Đợt ${c.idx}!`); this.vHandover(c.name, c.idx); });
	}

	/* ================================================================ 7. ĐỐI SOÁT */
	vReconcile(name) {
		this.loading();
		this.api("get_order", { name }).then((o) => {
			this.cur = { name, o };
			const done = o.status === "Hoàn thành", can = o.status === "Chờ đối soát";
			this.$root.html(`
				${this.crumbs([{ t: "Điều phối đơn dịch vụ", v: "" }, { t: "#" + o.order_code, v: "order", n: o.name }, { t: done ? "Hoàn thành đơn" : "Đối soát" }],
					`<button class="sd-btn" data-act="go" data-v="order" data-n="${o.name}">← Quay lại Chi tiết đơn</button>`)}
				${done ? `<div class="sd-result sd-result-ok"><b>Đã hoàn thành đối soát đơn #${this.esc(o.order_code)}</b><p>Hồ sơ đã được kết chuyển về bộ phận CSKH &amp; Bảo hành lúc ${this.fdt(o.completed_on)}.</p>
					<button class="sd-btn sd-btn-p" data-act="go" data-v="aftersales" data-n="${o.name}">Xem bàn giao sau bán</button> <button class="sd-btn" data-act="go" data-v="">Về danh sách điều phối</button></div>` : ""}
				<div class="sd-summary sd-sum3">
					<div><label>Mã đơn hàng</label><b>#${this.esc(o.order_code)}</b></div>
					<div><label>Khách hàng</label><b>${this.esc(o.customer_name)}</b> <span class="sd-muted">(${this.esc(o.phone)})</span></div>
					<div><label>Cửa hàng tiếp nhận</label><b>${this.esc(o.store)}</b></div>
					<div><label>Tiến độ giao vận</label><b>${o.done_count}/${o.total_count} đợt hoàn tất</b></div>
					<div><label>Trạng thái hiện tại</label>${this.badge(o.status)}</div>
					<div><label>Thời điểm hoàn thành</label><b>${o.completed_on ? this.fdt(o.completed_on) : "Đang chờ đối soát"}</b></div>
				</div>
				<div class="sd-sec"><h2>Bảng đối soát kết quả dịch vụ khách hàng</h2><span class="sd-muted">${o.done_count} trên ${o.total_count} đợt đạt tiêu chuẩn nghiệm thu</span></div>
				<div class="sd-tablewrap"><table class="sd-table"><thead><tr><th>Đợt phục vụ</th><th>Sản phẩm / Dịch vụ</th><th>Kết quả &amp; Biên bản</th><th>Bộ phận phụ trách</th><th>Trạng thái</th></tr></thead><tbody>
				${o.batches.map((b) => `<tr><td><b>Đợt ${String(b.idx).padStart(2, "0")}</b><div class="sd-muted">${this.esc(b.batch_type)}</div></td><td><span class="sd-ico">${this.icon(b.batch_type)}</span>${this.esc(b.items_desc)}</td>
					<td>${b.handover_at ? "Hoàn tất lúc " + this.fdt(b.handover_at) : "—"}<div class="sd-muted">${this.esc(b.result_note || "")}${b.handover_doc ? " · Biên bản " + this.esc(b.handover_doc) : ""}</div></td><td>${this.esc(b.assignee || b.department || "—")}</td><td>${this.badge(b.batch_status)}</td></tr>`).join("")}</tbody></table></div>
				<div class="sd-card"><label>Ghi chú đối soát (không bắt buộc)</label><textarea class="sd-input" name="note" rows="3" placeholder="Ghi nhận tình trạng nghiệm thu, chứng từ bàn giao hoặc phụ phí vật tư (nếu có)…" ${can ? "" : "disabled"}>${this.esc(o.reconcile_note || "")}</textarea></div>
				${can ? `<div class="sd-foot"><span class="sd-muted">Hoàn thành đơn sẽ chuyển hồ sơ sang CSKH &amp; Bảo hành (dự kiến gọi D+3).</span><span><button class="sd-btn" data-act="go" data-v="order" data-n="${o.name}">← Quay lại Chi tiết đơn</button> <button class="sd-btn sd-btn-g" data-act="complete_order">Xác nhận hoàn thành</button></span></div>` : ""}
				${!can && !done ? `<div class="sd-note">Đơn chưa đủ điều kiện đối soát: còn ${o.total_count - o.done_count} đợt chưa hoàn tất.</div>` : ""}`);
		}).catch((e) => this.fail(e));
	}
	completeOrder(el) {
		const c = this.cur;
		this.callWrite(el, "complete_order", { name: c.name, note: this.$root.find("[name=note]").val() }).then(() => { this.toast(`Đã hoàn thành đối soát đơn #${c.o.order_code}`); this.vReconcile(c.name); });
	}

	/* ================================================================ 8. SAU BÁN / CSKH */
	vAfterSales(name) {
		this.loading();
		this.api("get_order", { name }).then((o) => {
			this.cur = { name, o };
			const st = o.aftersales_status, accepted = st && st !== "Chờ CSKH tiếp nhận";
			const contacts = (o.logs || []).filter((l) => l.kind === "Liên hệ CSKH");
			const emptyMsg = accepted
				? 'Chưa có cuộc gọi CSKH nào được ghi nhận. Điền biểu mẫu phía trên để lưu lần liên hệ đầu tiên.'
				: 'Chưa có ghi nhận sau bán. Hãy bấm "Tiếp nhận bàn giao" để mở luồng CSKH.';
			this.$root.html(`
				${this.crumbs([{ t: "Điều phối đơn dịch vụ", v: "" }, { t: "#" + o.order_code, v: "order", n: o.name }, { t: "Sau bán / CSKH" }],
					`<button class="sd-btn" data-act="go" data-v="order" data-n="${o.name}">← Quay lại Chi tiết đơn</button>`)}
				<div class="sd-summary sd-sum3">
					<div><label>Đơn hàng</label><b>#${this.esc(o.order_code)}</b> ${this.badge(o.status)}</div>
					<div><label>Trạng thái sau bán</label>${this.badge(st || "Chờ CSKH tiếp nhận")}</div>
					<div><label>Tiến độ bàn giao</label><b>${o.done_count}/${o.total_count} đợt hoàn tất</b></div>
					<div><label>CSKH phụ trách</label><b>${this.esc(o.aftersales_owner || "Chưa tiếp nhận")}</b></div>
					<div><label>Khách hàng</label><b>${this.esc(o.customer_name)}</b><div class="sd-muted">${this.svg("phone", 12)} ${this.esc(o.phone)}</div></div>
					<div><label>Địa chỉ giao &amp; lắp đặt</label><b>${this.esc(o.address || "—")}</b></div>
				</div>
				<div class="sd-sec"><h2>Tóm tắt kết quả ${o.total_count} đợt bàn giao</h2></div>
				${o.batches.filter((b) => b.batch_status === "Hoàn tất").map((b) => `<div class="sd-card"><div class="sd-between"><b>Đợt ${String(b.idx).padStart(2, "0")} · ${this.esc(b.batch_type)}</b>${this.badge("Hoàn tất")}</div>
					<p>${this.esc(b.items_desc)}</p><div class="sd-muted">Hoàn tất lúc ${this.fdt(b.handover_at)} · ${this.esc(b.assignee || "")} ${b.result_note ? "· " + this.esc(b.result_note) : ""}</div></div>`).join("")}
				${o.reconcile_note ? `<div class="sd-note">Ghi chú đối soát từ Kinh doanh: “${this.esc(o.reconcile_note)}”</div>` : ""}
				<div class="sd-sec"><h2>Chăm sóc sau bán &amp; Đánh giá</h2><span class="sd-muted">CSKH Trung tâm</span></div>
				${accepted ? "" : `<div class="sd-note"><span>Hồ sơ đã hoàn tất lắp đặt. Cần bấm <b>Tiếp nhận bàn giao</b> để mở luồng CSKH.</span><button class="sd-btn sd-btn-p" data-act="accept_as">Tiếp nhận bàn giao</button></div>`}
				<div class="sd-card ${accepted ? "" : "sd-disabled"}"><h3>Ghi nhận liên hệ CSKH</h3>
					<div class="sd-row3">
						<div><label>Thời điểm liên hệ</label><input class="sd-input" type="datetime-local" name="contacted_at" value="${this.toInput()}"></div>
						<div><label>Kênh liên hệ</label><select class="sd-select" name="channel"><option>Cuộc gọi thoại (Call Center)</option><option>Zalo ZNS / CSKH</option><option>Tin nhắn SMS Brandname</option></select></div>
						<div><label>Kết quả liên hệ</label><select class="sd-select" name="outcome" data-live="as_outcome"><option>Khách xác nhận sử dụng bình thường</option><option>Chưa liên hệ được (Máy bận / Không nghe máy)</option><option>Khách yêu cầu hỗ trợ phát sinh</option></select></div>
						<div><label>Đánh giá hài lòng (CSAT)</label><select class="sd-select" name="csat"><option value="5/5">5/5 – Rất hài lòng</option><option value="4/5">4/5 – Hài lòng</option><option value="3/5">3/5 – Bình thường</option><option value="2/5">2/5 – Chưa hài lòng</option><option value="1/5">1/5 – Không hài lòng</option></select></div>
					</div>
					<div class="sd-support-wrap" style="display:none"><label>Nội dung yêu cầu hỗ trợ *</label><textarea class="sd-input" name="support" rows="2" placeholder="Mô tả chi tiết sự cố / yêu cầu kỹ thuật phát sinh để tạo việc cho CSKH…"></textarea></div>
					<label>Ghi chú cuộc gọi</label><textarea class="sd-input" name="note" rows="2" placeholder="Ghi lại phản hồi của khách hàng về thiết bị và chất lượng giao lắp…"></textarea>
					<div class="sd-btns"><button class="sd-btn sd-btn-p" data-act="save_contact" ${accepted ? "" : "disabled"}>Lưu phản hồi</button></div></div>
				<div class="sd-sec"><h2>Lịch sử tiếp nhận &amp; liên hệ</h2><span class="sd-pill">${contacts.length} sự kiện</span></div>
				<div class="sd-log">${contacts.map((l) => `<div class="sd-logi"><time>${this.fdt(l.log_at)}</time><b>${this.esc(l.channel || l.kind)}</b> · <i>${this.esc(l.outcome || "")}</i><p>${this.esc(l.content || "")}</p><small>${this.esc(l.by_user || "")}</small></div>`).join("") || `<div class="sd-muted">${emptyMsg}</div>`}</div>`);
			this.live = () => {
				const needSup = this.$root.find("[name=outcome]").val() === "Khách yêu cầu hỗ trợ phát sinh";
				this.$root.find(".sd-support-wrap").toggle(needSup);
			};
		}).catch((e) => this.fail(e));
	}
	acceptAfterSales(el) { const c = this.cur; this.callWrite(el, "accept_aftersales", { name: c.name }).then(() => { this.toast("Đã tiếp nhận bàn giao – mở luồng CSKH"); this.vAfterSales(c.name); }); }
	saveContact(el) {
		const c = this.cur, v = (n) => this.$root.find(`[name=${n}]`).val();
		const csat = v("csat"), noteRaw = (v("note") || "").trim();
		const noteWithCsat = [csat ? `CSAT: ${csat}` : "", noteRaw].filter(Boolean).join(" · ");
		this.callWrite(el, "log_contact", { name: c.name, contacted_at: this.fromInput(v("contacted_at")), channel: v("channel"), outcome: v("outcome"), support_request: v("support"), note: noteWithCsat })
			.then(() => { this.toast("Đã lưu ghi nhận liên hệ CSKH"); this.vAfterSales(c.name); });
	}

	/* ================================================================ 9. KHẢO SÁT HIỆN TRƯỜNG */
	vSurvey(name, idx) {
		this.loading();
		this.api("get_survey", { name, batch_idx: idx || 1 }).then((s) => {
			this.cur = { name, idx: +(idx || 1), s };
			const o = s.order_info;
			const f = (n, label, type, extra, span2) => `<div class="sd-f ${span2 ? "sd-span2" : ""}"><label>${label}</label>${type === "area" ? `<textarea class="sd-input" name="${n}" rows="3">${this.esc(s[n] || "")}</textarea>` : `<input class="sd-input" name="${n}" type="${type || "text"}" value="${this.esc(s[n] == null ? "" : s[n])}" ${extra || ""}>`}</div>`;
			const over = s.pipe_length && s.pipe_standard ? Math.max(0, s.pipe_length - s.pipe_standard) : 0;
			this.$root.html(`
				${this.crumbs([{ t: "Điều phối đơn dịch vụ", v: "" }, { t: "#" + o.order_code, v: "order", n: o.name }, { t: "Khảo sát hiện trường" }],
					`<button class="sd-btn" data-act="go" data-v="order" data-n="${o.name}">← Quay lại Chi tiết đơn</button> <button class="sd-btn" data-act="print">${this.svg("print", 14)}<span>In biên bản</span></button> <button class="sd-btn sd-btn-p" data-act="save_survey">${this.svg("save", 14)}<span>Lưu kết quả khảo sát</span></button>`)}
				<div class="sd-card sd-between">
					<div><h2>Biên bản khảo sát điều kiện lắp đặt</h2><div class="sd-muted">${s.report_no ? "Số " + this.esc(s.report_no) : "Chưa lưu"} · Dự án: ${this.esc(s.project || "")}</div></div>
					${this.badge(s.status || "Đang khảo sát")}
				</div>
				<div class="sd-card sd-4c">
					<div><label>Khách hàng &amp; liên hệ</label><b>${this.esc(o.customer_name)}</b><div class="sd-muted">${this.svg("phone", 12)} ${this.esc(o.phone)}</div></div>
					<div><label>Địa chỉ thi công</label><b>${this.esc(o.address || "—")}</b></div>
					<div><label>Kho phụ trách</label><b>${this.esc(o.store)}</b></div>
					<div><label>Lịch hẹn dự kiến</label>${(() => { const b = o.batches.find((x) => x.idx === this.cur.idx) || {}; return `<b>${this.fslot(b.confirmed_at || b.requested_at, b.confirmed_end) || "—"}</b>`; })()}</div>
				</div>
				<div class="sd-sec"><h2>1 · Khảo sát vị trí lắp đặt</h2></div>
				<div class="sd-card sd-form">
					${f("technician", "Kỹ thuật viên khảo sát", "text", "", true)}
					${f("survey_at", "Thời điểm khảo sát", "datetime-local")}
					<div class="sd-f"><label>Loại công trình</label><select class="sd-select" name="building_type">${["", "Nhà phố", "Chung cư cao tầng", "Văn phòng / Cửa hàng", "Khách sạn / Resort", "Khác"].map((x) => `<option ${s.building_type === x ? "selected" : ""}>${x}</option>`).join("")}</select></div>
					${f("survey_reason", "Lý do khảo sát", "area", "", true)}
					${f("indoor_pos", "Vị trí dàn lạnh / thiết bị trong nhà", "area")}
					${f("outdoor_pos", "Vị trí dàn nóng / ngoài trời", "area")}
					${f("pipe_length", "Chiều dài đường ống đo thực tế (mét)", "number", 'step="0.1" data-live="pipe"')}
					${f("pipe_standard", "Định mức gói (mét)", "number", 'step="0.1" data-live="pipe"')}
					<div class="sd-f"><label>Vượt định mức</label><b class="sd-pipe ${over ? "sd-red" : "sd-green"}">${over ? "+" + over.toFixed(1).replace(".", ",") + " m" : "Trong định mức"}</b></div>
				</div>
				<div class="sd-sec"><h2>2 · Điều kiện thi công &amp; phương án đề xuất</h2></div>
				<div class="sd-card sd-form">
					${f("building_rules", "Quy định Ban quản lý / tòa nhà", "area", "", true)}
					${f("height_method", "Phương tiện thi công cao độ")}
					${f("drilling_plan", "Khoan đục xuyên tường", "area")}
				</div>
				<div class="sd-sec"><h2>3 · Vật tư &amp; dụng cụ kỹ thuật theo khảo sát</h2></div>
				<div class="sd-tablewrap"><table class="sd-table sd-mat"><thead><tr><th style="width:22%">Hạng mục vật tư / thiết bị</th><th style="width:28%">Quy cách kỹ thuật</th><th style="width:12%">Số lượng</th><th style="width:18%">Tình trạng cấp</th><th style="width:16%">Phát sinh tạm tính (VNĐ / ghi chú)</th><th style="width:36px"></th></tr></thead><tbody>
				${(s.materials || []).map((m) => this.matRow(m)).join("")}</tbody></table></div>
				<div class="sd-btns"><button class="sd-btn" data-act="survey_add">+ Thêm vật tư</button></div>
				<div class="sd-sec"><h2>4 · Nhận xét &amp; ghi chú của Kỹ thuật viên hiện trường</h2></div>
				<div class="sd-card sd-form">
					${f("tech_note", "Nhận xét của kỹ thuật viên", "area", "", true)}
					<div class="sd-f"><label class="sd-check-label"><input type="checkbox" name="customer_signed" ${s.customer_signed ? "checked" : ""}> Khách hàng đã ký xác nhận sơ đồ phác thảo vị trí treo máy</label></div>
					${f("readiness", "Độ sẵn sàng thi công (%)", "number", 'min="0" max="100"')}
					<div class="sd-f"><label>Trạng thái khảo sát</label><select class="sd-select" name="status">${["Đang khảo sát", "Đã khảo sát"].map((x) => `<option ${s.status === x ? "selected" : ""}>${x}</option>`).join("")}</select></div>
				</div>
				<div class="sd-foot">
					<span class="sd-muted">Lưu biên bản sẽ đồng bộ trực tiếp vào hồ sơ đơn #${this.esc(o.order_code)}.</span>
					<span><button class="sd-btn" data-act="print">${this.svg("print", 14)}<span>In biên bản</span></button> <button class="sd-btn sd-btn-p" data-act="save_survey">${this.svg("save", 14)}<span>Lưu kết quả khảo sát</span></button></span>
				</div>`);
			this.live = () => {
				const a = parseFloat(this.$root.find("[name=pipe_length]").val()) || 0;
				const b = parseFloat(this.$root.find("[name=pipe_standard]").val()) || 0;
				const ov = Math.max(0, a - b);
				this.$root.find(".sd-pipe").toggleClass("sd-red", ov > 0).toggleClass("sd-green", !ov).text(ov ? "+" + ov.toFixed(1).replace(".", ",") + " m" : "Trong định mức");
			};
			if (s.survey_at) this.$root.find("[name=survey_at]").val(this.toInput(s.survey_at));
			this.autoResizeAreas();
		}).catch((e) => this.fail(e));
	}
	matRow(m) {
		m = m || {};
		const i = (n, ph) => `<td><input class="sd-input" data-m="${n}" value="${this.esc(m[n] || "")}" placeholder="${ph}"></td>`;
		return `<tr>${i("item", "Ống đồng…")}${i("spec", "Quy cách")}${i("qty", "SL")}${i("supply", "Sẵn kho / Theo xe")}${i("extra_cost", "Kèm combo / Phụ phí VNĐ")}<td><a role="button" tabindex="0" class="sd-btn" style="padding:0 8px;height:28px;" data-act="survey_del" title="Xóa dòng">✕</a></td></tr>`;
	}
	surveyAddRow() { this.$root.find(".sd-mat tbody").append(this.matRow()); }
	saveSurvey(el) {
		const c = this.cur, v = (n) => this.$root.find(`[name=${n}]`).val();
		const data = {};
		["technician", "building_type", "survey_reason", "indoor_pos", "outdoor_pos", "pipe_length", "pipe_standard", "building_rules", "height_method", "drilling_plan", "tech_note", "readiness", "status"].forEach((k) => (data[k] = v(k)));
		data.survey_at = this.fromInput(v("survey_at"));
		data.project = c.s.project;
		data.customer_signed = this.$root.find("[name=customer_signed]").is(":checked") ? 1 : 0;
		data.materials = this.$root.find(".sd-mat tbody tr").map((_, tr) => { const r = {}; $(tr).find("[data-m]").each((__, el2) => (r[$(el2).data("m")] = $(el2).val())); return r; }).get();
		this.callWrite(el, "save_survey", { name: c.name, batch_idx: c.idx, data: JSON.stringify(data) }).then((r) => { this.toast("Đã lưu kết quả khảo sát thành công! " + r.report_no); this.vSurvey(c.name, c.idx); });
	}

	/* ================================================================ 10. TƯƠNG TÁC MẠNG XÃ HỘI (FIGMA #1:653) */
	vSocial() {
		this.loading();
		this._socFilter = this._socFilter || { channel: "", status: "", urgency: "" };
		frappe.call({
			method: "frappe.client.get_list",
			args: {
				doctype: "DMX Social Interaction",
				fields: ["name", "channel", "interaction_time", "status", "urgency", "crm_lead", "crm_deal", "customer", "assigned_to", "message_content", "resolution_note"],
				order_by: "interaction_time desc",
				limit_page_length: 100,
			},
		}).then((r) => {
			this._socRows = r.message || [];
			if (!this._socSel || !this._socRows.some((x) => x.name === this._socSel)) {
				this._socSel = (this._socRows.find((x) => x.urgency === "Khẩn cấp") || this._socRows[0] || {}).name || null;
			}
			const urg = this._socRows.filter((x) => x.urgency === "Khẩn cấp" && x.status !== "Đã giải quyết").length;
			const open = this._socRows.filter((x) => x.status !== "Đã giải quyết").length;
			const done = this._socRows.filter((x) => x.status === "Đã giải quyết").length;
			const pills = `<span class="sd-kpi-pill is-red">Khẩn cấp <b>${urg}</b></span>
				<span class="sd-kpi-pill is-blue">Đang mở <b>${open}</b></span>
				<span class="sd-kpi-pill is-green">Đã giải quyết <b>${done}</b></span>`;
			const f = this._socFilter;
			const sel = (name, label, list, cur) => `<select data-live="${name}" class="sd-select">
				<option value="">${label}</option>${list.map((x) => `<option ${cur === x ? "selected" : ""}>${this.esc(x)}</option>`).join("")}</select>`;
			this.$root.html(`
				${this.tabs("social", pills, "", `<button class="sd-btn sd-btn-y" data-act="social_new">+ Ghi nhận</button>`)}
				<div class="sd-workspace">
					<div class="sd-filters">
						${sel("soc_channel", "Kênh tương tác", ["Zalo OA", "Facebook Fanpage", "TikTok", "Instagram"], f.channel)}
						${sel("soc_status", "Trạng thái", ["Mới", "Đang xử lý", "Đã giải quyết"], f.status)}
						${sel("soc_urgency", "Mức độ", ["Bình thường", "Khẩn cấp"], f.urgency)}
						<span class="sd-count sd-soc-count" style="margin-left:auto"></span>
					</div>
					<div class="sd-split-3862">
						<div class="sd-msg-list"></div>
						<aside class="sd-drawer sd-soc-detail"></aside>
					</div>
				</div>`);
			this.live = (el) => {
				const k = el.data("live");
				if (k === "soc_channel") this._socFilter.channel = el.val();
				if (k === "soc_status") this._socFilter.status = el.val();
				if (k === "soc_urgency") this._socFilter.urgency = el.val();
				this.renderSocial();
			};
			this.renderSocial();
		}).catch((e) => this.fail(e));
	}
	renderSocial() {
		const f = this._socFilter || {};
		const list = (this._socRows || []).filter((x) =>
			(!f.channel || x.channel === f.channel) &&
			(!f.status || x.status === f.status) &&
			(!f.urgency || x.urgency === f.urgency)
		);
		this.$root.find(".sd-soc-count").html(`<span>Hiển thị <b>${list.length}</b> / <b>${(this._socRows || []).length}</b> tương tác</span>`);
		if (!list.some((x) => x.name === this._socSel)) this._socSel = (list[0] || {}).name || null;
		this.$root.find(".sd-msg-list").html(list.map((x) => {
			const act = x.name === this._socSel;
			const urg = x.urgency === "Khẩn cấp";
			return `<div class="sd-msg-item ${act ? "is-active" : ""} ${urg ? "is-urgent" : ""}" role="button" tabindex="0" data-act="social_select" data-n="${this.esc(x.name)}">
				<div class="sd-between"><b>${this.esc(x.customer || x.crm_deal || x.crm_lead || x.name)}</b><span class="sd-badge ${urg ? "sd-red" : "sd-blue"}"><i></i>${this.esc(x.channel)}</span></div>
				<p class="sd-muted" style="margin:6px 0;color:var(--sd-text)">${this.esc((x.message_content || "").slice(0, 120))}</p>
				<div class="sd-between"><span class="sd-badge ${x.status === "Đã giải quyết" ? "sd-green" : x.status === "Đang xử lý" ? "sd-amber" : "sd-blue"}"><i></i>${this.esc(x.status)}</span><span class="sd-muted">${this.fdt(x.interaction_time)}</span></div>
			</div>`;
		}).join("") || '<div class="sd-card sd-empty">Không có tương tác nào khớp bộ lọc.</div>');
		const cur = list.find((x) => x.name === this._socSel);
		const $d = this.$root.find(".sd-soc-detail");
		if (!cur) return $d.html('<div class="sd-empty" style="padding:24px">Chọn một tương tác bên trái để xử lý.</div>');
		$d.html(`
			<div class="sd-drawer-head">
				<div><div class="sd-drawer-code">${this.esc(cur.name)}</div>
					<div style="margin-top:6px;display:flex;gap:6px;flex-wrap:wrap">
						<span class="sd-badge sd-blue"><i></i>${this.esc(cur.channel)}</span>
						<span class="sd-badge ${cur.urgency === "Khẩn cấp" ? "sd-red" : "sd-gray"}"><i></i>${this.esc(cur.urgency)}</span>
						<span class="sd-badge ${cur.status === "Đã giải quyết" ? "sd-green" : cur.status === "Đang xử lý" ? "sd-amber" : "sd-blue"}"><i></i>${this.esc(cur.status)}</span>
					</div>
				</div>
				<div class="sd-muted">${this.fdt(cur.interaction_time)}</div>
			</div>
			<div class="sd-drawer-box">
				<div><b>Khách hàng:</b> ${this.esc(cur.customer || "—")}</div>
				<div class="sd-muted" style="margin-top:4px">
					${cur.crm_deal ? `Deal: <a href="/app/crm-deal/${encodeURIComponent(cur.crm_deal)}" data-act="noop" style="color:var(--dmx-blue);font-weight:600">${this.esc(cur.crm_deal)}</a>` : ""}
					${cur.crm_lead ? ` · Lead: <a href="/app/crm-lead/${encodeURIComponent(cur.crm_lead)}" data-act="noop" style="color:var(--dmx-blue);font-weight:600">${this.esc(cur.crm_lead)}</a>` : ""}
					${cur.assigned_to ? ` · Phụ trách: <b>${this.esc(cur.assigned_to)}</b>` : ""}
				</div>
			</div>
			<label>Nội dung khách hàng</label>
			<div class="sd-card" style="background:var(--sd-surface);margin-bottom:12px">${this.esc(cur.message_content || "—")}</div>
			<label>Ghi chú xử lý</label>
			<textarea class="sd-input" name="soc_note" rows="3" placeholder="Nhập ghi chú xử lý thực tế...">${this.esc(cur.resolution_note || "")}</textarea>
			<div class="sd-btns">
				<a class="sd-btn" data-act="noop" href="/app/dmx-social-interaction/${encodeURIComponent(cur.name)}">Mở Form</a>
				${cur.status !== "Đang xử lý" ? `<button class="sd-btn sd-btn-p" data-act="social_status" data-n="${this.esc(cur.name)}" data-s="Đang xử lý">Đang xử lý</button>` : ""}
				${cur.status !== "Đã giải quyết" ? `<button class="sd-btn sd-btn-g" data-act="social_status" data-n="${this.esc(cur.name)}" data-s="Đã giải quyết">Đã giải quyết</button>` : ""}
			</div>`);
	}
	updateSocialStatus(name, status, el) {
		const note = this.$root.find("[name=soc_note]").val() || "";
		el.prop("disabled", true);
		Promise.resolve(frappe.call({
			method: "frappe.client.set_value",
			args: { doctype: "DMX Social Interaction", name, fieldname: { status, resolution_note: note } },
		})).then(() => { this.toast(`Đã cập nhật trạng thái: ${status}`); this.vSocial(); })
			.finally(() => el.prop("disabled", false));
	}
	newSocialModal() {
		const d = new frappe.ui.Dialog({
			title: "Ghi nhận tương tác MXH",
			fields: [
				{ fieldname: "channel", label: "Kênh tương tác", fieldtype: "Select", options: "Zalo OA\nFacebook Fanpage\nTikTok\nInstagram", reqd: 1, default: "Zalo OA" },
				{ fieldname: "urgency", label: "Mức độ", fieldtype: "Select", options: "Bình thường\nKhẩn cấp", reqd: 1, default: "Bình thường" },
				{ fieldname: "status", label: "Trạng thái", fieldtype: "Select", options: "Mới\nĐang xử lý\nĐã giải quyết", reqd: 1, default: "Mới" },
				{ fieldname: "customer", label: "Khách hàng", fieldtype: "Link", options: "Customer" },
				{ fieldname: "message_content", label: "Nội dung tin nhắn", fieldtype: "Text", reqd: 1 },
			],
			primary_action_label: "Lưu tương tác",
			primary_action: (v) => {
				frappe.call({ method: "frappe.client.insert", args: { doc: { doctype: "DMX Social Interaction", ...v } } })
					.then(() => { d.hide(); this.toast("Đã lưu tương tác mới"); this.vSocial(); });
			},
		});
		d.show();
	}

	/* ================================================================ 11. QUY TẮC TỰ ĐỘNG HÓA (FIGMA #9:2) */
	vAutomation(sub) {
		this.loading();
		frappe.call({
			method: "frappe.client.get_list",
			args: {
				doctype: "DMX Automation Rule",
				fields: ["name", "rule_name", "target_doctype", "trigger_type", "target_stage", "delay_hours", "enabled", "filter_field", "filter_operator", "filter_value", "trigger_count", "last_triggered_at"],
				order_by: "enabled desc, modified desc",
				limit_page_length: 100,
			},
		}).then((r) => {
			this._ruleRows = r.message || [];
			if (!this._ruleSel || !this._ruleRows.some((x) => x.name === this._ruleSel)) {
				this._ruleSel = (this._ruleRows[0] || {}).name || null;
			}
			const on = this._ruleRows.filter((x) => x.enabled).length;
			const total = this._ruleRows.length;
			const pills = `<span class="sd-kpi-pill is-green">${on}/${total} đang bật</span>`;
			this.$root.html(`
				${this.tabs("automation", pills, "", `<button class="sd-btn sd-btn-p" data-act="rule_new">+ Tạo quy tắc</button>`)}
				<div class="sd-workspace">
					<div class="sd-split-4555">
						<div class="sd-rule-list"></div>
						<aside class="sd-drawer sd-rule-detail"></aside>
					</div>
				</div>`);
			this.renderAutomationList();
			this.renderAutomationDetail();
			if (sub === "new") this.newRuleModal();
		}).catch((e) => this.fail(e));
	}
	renderAutomationList() {
		const cards = (this._ruleRows || []).map((x) => {
			const trig = x.delay_hours && ["After creation", "After last update", "Based on date field"].includes(x.trigger_type)
				? `${x.trigger_type} ${x.delay_hours}h`
				: x.trigger_type;
			return `
			<div class="sd-rule-card ${x.name === this._ruleSel ? "is-active" : ""}" role="button" tabindex="0" data-act="rule_select" data-n="${this.esc(x.name)}">
				<div class="sd-between"><b>${this.esc(x.rule_name || x.name)}</b>${x.enabled ? "" : '<span class="sd-badge sd-gray"><i></i>Đang tắt</span>'}</div>
				<div class="sd-rule-tags">
					<span class="sd-rule-tag is-blue">${this.esc(trig || "—")}</span>
					<span class="sd-rule-tag">${this.esc(x.target_doctype || "—")}</span>
				</div>
			</div>`;
		}).join("");
		this.$root.find(".sd-rule-list").html(`
			<h2 class="sd-rule-sec-title">Quy tắc đang bật</h2>
			${cards || '<div class="sd-card sd-empty">Chưa có quy tắc tự động hóa nào.</div>'}`);
	}
	renderAutomationDetail() {
		this.renderAutomationList();
		const $d = this.$root.find(".sd-rule-detail");
		if (!this._ruleSel) return $d.html('<div class="sd-empty" style="padding:24px">Chọn một quy tắc bên trái để xem chi tiết.</div>');
		$d.html('<div class="sd-loading" style="padding:24px">Đang tải quy tắc…</div>');
		frappe.call({ method: "frappe.client.get", args: { doctype: "DMX Automation Rule", name: this._ruleSel } }).then((r) => {
			const doc = r.message;
			const acts = doc.actions || [];
			$d.html(`
				<div class="sd-drawer-head">
					<div><div class="sd-drawer-code">${this.esc(doc.rule_name || doc.name)}</div>
						<div style="margin-top:4px"><span class="sd-badge ${doc.enabled ? "sd-green" : "sd-gray"}"><i></i>${doc.enabled ? "Đang bật" : "Đang tắt"}</span></div>
					</div>
					<div class="sd-actions">
						<button class="sd-btn ${doc.enabled ? "" : "sd-btn-g"}" data-act="rule_toggle" data-n="${this.esc(doc.name)}" data-en="${doc.enabled ? 0 : 1}">${doc.enabled ? "Tắt quy tắc" : "Bật quy tắc"}</button>
						<a class="sd-btn sd-btn-p" data-act="noop" href="/app/dmx-automation-rule/${encodeURIComponent(doc.name)}">Chỉnh sửa</a>
					</div>
				</div>
				<div class="sd-form" style="margin-bottom:14px">
					<div><label>Đối tượng áp dụng</label><b>${this.esc(doc.target_doctype)}</b></div>
					<div><label>Điều kiện kích hoạt</label><b>${this.esc(doc.trigger_type)}</b></div>
					<div><label>Điều kiện lọc</label><b>${doc.filter_field ? `${this.esc(doc.filter_field)} ${this.esc(doc.filter_operator || "")} ${this.esc(doc.filter_value || "")}` : "Áp dụng tất cả"}</b></div>
					<div><label>Số lần kích hoạt</label><b>${doc.trigger_count || 0}</b> <span class="sd-muted">${doc.last_triggered_at ? "· " + this.fdt(doc.last_triggered_at) : ""}</span></div>
					${doc.pain_point ? `<div class="sd-span2"><label>Pain Point (B1/B9)</label><b>${this.esc(doc.pain_point)}</b></div>` : ""}
				</div>
				<h3 style="margin-bottom:8px">Hành động thực thi (${acts.length})</h3>
				<div class="sd-tablewrap"><table class="sd-table"><thead><tr><th>Loại hành động</th><th>Loại hoạt động</th><th>Trường / Nội dung</th></tr></thead><tbody>
					${acts.map((a) => `<tr><td><b>${this.esc(a.action_type)}</b></td><td>${this.esc(a.activity_type || "—")}</td><td class="sd-muted">${this.esc(a.activity_summary || a.target_field || a.message_template || a.webhook_url || "—")}</td></tr>`).join("") || '<tr><td colspan="3" class="sd-empty" style="padding:16px">Chưa cấu hình hành động.</td></tr>'}
				</tbody></table></div>`);
		}).catch((e) => $d.html(`<div class="sd-empty">Không tải được quy tắc: ${this.esc((e && e.message) || "")}</div>`));
	}
	toggleRule(name, enabled, el) {
		el.prop("disabled", true);
		Promise.resolve(frappe.call({ method: "frappe.client.set_value", args: { doctype: "DMX Automation Rule", name, fieldname: "enabled", value: enabled } }))
			.then(() => { this.toast(enabled ? "Đã bật quy tắc" : "Đã tắt quy tắc"); this.vAutomation(); })
			.finally(() => el.prop("disabled", false));
	}
	closeModal() {
		this.$root.find(".sd-modal-backdrop").remove();
		$(document).off("keydown.dmxModal");
	}
	ruleActionRowHtml(row = {}) {
		const types = ["Create Activity", "Send Message", "Update Record", "Add Followers", "Create Record", "Send Webhook Notification"];
		const cur = row.action_type || "Create Activity";
		return `<tr>
			<td style="width:192px">
				<select class="sd-mselect sd-mselect-sm" name="act_type">
					${types.map((t) => `<option value="${this.esc(t)}" ${t === cur ? "selected" : ""}>${this.esc(t)}</option>`).join("")}
				</select>
			</td>
			<td><input type="text" class="sd-minput sd-minput-sm" name="act_summary" value="${this.esc(row.summary || "")}" placeholder="Nhập tóm tắt / nội dung hành động..." /></td>
			<td style="width:224px"><input type="text" class="sd-minput sd-minput-sm" name="act_due_assign" value="${this.esc(row.due_assign || "")}" placeholder="VD: 3 ngày • NV phụ trách" /></td>
			<td class="r"><button type="button" class="sd-mact-del" title="Xóa hành động" aria-label="Xóa hành động" data-act="rule_modal_del_act">${this.svg("trash", 16)}</button></td>
		</tr>`;
	}
	addRuleModalActionRow() {
		const $tb = this.$root.find(".sd-mact-table tbody");
		if ($tb.length) $tb.append(this.ruleActionRowHtml({ action_type: "Create Activity", summary: "", due_assign: "1 ngày • NV phụ trách" }));
	}
	newRuleModal() {
		this.closeModal();
		const fields = ["deal_value", "status", "source", "territory", "lead_name", "organization", "annual_revenue", "email", "mobile_no", ""];
		const ops = [">=", "<=", "contains", "equals", "not equals", "in", "is set"];
		const triggers = ["Stage is set to", "On create", "On create and edit", "After creation", "After last update", "Based on date field", "On webhook"];
		const painPoints = [
			"PP1 — Lead đa kênh dễ bị bỏ sót nếu không gọi nhắc trong 24h",
			"PP1 — Khách hàng cân nhắc báo giá nhưng sales quên gọi bám sát sau 3 ngày",
			"PP2 — Thời gian phản hồi đầu tiên vượt SLA 30 phút làm giảm tỷ lệ chuyển đổi",
			"PP2 — Đơn dự án B2B / VIP giá trị lớn cần Trưởng nhóm hỗ trợ duyệt giá & công nợ sớm",
			"PP3 — Cơ hội bị treo lâu ngày (14 ngày) không chăm sóc gây sai lệch dự báo doanh thu",
			"PP3 — Cơ hội quá hạn dự kiến chốt (Expected Closing) làm báo cáo Forecast thiếu tin cậy",
			"B1/C7 — Tự động tạo lịch gọi nhắc Lead cá nhân theo MSSV trong 24h",
			"B6/A8 — Đồng bộ tức thời khách đăng ký tư vấn từ WordPress về CRM Lead",
			"B5/A7 — Ghi nhận tức thời thành tích chốt đơn lên nhóm Telegram & phản hồi log về CRM",
			"B10 — Nhắc lịch bảo dưỡng định kỳ 90/180 ngày & chăm sóc sau bán để tăng tỷ lệ quay lại",
		];
		const html = `
		<div class="sd-modal-backdrop" data-act="rule_modal_close" role="dialog" aria-modal="true" aria-labelledby="sd-rule-modal-title">
			<div class="sd-modal" data-act="noop">
				<div class="sd-modal-head">
					<div class="sd-modal-head-l">
						<span class="sd-modal-ico">${this.svg("code", 20)}</span>
						<h3 id="sd-rule-modal-title" class="sd-modal-title">Tạo quy tắc mới</h3>
					</div>
					<button type="button" class="sd-modal-close" aria-label="Đóng" data-act="rule_modal_close">${this.svg("close", 16)}</button>
				</div>
				<div class="sd-modal-body">
					<div class="sd-modal-grid2">
						<div class="sd-modal-col">
							<div class="sd-mfield">
								<label class="sd-mlabel" for="sd-r-name">Tên quy tắc <span class="req">*</span></label>
								<input id="sd-r-name" type="text" class="sd-minput" name="rule_name" placeholder="VD: Nhắc gọi lead - 24521756" />
							</div>
							<div class="sd-mfield">
								<label class="sd-mlabel" for="sd-r-model">Model áp dụng <span class="req">*</span></label>
								<select id="sd-r-model" class="sd-mselect" name="target_doctype">
									<option value="CRM Lead" selected>CRM Lead</option>
									<option value="CRM Deal">CRM Deal</option>
								</select>
							</div>
							<div class="sd-mfield">
								<label class="sd-mlabel" for="sd-r-trig">Loại Trigger <span class="req">*</span></label>
								<select id="sd-r-trig" class="sd-mselect" name="trigger_type">
									${triggers.map((t) => `<option value="${this.esc(t)}">${this.esc(t)}</option>`).join("")}
								</select>
							</div>
							<div class="sd-mfield">
								<label class="sd-mlabel" for="sd-r-delay">Giai đoạn / Độ trễ (giờ)</label>
								<input id="sd-r-delay" type="text" class="sd-minput" name="stage_or_delay" value="24" placeholder="VD: 24 hoặc Báo giá" />
							</div>
						</div>
						<div class="sd-modal-col">
							<div class="sd-mfield">
								<span class="sd-mlabel">Điều kiện lọc (Domain)</span>
								<div class="sd-mdomain-row">
									<div class="sd-mdomain-cell">
										<label class="sd-msublabel" for="sd-r-ff">Trường</label>
										<select id="sd-r-ff" class="sd-mselect sd-mselect-sm" name="filter_field">
											${fields.map((f) => `<option value="${this.esc(f)}">${this.esc(f || "Không lọc")}</option>`).join("")}
										</select>
									</div>
									<div class="sd-mdomain-cell">
										<label class="sd-msublabel" for="sd-r-fo">Toán tử</label>
										<select id="sd-r-fo" class="sd-mselect sd-mselect-sm" name="filter_operator">
											${ops.map((o) => `<option value="${this.esc(o)}">${this.esc(o)}</option>`).join("")}
										</select>
									</div>
									<div class="sd-mdomain-cell">
										<label class="sd-msublabel" for="sd-r-fv">Giá trị</label>
										<input id="sd-r-fv" type="text" class="sd-minput sd-minput-sm" name="filter_value" value="1.000.000" />
									</div>
								</div>
							</div>
							<div class="sd-mfield">
								<label class="sd-mlabel" for="sd-r-pp">Pain Point (B1/B9)</label>
								<select id="sd-r-pp" class="sd-mselect" name="pain_point">
									${painPoints.map((p) => `<option value="${this.esc(p)}">${this.esc(p)}</option>`).join("")}
									<option value="__custom__">Khác (tự nhập mô tả Pain Point)...</option>
								</select>
								<input id="sd-r-pp-custom" type="text" class="sd-minput" name="pain_point_custom" placeholder="Nhập mô tả Pain Point tùy chỉnh..." style="display:none;margin-top:6px" />
							</div>
							<div class="sd-mtoggle-wrap">
								<div class="sd-mtoggle-card">
									<span class="sd-mlabel">Đang bật</span>
									<button type="button" class="sd-switch is-on" role="switch" aria-checked="true" aria-label="Đang bật" data-act="rule_modal_toggle" data-enabled="1">
										<span class="sd-switch-thumb"></span>
									</button>
								</div>
							</div>
						</div>
					</div>
					<div class="sd-mact-sec">
						<div class="sd-mact-head">
							<h4>Danh sách hành động</h4>
							<button type="button" class="sd-mact-add" data-act="rule_modal_add_act">+ Thêm hành động</button>
						</div>
						<div class="sd-mact-box">
							<table class="sd-mact-table">
								<thead>
									<tr>
										<th style="width:192px">Loại hành động</th>
										<th>Tham số / Tóm tắt</th>
										<th style="width:224px">Hạn (ngày) / Người nhận</th>
										<th class="r">Xóa</th>
									</tr>
								</thead>
								<tbody>
									${this.ruleActionRowHtml({ action_type: "Create Activity", summary: "Gọi nhắc khách hàng chốt đơn", due_assign: "3 ngày • NV phụ trách" })}
									${this.ruleActionRowHtml({ action_type: "Send Message", summary: "Gửi tin Zalo OA kèm mã giảm", due_assign: "0 ngày • SĐT khách" })}
								</tbody>
							</table>
						</div>
					</div>
					<div class="sd-modal-foot">
						<button type="button" class="sd-modal-btn" data-act="rule_modal_close">Hủy</button>
						<button type="button" class="sd-modal-btn is-primary" data-act="rule_modal_save">${this.svg("check", 16)}<span>Lưu quy tắc</span></button>
					</div>
				</div>
			</div>
		</div>`;
		this.$root.append(html);
		this.$root.find("#sd-r-pp").on("change", function () {
			const isCustom = $(this).val() === "__custom__";
			const $inp = $("#sd-r-pp-custom").toggle(isCustom);
			if (isCustom) $inp.trigger("focus");
		});
		$(document).on("keydown.dmxModal", (e) => { if (e.key === "Escape") this.closeModal(); });
	}
	saveRuleModal(el) {
		const $m = this.$root.find(".sd-modal");
		const rule_name = ($m.find("[name=rule_name]").val() || "").trim();
		if (!rule_name) {
			this.toast("Vui lòng nhập Tên quy tắc", "orange");
			return $m.find("[name=rule_name]").trigger("focus");
		}
		const target_doctype = $m.find("[name=target_doctype]").val() || "CRM Lead";
		const trigger_type = $m.find("[name=trigger_type]").val() || "Stage is set to";
		const stageOrDelay = ($m.find("[name=stage_or_delay]").val() || "").trim();
		const filter_field = ($m.find("[name=filter_field]").val() || "").trim();
		const filter_operator = $m.find("[name=filter_operator]").val() || ">=";
		let filter_value = ($m.find("[name=filter_value]").val() || "").trim();
		if (filter_field && [">=", "<="].includes(filter_operator) && /^[\d.,\s]+$/.test(filter_value)) {
			filter_value = filter_value.replace(/\./g, "").replace(/,/g, ".").replace(/\s+/g, "");
		}
		const ppSel = ($m.find("[name=pain_point]").val() || "").trim();
		const pain_point = ppSel === "__custom__" ? ($m.find("[name=pain_point_custom]").val() || "").trim() : ppSel;
		const enabled = $m.find(".sd-switch").hasClass("is-on") ? 1 : 0;

		const actions = [];
		$m.find(".sd-mact-table tbody tr").each((_, tr) => {
			const $tr = $(tr);
			const action_type = $tr.find("[name=act_type]").val() || "Create Activity";
			const summary = ($tr.find("[name=act_summary]").val() || "").trim();
			const dueRaw = ($tr.find("[name=act_due_assign]").val() || "").trim();
			const dueMatch = dueRaw.match(/-?\d+/);
			const emailMatch = dueRaw.match(/[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}/i);
			const act = { action_type };
			if (action_type === "Create Activity") {
				act.activity_type = "Call";
				act.activity_summary = summary || `Theo dõi ${rule_name}`;
				act.due_in_days = dueMatch ? parseInt(dueMatch[0], 10) : 1;
				if (emailMatch) act.assign_to_user = emailMatch[0];
			} else if (action_type === "Send Message") {
				act.message_template = summary;
			} else if (action_type === "Update Record" || action_type === "Create Record") {
				const parts = summary.split("=");
				act.target_field = parts.length > 1 ? parts[0].trim() : "tag";
				act.target_value = parts.length > 1 ? parts.slice(1).join("=").trim() : summary;
			} else if (action_type === "Send Webhook Notification") {
				if (/^https?:\/\//i.test(summary)) act.webhook_url = summary;
				else act.message_template = summary;
			} else if (action_type === "Add Followers" && emailMatch) {
				act.assign_to_user = emailMatch[0];
			}
			actions.push(act);
		});
		if (!actions.length) return this.toast("Vui lòng thêm ít nhất 1 hành động", "orange");

		const doc = {
			doctype: "DMX Automation Rule",
			rule_name,
			target_doctype,
			trigger_type,
			enabled,
			filter_field,
			filter_operator: filter_field ? filter_operator : "",
			filter_value: filter_field ? filter_value : "",
			pain_point,
			actions,
		};
		if (trigger_type === "Stage is set to" && stageOrDelay && !/^-?\d+$/.test(stageOrDelay)) {
			doc.target_stage = stageOrDelay;
		} else if (stageOrDelay && /^-?\d+$/.test(stageOrDelay)) {
			doc.delay_hours = parseInt(stageOrDelay, 10);
		} else if (stageOrDelay) {
			doc.target_stage = stageOrDelay;
		}

		el.prop("disabled", true);
		Promise.resolve(frappe.call({ method: "frappe.client.insert", args: { doc } }))
			.then((r) => {
				this.closeModal();
				this.toast("Đã tạo quy tắc mới");
				this._ruleSel = r.message && r.message.name;
				this.vAutomation();
			})
			.catch((e) => {
				const msg = (e && e.message) || "Không lưu được quy tắc, vui lòng kiểm tra lại.";
				this.toast(msg, "red");
			})
			.finally(() => el.prop("disabled", false));
	}

	/* ================================================================ 11B. THIẾT BỊ & BẢO DƯỠNG KH (FIGMA #9:205) */
	formatPhone(p) {
		const d = String(p || "").replace(/\D+/g, "");
		if (d.length === 10) return `${d.slice(0, 4)} ${d.slice(4, 7)} ${d.slice(7)}`;
		return p || "—";
	}
	isAppliancesRoute() {
		const route = frappe.get_route();
		return route[0] === "dmx-dispatch" && route[1] === "appliances";
	}
	applianceTabs(disabled = false) {
		const attr = disabled ? " disabled" : "";
		return this.tabs("appliances", "", "", `
			<button type="button" class="sd-app-btn" data-act="app_sync"${attr}>${this.svg("refresh", 16)}<span>Đồng bộ từ Hóa đơn</span></button>
			<button type="button" class="sd-app-btn is-soft" data-act="app_scan"${attr}>${this.svg("bell", 16)}<span>Quét nhắc bảo dưỡng 90/180 ngày</span></button>
			<button type="button" class="sd-app-btn is-primary" data-act="app_new"${attr}>+ Thêm thiết bị</button>`);
	}
	vAppliances() {
		if (!this.isAppliancesRoute()) return;
		const request = this._appRequest = (this._appRequest || 0) + 1;
		const isCurrent = () => this.isAppliancesRoute() && this._appRequest === request;
		this.live = null;
		this.$root.html(`${this.applianceTabs(true)}<div class="sd-loading" role="status">Đang tải dữ liệu…</div>`);
		if (!this._appFilter) this._appFilter = { search: "", cycle: "", status: "", sort: "asc" };
		frappe.call({
			method: "frappe.client.get_list",
			args: {
				doctype: "DMX Customer Appliance",
				fields: ["name", "customer", "customer_phone", "customer_email", "item_code", "item_name", "sales_invoice", "purchase_date", "maintenance_cycle", "cycle_days", "next_due_date", "warranty_expiry_date", "reminder_status", "linked_deal"],
				order_by: "next_due_date asc",
				limit_page_length: 500,
			},
		}).then((r) => {
			if (!isCurrent()) return;
			this._appRows = r.message || [];
			const total = this._appRows.length;
			const pending = this._appRows.filter((x) => x.reminder_status === "Chờ đến hạn").length;
			const dealCount = this._appRows.filter((x) => x.linked_deal || x.reminder_status === "Đã tạo Deal & Gửi mail").length;
			const covered = this._appRows.filter((x) => x.linked_deal || ["Đã tạo Deal & Gửi mail", "Đã hoàn tất"].includes(x.reminder_status)).length;
			const pct = total ? ((covered / total) * 100).toFixed(1).replace(".", ",") : "0,0";
			const f = this._appFilter;

			this.$root.html(`
				${this.applianceTabs()}
				<div class="sd-workspace">
					<p class="sd-app-sub" style="margin:0 0 16px">Theo dõi chu kỳ vệ sinh máy lạnh (180 ngày) và thay lõi lọc nước (90 ngày) tự động từ Hóa đơn.</p>
					<section class="sd-app-kpis" aria-label="Chỉ số tổng quan thiết bị và bảo dưỡng">
						<article class="sd-app-kpi">
							<div class="sd-app-kpi-l">
								<span class="sd-app-kpi-lbl">Tổng thiết bị theo dõi</span>
								<div class="sd-app-kpi-valrow"><span class="sd-app-kpi-val">${total}</span></div>
							</div>
							<span class="sd-app-kpi-ico is-blue">${this.svg("monitor", 20)}</span>
						</article>
						<article class="sd-app-kpi">
							<div class="sd-app-kpi-l">
								<span class="sd-app-kpi-lbl">Sắp / Chờ đến hạn</span>
								<div class="sd-app-kpi-valrow">
									<span class="sd-app-kpi-val is-amber">${pending}</span>
									<span class="sd-app-kpi-pill is-amber">Cần nhắc</span>
								</div>
							</div>
							<span class="sd-app-kpi-ico is-amber">${this.svg("clock", 20)}</span>
						</article>
						<article class="sd-app-kpi">
							<div class="sd-app-kpi-l">
								<span class="sd-app-kpi-lbl">Đã tạo Deal bảo dưỡng</span>
								<div class="sd-app-kpi-valrow">
									<span class="sd-app-kpi-val is-blue">${dealCount}</span>
									<span class="sd-app-kpi-pill is-blue">Đang xử lý</span>
								</div>
							</div>
							<span class="sd-app-kpi-ico is-blue">${this.svg("file_check", 20)}</span>
						</article>
						<article class="sd-app-kpi">
							<div class="sd-app-kpi-l">
								<span class="sd-app-kpi-lbl">Tỷ lệ phủ nhắc lịch</span>
								<div class="sd-app-kpi-valrow">
									<span class="sd-app-kpi-val is-green">${pct}%</span>
									<span class="sd-app-kpi-pill is-green">Đạt chuẩn</span>
								</div>
							</div>
							<span class="sd-app-kpi-ico is-green">${this.svg("check_circle", 20)}</span>
						</article>
					</section>
					<section class="sd-app-card" aria-label="Danh sách thiết bị và lịch bảo dưỡng">
						<div class="sd-app-toolbar">
							<div class="sd-app-search">
								<span class="sd-app-search-ico">${this.svg("search", 16)}</span>
								<input type="search" data-live="1" name="app_search" value="${this.esc(f.search)}" placeholder="Tìm theo tên thiết bị, khách hàng, mã hồ sơ..." />
							</div>
							<div class="sd-app-filters">
								<select class="sd-app-select" data-live="1" name="app_cycle" aria-label="Lọc theo chu kỳ">
									<option value="" ${!f.cycle ? "selected" : ""}>Chu kỳ: Tất cả</option>
									<option value="90" ${f.cycle === "90" ? "selected" : ""}>Chu kỳ: 90 ngày</option>
									<option value="180" ${f.cycle === "180" ? "selected" : ""}>Chu kỳ: 180 ngày</option>
								</select>
								<select class="sd-app-select" data-live="1" name="app_status" aria-label="Lọc theo trạng thái">
									<option value="" ${!f.status ? "selected" : ""}>Trạng thái: Tất cả</option>
									<option value="Chờ đến hạn" ${f.status === "Chờ đến hạn" ? "selected" : ""}>Trạng thái: Chờ đến hạn</option>
									<option value="Đã tạo Deal & Gửi mail" ${f.status === "Đã tạo Deal & Gửi mail" ? "selected" : ""}>Trạng thái: Đã tạo Deal</option>
									<option value="Đã hoàn tất" ${f.status === "Đã hoàn tất" ? "selected" : ""}>Trạng thái: Đã hoàn tất</option>
									<option value="Đã thu hồi / Đổi trả" ${f.status === "Đã thu hồi / Đổi trả" ? "selected" : ""}>Trạng thái: Đã thu hồi</option>
								</select>
								<select class="sd-app-select" data-live="1" name="app_sort" aria-label="Sắp xếp theo ngày đến hạn">
									<option value="asc" ${f.sort === "asc" ? "selected" : ""}>Sắp xếp: Ngày đến hạn gần nhất</option>
									<option value="desc" ${f.sort === "desc" ? "selected" : ""}>Sắp xếp: Ngày đến hạn xa nhất</option>
									<option value="name" ${f.sort === "name" ? "selected" : ""}>Sắp xếp: Mã hồ sơ mới nhất</option>
								</select>
							</div>
						</div>
						<div class="sd-app-tablewrap">
							<table class="sd-app-table">
								<thead>
									<tr>
										<th>Mã &amp; Thiết bị</th>
										<th>Khách hàng</th>
										<th>Chu kỳ</th>
										<th>Ngày đến hạn tiếp theo</th>
										<th>Trạng thái nhắc</th>
										<th class="r">Deal liên kết / Thao tác</th>
									</tr>
								</thead>
								<tbody class="sd-app-tbody"></tbody>
							</table>
						</div>
					</section>
				</div>`);
			this.live = ($el) => {
				const nm = $el.attr("name");
				if (nm === "app_search") this._appFilter.search = $el.val() || "";
				if (nm === "app_cycle") this._appFilter.cycle = $el.val() || "";
				if (nm === "app_status") this._appFilter.status = $el.val() || "";
				if (nm === "app_sort") this._appFilter.sort = $el.val() || "asc";
				this.renderAppliancesTable();
			};
			this.renderAppliancesTable();
		}).catch((e) => {
			if (!isCurrent()) return;
			this.$root.html(`${this.applianceTabs(true)}<div class="sd-empty" role="alert">Không tải được danh sách thiết bị. ${this.esc((e && e.message) || "")}</div>`);
		});
	}
	renderAppliancesTable() {
		const f = this._appFilter || {};
		const q = (f.search || "").trim().toLowerCase();
		const today = new Date();
		today.setHours(0, 0, 0, 0);

		let rows = (this._appRows || []).filter((x) => {
			const cDays = String(x.cycle_days || ((x.maintenance_cycle || "").includes("90") ? 90 : 180));
			if (f.cycle && cDays !== f.cycle) return false;
			if (f.status && x.reminder_status !== f.status) return false;
			if (q) {
				const hay = `${x.name || ""} ${x.item_name || ""} ${x.item_code || ""} ${x.customer || ""} ${x.customer_phone || ""} ${x.linked_deal || ""}`.toLowerCase();
				if (!hay.includes(q)) return false;
			}
			return true;
		});

		rows = rows.slice().sort((a, b) => {
			if (f.sort === "desc") return String(b.next_due_date || "").localeCompare(String(a.next_due_date || ""));
			if (f.sort === "name") return String(b.name || "").localeCompare(String(a.name || ""));
			return String(a.next_due_date || "").localeCompare(String(b.next_due_date || ""));
		});

		const statusMeta = (s) => {
			if (s === "Chờ đến hạn") return { cls: "is-wait", text: "Chờ đến hạn" };
			if (s === "Đã tạo Deal & Gửi mail") return { cls: "is-deal", text: "Đã tạo Deal" };
			if (s === "Đã hoàn tất") return { cls: "is-done", text: "Đã hoàn tất" };
			return { cls: "is-revoked", text: s || "Khác" };
		};

		const html = rows.map((x) => {
			const is90 = Number(x.cycle_days) === 90 || (x.maintenance_cycle || "").includes("90");
			const cat = is90 ? "Máy lọc nước" : "Máy lạnh";
			const dueDate = this.parse(x.next_due_date);
			const diffDays = dueDate ? Math.round((dueDate - today) / 86400000) : 999;
			const isSoon = diffDays <= 10;
			const st = statusMeta(x.reminder_status);
			const actionCell = x.linked_deal
				? `<a class="sd-app-deal-link" data-act="noop" href="/app/crm-deal/${encodeURIComponent(x.linked_deal)}">${this.esc(x.linked_deal)}</a>`
				: `<a class="sd-app-detail-btn" data-act="noop" href="/app/dmx-customer-appliance/${encodeURIComponent(x.name)}">Xem chi tiết</a>`;
			return `<tr>
				<td>
					<div class="sd-app-name">${this.esc(x.item_name || x.item_code || x.name)}</div>
					<div class="sd-app-meta">${this.esc(x.name)} · ${cat}</div>
				</td>
				<td>
					<div class="sd-app-cust">${this.esc(x.customer || "—")}</div>
					<div class="sd-app-meta">${this.esc(this.formatPhone(x.customer_phone))}</div>
				</td>
				<td><span class="sd-app-pill ${is90 ? "is-90" : "is-180"}">${is90 ? "90 ngày" : "180 ngày"}</span></td>
				<td><span class="sd-app-due ${isSoon ? "is-soon" : ""}">${this.esc(this.fdate(x.next_due_date) || "—")}</span></td>
				<td><span class="sd-app-pill ${st.cls}">${this.esc(st.text)}</span></td>
				<td class="r">${actionCell}</td>
			</tr>`;
		}).join("");

		this.$root.find(".sd-app-tbody").html(
			html || '<tr><td colspan="6" class="sd-empty" style="padding:32px">Chưa có thiết bị nào khớp bộ lọc.</td></tr>'
		);
	}
	syncAppliances(el) {
		el.prop("disabled", true);
		Promise.resolve(frappe.call({ method: "dmx_crm_custom.api_a49.sync_existing_invoices_to_appliances" }))
			.then((r) => {
				const cnt = (r.message && r.message.synced_count) || 0;
				this.toast(cnt ? `Đã đồng bộ thêm ${cnt} thiết bị từ Hóa đơn.` : "Tất cả hóa đơn đã được đồng bộ.");
				this.vAppliances();
			})
			.catch((e) => this.toast((e && e.message) || "Đồng bộ hóa đơn thất bại.", "red"))
			.finally(() => el.prop("disabled", false));
	}
	scanAppliances(el) {
		el.prop("disabled", true);
		Promise.resolve(frappe.call({ method: "dmx_crm_custom.api_a49.run_maintenance_reminder_job" }))
			.then((r) => {
				const cnt = (r.message && r.message.processed_count) || 0;
				this.toast(cnt ? `Đã quét và tạo ${cnt} Deal nhắc bảo dưỡng.` : "Không có thiết bị mới đến hạn trong 7 ngày tới.");
				this.vAppliances();
			})
			.catch((e) => this.toast((e && e.message) || "Quét nhắc bảo dưỡng thất bại.", "red"))
			.finally(() => el.prop("disabled", false));
	}
	newApplianceModal() {
		const d = new frappe.ui.Dialog({
			title: "Thêm thiết bị theo dõi bảo dưỡng",
			fields: [
				{ fieldname: "customer", label: "Khách hàng", fieldtype: "Link", options: "Customer", reqd: 1 },
				{ fieldname: "item_code", label: "Sản phẩm", fieldtype: "Link", options: "Item", reqd: 1 },
				{ fieldname: "purchase_date", label: "Ngày mua / Lắp đặt", fieldtype: "Date", default: frappe.datetime.get_today(), reqd: 1 },
				{ fieldname: "maintenance_cycle", label: "Chu kỳ bảo dưỡng", fieldtype: "Select", options: "90 ngày - Thay lõi lọc nước\n180 ngày - Vệ sinh máy lạnh", default: "90 ngày - Thay lõi lọc nước", reqd: 1 },
				{ fieldname: "notes", label: "Ghi chú kỹ thuật", fieldtype: "Small Text" },
			],
			primary_action_label: "Lưu thiết bị",
			primary_action: (v) => {
				const cycle_days = (v.maintenance_cycle || "").includes("90") ? 90 : 180;
				const next_due_date = frappe.datetime.add_days(v.purchase_date, cycle_days);
				frappe.call({
					method: "frappe.client.insert",
					args: {
						doc: {
							doctype: "DMX Customer Appliance",
							...v,
							cycle_days,
							next_due_date,
							reminder_status: "Chờ đến hạn",
						},
					},
				}).then(() => { d.hide(); this.toast("Đã thêm thiết bị theo dõi mới"); this.vAppliances(); });
			},
		});
		d.show();
	}

	/* ================================================================ 12. NHÂN VIÊN ẢO AI AGENT (FIGMA #1:379) */
	vAIAgent() {
		this.loading();
		Promise.all([
			frappe.call({
				method: "frappe.client.get_list",
				args: {
					doctype: "DMX AI Agent Log",
					fields: ["name", "agent_role", "skill_executed", "reference_doctype", "reference_docname", "ai_score", "llm_provider", "executed_by", "analysis_summary", "suggested_script", "creation"],
					order_by: "creation desc",
					limit_page_length: 50,
				},
			}),
			frappe.call({ method: "frappe.client.get_list", args: { doctype: "CRM Deal", fields: ["name", "organization", "status"], order_by: "modified desc", limit_page_length: 25 } }),
			frappe.call({ method: "frappe.client.get_list", args: { doctype: "CRM Lead", fields: ["name", "first_name", "last_name", "status"], order_by: "modified desc", limit_page_length: 25 } }),
		]).then(([logRes, dealRes, leadRes]) => {
			this._aiLogs = logRes.message || [];
			const deals = dealRes.message || [];
			const leads = leadRes.message || [];
			const lastAudit = this._aiLogs.find((x) => (x.agent_role || "").includes("Auditor"));
			const curTarget = this._aiTarget || "";
			const pills = `<span class="sd-kpi-pill is-blue">Nhật ký AI <b>${this._aiLogs.length}</b></span>`;
			this.$root.html(`
				${this.tabs("ai_agent", pills, "", `<button class="sd-btn sd-btn-p" data-act="ai_run_auditor">Chạy AI Kiểm toán Pipeline &amp; SLA</button>`)}
				<div class="sd-workspace">
					<div class="sd-ai-grid">
						<div class="sd-card">
							<div class="sd-between" style="padding-bottom:10px;border-bottom:1px solid var(--sd-border);margin-bottom:12px">
								<div><h3 style="margin:0">DMX Sales Copilot</h3><span class="sd-muted">Tư vấn &amp; Chấm điểm</span></div>
								<span class="sd-badge sd-blue"><i></i>CRM Lead / Deal</span>
							</div>
							<div class="sd-form" style="margin-bottom:10px">
								<div><label>Đối tượng</label>
									<select class="sd-select" name="ai_ref_target" data-live="ai_ref_target">
										${deals.map((d) => `<option value="CRM Deal::${this.esc(d.name)}" ${("CRM Deal::" + d.name) === curTarget ? "selected" : ""}>Deal: ${this.esc(d.name)}${d.organization ? " — " + this.esc(d.organization) : ""}</option>`).join("")}
										${leads.map((l) => `<option value="CRM Lead::${this.esc(l.name)}" ${("CRM Lead::" + l.name) === curTarget ? "selected" : ""}>Lead: ${this.esc(l.name)}${l.first_name ? " — " + this.esc(l.first_name) : ""}</option>`).join("")}
									</select>
								</div>
							</div>
							<div class="sd-btns" style="justify-content:flex-start;margin-top:4px">
								<button class="sd-btn sd-btn-p" data-act="ai_run_copilot">Trợ lý AI Tư vấn &amp; Chấm điểm</button>
								<button class="sd-btn sd-btn-g" data-act="ai_apply_copilot">Lưu Kịch bản &amp; Tạo Lịch gọi</button>
							</div>
							<div class="sd-ai-box sd-copilot-out"><span class="sd-muted">Chọn một Lead/Deal và bấm chạy để xem kết quả phân tích &amp; kịch bản từ AI.</span></div>
						</div>
						<div class="sd-card">
							<div class="sd-between" style="padding-bottom:10px;border-bottom:1px solid var(--sd-border);margin-bottom:12px">
								<div><h3 style="margin:0">DMX Pipeline Auditor</h3><span class="sd-muted">Kiểm toán Pipeline &amp; SLA</span></div>
								<button class="sd-btn sd-btn-p" data-act="ai_run_auditor">Chạy Kiểm toán</button>
							</div>
							<div class="sd-ai-box sd-auditor-out">
								${lastAudit ? `<div><b>Lần kiểm toán gần nhất:</b> ${this.fdt(lastAudit.creation)}</div><div style="margin-top:8px">${lastAudit.analysis_summary || "—"}</div>` : '<span class="sd-muted">Chưa có bản kiểm toán nào. Bấm "Chạy Kiểm toán" để thực thi.</span>'}
							</div>
						</div>
					</div>
					<div class="sd-sec"><h2>Nhật ký AI</h2><span class="sd-pill">${this._aiLogs.length} bản ghi</span></div>
					<div class="sd-tablewrap"><table class="sd-table"><thead><tr><th>Thời gian</th><th>Vai trò AI</th><th>Đối tượng</th><th>Điểm</th><th>Nguồn LLM</th><th>Thao tác</th></tr></thead><tbody>
						${this._aiLogs.map((l) => `<tr>
							<td class="sd-nowrap">${this.fdt(l.creation)}</td>
							<td><b>${this.esc(l.agent_role)}</b><div class="sd-muted">${this.esc(l.skill_executed || "")}</div></td>
							<td>${l.reference_doctype ? `${this.esc(l.reference_doctype)}: <b>${this.esc(l.reference_docname || "")}</b>` : "Toàn hệ thống"}</td>
							<td>${l.ai_score ? `<span class="sd-ai-score">${l.ai_score}/100</span>` : "—"}</td>
							<td class="sd-muted">${this.esc(l.llm_provider || "—")}</td>
							<td><button class="sd-btn" data-act="ai_view_log" data-n="${this.esc(l.name)}">Xem</button></td>
						</tr>`).join("") || '<tr><td colspan="6" class="sd-empty">Chưa có nhật ký AI.</td></tr>'}
					</tbody></table></div>
				</div>`);
			this.live = (el) => {
				if (el.data("live") === "ai_ref_target") {
					this._aiTarget = el.val() || "";
					this.$root.find(".sd-copilot-out").html('<span class="sd-muted">Chọn một Lead/Deal và bấm chạy để xem kết quả phân tích &amp; kịch bản từ AI.</span>');
				}
			};
		}).catch((e) => this.fail(e));
	}
	runAICopilot(apply, el) {
		const raw = this.$root.find("[name=ai_ref_target]").val() || "";
		this._aiTarget = raw;
		const [doctype, docname] = raw.split("::");
		if (!doctype || !docname) return frappe.msgprint("Chưa có CRM Lead/Deal nào để phân tích.");
		el.prop("disabled", true);
		this.$root.find(".sd-copilot-out").html('<div class="sd-muted">Đang chạy DMX Sales Copilot…</div>');
		// Nếu vừa chạy AI cho đúng hồ sơ này thì lưu lại chính kết quả đó (không gọi AI lần 2).
		const last = this._lastCopilot;
		const args = { doctype, docname, apply_actions: apply };
		if (apply && last && last.doctype === doctype && last.docname === docname) args.log_name = last.log_name;
		Promise.resolve(frappe.call({
			method: "dmx_crm_custom.api_ai_agent.run_sales_copilot",
			args,
		})).then((r) => {
			const res = r.message || {};
			if (!apply && res.log_name) this._lastCopilot = { doctype, docname, log_name: res.log_name };
			this.$root.find(".sd-copilot-out").html(`
				<div class="sd-between" style="margin-bottom:8px"><b>${this.esc(doctype)}: ${this.esc(docname)}</b><span class="sd-ai-score">Điểm: ${res.score ?? "—"}/100</span></div>
				<div>${res.analysis_html || this.esc(res.summary || "")}</div>
				${res.suggested_script ? `<label style="margin-top:10px">Kịch bản đề xuất</label><div style="white-space:pre-wrap">${this.esc(res.suggested_script)}</div>` : ""}`);
			if (apply) { this.toast("Đã lưu kịch bản & tạo lịch gọi"); this.vAIAgent(); }
		}).catch((e) => {
			this.$root.find(".sd-copilot-out").html(`<span class="sd-red">Lỗi: ${this.esc((e && e.message) || "Không gọi được AI")}</span>`);
		}).finally(() => el.prop("disabled", false));
	}
	runAIAuditor(el) {
		el.prop("disabled", true);
		this.$root.find(".sd-auditor-out").html('<div class="sd-muted">Đang kiểm toán toàn bộ Pipeline &amp; SLA…</div>');
		Promise.resolve(frappe.call({ method: "dmx_crm_custom.api_ai_agent.run_pipeline_auditor" }))
			.then(() => { this.toast("Đã hoàn tất kiểm toán Pipeline & SLA"); this.vAIAgent(); })
			.catch((e) => this.$root.find(".sd-auditor-out").html(`<span class="sd-red">Lỗi: ${this.esc((e && e.message) || "")}</span>`))
			.finally(() => el.prop("disabled", false));
	}
	viewAILog(name) {
		const log = (this._aiLogs || []).find((x) => x.name === name);
		if (!log) return;
		const d = new frappe.ui.Dialog({
			title: `${log.agent_role} (${log.name})`,
			size: "large",
			fields: [{ fieldtype: "HTML", fieldname: "body" }],
		});
		d.fields_dict.body.$wrapper.html(`
			<div style="margin-bottom:10px"><b>Đối tượng:</b> ${this.esc(log.reference_doctype || "Toàn hệ thống")} ${this.esc(log.reference_docname || "")} · <b>Thời gian:</b> ${this.fdt(log.creation)}</div>
			<div style="padding:12px;border:1px solid #E2E8F0;border-radius:8px;background:#F8FAFC">${log.analysis_summary || "—"}</div>
			${log.suggested_script ? `<h4 style="margin-top:12px">Kịch bản</h4><pre style="white-space:pre-wrap;background:#fff;padding:12px;border:1px solid #E2E8F0;border-radius:8px">${this.esc(log.suggested_script)}</pre>` : ""}`);
		d.show();
	}
};
