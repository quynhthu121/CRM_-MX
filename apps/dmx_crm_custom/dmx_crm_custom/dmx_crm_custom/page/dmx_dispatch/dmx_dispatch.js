// Copyright (c) 2026, Nhom CRM DMX UIT
// Giao diện "Điều phối đơn dịch vụ" – chuyển từ thiết kế Google Stitch sang Frappe Desk Page.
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
		this.state = { search: "", store: "", date_range: "", service_type: "", batch_status: "", page_length: 20, start: 0, open: {} };
		this.opts = null;
		this.bind();
	}

	/* ---------------------------------------------------------------- tiện ích */
	api(method, args) {
		return frappe
			.call({ method: "dmx_crm_custom.api." + method, args: args || {}, freeze: false })
			.then((r) => r.message);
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
		if (v >= 1e9) return (v / 1e9).toFixed(2).replace(/\.?0+$/, "") + " tỷ";
		if (v >= 1e6) return (v / 1e6).toFixed(1).replace(/\.0$/, "") + " triệu";
		return this.money(v);
	}
	initial(name) { return (name || "?").replace(/^(Gia đình|Công ty TNHH|Công ty|Khách sạn|Chị|Anh)\s+(anh|chị)?\s*/i, "").trim().charAt(0).toUpperCase() || "K"; }
	hue(name) { let h = 0; for (const c of name || "") h = (h * 31 + c.charCodeAt(0)) % 360; return h; }
	avatar(name) { return `<span class="sd-avatar" style="background:hsl(${this.hue(name)},70%,92%);color:hsl(${this.hue(name)},55%,32%)">${this.esc(this.initial(name))}</span>`; }
	icon(type) { return { "Nhận tại cửa hàng": "🏪", "Chỉ giao tận nơi": "🚚", "Giao kèm lắp": "🚚🔧", "Chỉ dịch vụ tại nhà": "🏠🛠️" }[type] || "📦"; }
	badge(status) {
		const m = {
			"Hoàn tất": "green", "Hoàn thành": "green", "Có hàng": "green", "Sẵn sàng để nhận": "green",
			"Kỹ thuật hết khung giờ": "red", "Đã đóng": "gray", "Đã đóng yêu cầu": "gray",
			"Chờ chốt lịch": "amber", "Đang điều phối": "amber", "Đang xử lý": "amber", "Đang chuẩn bị": "amber",
			"Chờ chuẩn bị hàng": "amber", "Chờ đối soát": "blue", "Đã chốt lịch": "blue",
			"Đã chốt lịch · Chờ phân công": "blue", "Đã phân công": "blue", "Chờ điều phối": "blue",
		};
		return `<span class="sd-badge sd-${m[status] || "gray"}"><i></i>${this.esc(status)}</span>`;
	}
	dot(level) { return `<span class="sd-todo sd-todo-${level || "info"}">${level === "danger" ? "⚠ " : ""}`; }
	loading() { this.$root.html('<div class="sd-loading">Đang tải dữ liệu…</div>'); }
	fail(e) { this.$root.html(`<div class="sd-empty">Không tải được dữ liệu. ${this.esc((e && e.message) || "")}</div>`); }

	crumbs(parts, actions) {
		const c = parts.map((p, i) => (i === parts.length - 1 ? `<b>${this.esc(p.t)}</b>` : `<a data-act="go" data-v="${p.v || ""}" data-n="${p.n || ""}">${this.esc(p.t)}</a>`)).join('<span class="sd-sl">/</span>');
		return `<div class="sd-head"><div class="sd-crumbs">${c}</div><div class="sd-actions">${actions || ""}</div></div>`;
	}
	tabs(active) {
		return `<div class="sd-tabs">
			<a data-act="go" data-v="overview" class="${active === "overview" ? "on" : ""}">Tổng quan CRM</a>
			<a data-act="go" data-v="" class="${active === "list" ? "on" : ""}">Danh sách điều phối</a></div>`;
	}

	/* ---------------------------------------------------------------- định tuyến */
	bind() {
		const me = this;
		this.$root.on("click", "[data-act]", function (e) {
			const el = $(this);
			const act = el.data("act");
			e.stopPropagation(); // chỉ xử lý hành động trong cùng (innermost) – tránh bấm nút lại mở/đóng cả dòng
			if (act === "noop") return; // liên kết tel: giữ hành vi mặc định
			if (me.acts[act]) { e.preventDefault(); me.acts[act].call(me, el, e); }
		});
		this.$root.on("input", "[data-live]", function () { me.live && me.live($(this)); });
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
		this.page.set_title({ list: "Điều phối đơn dịch vụ", overview: "Tổng quan CRM" }[view] || "Điều phối đơn dịch vụ");
		(views[view] || views.list)();
	}

	/* ---------------------------------------------------------------- hành động (event delegation) */
	get acts() {
		return {
			go: (el) => this.go(el.data("v"), el.data("n"), el.data("i")),
			refresh: () => this.route(),
			toggle: (el) => { const n = el.data("n"); this.state.open[n] = !this.state.open[n]; this.renderRows(); },
			toggle_card: (el) => el.closest(".sd-bcard").toggleClass("open"),
			copy: (el) => { frappe.utils.copy_to_clipboard(el.data("v")); this.toast("Đã sao chép mã " + el.data("v")); },
			print: () => window.print(),
			page_len: (el) => { this.state.page_length = +el.data("v"); this.state.start = 0; this.loadRows(); },
			page_go: (el) => { this.state.start = +el.data("v"); this.loadRows(); },
			new_order: () => this.newOrder(),
			pick_slot: (el) => this.pickSlot(el),
			send_slot: () => this.sendSlot(),
			resp: (el) => this.respond(el.data("r")),
			refuse_save: () => this.respond("refuse"),
			save_assign: () => this.saveAssign(),
			reset_assign: () => this.route(),
			ready: () => this.confirmReady(),
			save_handover: () => this.saveHandover(),
			complete_batch: (el) => this.completeBatch(el.data("n"), el.data("i")),
			complete_order: () => this.completeOrder(),
			accept_as: () => this.acceptAfterSales(),
			save_contact: () => this.saveContact(),
			survey_add: () => this.surveyAddRow(),
			survey_del: (el) => el.closest("tr").remove(),
			save_survey: () => this.saveSurvey(),
			block: (el) => this.reportBlocked(el.data("n"), el.data("i")),
			pick_batch: (el) => this.go("reschedule", el.data("n"), el.data("i")),
		};
	}

	/* ================================================================ TỔNG QUAN CRM */
	vOverview() {
		this.loading();
		this.page.set_primary_action("Tạo đơn", () => this.newOrder(), "add");
		this.api("get_crm_overview").then((d) => {
			const max = Math.max(1, ...d.stages.map((s) => s.total));
			const pct = Math.min(100, d.revenue_percent);
			const disp = d.dispatch;
			this.$root.html(`
				${this.crumbs([{ t: "Điều phối đơn dịch vụ", v: "" }, { t: "Tổng quan CRM" }])}
				${this.tabs("overview")}
				<div class="sd-kpis">
					<div class="sd-kpi"><span>Tổng Lead</span><b>${d.leads_total}</b><small>${d.leads_by_status.map((x) => this.esc(x.status) + ": " + x.total).join(" · ") || "—"}</small></div>
					<div class="sd-kpi"><span>Tổng Deal</span><b>${d.deals_total}</b><small>${d.deals_won} đã hoàn tất</small></div>
					<div class="sd-kpi"><span>Báo giá / Đơn hàng</span><b>${d.quotations} / ${d.sales_orders}</b><small>Quotation · Sales Order ${d.year}</small></div>
					<div class="sd-kpi sd-kpi-accent"><span>Đơn điều phối đang mở</span><b>${disp.open}</b><small>${disp.blocked} vướng lịch · ${disp.waiting_reconcile} chờ đối soát</small></div>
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
						<div class="sd-muted">Đạt ${d.revenue_percent}% chỉ tiêu đội bán hàng TP.HCM · Nguồn: ${this.esc(d.revenue_source)}</div>
						<h3 style="margin-top:18px">Theo nhân viên phụ trách</h3>
						<table class="sd-mini"><thead><tr><th>Nhân viên</th><th>Deal</th><th>Hoàn tất</th><th>Thất bại</th></tr></thead><tbody>
						${d.owners.map((o) => `<tr><td>${this.avatar(o.name)} ${this.esc(o.name)}</td><td>${o.total}</td><td>${o.won}</td><td>${o.lost}</td></tr>`).join("") || '<tr><td colspan="4" class="sd-muted">Chưa có Deal</td></tr>'}
						</tbody></table>
					</div>
				</div>`);
		}).catch((e) => this.fail(e));
	}
	stageKey(s) { return { "Tiếp nhận nhu cầu": "1", "Tư vấn sản phẩm": "2", "Gửi báo giá": "3", "Chốt đơn & Giao lắp": "4", "Hoàn tất": "5", "Thất bại": "6" }[s] || "1"; }

	/* ================================================================ DANH SÁCH */
	vList() {
		this.page.set_primary_action("Tạo đơn", () => this.newOrder(), "add");
		this.page.set_secondary_action("Làm mới", () => this.route(), "refresh");
		this.api("get_filter_options").then((o) => {
			this.opts = o;
			const sel = (name, label, list, cur) => `<select data-live="${name}" class="sd-select">
				<option value="">${label}: Tất cả</option>${list.map((x) => `<option ${cur === x ? "selected" : ""}>${this.esc(x)}</option>`).join("")}</select>`;
			const st = this.state;
			this.$root.html(`
				${this.crumbs([{ t: "Điều phối đơn dịch vụ", v: "" }, { t: "Danh sách" }])}
				${this.tabs("list")}
				<div class="sd-filters">
					<input class="sd-input sd-search" data-live="search" placeholder="Tìm theo mã đơn, tên khách hàng hoặc SĐT" value="${this.esc(st.search)}">
					${sel("store", "Cửa hàng", o.stores, st.store)}
					${sel("date_range", "Ngày hẹn", ["7 ngày tới"], st.date_range)}
					${sel("service_type", "Hình thức phục vụ", o.service_types, st.service_type)}
					${sel("batch_status", "Trạng thái đợt", o.batch_statuses, st.batch_status)}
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
		this.api("get_orders", { search: st.search, store: st.store, date_range: st.date_range, service_type: st.service_type,
			batch_status: st.batch_status, page_length: st.page_length, start: st.start }).then((r) => {
			this.rows = r.rows; this.total = r.total;
			if (first && !Object.keys(st.open).length) { const hot = r.rows.find((x) => x.todo_level === "danger") || r.rows[0]; if (hot) st.open[hot.name] = true; }
			this.$root.find(".sd-count").html(`Tổng số: <b>${r.total}</b> đơn điều phối`);
			this.renderRows();
			const pages = [20, 50, 100].map((n) => `<a data-act="page_len" data-v="${n}" class="${st.page_length === n ? "on" : ""}">${n}</a>`).join("");
			const prev = st.start > 0 ? `<a data-act="page_go" data-v="${Math.max(0, st.start - st.page_length)}">‹ Trước</a>` : "";
			const next = st.start + st.page_length < r.total ? `<a data-act="page_go" data-v="${st.start + st.page_length}">Sau ›</a>` : "";
			this.$root.find(".sd-pager").html(`<div>${pages}</div><div class="sd-muted">${prev} ${r.total ? st.start + 1 : 0}–${Math.min(r.total, st.start + st.page_length)} / ${r.total} ${next}</div>`);
		}).catch((e) => this.fail(e));
	}
	renderRows() {
		const html = (this.rows || []).map((o) => {
			const open = this.state.open[o.name];
			const sub = open ? `<tr class="sd-subrow"><td colspan="8">${this.batchTable(o)}</td></tr>` : "";
			return `<tr class="sd-row ${open ? "open" : ""}" data-act="toggle" data-n="${o.name}">
				<td class="sd-chev">${open ? "⌄" : "›"}</td>
				<td class="sd-code"><a data-act="go" data-v="order" data-n="${o.name}">#${this.esc(o.order_code)}</a></td>
				<td><div class="sd-cust">${this.avatar(o.customer_name)}<div><b>${this.esc(o.customer_name)}</b><small>${this.esc(o.phone)}</small></div></div></td>
				<td>${this.esc(o.store)}</td>
				<td><span class="sd-prog sd-prog-${o.done_count && o.done_count === o.total_count ? "ok" : o.todo_level === "danger" ? "bad" : "mid"}"></span>${o.done_count}/${o.total_count} đợt hoàn tất</td>
				<td>${o.nearest_at ? this.rel(o.nearest_at) : '<span class="sd-muted">Chưa chốt lịch</span>'}</td>
				<td>${this.dot(o.todo_level)}${this.esc(o.todo_text)}</span></td>
				<td><button class="sd-btn" data-act="go" data-v="order" data-n="${o.name}">Chi tiết</button></td></tr>${sub}`;
		}).join("");
		this.$root.find(".sd-rows").html(html || '<tr><td colspan="8" class="sd-empty">Không có đơn điều phối nào khớp bộ lọc.</td></tr>');
	}
	batchTable(o) {
		return `<div class="sd-sub"><div class="sd-sub-h">📦 Chi tiết các đợt phục vụ đơn #${this.esc(o.order_code)}</div>
			<table class="sd-table sd-inner"><thead><tr><th>Đợt</th><th>Hình thức &amp; Thiết bị</th><th>Lịch khách yêu cầu</th><th>Lịch đã xác nhận</th><th>Bộ phận phụ trách</th><th>Trạng thái đợt</th><th>Thao tác</th></tr></thead><tbody>
			${o.batches.map((b) => `<tr class="${b.batch_status === "Kỹ thuật hết khung giờ" ? "sd-bad" : ""}">
				<td>Đợt ${b.idx}</td>
				<td><span class="sd-ico">${this.icon(b.batch_type)}</span> ${this.esc(b.batch_type)} <small>(${this.esc(b.items_desc)})</small></td>
				<td>${this.fslot(b.requested_at) || "—"}</td>
				<td>${b.confirmed_at ? this.fslot(b.confirmed_at, b.confirmed_end) : `<span class="sd-red">Chưa chốt lịch${b.blocker_reason ? " (" + this.esc(b.blocker_reason) + ")" : ""}</span>`}</td>
				<td>${this.esc(b.assignee || b.department || "—")}</td>
				<td>${this.badge(b.batch_status)}</td>
				<td>${this.batchActions(o, b)}</td></tr>`).join("")}
			</tbody></table></div>`;
	}
	batchActions(o, b) {
		const a = (act, v, label, primary) => `<button class="sd-btn ${primary ? "sd-btn-p" : ""}" data-act="go" data-v="${v}" data-n="${o.name}" data-i="${b.idx}">${label}</button>`;
		const s = b.batch_status, out = [];
		if (s === "Kỹ thuật hết khung giờ" || s === "Chờ chốt lịch") out.push(a("go", "reschedule", "Đổi lịch hẹn"), `<a class="sd-btn" data-act="noop" href="tel:${this.esc(o.phone)}">Gọi khách</a>`);
		else if (b.batch_type === "Nhận tại cửa hàng" && ["Chờ chuẩn bị hàng", "Đang chuẩn bị", "Sẵn sàng để nhận"].includes(s)) out.push(a("go", "handover", "Theo dõi nhận hàng"));
		else if (["Đã chốt lịch · Chờ phân công", "Đã phân công", "Đang điều phối"].includes(s)) out.push(a("go", "assign", s === "Đã phân công" ? "Xem phân công" : "Gán nhân sự", s !== "Đã phân công"));
		else out.push(a("go", "order", "Xem"));
		return out.join(" ");
	}

	/* ---------------------------------------------------------------- Tạo đơn mới */
	newOrder() {
		const stores = (this.opts && this.opts.stores) || [];
		const d = new frappe.ui.Dialog({
			title: "Tạo đơn điều phối mới",
			fields: [
				{ fieldname: "customer_name", label: "Khách hàng", fieldtype: "Data", reqd: 1 },
				{ fieldname: "phone", label: "Số điện thoại", fieldtype: "Data", reqd: 1 },
				{ fieldname: "store", label: "Cửa hàng phụ trách", fieldtype: "Data", reqd: 1, default: stores[0] || "" },
				{ fieldname: "cb", fieldtype: "Column Break" },
				{ fieldname: "batch_type", label: "Hình thức phục vụ", fieldtype: "Select", options: ["Nhận tại cửa hàng", "Chỉ giao tận nơi", "Giao kèm lắp", "Chỉ dịch vụ tại nhà"].join("\n"), default: "Nhận tại cửa hàng", reqd: 1 },
				{ fieldname: "requested_at", label: "Lịch khách yêu cầu", fieldtype: "Datetime" },
				{ fieldname: "sb", fieldtype: "Section Break" },
				{ fieldname: "items_desc", label: "Thiết bị / Sản phẩm", fieldtype: "Small Text", reqd: 1 },
				{ fieldname: "address", label: "Địa chỉ giao / lắp đặt", fieldtype: "Small Text" },
			],
			primary_action_label: "Tạo đơn",
			primary_action: (v) => {
				this.api("create_order", v).then((r) => { d.hide(); this.toast(r.message); this.go("order", r.name); });
			},
		});
		d.show();
	}

	/* ================================================================ CHI TIẾT ĐƠN */
	vOrder(name) {
		this.loading();
		Promise.all([this.api("get_order", { name }), this.api("get_sibling_orders", { name })]).then(([o, sib]) => {
			this.order = o;
			const pct = o.total_count ? Math.round((o.done_count * 100) / o.total_count) : 0;
			const blocked = o.batches.find((b) => b.batch_status === "Kỹ thuật hết khung giờ");
			const open = o.batches.filter((b) => !["Hoàn tất", "Đã đóng yêu cầu"].includes(b.batch_status));
			const acts = `<button class="sd-btn" data-act="refresh">⟳</button>
				<button class="sd-btn" data-act="copy" data-v="${this.esc(o.order_code)}">Sao chép mã</button>
				<button class="sd-btn" data-act="print">In phiếu</button>
				${open.find((b) => ["Kỹ thuật hết khung giờ", "Chờ chốt lịch"].includes(b.batch_status)) ? `<button class="sd-btn sd-btn-p" data-act="pick_batch" data-n="${o.name}" data-i="${(blocked || open[0]).idx}">Đề xuất lịch mới</button>` : ""}`;
			this.$root.html(`
				${this.crumbs([{ t: "Điều phối đơn dịch vụ", v: "" }, { t: "#" + o.order_code }], acts)}
				${sib.length > 1 ? `<div class="sd-strip"><b>Các đơn của khách này:</b> ${sib.map((s) => `<a data-act="go" data-v="order" data-n="${s.name}" class="${s.name === o.name ? "on" : ""}">#${this.esc(s.name)} (${this.esc(s.service_type)})</a>`).join("")}</div>` : ""}
				<div class="sd-summary">
					<div><label>Mã đơn &amp; khách hàng</label><div class="sd-big">#${this.esc(o.order_code)} ${this.badge(o.status)}</div>
						<div class="sd-cust">${this.avatar(o.customer_name)}<div><b>${this.esc(o.customer_name)}</b><small>📞 ${this.esc(o.phone)}</small></div></div></div>
					<div><label>Chi nhánh phụ trách</label><div class="sd-big2">🏬 ${this.esc(o.store)}</div>
						<div class="sd-muted">${this.esc(o.address || "")}</div><div class="sd-muted">Nhân viên tạo đơn: <b>${this.esc(o.creator_name || "")}</b></div></div>
					<div><label>Tiến độ điều phối</label><div class="sd-between"><b>${o.done_count}/${o.total_count} đợt hoàn tất</b><span>${pct}%</span></div>
						<div class="sd-progress"><div style="width:${pct}%"></div></div>
						<div class="sd-muted">${o.batches.map((b) => `Đợt ${b.idx}: <b class="${b.batch_status === "Hoàn tất" ? "sd-green" : b.batch_status === "Kỹ thuật hết khung giờ" ? "sd-red" : ""}">${b.batch_status === "Hoàn tất" ? "Xong" : b.batch_status === "Kỹ thuật hết khung giờ" ? "Nghẽn lịch" : this.esc(b.batch_status)}</b>`).join(" · ")}</div></div>
					<div class="sd-alert sd-alert-${o.todo_level}"><b>${o.todo_level === "danger" ? "⚠ Việc cần xử lý ngay" : "Việc cần xử lý"}</b>
						<p>${this.esc(o.todo_text)}${blocked && blocked.blocker_reason ? `.</p><p class="sd-muted">Lý do: ${this.esc(blocked.blocker_reason)}` : ""}</p>
						${blocked ? `<button class="sd-btn sd-btn-danger" data-act="pick_batch" data-n="${o.name}" data-i="${blocked.idx}">Xử lý đổi lịch ngay</button>` : ""}</div>
				</div>
				<div class="sd-sec"><h2>Đợt phục vụ</h2><span class="sd-pill">${o.total_count} đợt</span><span class="sd-muted">Quy trình điều phối dịch vụ ${o.service_type === "Đa chặng" ? "đa chặng" : "một chặng"}</span></div>
				${o.batches.map((b) => this.batchCard(o, b)).join("")}
				<div class="sd-foot"><span class="sd-muted">* Chỉ đánh dấu hoàn tất đơn khi cả ${o.total_count}/${o.total_count} đợt dịch vụ đã được nghiệm thu.</span>
					<span>${o.status === "Chờ đối soát" ? `<button class="sd-btn sd-btn-p" data-act="go" data-v="reconcile" data-n="${o.name}">Đối soát &amp; Hoàn thành đơn</button>` : ""}
					${o.status === "Hoàn thành" ? `<button class="sd-btn" data-act="go" data-v="reconcile" data-n="${o.name}">Xem đối soát</button> <button class="sd-btn sd-btn-p" data-act="go" data-v="aftersales" data-n="${o.name}">Sau bán / CSKH</button>` : ""}</span></div>
				<div class="sd-sec"><h2>Lịch sử trao đổi &amp; xử lý</h2></div>
				<div class="sd-log">${(o.logs || []).map((l) => `<div class="sd-logi"><time>${this.fdt(l.log_at)}</time><b>${this.esc(l.kind)}</b>${l.batch_no ? ` · đợt ${l.batch_no}` : ""}${l.outcome ? ` · <i>${this.esc(l.outcome)}</i>` : ""}<p>${this.esc(l.content || "")}</p><small>${this.esc(l.by_user || "")}</small></div>`).join("") || '<div class="sd-muted">Chưa có ghi nhận.</div>'}</div>`);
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
			if (["Đã chốt lịch · Chờ phân công", "Đã phân công"].includes(b.batch_status)) btns.push(`<button class="sd-btn sd-btn-p" data-act="go" data-v="assign" data-n="${o.name}" data-i="${b.idx}">${b.batch_status === "Đã phân công" ? "Xem phân công" : "Phân công thực hiện"}</button>`);
			if (b.batch_type === "Nhận tại cửa hàng") btns.push(`<button class="sd-btn sd-btn-p" data-act="go" data-v="handover" data-n="${o.name}" data-i="${b.idx}">Theo dõi nhận hàng</button>`);
			if (b.batch_status === "Đã phân công" && b.batch_type !== "Nhận tại cửa hàng") btns.push(`<button class="sd-btn" data-act="complete_batch" data-n="${o.name}" data-i="${b.idx}">Ghi nhận hoàn tất đợt</button>`);
			if (needsTech) btns.push(`<button class="sd-btn" data-act="go" data-v="survey" data-n="${o.name}" data-i="${b.idx}">Khảo sát hiện trường</button>`);
			if (!bad) btns.push(`<button class="sd-btn" data-act="block" data-n="${o.name}" data-i="${b.idx}">Báo vướng lịch</button>`);
			btns.push(`<a class="sd-btn" data-act="noop" href="tel:${this.esc(o.phone)}">Gọi khách: ${this.esc(o.phone)}</a>`);
		}
		return `<div class="sd-bcard ${bad ? "bad" : ""} ${done || closed ? "" : "open"}">
			<div class="sd-bhead" data-act="toggle_card"><span class="sd-bico">${this.icon(b.batch_type)}</span>
				<div class="sd-bt"><b>Đợt ${String(b.idx).padStart(2, "0")}: ${this.esc(b.batch_type)}</b> ${this.badge(b.batch_status)}
				${b.next_owner && !done ? `<span class="sd-chip">Xử lý tiếp: <b>${this.esc(b.next_owner)}</b></span>` : ""}
				<div class="sd-muted">Thiết bị: <b>${this.esc(b.items_desc)}</b></div></div>
				<div class="sd-bright">${done ? `Hoàn tất lúc ${this.fdt(b.handover_at)}` : bad ? `<span class="sd-red">Lý do: ${this.esc(b.blocker_reason || "")}</span>` : ""}
				<div class="sd-muted">Lịch hẹn khách: ${this.fslot(b.requested_at) || "—"}</div></div><span class="sd-chev2">⌄</span></div>
			<div class="sd-bbody">
				<div class="sd-4">
					<div><label>Lịch khách yêu cầu</label><b>${this.fdate(b.requested_at) || "—"}</b><div class="sd-muted">Thời gian: <b>${this.ftime(b.requested_at)}</b></div></div>
					<div><label>Lịch đã xác nhận</label>${b.confirmed_at ? `<b>${this.fdate(b.confirmed_at)}</b><div class="sd-muted">${this.ftime(b.confirmed_at)} – ${this.ftime(b.confirmed_end)}</div>` : `<b class="sd-red">Chưa chốt lịch</b><div class="sd-muted">${b.proposed_slot ? "Đã gửi đề xuất: " + this.esc(b.proposed_slot) : "Đang chờ kinh doanh liên hệ"}</div>`}</div>
					<div><label>Bộ phận báo vướng</label><b class="${bad ? "sd-red" : ""}">${this.esc(b.blocker_dept || "—")}</b><div class="sd-muted">${this.esc(b.blocker_reason || "")}</div></div>
					<div><label>Bộ phận xử lý tiếp theo</label><b class="sd-indigo">${this.esc(b.next_owner || (done ? "Đã xong" : "—"))}</b><div class="sd-muted">${this.esc(b.assignee || "")}</div></div>
				</div>
				${fe.length ? `<div class="sd-sec sd-sec-s"><h3>Kiểm tra khả năng đáp ứng 3 bên</h3><span class="sd-muted">(tự động đồng bộ nguồn lực)</span></div>
				<table class="sd-table sd-inner"><thead><tr><th>Bộ phận phụ trách</th><th>Nội dung kiểm tra</th><th>Kết quả kiểm tra</th><th>Ghi chú &amp; khung giờ sẵn sàng</th></tr></thead><tbody>
				${fe.map((r) => `<tr class="${r.ok ? "" : "sd-bad"}"><td>${r.icon} ${this.esc(r.dept)}</td><td>${this.esc(r.check)}</td><td><span class="sd-badge sd-${r.ok ? "green" : "red"}"><i></i>${this.esc(r.result)}</span></td><td class="sd-muted">${this.esc(r.note)}</td></tr>`).join("")}</tbody></table>` : ""}
				${done && b.result_note ? `<div class="sd-note">Kết quả: ${this.esc(b.result_note)}</div>` : ""}
				<div class="sd-btns">${btns.join(" ")}</div></div></div>`;
	}
	completeBatch(name, idx) {
		frappe.confirm("Xác nhận đợt này đã hoàn tất (khách đã nghiệm thu)?", () => {
			this.api("save_handover", { name, batch_idx: idx, note: "Đã nghiệm thu" }).then(() => { this.toast("Đã ghi nhận hoàn tất đợt " + idx); this.route(); });
		});
	}
	reportBlocked(name, idx) {
		const d = new frappe.ui.Dialog({
			title: "Báo vướng lịch – đợt " + idx,
			fields: [
				{ fieldname: "department", label: "Bộ phận báo vướng", fieldtype: "Select", options: ["Đội Kỹ thuật", "Đội Giao nhận", "Kho cửa hàng"].join("\n"), reqd: 1, default: "Đội Kỹ thuật" },
				{ fieldname: "reason", label: "Lý do", fieldtype: "Small Text", reqd: 1, default: "Hết khung giờ trong ngày khách yêu cầu" },
			],
			primary_action_label: "Báo vướng",
			primary_action: (v) => this.api("report_blocked", { name, batch_idx: idx, ...v }).then(() => { d.hide(); this.toast("Đã chuyển Kinh doanh đề xuất lịch mới", "orange"); this.route(); }),
		});
		d.show();
	}

	/* ================================================================ ĐỀ XUẤT LỊCH MỚI */
	vReschedule(name, idx) {
		this.loading();
		Promise.all([this.api("get_order", { name }), this.api("get_slot_suggestions", { name, batch_idx: idx || 1 })]).then(([o, s]) => {
			const b = o.batches.find((x) => x.idx === +(idx || s.batch.idx)) || o.batches[0];
			this.cur = { name, idx: b.idx, slot: null, o, b, slots: s.slots };
			const head = this.crumbs([{ t: "Điều phối đơn dịch vụ", v: "" }, { t: "#" + o.order_code, v: "order", n: o.name }, { t: "Đề xuất lịch mới" }],
				`<button class="sd-btn" data-act="go" data-v="order" data-n="${o.name}">← Quay lại chi tiết</button>`);
			const info = `<div class="sd-card sd-cardrow"><div>${this.avatar(o.customer_name)} <b>${this.esc(o.customer_name)}</b> · ${this.esc(o.phone)}</div>
				<div>Đợt ${b.idx}: <b>${this.esc(b.batch_type)}</b> – ${this.esc(b.items_desc)}</div><div>${this.badge(b.batch_status)}</div></div>`;
			if (b.batch_status === "Chờ chốt lịch" && b.proposed_start) return this.renderAwait(head, info);
			if (b.batch_status === "Đã chốt lịch · Chờ phân công") {
				return this.$root.html(`${head}${info}<div class="sd-result sd-result-ok"><b>✔ Đã chốt lịch thành công sang: ${this.fslot(b.confirmed_at, b.confirmed_end)}</b>
					<p>Đơn đã chuyển sang trạng thái: <b>Đã chốt lịch · Chờ phân công</b></p>
					<button class="sd-btn sd-btn-p" data-act="go" data-v="assign" data-n="${o.name}" data-i="${b.idx}">Phân công giao nhận &amp; lắp đặt</button>
					<button class="sd-btn" data-act="go" data-v="order" data-n="${o.name}">Quay lại Chi tiết đơn</button></div>`);
			}
			if (b.batch_status === "Đã đóng yêu cầu") {
				return this.$root.html(`${head}${info}<div class="sd-result sd-result-bad"><b>Đã ghi nhận khách từ chối và đóng yêu cầu điều phối đợt ${b.idx}</b><p>${this.esc(b.result_note || "")}</p>
					<button class="sd-btn" data-act="go" data-v="order" data-n="${o.name}">Quay lại Chi tiết đơn</button></div>`);
			}
			this.$root.html(`${head}${info}
				<div class="sd-sec"><h2>Phương án thay thế khả dụng</h2><span class="sd-muted">Chọn 1 khung giờ đồng thuận để gửi khách qua CSKH hoặc SMS</span></div>
				<div class="sd-tablewrap"><table class="sd-table"><thead><tr><th style="width:60px">Chọn</th><th>Ngày</th><th>Khung giờ</th><th>Giao nhận</th><th>Kỹ thuật</th><th>Khả năng đáp ứng</th></tr></thead><tbody>
				${s.slots.map((x, i) => `<tr class="sd-slot" data-act="pick_slot" data-i="${i}"><td><input type="radio" name="slot" ${i === 0 ? "" : ""}></td><td>${this.fdate(x.start)}</td><td><b>${x.label_time}</b></td><td>${this.esc(x.transport)}</td><td>${this.esc(x.tech)}</td><td><span class="sd-badge sd-green"><i></i>Đủ điều kiện 3 bên</span></td></tr>`).join("") || '<tr><td colspan="6" class="sd-empty">Không còn khung giờ khả dụng trong 7 ngày tới – hãy liên hệ khách để chọn thời điểm khác.</td></tr>'}
				</tbody></table></div>
				<div class="sd-card"><label>Ghi chú / Mẫu nội dung trao đổi với khách hàng:</label>
				<textarea class="sd-input sd-ta" name="message" rows="3"></textarea>
				<div class="sd-muted">Tin nhắn được lưu vào lịch sử đơn ${this.esc(o.order_code)} và gửi qua Zalo ZNS / SMS.</div></div>
				<div class="sd-foot"><span class="sd-sel">Đang chọn: <b>—</b></span><span><button class="sd-btn" data-act="go" data-v="order" data-n="${o.name}">Hủy</button>
				<button class="sd-btn sd-btn-p" data-act="send_slot">Gửi phương án cho khách</button></span></div>`);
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
	}
	sendSlot() {
		const c = this.cur;
		if (!c.slot) return frappe.msgprint("Vui lòng chọn một khung giờ đề xuất.");
		this.api("propose_schedule", { name: c.name, batch_idx: c.idx, start: c.slot.start, end: c.slot.end, message: this.$root.find("[name=message]").val() })
			.then(() => { this.toast(`Đã gửi phương án ${this.fdate(c.slot.start)} (${c.slot.label_time}) tới khách`); this.vReschedule(c.name, c.idx); });
	}
	renderAwait(head, info) {
		const c = this.cur, b = c.b;
		this.$root.html(`${head}${info}
			<div class="sd-card"><h3>Ghi nhận phản hồi của khách</h3><div class="sd-await"><b>⏳ Chờ khách phản hồi</b>
			<p>Đã gửi đề xuất khung giờ: <b>${this.esc(b.proposed_slot)}</b> tới số điện thoại <b>${this.esc(c.o.phone)}</b> (${this.esc(c.o.customer_name)}).</p>
			<p>Trạng thái đơn: <b>Chờ xác nhận lại</b></p></div>
			<div class="sd-btns"><button class="sd-btn" data-act="resp" data-r="pending">Chờ xác nhận lại</button>
			<button class="sd-btn sd-btn-danger" data-act="resp" data-r="refuse_form">Khách từ chối</button>
			<button class="sd-btn sd-btn-p" data-act="resp" data-r="agree">Khách đồng ý</button></div>
			<div class="sd-refuse" style="display:none"><h3>Ghi nhận khách từ chối lịch</h3>
			<div class="sd-muted">Phương án đã gửi: ${this.esc(b.proposed_slot)} – Đợt ${b.idx} (${this.esc(b.items_desc)})</div>
			<label>Lý do từ chối *</label><textarea class="sd-input" name="reason" rows="2" placeholder="Ví dụ: Khách không có mặt trong khung giờ đề xuất"></textarea>
			<label>Hướng xử lý *</label><textarea class="sd-input" name="action" rows="2">Đóng yêu cầu điều phối đợt ${b.idx} theo trao đổi với khách</textarea>
			<div class="sd-btns"><button class="sd-btn" data-act="go" data-v="order" data-n="${c.name}">Quay lại</button><button class="sd-btn sd-btn-danger" data-act="refuse_save">Lưu phản hồi và đóng yêu cầu</button></div></div></div>`);
	}
	respond(result) {
		const c = this.cur;
		if (result === "refuse_form") return this.$root.find(".sd-refuse").slideDown(120);
		const args = { name: c.name, batch_idx: c.idx, result };
		if (result === "refuse") { args.reason = this.$root.find("[name=reason]").val(); args.action = this.$root.find("[name=action]").val(); }
		this.api("respond_schedule", args).then(() => {
			this.toast({ agree: "Đã chốt lịch thành công – chờ phân công", refuse: "Đã ghi nhận khách từ chối và đóng yêu cầu", pending: "Đã ghi nhận: chờ khách xác nhận lại" }[result], result === "refuse" ? "orange" : "green");
			this.vReschedule(c.name, c.idx);
		});
	}

	/* ================================================================ PHÂN CÔNG */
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
			this.$root.html(`
				${this.crumbs([{ t: "Điều phối đơn dịch vụ", v: "" }, { t: "#" + o.order_code, v: "order", n: o.name }, { t: "Phân công giao nhận & lắp đặt" }],
					`<button class="sd-btn" data-act="go" data-v="order" data-n="${o.name}">← Quay lại chi tiết</button>`)}
				<div class="sd-card sd-4c">
					<div><label>Đơn</label><b>#${this.esc(o.order_code)}</b><div class="sd-muted">Đợt ${b.idx} / ${o.batches.length}</div></div>
					<div><label>Khách hàng</label><b>${this.esc(o.customer_name)}</b><div class="sd-muted">${this.esc(o.phone)}</div></div>
					<div><label>Cửa hàng xuất bán / Địa chỉ giao</label><b>${this.esc(o.store)}</b><div class="sd-muted">${this.esc(o.address || "")}</div></div>
					<div><label>Lịch hẹn đã chốt</label><b>${b.confirmed_at ? this.fdate(b.confirmed_at) + " · " + this.ftime(b.confirmed_at) + "–" + this.ftime(b.confirmed_end) : "Chưa chốt"}</b><div>${this.badge(b.batch_status)}</div></div>
				</div>
				<div class="sd-card"><b>Nội dung đợt ${b.idx}:</b> ${this.esc(b.batch_type)} – ${this.esc(b.items_desc)}</div>
				${steps.length ? `<div class="sd-sec"><h2>Quy trình thực thi 3 bên tuần tự</h2></div><div class="sd-steps">${steps.map((s, i) => `<div><span class="sd-n">${i + 1}</span><small>${this.esc(s[0])}</small><b>${this.esc(s[1])}</b><div class="sd-muted">${this.esc(s[2])}</div></div>`).join("")}</div>` : ""}
				<div class="sd-sec"><h2>Công việc của đợt ${b.idx}</h2><span class="sd-pill">${need.length} công đoạn bắt buộc</span></div>
				<div class="sd-tablewrap"><table class="sd-table"><thead><tr><th>#</th><th>Công việc</th><th>Bộ phận</th><th>Người / Đội phụ trách</th><th>Thông tin</th></tr></thead><tbody>
				${need.map((k, i) => {
					const [job, dept, field] = roles[k], list = res[dept] || [];
					return `<tr><td>${i + 1}</td><td><b>${job}</b></td><td>${dept}</td><td>
						<select class="sd-select" name="${field}" data-live="assign" ${ok ? "" : "disabled"}><option value="">— Chọn —</option>
						${list.map((r) => `<option value="${this.esc(r.name)}" ${b[field] === r.name ? "selected" : ""}>${this.esc(r.name)}</option>`).join("")}</select></td>
						<td class="sd-muted sd-info" data-f="${field}"></td></tr>`;
				}).join("")}</tbody></table></div>
				${Object.keys(res).length ? "" : '<div class="sd-note">Chưa có nguồn lực nào. Chạy lệnh seed hoặc thêm bản ghi "DMX Service Resource".</div>'}
				<div class="sd-foot"><span class="sd-muted">Thay đổi sẽ được ghi vào đơn và gửi thông báo đến người phụ trách.</span>
				<span><button class="sd-btn" data-act="reset_assign">Đặt lại mặc định</button> <button class="sd-btn sd-btn-p" data-act="save_assign" ${ok ? "" : "disabled"}>Lưu phân công</button></span></div>`);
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
			td.html(r ? [r.detail, r.phone ? "SĐT: " + r.phone : "", r.shift_note].filter(Boolean).map((x) => this.esc(x)).join(" · ") : "");
		});
	}
	saveAssign() {
		const c = this.cur, v = (n) => this.$root.find(`[name=${n}]`).val() || null;
		this.api("save_assignment", { name: c.name, batch_idx: c.idx, assign_store: v("assign_store"), assign_transport: v("assign_transport"), assign_tech: v("assign_tech") })
			.then((o) => {
				const b = o.batches.find((x) => x.idx === c.idx);
				this.toast("Phân công thành công! Đơn chuyển sang: Đã phân công · Chờ Kho bàn giao");
				this.$root.find(".sd-foot").before(`<div class="sd-result sd-result-ok"><b>✔ Phân công thành công!</b><p>Đơn ${this.esc(o.order_code)} chuyển sang trạng thái: <b>Đã phân công · Chờ Kho bàn giao</b></p><p>${this.esc(b.assignee)}</p>
					<button class="sd-btn sd-btn-p" data-act="go" data-v="order" data-n="${c.name}">Về trang Chi tiết đơn</button></div>`);
			});
	}

	/* ================================================================ NHẬN HÀNG / BÀN GIAO */
	vHandover(name, idx) {
		this.loading();
		this.api("get_order", { name }).then((o) => {
			const b = o.batches.find((x) => x.idx === +idx) || o.batches.find((x) => x.batch_type === "Nhận tại cửa hàng") || o.batches[0];
			this.cur = { name, idx: b.idx, o, b };
			const ready = !!b.ready_at, done = b.batch_status === "Hoàn tất";
			this.$root.html(`
				${this.crumbs([{ t: "Điều phối đơn dịch vụ", v: "" }, { t: "#" + o.order_code, v: "order", n: o.name }, { t: "Thực hiện bàn giao" }],
					`<button class="sd-btn" data-act="go" data-v="order" data-n="${o.name}">← Quay về chi tiết đơn</button>`)}
				<div class="sd-card sd-cardrow"><div>Mã đơn: <b>#${this.esc(o.order_code)}</b></div><div>Khách hàng: <b>${this.esc(o.customer_name)}</b> (${this.esc(o.phone)})</div><div>Cửa hàng: <b>${this.esc(o.store)}</b></div><div>Tiến độ: <b>${o.done_count}/${o.total_count} đợt hoàn tất</b></div></div>
				<div class="sd-card"><div class="sd-between"><div><b>Đợt ${String(b.idx).padStart(2, "0")}</b> · ${this.esc(b.batch_type)} (${this.esc(b.items_desc)})</div>${this.badge(b.batch_status)}</div>
				<div class="sd-muted">Lịch nhận: ${this.fslot(b.confirmed_at || b.requested_at, b.confirmed_end) || "—"}${b.assignee ? " · Phụ trách: " + this.esc(b.assignee) : ""}</div></div>
				<div class="sd-sec"><h2>Quy trình xử lý tại Kho cửa hàng</h2><span class="sd-pill">2 giai đoạn nhận hàng tại quầy</span></div>
				<div class="sd-tablewrap"><table class="sd-table"><thead><tr><th>#</th><th>Công việc</th><th>Bộ phận &amp; đầu mối</th><th>Trạng thái</th><th>Thời điểm ghi nhận</th><th>Thao tác</th></tr></thead><tbody>
					<tr><td>1</td><td><b>Chuẩn bị hàng</b><div class="sd-muted">Kiểm tra kiện &amp; phụ kiện tại kho</div></td><td>Kho ${this.esc(o.store)}</td>
					<td>${ready || done ? this.badge("Sẵn sàng để nhận") : this.badge("Đang chuẩn bị")}</td><td>${ready ? this.fdt(b.ready_at) : "Chưa ghi nhận"}</td>
					<td>${ready || done ? "" : '<button class="sd-btn sd-btn-p" data-act="ready">Xác nhận sẵn sàng</button>'}</td></tr>
					<tr><td>2</td><td><b>Bàn giao cho khách</b><div class="sd-muted">Khách kiểm tra phụ kiện &amp; ký nhận</div></td><td>Quầy Giao nhận – ${this.esc(o.store)}</td>
					<td>${done ? this.badge("Hoàn tất") : ready ? this.badge("Đang chuẩn bị").replace("Đang chuẩn bị", "Chờ khách đến nhận") : '<span class="sd-muted">Chờ Bước 1 hoàn thành</span>'}</td><td>${done ? this.fdt(b.handover_at) : "Chưa ghi nhận"}</td><td></td></tr></tbody></table></div>
				<div class="sd-grid2"><div class="sd-card"><h3>Xác thực mã nhận hàng</h3><p class="sd-muted">Khách xuất trình mã QR đơn hàng hoặc cung cấp số điện thoại <b>${this.esc(o.phone)}</b> tại quầy kho để đối chiếu bàn giao.</p></div>
				<div class="sd-card"><h3>Danh mục kiện hàng</h3><p class="sd-muted">${this.esc(b.items_desc)}</p></div></div>
				${done ? `<div class="sd-result sd-result-ok"><b>✔ Đã hoàn tất bàn giao Đợt ${b.idx} (${this.esc(b.batch_type)})!</b><p>Biên bản bàn giao số <b>#${this.esc(b.handover_doc)}</b> đã đồng bộ lên hệ thống.</p>
					<button class="sd-btn" data-act="go" data-v="order" data-n="${o.name}">Quay lại Chi tiết đơn</button> ${o.status === "Chờ đối soát" ? `<button class="sd-btn sd-btn-p" data-act="go" data-v="reconcile" data-n="${o.name}">Đối soát &amp; Hoàn thành đơn</button>` : ""}</div>`
				: `<div class="sd-card ${ready ? "" : "sd-disabled"}"><h3>Ghi nhận bàn giao cho khách</h3>
					<label>Thời điểm bàn giao</label><input class="sd-input" type="datetime-local" name="handover_at" value="${this.toInput()}">
					<label>Ghi chú bàn giao</label><textarea class="sd-input" name="note" rows="2" placeholder="Khách đã kiểm tra đầy đủ phụ kiện nguyên tem niêm phong, ký nhận biên bản…"></textarea>
					<div class="sd-btns"><button class="sd-btn" data-act="go" data-v="order" data-n="${o.name}">Hủy bỏ</button><button class="sd-btn sd-btn-p" data-act="save_handover" ${ready ? "" : "disabled"}>Lưu bàn giao</button></div></div>`}`);
		}).catch((e) => this.fail(e));
	}
	confirmReady() { const c = this.cur; this.api("confirm_ready", { name: c.name, batch_idx: c.idx }).then(() => { this.toast("Kho đã xác nhận sẵn sàng"); this.vHandover(c.name, c.idx); }); }
	saveHandover() {
		const c = this.cur;
		this.api("save_handover", { name: c.name, batch_idx: c.idx, handover_at: this.fromInput(this.$root.find("[name=handover_at]").val()), note: this.$root.find("[name=note]").val() })
			.then(() => { this.toast(`Đã hoàn tất bàn giao Đợt ${c.idx}!`); this.vHandover(c.name, c.idx); });
	}

	/* ================================================================ ĐỐI SOÁT */
	vReconcile(name) {
		this.loading();
		this.api("get_order", { name }).then((o) => {
			this.cur = { name, o };
			const done = o.status === "Hoàn thành", can = o.status === "Chờ đối soát";
			this.$root.html(`
				${this.crumbs([{ t: "Điều phối đơn dịch vụ", v: "" }, { t: "#" + o.order_code, v: "order", n: o.name }, { t: done ? "Hoàn thành đơn" : "Đối soát" }],
					`<button class="sd-btn" data-act="go" data-v="order" data-n="${o.name}">← Quay về Chi tiết đơn</button>`)}
				${done ? `<div class="sd-result sd-result-ok"><b>✔ Đã hoàn thành đối soát đơn #${this.esc(o.order_code)}</b><p>Hồ sơ đã được kết chuyển về bộ phận CSKH &amp; Bảo hành lúc ${this.fdt(o.completed_on)}.</p>
					<button class="sd-btn sd-btn-p" data-act="go" data-v="aftersales" data-n="${o.name}">Xem bàn giao sau bán</button> <button class="sd-btn" data-act="go" data-v="">Về danh sách điều phối</button></div>` : ""}
				<div class="sd-summary sd-sum3"><div><label>Mã đơn hàng</label><b>#${this.esc(o.order_code)}</b></div><div><label>Khách hàng</label><b>${this.esc(o.customer_name)}</b> <span class="sd-muted">(${this.esc(o.phone)})</span></div>
					<div><label>Cửa hàng tiếp nhận</label><b>${this.esc(o.store)}</b></div><div><label>Tiến độ giao vận</label><b>${o.done_count}/${o.total_count} đợt hoàn tất</b></div><div><label>Trạng thái hiện tại</label>${this.badge(o.status)}</div></div>
				<div class="sd-sec"><h2>Bảng đối soát kết quả dịch vụ khách hàng</h2><span class="sd-muted">${o.done_count} trên ${o.total_count} đợt đạt tiêu chuẩn nghiệm thu</span></div>
				<div class="sd-tablewrap"><table class="sd-table"><thead><tr><th>Đợt phục vụ</th><th>Sản phẩm / Dịch vụ</th><th>Kết quả đã ghi nhận</th><th>Bộ phận phụ trách</th><th>Trạng thái</th></tr></thead><tbody>
				${o.batches.filter((b) => b.batch_status !== "Đã đóng yêu cầu").map((b) => `<tr><td><b>Đợt ${String(b.idx).padStart(2, "0")}</b><div class="sd-muted">${this.esc(b.batch_type)}</div></td><td>${this.icon(b.batch_type)} ${this.esc(b.items_desc)}</td>
					<td>${b.handover_at ? "Hoàn tất lúc " + this.fdt(b.handover_at) : "—"}<div class="sd-muted">${this.esc(b.result_note || "")}${b.handover_doc ? " · Biên bản " + this.esc(b.handover_doc) : ""}</div></td><td>${this.esc(b.assignee || b.department || "—")}</td><td>${this.badge(b.batch_status)}</td></tr>`).join("")}</tbody></table></div>
				<div class="sd-card"><label>Ghi chú đối soát (không bắt buộc)</label><textarea class="sd-input" name="note" rows="3" ${can ? "" : "disabled"}>${this.esc(o.reconcile_note || "")}</textarea></div>
				${can ? `<div class="sd-foot"><span class="sd-muted">Hoàn thành đơn sẽ chuyển hồ sơ sang CSKH &amp; Bảo hành (dự kiến gọi D+3).</span><span><button class="sd-btn" data-act="go" data-v="order" data-n="${o.name}">← Quay về Chi tiết đơn</button> <button class="sd-btn sd-btn-p" data-act="complete_order">✔ Xác nhận hoàn thành</button></span></div>` : ""}
				${!can && !done ? `<div class="sd-note">Đơn chưa đủ điều kiện đối soát: còn ${o.total_count - o.done_count} đợt chưa hoàn tất.</div>` : ""}`);
		}).catch((e) => this.fail(e));
	}
	completeOrder() {
		const c = this.cur;
		this.api("complete_order", { name: c.name, note: this.$root.find("[name=note]").val() }).then(() => { this.toast(`Đã hoàn thành đối soát đơn #${c.o.order_code}`); this.vReconcile(c.name); });
	}

	/* ================================================================ SAU BÁN / CSKH */
	vAfterSales(name) {
		this.loading();
		this.api("get_order", { name }).then((o) => {
			this.cur = { name, o };
			const st = o.aftersales_status, accepted = st && st !== "Chờ CSKH tiếp nhận";
			const contacts = (o.logs || []).filter((l) => l.kind === "Liên hệ CSKH");
			this.$root.html(`
				${this.crumbs([{ t: "Điều phối đơn dịch vụ", v: "" }, { t: "#" + o.order_code, v: "order", n: o.name }, { t: "Sau bán" }],
					`<button class="sd-btn" data-act="go" data-v="reconcile" data-n="${o.name}">← Quay lại Đối soát</button>`)}
				<div class="sd-summary sd-sum3"><div><label>Đơn hàng</label><b>#${this.esc(o.order_code)}</b> ${this.badge(o.status)}</div><div><label>Trạng thái sau bán</label><b>${this.esc(st || "—")}</b></div>
					<div><label>Tiến độ bàn giao</label><b>${o.done_count}/${o.total_count} đợt hoàn tất</b></div><div><label>CSKH phụ trách</label><b>${this.esc(o.aftersales_owner || "Chưa tiếp nhận")}</b></div>
					<div><label>Khách hàng</label><b>${this.esc(o.customer_name)}</b><div class="sd-muted">📞 ${this.esc(o.phone)}</div></div><div><label>Địa chỉ giao &amp; lắp đặt</label><b>${this.esc(o.address || "—")}</b></div></div>
				<div class="sd-sec"><h2>Tóm tắt kết quả ${o.total_count} đợt bàn giao</h2></div>
				${o.batches.filter((b) => b.batch_status === "Hoàn tất").map((b) => `<div class="sd-card"><div class="sd-between"><b>Đợt ${String(b.idx).padStart(2, "0")} · ${this.esc(b.batch_type)}</b>${this.badge("Hoàn tất")}</div>
					<p>${this.esc(b.items_desc)}</p><div class="sd-muted">Hoàn tất lúc ${this.fdt(b.handover_at)} · ${this.esc(b.assignee || "")} ${b.result_note ? "· " + this.esc(b.result_note) : ""}</div></div>`).join("")}
				${o.reconcile_note ? `<div class="sd-note">Ghi chú đối soát từ Kinh doanh: “${this.esc(o.reconcile_note)}”</div>` : ""}
				<div class="sd-sec"><h2>Chăm sóc sau bán &amp; Đánh giá</h2><span class="sd-muted">CSKH Trung tâm</span></div>
				${accepted ? "" : `<div class="sd-note">Hồ sơ đã hoàn tất lắp đặt. Cần bấm <b>Tiếp nhận bàn giao</b> để mở luồng CSKH. <button class="sd-btn sd-btn-p" data-act="accept_as">Tiếp nhận bàn giao</button></div>`}
				<div class="sd-card ${accepted ? "" : "sd-disabled"}"><h3>Ghi nhận liên hệ CSKH</h3>
					<div class="sd-row3"><div><label>Thời điểm liên hệ</label><input class="sd-input" type="datetime-local" name="contacted_at" value="${this.toInput()}"></div>
					<div><label>Kênh liên hệ</label><select class="sd-select" name="channel"><option>Cuộc gọi thoại (Call Center)</option><option>Zalo ZNS / CSKH</option><option>Tin nhắn SMS Brandname</option></select></div>
					<div><label>Kết quả liên hệ</label><select class="sd-select" name="outcome"><option>Khách xác nhận sử dụng bình thường</option><option>Chưa liên hệ được (Máy bận / Không nghe máy)</option><option>Khách yêu cầu hỗ trợ phát sinh</option></select></div></div>
					<label>Nội dung yêu cầu hỗ trợ (nếu có)</label><textarea class="sd-input" name="support" rows="2"></textarea>
					<label>Ghi chú cuộc gọi</label><textarea class="sd-input" name="note" rows="2"></textarea>
					<div class="sd-btns"><button class="sd-btn sd-btn-p" data-act="save_contact" ${accepted ? "" : "disabled"}>Lưu phản hồi</button></div></div>
				<div class="sd-sec"><h2>Lịch sử tiếp nhận &amp; liên hệ</h2><span class="sd-pill">${contacts.length} sự kiện</span></div>
				<div class="sd-log">${contacts.map((l) => `<div class="sd-logi"><time>${this.fdt(l.log_at)}</time><b>${this.esc(l.channel || l.kind)}</b> · <i>${this.esc(l.outcome || "")}</i><p>${this.esc(l.content || "")}</p><small>${this.esc(l.by_user || "")}</small></div>`).join("") || '<div class="sd-muted">Chưa có ghi nhận sau bán. Hãy bấm "Tiếp nhận bàn giao" để bắt đầu quy trình.</div>'}</div>`);
		}).catch((e) => this.fail(e));
	}
	acceptAfterSales() { const c = this.cur; this.api("accept_aftersales", { name: c.name }).then(() => { this.toast("Đã tiếp nhận bàn giao – mở luồng CSKH"); this.vAfterSales(c.name); }); }
	saveContact() {
		const c = this.cur, v = (n) => this.$root.find(`[name=${n}]`).val();
		this.api("log_contact", { name: c.name, contacted_at: this.fromInput(v("contacted_at")), channel: v("channel"), outcome: v("outcome"), support_request: v("support"), note: v("note") })
			.then(() => { this.toast("Đã lưu ghi nhận liên hệ CSKH"); this.vAfterSales(c.name); });
	}

	/* ================================================================ KHẢO SÁT HIỆN TRƯỜNG */
	vSurvey(name, idx) {
		this.loading();
		this.api("get_survey", { name, batch_idx: idx || 1 }).then((s) => {
			this.cur = { name, idx: +(idx || 1), s };
			const o = s.order_info, f = (n, label, type, extra) => `<div class="sd-f"><label>${label}</label>${type === "area" ? `<textarea class="sd-input" name="${n}" rows="2">${this.esc(s[n] || "")}</textarea>` : `<input class="sd-input" name="${n}" type="${type || "text"}" value="${this.esc(s[n] == null ? "" : s[n])}" ${extra || ""}>`}</div>`;
			const over = s.pipe_length && s.pipe_standard ? Math.max(0, s.pipe_length - s.pipe_standard) : 0;
			this.$root.html(`
				${this.crumbs([{ t: "Điều phối đơn dịch vụ", v: "" }, { t: "#" + o.order_code, v: "order", n: o.name }, { t: "Khảo sát hiện trường" }],
					`<button class="sd-btn" data-act="go" data-v="order" data-n="${o.name}">← Quay lại Chi tiết đơn</button> <button class="sd-btn" data-act="print">In</button> <button class="sd-btn sd-btn-p" data-act="save_survey">💾 Lưu kết quả khảo sát</button>`)}
				<div class="sd-card"><h2>Biên bản khảo sát điều kiện lắp đặt</h2><div class="sd-muted">${this.esc(s.status)} · ${s.report_no ? "Số " + this.esc(s.report_no) : "Chưa lưu"} · Dự án: ${this.esc(s.project || "")}</div></div>
				<div class="sd-card sd-4c"><div><label>Khách hàng &amp; liên hệ</label><b>${this.esc(o.customer_name)}</b><div class="sd-muted">📞 ${this.esc(o.phone)}</div></div>
					<div><label>Địa chỉ thi công</label><b>${this.esc(o.address || "—")}</b></div><div><label>Kho phụ trách</label><b>${this.esc(o.store)}</b></div>
					<div><label>Lịch hẹn dự kiến</label>${(() => { const b = o.batches.find((x) => x.idx === this.cur.idx) || {}; return `<b>${this.fslot(b.confirmed_at || b.requested_at, b.confirmed_end) || "—"}</b>`; })()}</div></div>
				<div class="sd-sec"><h2>1 · Khảo sát vị trí lắp đặt</h2></div>
				<div class="sd-card sd-form">${f("technician", "Kỹ thuật viên khảo sát")}${f("survey_at", "Thời điểm khảo sát", "datetime-local")}
					<div class="sd-f"><label>Loại công trình</label><select class="sd-select" name="building_type">${["", "Nhà phố", "Chung cư cao tầng", "Văn phòng / Cửa hàng", "Khác"].map((x) => `<option ${s.building_type === x ? "selected" : ""}>${x}</option>`).join("")}</select></div>
					${f("survey_reason", "Lý do khảo sát", "area")}${f("indoor_pos", "Vị trí dàn lạnh / thiết bị trong nhà", "area")}${f("outdoor_pos", "Vị trí dàn nóng / ngoài trời", "area")}
					${f("pipe_length", "Chiều dài đường ống đo thực tế (mét)", "number", 'step="0.1" data-live="pipe"')}${f("pipe_standard", "Định mức gói (mét)", "number", 'step="0.1" data-live="pipe"')}
					<div class="sd-f"><label>Vượt định mức</label><b class="sd-pipe ${over ? "sd-red" : "sd-green"}">${over ? "+" + over.toFixed(1) + " m" : "Trong định mức"}</b></div></div>
				<div class="sd-sec"><h2>2 · Điều kiện thi công &amp; phương án đề xuất</h2></div>
				<div class="sd-card sd-form">${f("building_rules", "Quy định Ban quản lý / tòa nhà", "area")}${f("height_method", "Phương tiện thi công cao độ")}${f("drilling_plan", "Khoan đục xuyên tường", "area")}</div>
				<div class="sd-sec"><h2>3 · Vật tư &amp; dụng cụ kỹ thuật theo khảo sát</h2></div>
				<div class="sd-tablewrap"><table class="sd-table sd-mat"><thead><tr><th>Hạng mục vật tư / thiết bị</th><th>Quy cách kỹ thuật</th><th>Số lượng</th><th>Tình trạng cấp</th><th>Phát sinh tạm tính</th><th></th></tr></thead><tbody>
				${(s.materials || []).map((m) => this.matRow(m)).join("")}</tbody></table></div>
				<div class="sd-btns"><button class="sd-btn" data-act="survey_add">+ Thêm vật tư</button></div>
				<div class="sd-sec"><h2>4 · Nhận xét &amp; ghi chú của Kỹ thuật viên hiện trường</h2></div>
				<div class="sd-card sd-form">${f("tech_note", "Nhận xét", "area")}<div class="sd-f"><label><input type="checkbox" name="customer_signed" ${s.customer_signed ? "checked" : ""}> Khách hàng đã ký xác nhận sơ đồ phác thảo vị trí treo máy</label></div>
				${f("readiness", "Độ sẵn sàng thi công (%)", "number", 'min="0" max="100"')}
				<div class="sd-f"><label>Trạng thái</label><select class="sd-select" name="status">${["Đang khảo sát", "Đã khảo sát"].map((x) => `<option ${s.status === x ? "selected" : ""}>${x}</option>`).join("")}</select></div></div>`);
			this.live = () => { const a = parseFloat(this.$root.find("[name=pipe_length]").val()) || 0, b = parseFloat(this.$root.find("[name=pipe_standard]").val()) || 0; const ov = Math.max(0, a - b); this.$root.find(".sd-pipe").toggleClass("sd-red", ov > 0).toggleClass("sd-green", !ov).text(ov ? "+" + ov.toFixed(1) + " m" : "Trong định mức"); };
			if (s.survey_at) this.$root.find("[name=survey_at]").val(this.toInput(s.survey_at));
		}).catch((e) => this.fail(e));
	}
	matRow(m) {
		m = m || {};
		const i = (n, ph) => `<td><input class="sd-input" data-m="${n}" value="${this.esc(m[n] || "")}" placeholder="${ph}"></td>`;
		return `<tr>${i("item", "Ống đồng…")}${i("spec", "Quy cách")}${i("qty", "SL")}${i("supply", "Sẵn kho / Theo xe")}${i("extra_cost", "Kèm combo / Vượt định mức")}<td><a data-act="survey_del">✕</a></td></tr>`;
	}
	surveyAddRow() { this.$root.find(".sd-mat tbody").append(this.matRow()); }
	saveSurvey() {
		const c = this.cur, v = (n) => this.$root.find(`[name=${n}]`).val();
		const data = {};
		["technician", "building_type", "survey_reason", "indoor_pos", "outdoor_pos", "pipe_length", "pipe_standard", "building_rules", "height_method", "drilling_plan", "tech_note", "readiness", "status"].forEach((k) => (data[k] = v(k)));
		data.survey_at = this.fromInput(v("survey_at"));
		data.project = c.s.project;
		data.customer_signed = this.$root.find("[name=customer_signed]").is(":checked") ? 1 : 0;
		data.materials = this.$root.find(".sd-mat tbody tr").map((_, tr) => { const r = {}; $(tr).find("[data-m]").each((__, el) => (r[$(el).data("m")] = $(el).val())); return r; }).get();
		this.api("save_survey", { name: c.name, batch_idx: c.idx, data: JSON.stringify(data) }).then((r) => { this.toast("Đã lưu kết quả khảo sát thành công! " + r.report_no); this.vSurvey(c.name, c.idx); });
	}
};
