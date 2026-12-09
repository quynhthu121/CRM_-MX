// Copyright (c) 2026, Nhom CRM DMX UIT
// Giao diện "Điều phối đơn dịch vụ" – chuẩn hóa từ Google Stitch sang Frappe Desk Page.
// Dữ liệu thật qua dmx_crm_custom.api.* ; không có dữ liệu cứng trong giao diện.

frappe.pages["dmx-dispatch"].on_page_load = function (wrapper) {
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
		};
		this.opts = null;
		this.bind();
	}

	/* ---------------------------------------------------------------- tiện ích */
	api(method, args) {
		return frappe
			.call({ method: "dmx_crm_custom.api." + method, args: args || {}, freeze: false })
			.then((r) => r.message);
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
		return `<div class="sd-head"><div class="sd-crumbs">${c}</div><div class="sd-actions">${actions || ""}</div></div>`;
	}
	tabs(active, rightHtml) {
		return `<div class="sd-head">
			<div class="sd-tabs">
				<a role="button" tabindex="0" data-act="go" data-v="overview" class="${active === "overview" ? "on" : ""}">Tổng quan CRM</a>
				<a role="button" tabindex="0" data-act="go" data-v="" class="${active === "list" ? "on" : ""}">Danh sách điều phối</a>
			</div>
			<div class="sd-actions">${rightHtml || ""}</div>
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
			this.$root.html(`
				${this.tabs("overview", `<span class="sd-muted">Số liệu trực tiếp từ hệ thống CRM &amp; Sales Order ${d.year}</span>`)}
				<div class="sd-kpis">
					<div class="sd-kpi"><span>Tổng Lead</span><b>${d.leads_total}</b><small>${d.leads_by_status.map((x) => this.esc(x.status) + ": " + x.total).join(" · ") || "—"}</small></div>
					<div class="sd-kpi"><span>Tổng Deal</span><b>${d.deals_total}</b><small>${d.deals_won} đã hoàn tất</small></div>
					<div class="sd-kpi"><span>Báo giá / Đơn bán</span><b>${d.quotations} / ${d.sales_orders}</b><small>Báo giá · Đơn bán năm ${d.year}</small></div>
					<div class="sd-kpi sd-kpi-accent" role="button" tabindex="0" data-act="filter_open" title="Bấm để xem các đơn điều phối đang mở">
						<span>Đơn điều phối đang mở</span><b>${disp.open}</b><small>${disp.blocked} vướng lịch · ${disp.waiting_reconcile} chờ đối soát →</small>
					</div>
				</div>
				<div class="sd-grid2">
					<div class="sd-card">
						<h3>Deal theo giai đoạn</h3>
						${d.stages.map((s) => `<div class="sd-bar"><div class="sd-bar-l">${this.esc(s.status)}</div>
							<div class="sd-bar-t"><div class="sd-bar-f sd-stage-${this.stageKey(s.status)}" style="width:${(s.total / max) * 100}%"></div></div>
							<div class="sd-bar-v"><b>${s.total}</b><small>${this.short(s.value)}</small></div></div>`).join("")}
					</div>
					<div class="sd-card">
						<h3>Doanh thu thực tế ${d.year} so với chỉ tiêu</h3>
						<div class="sd-rev"><b>${this.money(d.revenue)}</b><span>/ ${this.money(d.target)}</span></div>
						<div class="sd-progress"><div style="width:${pct}%"></div></div>
						<div class="sd-muted">Đạt ${pctStr}% chỉ tiêu đội bán hàng TP.HCM · Nguồn: ${this.esc(d.revenue_source)}</div>
						<h3 style="margin-top:18px">Theo nhân viên phụ trách</h3>
						<table class="sd-mini"><thead><tr><th>Nhân viên</th><th class="r">Deal</th><th class="r">Hoàn tất</th><th class="r">Thất bại</th></tr></thead><tbody>
						${d.owners.map((o) => `<tr><td><div class="sd-mini-user">${this.avatar(o.name)}<span>${this.esc(o.name)}</span></div></td><td class="r">${o.total}</td><td class="r">${o.won}</td><td class="r">${o.lost}</td></tr>`).join("") || '<tr><td colspan="4" class="sd-muted">Chưa có Deal</td></tr>'}
						</tbody></table>
					</div>
				</div>`);
		}).catch((e) => this.fail(e));
	}
	stageKey(s) { return { "Tiếp nhận nhu cầu": "1", "Tư vấn sản phẩm": "2", "Gửi báo giá": "3", "Chốt đơn & Giao lắp": "4", "Hoàn tất": "5", "Thất bại": "6" }[s] || "1"; }

	/* ================================================================ 2. DANH SÁCH */
	vList() {
		this.page.set_primary_action("Tạo đơn", () => this.newOrder(), "add");
		this.page.set_secondary_action("Làm mới", () => this.route(), "refresh");
		this.api("get_filter_options").then((o) => {
			this.opts = o;
			const sel = (name, label, list, cur) => `<select data-live="${name}" class="sd-select">
				<option value="">${label}: Tất cả</option>${list.map((x) => `<option ${cur === x ? "selected" : ""}>${this.esc(x)}</option>`).join("")}</select>`;
			const st = this.state;
			this.$root.html(`
				${this.tabs("list", `<span class="sd-muted">Ưu tiên đơn vướng lịch &amp; đang mở lên đầu</span>`)}
				<div class="sd-filters">
					<div class="sd-search-wrap">
						<span class="sd-search-ico">${this.svg("search", 15)}</span>
						<input class="sd-input sd-search" data-live="search" placeholder="Tìm mã đơn, tên khách hoặc SĐT…" value="${this.esc(st.search)}">
					</div>
					${sel("order_status", "Trạng thái đơn", o.order_statuses || [], st.order_status)}
					${sel("store", "Cửa hàng", o.stores, st.store)}
					${sel("date_range", "Ngày hẹn", ["Hôm nay", "Quá hạn", "7 ngày tới"], st.date_range)}
					${sel("service_type", "Hình thức", o.service_types, st.service_type)}
					${sel("batch_status", "Trạng thái đợt", o.batch_statuses, st.batch_status)}
					<button class="sd-btn" data-act="clear_filters" title="Xóa toàn bộ bộ lọc">Xóa lọc</button>
				</div>
				<div class="sd-count"></div>
				<div class="sd-tablewrap"><table class="sd-table"><thead><tr>
					<th style="width:32px"></th><th>Mã đơn</th><th>Khách hàng</th><th>Cửa hàng</th><th>Tiến độ</th><th>Lịch hẹn gần nhất</th><th>Việc cần xử lý</th><th>Hành động</th>
				</tr></thead><tbody class="sd-rows"></tbody></table></div>
				<div class="sd-pager"></div>`);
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
			if (first && !Object.keys(st.open).length) {
				const hot = r.rows.find((x) => x.todo_level === "danger") || r.rows.find((x) => x.status !== "Hoàn thành") || r.rows[0];
				if (hot) st.open[hot.name] = true;
			}
			this.$root.find(".sd-count").html(`<span>Tổng số: <b>${r.total}</b> đơn điều phối</span>`);
			this.renderRows();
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
			const open = this.state.open[o.name];
			const sub = open ? `<tr class="sd-subrow"><td colspan="8">${this.batchTable(o)}</td></tr>` : "";
			return `<tr class="sd-row ${open ? "open" : ""}" role="button" tabindex="0" data-act="toggle" data-n="${o.name}">
				<td class="sd-chev">${open ? "⌄" : "›"}</td>
				<td class="sd-code"><a role="button" tabindex="0" data-act="go" data-v="order" data-n="${o.name}">#${this.esc(o.order_code)}</a></td>
				<td><div class="sd-cust">${this.avatar(o.customer_name)}<div><b>${this.esc(o.customer_name)}</b><small>${this.esc(o.phone)}</small></div></div></td>
				<td>${this.esc(o.store)}</td>
				<td class="sd-nowrap"><span class="sd-prog sd-prog-${o.done_count && o.done_count === o.total_count ? "ok" : o.todo_level === "danger" ? "bad" : "mid"}"></span>${o.done_count}/${o.total_count} đợt hoàn tất</td>
				<td class="sd-nowrap">${o.nearest_at ? this.rel(o.nearest_at) : '<span class="sd-muted">Chưa chốt lịch</span>'}</td>
				<td>${this.dot(o.todo_level, o.todo_text)}</td>
				<td><button class="sd-btn" data-act="go" data-v="order" data-n="${o.name}">Chi tiết</button></td></tr>${sub}`;
		}).join("");
		this.$root.find(".sd-rows").html(html || '<tr><td colspan="8" class="sd-empty">Không có đơn điều phối nào khớp bộ lọc.</td></tr>');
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
			this.$root.html(`
				${this.crumbs([{ t: "Điều phối đơn dịch vụ", v: "" }, { t: "#" + o.order_code, v: "order", n: o.name }, { t: "Phân công thực hiện" }],
					`<button class="sd-btn" data-act="go" data-v="order" data-n="${o.name}">← Quay lại Chi tiết đơn</button>`)}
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
				<span><button class="sd-btn" data-act="reset_assign">Khôi phục đã lưu</button> <button class="sd-btn sd-btn-p" data-act="save_assign" ${ok ? "" : "disabled"}>Lưu phân công</button></span></div>`);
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
				${can ? `<div class="sd-foot"><span class="sd-muted">Hoàn thành đơn sẽ chuyển hồ sơ sang CSKH &amp; Bảo hành (dự kiến gọi D+3).</span><span><button class="sd-btn" data-act="go" data-v="order" data-n="${o.name}">← Quay lại Chi tiết đơn</button> <button class="sd-btn sd-btn-p" data-act="complete_order">Xác nhận hoàn thành</button></span></div>` : ""}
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
};
