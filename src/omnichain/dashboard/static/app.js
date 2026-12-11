/* OmniChain dashboard. Plain JS, no external libraries. Wording lives in i18n.js. */

const $ = (sel, el = document) => el.querySelector(sel);
const $$ = (sel, el = document) => [...el.querySelectorAll(sel)];
const view = () => $("#view");
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const short = (name) => String(name || "").split(" (")[0];
const inr = (v) => "₹" + Math.round(v).toLocaleString("en-IN");
const money = (v) => (Math.abs(v) >= 10000000 ? `₹${+(v / 10000000).toFixed(2)} ${LANG === "hi" ? "करोड़" : "crore"}`
  : Math.abs(v) >= 100000 ? `₹${(v / 100000).toFixed(2)} ${LANG === "hi" ? "लाख" : "lakh"}` : inr(v));
const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
const DAYS = ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"];
const CITY_HI = { Nagpur: "नागपुर", Gurugram: "गुरुग्राम", Patna: "पटना", Pune: "पुणे", Hyderabad: "हैदराबाद", Indore: "इंदौर" };
const cityName = (c) => (LANG === "hi" ? CITY_HI[c] || c : c);
function parseDate(iso) { const [y, m, d] = iso.slice(0, 10).split("-").map(Number); return new Date(y, m - 1, d); }
const MONTHS_HI = ["जन॰", "फ़र॰", "मार्च", "अप्रैल", "मई", "जून", "जुल॰", "अग॰", "सित॰", "अक्टू॰", "नव॰", "दिस॰"];
const DAYS_HI = ["रवि", "सोम", "मंगल", "बुध", "गुरु", "शुक्र", "शनि"];
function niceDate(iso, withDay = true) {
  if (!iso) return "-";
  const d = parseDate(iso);
  const [days, months] = LANG === "hi" ? [DAYS_HI, MONTHS_HI] : [DAYS, MONTHS];
  return `${withDay ? days[d.getDay()] + ", " : ""}${d.getDate()} ${months[d.getMonth()]}`;
}
function niceTime(iso) { return iso ? `${niceDate(iso, false)}, ${iso.slice(11, 16)}` : "-"; }

/* Line icons, 24x24, drawn for this dashboard (stroke = currentColor). */
const ICONS = {
  today: '<circle cx="12" cy="12" r="8.5"/><path d="M12 7.5V12l3 2"/>',
  truck: '<path d="M2.5 6.5h11v9h-11zM13.5 10h4l3 3v2.5h-7"/><circle cx="6.5" cy="17" r="1.8"/><circle cx="17" cy="17" r="1.8"/>',
  map: '<path d="M9 4.5 3.5 6.5v13L9 17.5l6 2 5.5-2v-13L15 6.5zM9 4.5v13M15 6.5v13"/>',
  boxes: '<path d="M3.5 12.5h8v7h-8zM12.5 12.5h8v7h-8zM8 5h8v7.5H8z"/>',
  sliders: '<path d="M4 7h9M17 7h3M4 17h3M11 17h9"/><circle cx="15" cy="7" r="2"/><circle cx="9" cy="17" r="2"/>',
  hourglass: '<path d="M7 3.5h10M7 20.5h10M8 3.5c0 5 8 5 8 8.5s-8 3.5-8 8.5M16 3.5c0 5-8 5-8 8.5s8 3.5 8 8.5"/>',
  route: '<circle cx="5.5" cy="18.5" r="2"/><circle cx="18.5" cy="5.5" r="2"/><path d="M7.5 18.5h7a3 3 0 0 0 0-6h-5a3 3 0 0 1 0-6h7"/>',
  factory: '<path d="M3 20.5V10l5 3V10l5 3V5.5h4v15zM3 20.5h18v-15"/>',
  stamp: '<path d="M4.5 12.5 9.5 17.5 19.5 6.5"/>',
  log: '<path d="M8 6.5h12M8 12h12M8 17.5h12"/><circle cx="4" cy="6.5" r=".8"/><circle cx="4" cy="12" r=".8"/><circle cx="4" cy="17.5" r=".8"/>',
  doc: '<path d="M6 3.5h8.5L19 8v12.5H6zM14 3.5V8h5M9 12.5h7M9 16h7"/>',
  gear: '<circle cx="12" cy="12" r="3"/><path d="M12 2.8v2.4M12 18.8v2.4M2.8 12h2.4M18.8 12h2.4M5.5 5.5l1.7 1.7M16.8 16.8l1.7 1.7M5.5 18.5l1.7-1.7M16.8 7.2l1.7-1.7"/>',
  search: '<circle cx="10.5" cy="10.5" r="6"/><path d="m15 15 5 5"/>',
  moon: '<path d="M19.5 14.5A8 8 0 0 1 9.5 4.5a8 8 0 1 0 10 10z"/>',
  sun: '<circle cx="12" cy="12" r="4"/><path d="M12 2.5v2M12 19.5v2M2.5 12h2M19.5 12h2M5.3 5.3l1.4 1.4M17.3 17.3l1.4 1.4M5.3 18.7l1.4-1.4M17.3 6.7l1.4-1.4"/>',
  refresh: '<path d="M19.5 12a7.5 7.5 0 1 1-2.2-5.3M19.5 4v4.5H15"/>',
  help: '<circle cx="12" cy="12" r="8.5"/><path d="M9.6 9.5a2.5 2.5 0 1 1 3.4 2.3c-.6.3-1 .8-1 1.5v.5M12 16.8v.2"/>',
  shield: '<path d="M12 3 4.5 6v5.5c0 4.6 3.2 8 7.5 9.5 4.3-1.5 7.5-4.9 7.5-9.5V6z"/><path d="m8.8 12 2.3 2.3 4.2-4.6"/>',
  alert: '<path d="M12 4 2.8 19.5h18.4z"/><path d="M12 10v4.5M12 17v.2"/>',
  swap: '<path d="M4 8h14l-3.5-3.5M20 16H6l3.5 3.5"/>',
  block: '<circle cx="12" cy="12" r="8.5"/><path d="M6 6l12 12"/>',
  download: '<path d="M12 4v11M7.5 10.5 12 15l4.5-4.5M4.5 19.5h15"/>',
  copy: '<path d="M8.5 8.5h11v11h-11z"/><path d="M15.5 8.5v-4h-11v11h4"/>',
  print: '<path d="M7 9V3.5h10V9M7 17H4.5V9h15v8H17M7 14h10v6.5H7z"/>',
  play: '<path d="M8 5.5v13l10-6.5z"/>',
  dot: '<circle cx="12" cy="12" r="2.5"/>',
  menu: '<path d="M4 7h16M4 12h16M4 17h16"/>',
  bell: '<path d="M6 16.5V11a6 6 0 1 1 12 0v5.5l1.5 2h-15zM10 20.5a2 2 0 0 0 4 0"/>',
  home: '<path d="M4 10.5 12 4l8 6.5V20h-5.5v-6h-5v6H4z"/>',
  chart: '<path d="M4 20V4M4 20h16M8 16v-5M12 16V8M16 16v-3"/>',
  more: '<circle cx="12" cy="6" r="1.3"/><circle cx="12" cy="12" r="1.3"/><circle cx="12" cy="18" r="1.3"/>',
  plus: '<path d="M12 5v14M5 12h14"/>',
  clock: '<circle cx="12" cy="12" r="8.5"/><path d="M12 7.5V12l3 2"/>',
  check: '<path d="M4.5 12.5 9.5 17.5 19.5 6.5"/>',
  handshake: '<path d="M3 11.5 7 7.5l3.5 1.5L14 7l7 5.5M3 11.5l5.5 5.5a1.6 1.6 0 0 0 2.3-2.3M10.8 14.7l1.7 1.7a1.6 1.6 0 0 0 2.3-2.3L12 11.2M14.8 14.1l.9.9a1.6 1.6 0 0 0 2.3-2.3L16.6 11"/>',
  scan: '<path d="M4 8V5.5A1.5 1.5 0 0 1 5.5 4H8M16 4h2.5A1.5 1.5 0 0 1 20 5.5V8M20 16v2.5a1.5 1.5 0 0 1-1.5 1.5H16M8 20H5.5A1.5 1.5 0 0 1 4 18.5V16M4 12h16"/>',
  target: '<circle cx="12" cy="12" r="8.5"/><circle cx="12" cy="12" r="4.5"/><circle cx="12" cy="12" r="1"/>',
  pulse: '<path d="M3 12.5h4l2.2-5.5 4.3 11 2.3-5.5H21"/>',
  mail: '<path d="M3.5 6h17v12h-17z"/><path d="m3.8 6.5 8.2 6.5 8.2-6.5"/>',
  user: '<circle cx="12" cy="8" r="3.5"/><path d="M5 20c.8-3.6 3.6-5.5 7-5.5s6.2 1.9 7 5.5"/>',
};
const icon = (name) => `<span class="ico" aria-hidden="true"><svg viewBox="0 0 24 24">${ICONS[name] || ICONS.dot}</svg></span>`;

const state = { tab: "today", selected: {}, hub: null, orders: null, coldLast: true, whatif: { mult: 1, sku: "" },
  activityFilter: "all", showAllMedium: false, mapSel: null, weather: null, lastPulse: null,
  settingsDraft: {}, offlineCount: 0, searchIndex: null };
const memory = {
  get(k) { try { return localStorage.getItem(k); } catch { return null; } },
  set(k, v) { try { localStorage.setItem(k, v); } catch { /* storage unavailable */ } },
};

async function api(path, opts) {
  const url = path + (path.includes("?") ? "&" : "?") + "lang=" + LANG;
  const res = await fetch(url, opts);
  const data = await res.json();
  if (res.status === 401 && data.auth === "required") { showSignIn(); throw new Error(data.error); }
  if (!res.ok) throw new Error(data.error || `Request failed (${res.status})`);
  return data;
}

function toast(msg, action, ms) {
  const box = $("#toast"), btn = $("#toast-btn");
  $("#toast-msg").textContent = msg;
  btn.hidden = !action;
  if (action) { btn.textContent = action.label; btn.onclick = () => { box.classList.remove("show"); action.run(); }; }
  box.classList.add("show");
  clearTimeout(toast._t);
  toast._t = setTimeout(() => box.classList.remove("show"), ms || (action ? 7000 : 2600));
}

function setPill(id, n) {
  const p = $(id);
  p.textContent = n;
  p.classList.toggle("show", n > 0);
}

/* ------------------------------------------------------------------ */
/* Chrome: language, theme, navigation                                 */
/* ------------------------------------------------------------------ */
function applyChrome() {
  document.documentElement.lang = LANG;
  $$("[data-i18n]").forEach((el) => { el.textContent = t(el.dataset.i18n); });
  $$("#nav button").forEach((b) => { b.title = t(`nav.${b.dataset.tab}`); });
  $$(".seg button").forEach((b) => { b.classList.toggle("on", b.dataset.lang === LANG); b.setAttribute("aria-pressed", b.dataset.lang === LANG); });
  $("#help-btn").title = `${t("top.help")} (?)`; $("#help-btn").setAttribute("aria-label", t("top.help"));
  $$("[data-ico]").forEach((el) => { el.outerHTML = icon(el.dataset.ico); });
  const dark = document.documentElement.dataset.theme === "dark";
  $("#theme").innerHTML = icon(dark ? "sun" : "moon");
  $("#theme").title = dark ? t("top.light") : t("top.dark");
  $("#refresh").title = t("top.refresh"); $("#bell").title = t("top.bell");
  const n = me();
  $("#avatar-initials").textContent = n ? n.split(/\s+/).map((w) => w[0]).join("").slice(0, 2).toUpperCase() : "OC";
  $("#avatar").title = n || t("av.guest");
}

/* Buttons that sit in the page header, top right (like "+ New" in Zoho). */
function actions(html) { $("#page-actions").innerHTML = html || ""; }

const CRUMB = { today: null, shipments: "grp.monitor", map: "grp.monitor", suppliers: "grp.monitor", stock: "grp.plan", clearance: "grp.plan",
  whatif: "grp.plan", warehouse: "grp.plan", orders: "grp.decide", report: "grp.records", activity: "grp.records", settings: "grp.records", health: "grp.records", promise: "grp.sales", accuracy: "grp.records", receive: "grp.monitor", management: "grp.records", import: "grp.records" };

const TABS = {
  today: renderToday, shipments: renderShipments, map: renderMap, stock: renderStock, whatif: renderWhatif,
  warehouse: renderWarehouse, suppliers: renderSuppliers, orders: renderOrders, activity: renderActivity, report: renderReport,
  clearance: renderClearance, settings: renderSettings, health: renderHealth, promise: renderPromise, accuracy: renderAccuracy, receive: renderReceive, management: renderManagement, import: renderImport,
};

function go(tab, id) {
  state.tab = tab;
  if (id) state.selected[tab] = id;
  $$("#nav button").forEach((b) => b.classList.toggle("active", b.dataset.tab === tab));
  $("#page-title").textContent = t(`page.${tab}`);
  $("#crumbs").innerHTML = CRUMB[tab] ? `<a href="#today">${t("nav.today")}</a> / ${t(CRUMB[tab])}` : t("crumb.home");
  $("#updated").textContent = t("updated", { t: new Date().toLocaleTimeString(LANG === "hi" ? "hi-IN" : "en-IN", { hour: "2-digit", minute: "2-digit" }) });
  actions("");
  history.replaceState(null, "", `#${tab}${id ? "/" + id : ""}`);
  view().innerHTML = skeleton();
  render();
  window.scrollTo({ top: 0 });
}

function render() {
  return TABS[state.tab]().then(() => afterRender(view())).catch((err) => {
    view().innerHTML = `<div class="card empty error-box"><b>${t("err.t")}</b><div class="muted">${esc(err.message)}</div>
      <button class="btn primary small" id="retry">${t("retry")}</button></div>`;
    $("#retry").addEventListener("click", () => go(state.tab, state.selected[state.tab]));
  });
}

/* After every page draw: sortable tables, export buttons, keyboard access. */
function afterRender(root) {
  enhanceTables(root);
  $$("[data-kbd]", root).forEach((el) => {
    if (!el.hasAttribute("tabindex")) el.setAttribute("tabindex", "0");
    if (!el.hasAttribute("role")) el.setAttribute("role", "button");
  });
}

function skeleton() {
  return `<div class="skel-wrap" aria-busy="true" aria-label="${t("loading")}">
    <div class="grid kpis">${"<div class='card skel' style='height:96px'></div>".repeat(4)}</div>
    <div class="card skel" style="height:150px;margin-top:16px"></div><div class="card skel" style="height:220px;margin-top:16px"></div></div>`;
}

function scrollIntoViewOnNarrow(el) {
  if (window.innerWidth <= 1100 && el) el.scrollIntoView({ behavior: "smooth", block: "start" });
}

/* ------------------------------------------------------------------ */
/* Today                                                               */
/* ------------------------------------------------------------------ */
async function renderToday() {
  const [d, sh, po, su] = await Promise.all([api("/api/overview"), api("/api/shipments"), api("/api/purchase-orders"), api("/api/suppliers")]);
  state.lastToday = d.as_of;
  setPill("#nav-today", d.open_summary.CRITICAL);
  setPill("#nav-orders", d.po_drafts_awaiting_approval);
  setPill("#nav-clearance", d.cards.filter((c) => c.type === "PROJECTED_WASTE").length);
  setBell(d.open_summary.CRITICAL + d.po_drafts_awaiting_approval);
  const open = d.cards.filter((c) => !c.handled);
  const handled = d.cards.filter((c) => c.handled);
  const tabs = [["CRITICAL", open.filter((c) => c.severity === "CRITICAL")], ["HIGH", open.filter((c) => c.severity === "HIGH")],
    ["MEDIUM", open.filter((c) => c.severity === "MEDIUM")], ["DONE", handled]];
  if (!state.issueTab || (!tabs.find(([k]) => k === state.issueTab)[1].length && state.issueTab !== "DONE")) {
    state.issueTab = (tabs.find(([, l]) => l.length) || tabs[0])[0];
  }
  const list = tabs.find(([k]) => k === state.issueTab)[1];
  const road = sh.shipments.filter((s) => s.status === "IN_TRANSIT");
  const waiting = po.drafts.filter((x) => x.status === "PENDING_APPROVAL");

  view().innerHTML = `
    <div class="grid kpis" data-tour="headline">
      ${tile("t-red", "alert", t("kpi.act"), d.open_summary.CRITICAL, t("kpi.actHint"), null, "crit")}
      ${tile("t-amber", "clock", t("kpi.today"), d.open_summary.HIGH, t("kpi.todayHint"), null, "high")}
      ${tile("t-cyan", "truck", t("kpi.road"), d.in_transit, t("kpi.roadHint"), "shipments")}
      ${tile("t-green", "check", tt("kpi.otif"), `${d.network_otif_90d ?? "-"}%`, t("kpi.otifHint"), "suppliers")}
      ${tile("t-blue", "doc", t("kpi.waiting"), d.po_drafts_awaiting_approval, t("kpi.waitingHint"), "orders")}
    </div>
    <div class="dash">
      <div class="card flush">
        <div class="card-head"><h3>${t("dash.attention")}</h3><span class="muted" style="font-size:13px">${t("dash.updatedAuto")}</span></div>
        <div class="tabs" role="tablist">${tabs.map(([k, l]) => `<button role="tab" data-itab="${k}" class="${k === state.issueTab ? "on" : ""}" aria-selected="${k === state.issueTab}">${t("itab." + k)}<span class="n">${l.length}</span></button>`).join("")}</div>
        <div class="issues-list">${state.issueTab === "DONE" ? doneRows(list) : list.length ? list.map((c) => alertCard(c)).join("") : `<div class="empty">${t("allHandled")}</div>`}</div>
      </div>
      <div class="dash-side">
        <div class="card flush"><div class="card-head"><h3>${t("dash.road")}</h3><button class="link" data-link-tab="map">${t("dash.map")}</button></div>
          <ul class="mini">${road.map((s) => `<li data-link-tab="shipments" data-link-id="${s.shipment_id}" data-kbd style="cursor:pointer"><div class="t"><b>${esc(short(s.sku_name))}</b>
            <span>${s.shipment_id}, ${esc(s.lane.split(" → ").map(cityName).join(" → "))}</span></div>${s.late_days > 0 ? `<span class="chip warn">${t("st.late", { n: dayWord(s.late_days) })}</span>` : s.cold_verdict === "QUARANTINE" ? `<span class="chip bad">${t("map.warm")}</span>` : `<span class="chip cold">${t("st.road")}</span>`}</li>`).join("") || `<li class="muted">${t("dash.none")}</li>`}</ul></div>
        <div class="card flush"><div class="card-head"><h3>${t("dash.approve")}</h3><button class="link" data-link-tab="orders">${t("dash.all")}</button></div>
          <ul class="mini">${waiting.map((x) => `<li data-link-tab="orders" data-link-id="${esc(x.po_number)}" data-kbd style="cursor:pointer"><div class="t"><b>${x.quantity} × ${esc(short(x.sku_name))}</b>
            <span>${esc(x.supplier_name)}</span></div><span class="amt">${money(x.total_value_inr)}</span></li>`).join("") || `<li class="muted">${t("po.nothing")}</li>`}</ul></div>
        <div class="card flush"><div class="card-head"><h3>${t("dash.suppliers")}</h3><button class="link" data-link-tab="suppliers">${t("dash.all")}</button></div>
          <ul class="mini">${su.suppliers.map((x) => `<li><div class="t"><b>${esc(x.supplier.name)}</b><span>${t("dash.otif", { n: x.otif_pct ?? "-" })}</span></div>
            <span class="grade ${x.grade}" style="width:28px;height:28px;font-size:14px;flex-basis:28px">${x.grade}</span></li>`).join("")}</ul></div>
      </div>
    </div>
    ${d.model_trained ? "" : `<div class="warning" style="margin-top:14px">${icon("alert")}<span>${t("noModel")}</span></div>`}`;

  $$("[data-itab]").forEach((b) => b.addEventListener("click", () => { state.issueTab = b.dataset.itab; renderToday().then(() => afterRender(view())); }));
  bindIssueActions(d.cards);
}

function tile(color, ic, label, value, hint, link, cls = "") {
  return `<div class="card kpi ${cls}" ${link ? `data-link-tab="${link}" data-kbd style="cursor:pointer"` : ""}>
    <div class="tile"><span class="tile-ico ${color}">${icon(ic)}</span><div><div class="label">${label}</div>
    <div class="value num">${value}</div><div class="hint">${hint}</div></div></div></div>`;
}

function setBell(n) { const b = $("#bell-count"); b.textContent = n; b.hidden = !n; }

function kpi(cls, label, value, hint, link) {
  const textual = typeof value === "string" && /[A-Za-z\u0900-\u097F]{4}/.test(value);
  return `<div class="card kpi ${cls}" ${link ? `data-link-tab="${link}" data-kbd style="cursor:pointer"` : ""}>
    <div class="label">${label}</div><div class="value num ${textual ? "text" : ""}">${value}</div><div class="hint">${hint}</div></div>`;
}

function alertCard(c) {
  const link = c.link ? `<button class="btn small" data-link-tab="${c.link.tab}" data-link-id="${esc(c.link.id)}">${t("viewDetails")}</button>` : "";
  return `<div class="alert ${c.severity}" data-tour="card">
    <span class="bar"></span>
    <div class="body"><div class="title">${esc(c.title)}</div><div class="text">${esc(c.text)}</div></div>
    <div class="side">${link}<button class="kebab" data-menu="${esc(c.key)}" aria-label="${t("more")}">${icon("more")}</button></div>
  </div>`;
}

function doneRows(list) {
  if (!list.length) return `<div class="empty">${t("dash.noneDone")}</div>`;
  return list.map((c) => `<div class="alert">
    <span class="bar" style="background:var(--ok)"></span>
    <div class="body"><div class="title">${esc(c.title)}</div><div class="text">${c.handled.kind === "snoozed"
      ? t("is.snoozedBy", { n: esc(c.handled.by), d: niceDate(c.handled.until) }) : t("is.handledBy", { n: esc(c.handled.by), t: c.handled.at.slice(11, 16) })}${c.handled.note ? `: “${esc(c.handled.note)}”` : ""}</div></div>
    <div class="side"><button class="btn small" data-reopen="${esc(c.key)}">${t("is.reopen")}</button></div></div>`).join("");
}

/* Small dropdown menu next to a button (the ⋮ on each row, the bell, the avatar). */
function popMenu(anchor, items) {
  closePop();
  const r = anchor.getBoundingClientRect();
  const m = document.createElement("div");
  m.className = "popmenu"; m.setAttribute("role", "menu");
  m.innerHTML = items.map((it, i) => it.html ? it.html : `<button role="menuitem" data-i="${i}">${it.icon ? icon(it.icon) : ""}${esc(it.label)}</button>`).join("");
  document.body.appendChild(m);
  const w = m.offsetWidth;
  m.style.top = `${Math.min(r.bottom + 4, window.innerHeight - m.offsetHeight - 8)}px`;
  m.style.left = `${Math.max(8, Math.min(r.right - w, window.innerWidth - w - 8))}px`;
  $$("button[data-i]", m).forEach((b) => b.addEventListener("click", () => { closePop(); items[+b.dataset.i].run(); }));
  const first = $("button", m); if (first) first.focus();
  setTimeout(() => document.addEventListener("click", closePop, { once: true }), 0);
}
function closePop() { $$(".popmenu").forEach((m) => m.remove()); }

function bindIssueActions(cards) {
  $$("[data-menu]").forEach((b) => b.addEventListener("click", (e) => {
    e.stopPropagation();
    const c = cards.find((x) => x.key === b.dataset.menu);
    popMenu(b, [{ label: t("is.handled"), icon: "check", run: () => issueAction(c, "handled") }, { label: t("is.snooze"), icon: "clock", run: () => issueAction(c, "snoozed") }]);
  }));
  $$("[data-reopen]").forEach((b) => b.addEventListener("click", () => reopen(b.dataset.reopen)));
}

async function issueAction(c, kind) {
  const snooze = kind === "snoozed";
  const day = (n) => { const d = parseDate(state.lastToday || new Date().toISOString()); d.setDate(d.getDate() + n); return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`; };
  const ok = await modal({
    title: t(snooze ? "is.snoozeT" : "is.handledT"),
    body: `<p><b>${esc(c.title)}</b></p>
      ${snooze ? `<label class="flabel" for="m-until">${t("is.until")}</label><select id="m-until">
        <option value="${day(1)}">${t("is.tomorrow")}</option><option value="${day(3)}">${t("is.in3")}</option><option value="${day(7)}">${t("is.week")}</option></select>` : ""}
      <label class="flabel" for="m-note">${t(snooze ? "is.noteWhy" : "is.noteWhat")}</label><textarea id="m-note" rows="2"></textarea>
      ${nameField()}`,
    confirm: t(snooze ? "is.snooze" : "is.handled"),
    submit: async (v) => {
      if (!v.who) return t("st.nameNeeded");
      const r = await post("/api/handled", { key: c.key, kind, by: v.who, note: v.note, until: v.until, title: c.title });
      return r.ok ? null : r.error;
    },
  });
  if (ok) { applyChrome(); toast(t(snooze ? "is.snoozedT" : "is.handledToast"), { label: t("po.undo"), run: () => reopen(c.key) }, 8000); renderToday().then(() => afterRender(view())); }
}

async function reopen(key) {
  const r = await post("/api/handled/undo", { key, by: me() });
  toast(r.ok ? t("is.reopened") : r.error);
  if (state.tab === "today") renderToday().then(() => afterRender(view()));
}

/* ------------------------------------------------------------------ */
/* Shipments                                                           */
/* ------------------------------------------------------------------ */
const TEMP_CLS = { QUARANTINE: "bad", INSPECT: "warn", OK: "good", NOT_COLD_CHAIN: "neutral", NO_LOGGER_DATA: "warn" };
const tempChip = (v) => `<span class="chip ${TEMP_CLS[v] || "neutral"}">${t(`temp.${v}`)}</span>`;

function statusChips(s) {
  const out = [];
  if (s.status === "IN_TRANSIT") {
    out.push(s.late_days > 0 ? `<span class="chip warn">${t("st.late", { n: dayWord(s.late_days) })}</span>` : `<span class="chip cold">${t("st.road")}</span>`);
  } else {
    out.push(`<span class="chip good">${t("st.arrived")}</span>`);
    if (s.late_days > 0) out.push(`<span class="chip warn">${t("st.late", { n: dayWord(s.late_days) })}</span>`);
    if (s.in_full === false) out.push(`<span class="chip warn">${t("st.short", { n: s.qty_ordered - s.qty_received })}</span>`);
  }
  return out.join(" ");
}

const SHIP_FILTERS = {
  all: () => true,
  road: (s) => s.status === "IN_TRANSIT",
  problems: (s) => s.late_days > 0 || s.in_full === false || ["QUARANTINE", "INSPECT", "NO_LOGGER_DATA"].includes(s.cold_verdict),
  arrived: (s) => s.status !== "IN_TRANSIT",
};

async function renderShipments() {
  const all = (await api("/api/shipments")).shipments;
  const f = state.shipFilter || "all";
  const shipments = all.filter(SHIP_FILTERS[f]);
  const chips = `<div class="tabs" role="tablist">${Object.keys(SHIP_FILTERS).map((k) => `<button role="tab" class="${k === f ? "on" : ""}" data-sf="${k}">${t("sf." + k)}<span class="n">${all.filter(SHIP_FILTERS[k]).length}</span></button>`).join("")}</div>`;
  actions(`<button class="btn" id="sh-export">${icon("download")}${t("export")}</button>`);
  $("#sh-export").addEventListener("click", () => downloadCSV("shipments", ["Shipment", "Product", "Supplier", "Route", "Status", "Late days", "Ordered", "Received", "Temperature"],
    all.map((x) => [x.shipment_id, short(x.sku_name), x.supplier_name, x.lane, x.status, x.late_days, x.qty_ordered, x.qty_received ?? "", x.cold_verdict])));
  if (!shipments.length) {
    view().innerHTML = `<div class="card list">${chips}<div class="empty">${t("sf.none")}</div></div>`;
    $$("[data-sf]").forEach((b) => b.addEventListener("click", () => { state.shipFilter = b.dataset.sf; renderShipments().then(() => afterRender(view())); }));
    return;
  }
  const sel = state.selected.shipments && shipments.some((s) => s.shipment_id === state.selected.shipments) ? state.selected.shipments : shipments[0].shipment_id;
  state.selected.shipments = sel;
  view().innerHTML = `<div class="split">
    <div class="card list">${chips}<div class="table-wrap">
      <table data-sortable><thead><tr><th>${t("th.id")}</th><th>${t("th.product")}</th><th>${t("th.status")}</th><th>${t("th.temperature")}</th></tr></thead>
        <tbody>${shipments.map((s) => `<tr class="clickable ${s.shipment_id === sel ? "selected" : ""}" data-id="${s.shipment_id}" data-kbd>
          <td><span class="idlink">${s.shipment_id}</span><span class="sub">${niceDate(s.actual_arrival || s.expected_arrival, false)}</span></td>
          <td><b style="font-weight:500">${esc(short(s.sku_name))}</b><span class="sub">${esc(s.supplier_name)}, ${esc(s.lane.split(" → ").map(cityName).join(" → "))}</span></td>
          <td>${statusChips(s)}</td><td>${tempChip(s.cold_verdict)}</td></tr>`).join("")}</tbody></table></div>
      <div class="table-foot"><span>${t("tf.showing", { a: shipments.length, b: all.length })}</span><span>${t("tf.click")}</span></div>
    </div>
    <div class="card detail" id="ship-detail"><div class="loading">${t("loading")}</div></div>
  </div>`;
  $$("[data-sf]").forEach((b) => b.addEventListener("click", () => { state.shipFilter = b.dataset.sf; renderShipments().then(() => afterRender(view())); }));
  $$("tr[data-id]").forEach((tr) => tr.addEventListener("click", () => {
    $$("tr[data-id]").forEach((x) => x.classList.toggle("selected", x === tr));
    state.selected.shipments = tr.dataset.id;
    history.replaceState(null, "", `#shipments/${tr.dataset.id}`);
    loadShipment(tr.dataset.id).then(() => scrollIntoViewOnNarrow($("#ship-detail")));
  }));
  await loadShipment(sel);
}

async function loadShipment(id) {
  const box = $("#ship-detail");
  const s = await api(`/api/shipments/${encodeURIComponent(id)}`);
  if (state.selected.shipments !== id || !box.isConnected) return;
  const tm = s.timing, cold = s.cold_chain;
  const arrival = tm.state === "DELIVERED" ? t("sh.arrived", { d: niceDate(s.actual_arrival) }) : t("sh.due", { d: niceDate(s.expected_arrival) });
  const qty = tm.state === "DELIVERED" ? t("sh.qtyOf", { a: tm.qty_received, b: tm.qty_ordered }) : t("sh.qtyN", { a: tm.qty_ordered });
  let coldHtml = `<p class="muted">${t("sh.noCold")}</p>`;
  if (s.readings.length && cold.allowed_range_c) {
    coldHtml = `<div style="display:flex;justify-content:space-between;align-items:center;margin-top:6px;gap:8px">
        <h3 style="margin:0">${tt("sh.tempTitle")}</h3>${tempChip(cold.verdict)}</div>
      ${tempChart(s.readings, cold.allowed_range_c[0], cold.allowed_range_c[1])}
      <div class="legend"><span><i style="background:var(--band);height:10px"></i>${t("sh.safe", { a: cold.allowed_range_c[0], b: cold.allowed_range_c[1] })}</span>
        <span><i style="background:var(--cold)"></i>${t("sh.reading")}</span>
        <span><i style="background:var(--crit);height:8px;width:8px;border-radius:50%"></i>${t("sh.outside")}</span></div>
      <p class="muted" style="margin:8px 0 0">${t("sh.peak", { p: cold.peak_c, m: cold.minutes_outside_range })} ${t("sh.rule", { m: cold.quarantine_after_minutes ?? 60, c: cold.quarantine_delta_c ?? 2 })}</p>`;
  }
  const w = s.route_weather;
  const why = (w.reason || "").includes("delivered") ? t("sh.wDelivered") : (w.reason || "").includes("Offline") ? t("sh.wOffline") : t("sh.wFailed");
  let weatherHtml = `<p class="muted">${why}</p>`;
  if (w.available) {
    weatherHtml = `<div class="facts">${w.checkpoints.map((c) => `<div class="fact">
      <div class="k">${t("pt." + c.point.split(" ")[0])}${c.point.includes("(") ? " · " + esc(cityName(c.point.split("(")[1].replace(")", ""))) : ""}</div>
      <div class="v">${c.temp_c ?? "-"} °C</div><div class="k">${t("sh.rain", { r: c.precip_mm ?? 0, w: c.wind_kmh ?? "-" })}</div>
      ${c.risks.length ? `<span class="chip warn" style="margin-top:4px">${esc(c.risks[0])}</span>` : ""}</div>`).join("")}</div>
      <p class="muted" style="margin:0">${t("sh.wSource", { r: t("risk." + w.route_risk) })}</p>`;
  }
  box.innerHTML = `
    <div class="detail-head"><div><div class="muted" style="font-size:13px">${esc(s.shipment_id)}</div><h2>${esc(short(s.sku.sku_name))}</h2>
      <div class="muted">${esc(s.supplier.name)}, ${esc(cityName(s.supplier.origin_city))} → ${esc(destCity(s))}</div></div>
      <div class="actionbar">${tm.state !== "DELIVERED" ? `<button class="btn primary" id="sh-receive">${t("rc.btn")}</button>` : ""}
        ${shipMessages(s).length ? `<button class="btn" id="sh-msgmenu">${icon("copy")}${t("msg.menu")}</button>` : ""}</div></div>
    <div class="facts">
      <div class="fact"><div class="k">${t("sh.arrival")}</div><div class="v">${arrival}</div></div>
      <div class="fact"><div class="k">${t("sh.qty")}</div><div class="v num">${qty}</div></div>
      <div class="fact"><div class="k">${t("sh.dispatched")}</div><div class="v">${niceDate(s.dispatched_on)}</div></div>
    </div>
    ${coldHtml}
    <h3 style="margin-top:18px">${t("sh.weather")}</h3>${weatherHtml}
    <h3 style="margin-top:18px">${t("sh.todo")}</h3>
    <ul class="actions">${s.recommended_actions.map((a) => `<li>${esc(a)}</li>`).join("")}</ul>`;
  const msgs = shipMessages(s);
  if ($("#sh-msgmenu", box)) $("#sh-msgmenu", box).addEventListener("click", (e) => { e.stopPropagation(); popMenu(e.currentTarget, msgs.map((m) => ({ label: m.label, run: () => openMessage(m.label, m.text, m.subject) }))); });
  if ($("#sh-receive", box)) $("#sh-receive", box).addEventListener("click", () => receiveShipment(s));
}

function destCity(s) { return cityName((s.lane.split("(")[1] || "").replace(")", "")); }

/* Messages a person would actually send about this shipment. */
function shipMessages(s) {
  const tm = s.timing, cold = s.cold_chain, out = [];
  const v = { sup: s.supplier.name, id: s.shipment_id, q: tm.qty_ordered, p: short(s.sku.sku_name), o: cityName(s.supplier.origin_city),
    d: destCity(s), due: niceDate(s.expected_arrival), n: me() || t("msg.team") };
  if (tm.state !== "DELIVERED" && tm.overdue_days) out.push({ label: t("msg.lateL"), subject: t("msg.lateS", v), text: t("msg.late", v) });
  if (cold.verdict === "QUARANTINE") out.push({ label: t("msg.coldL"), subject: t("msg.coldS", v),
    text: t("msg.cold", { ...v, peak: cold.peak_c, m: cold.minutes_outside_range, max: cold.allowed_range_c[1] }) });
  if (tm.state === "DELIVERED" && tm.in_full === false) out.push({ label: t("msg.shortL"), subject: t("msg.shortS", v),
    text: t("msg.short", { ...v, a: tm.qty_received, b: tm.qty_ordered, k: tm.qty_ordered - tm.qty_received }) });
  return out;
}

async function receiveShipment(s) {
  const spoiled = s.cold_chain.verdict === "QUARANTINE";
  const ok = await modal({
    title: t("rc.t", { id: esc(s.shipment_id) }),
    body: `<p>${t("rc.d", { q: s.timing.qty_ordered, p: esc(short(s.sku.sku_name)), d: esc(destCity(s)) })}</p>
      ${spoiled ? `<div class="warning">${icon("alert")}<span>${t("rc.spoiled")}</span></div>` : ""}
      <label class="flabel" for="m-qty">${t("rc.qty")}</label><input id="m-qty" type="number" min="0" max="${s.timing.qty_ordered}" value="${s.timing.qty_ordered}" inputmode="numeric">
      <fieldset class="radios"><legend class="flabel">${t("rc.outcome")}</legend>
        <label><input type="radio" name="outcome" value="ACCEPT" ${spoiled ? "" : "checked"}> ${t("rc.accept")}</label>
        <label><input type="radio" name="outcome" value="QUARANTINE" ${spoiled ? "checked" : ""}> ${t("rc.quarantine")}</label></fieldset>
      <label class="flabel" for="m-note">${t("rc.note")}</label><textarea id="m-note" rows="2"></textarea>
      ${nameField()}`,
    confirm: t("rc.save"),
    submit: async (v) => {
      if (!v.who) return t("st.nameNeeded");
      const r = await post(`/api/shipments/${encodeURIComponent(s.shipment_id)}/receive`, { qty: parseInt(v.qty, 10), outcome: v.outcome, note: v.note, by: v.who });
      if (!r.ok) return r.error;
      const b = r.data.batch;
      toast(b ? t("rc.doneA", { q: r.data.qty_received, bin: b.bin_id, b: b.batch_id }) : t("rc.doneQ"), null, 6000);
      return null;
    },
  });
  if (ok) { state.searchIndex = null; renderShipments().then(() => afterRender(view())); }
}

function tempChart(readings, lo, hi) {
  const W = 640, H = 236, L = 38, R = 12, T = 22, B = 28;
  const temps = readings.map((r) => r.c);
  const yMin = Math.min(lo - 1, Math.floor(Math.min(...temps)));
  const yMax = Math.max(hi + 1.5, Math.ceil(Math.max(...temps)) + 0.5);
  const x = (i) => L + (i / Math.max(readings.length - 1, 1)) * (W - L - R);
  const y = (v) => T + (1 - (v - yMin) / (yMax - yMin)) * (H - T - B);
  const path = readings.map((r, i) => `${i ? "L" : "M"}${x(i).toFixed(1)},${y(r.c).toFixed(1)}`).join("");
  const out = readings.map((r, i) => (r.c > hi || r.c < lo) ? `<circle cx="${x(i)}" cy="${y(r.c)}" r="3.5" style="fill:var(--crit)"/>` : "").join("");
  const peakI = temps.indexOf(Math.max(...temps));
  const ticks = readings.map((r, i) => (r.t.slice(11, 16) === "00:00" ? i : -1)).filter((i) => i >= 0);
  const yTicks = [lo, hi, Math.round(yMax)].filter((v, i, a) => a.indexOf(v) === i);
  return `<svg class="chart" viewBox="0 0 ${W} ${H}" role="img" aria-label="${t("sh.tempTitle")}">
    <rect x="${L}" y="${y(hi)}" width="${W - L - R}" height="${y(lo) - y(hi)}" style="fill:var(--band)"/>
    ${yTicks.map((v) => `<line x1="${L}" x2="${W - R}" y1="${y(v)}" y2="${y(v)}" style="stroke:var(--grid)" stroke-dasharray="3 3"/><text x="${L - 6}" y="${y(v) + 4}" text-anchor="end">${v}°</text>`).join("")}
    ${ticks.map((i) => `<line x1="${x(i)}" x2="${x(i)}" y1="${T}" y2="${H - B}" style="stroke:var(--grid)"/><text x="${x(i)}" y="${H - 9}" text-anchor="middle">${niceDate(readings[i].t, false)}</text>`).join("")}
    <path d="${path}" fill="none" style="stroke:var(--cold)" stroke-width="2" stroke-linejoin="round"/>
    ${out}
    ${temps[peakI] > hi ? `<text x="${Math.min(x(peakI) + 8, W - 110)}" y="${y(temps[peakI]) + 4}" style="fill:var(--crit);font-weight:700">${t("peakLabel", { p: temps[peakI] })}</text>` : ""}
  </svg>`;
}

/* ------------------------------------------------------------------ */
/* Route map                                                           */
/* ------------------------------------------------------------------ */
function mapColor(s) {
  if (s.cold_verdict === "QUARANTINE") return "var(--crit)";
  if (s.status === "DELIVERED") return "var(--hist)";
  if (s.late_days > 0 || s.cold_verdict === "INSPECT") return "var(--high)";
  return "var(--ok)";
}
function mapLabel(s) {
  if (s.cold_verdict === "QUARANTINE") return t("map.warm");
  if (s.cold_verdict === "INSPECT") return t("map.blip");
  if (s.status === "DELIVERED") return t("st.arrived");
  if (s.late_days > 0) return t("map.lateL");
  return t("map.ok");
}

async function renderMap() {
  const d = await api("/api/routes");
  const ships = d.shipments;
  if (!state.mapSel || !ships.some((s) => s.shipment_id === state.mapSel)) {
    const first = ships.find((s) => s.status === "IN_TRANSIT") || ships[0];
    state.mapSel = first ? first.shipment_id : null;
  }
  const pts = [...d.hubs, ...d.suppliers];
  const lats = pts.map((p) => p.lat), lons = pts.map((p) => p.lon);
  const minLat = Math.min(...lats) - 1.6, maxLat = Math.max(...lats) + 1.6, minLon = Math.min(...lons) - 2.2, maxLon = Math.max(...lons) + 4.2;
  const kx = Math.cos(((minLat + maxLat) / 2) * Math.PI / 180);
  const W = 760, H = Math.round(W * (maxLat - minLat) / ((maxLon - minLon) * kx));
  const X = (lon) => ((lon - minLon) / (maxLon - minLon)) * W;
  const Y = (lat) => ((maxLat - lat) / (maxLat - minLat)) * H;

  let grid = "";
  for (let lat = Math.ceil(minLat); lat <= maxLat; lat += 2) grid += `<line x1="0" x2="${W}" y1="${Y(lat)}" y2="${Y(lat)}" style="stroke:var(--grid)"/><text x="6" y="${Y(lat) - 4}" style="font-size:10px">${lat}°N</text>`;
  for (let lon = Math.ceil(minLon); lon <= maxLon; lon += 2) grid += `<line y1="0" y2="${H}" x1="${X(lon)}" x2="${X(lon)}" style="stroke:var(--grid)"/><text x="${X(lon) + 4}" y="${H - 6}" style="font-size:10px">${lon}°E</text>`;

  const laneCount = {};
  const curves = ships.map((s) => {
    const key = `${s.from.city}-${s.to.city}`;
    const k = (laneCount[key] = (laneCount[key] || 0) + 1);
    const x1 = X(s.from.lon), y1 = Y(s.from.lat), x2 = X(s.to.lon), y2 = Y(s.to.lat);
    const mx = (x1 + x2) / 2, my = (y1 + y2) / 2, dx = x2 - x1, dy = y2 - y1, len = Math.hypot(dx, dy) || 1;
    const bend = 0.16 * k * (k % 2 ? 1 : -1);
    const cx = mx - (dy / len) * len * bend, cy = my + (dx / len) * len * bend;
    const p = s.progress, q = 1 - p;
    const tx = q * q * x1 + 2 * q * p * cx + p * p * x2, ty = q * q * y1 + 2 * q * p * cy + p * p * y2;
    return { s, d: `M${x1},${y1} Q${cx},${cy} ${x2},${y2}`, tx, ty, mid: [0.25 * x1 + 0.5 * cx + 0.25 * x2, 0.25 * y1 + 0.5 * cy + 0.25 * y2] };
  });

  const routesSvg = curves.map((c) => {
    const on = c.s.shipment_id === state.mapSel, col = mapColor(c.s);
    return `<path d="${c.d}" fill="none" style="stroke:${col}" stroke-width="${on ? 3.5 : 2}" stroke-dasharray="${c.s.status === "DELIVERED" ? "4 5" : "0"}" opacity="${on ? 1 : 0.55}"/>`;
  }).join("");
  const trucks = curves.filter((c) => c.s.status === "IN_TRANSIT").map((c) => {
    const on = c.s.shipment_id === state.mapSel;
    return `<g class="truck" data-id="${c.s.shipment_id}" transform="translate(${c.tx},${c.ty})">
      <circle r="${on ? 13 : 10}" style="fill:${mapColor(c.s)};stroke:var(--card)" stroke-width="3"/>
      <path d="M-5,-3 h6 v6 h-6z M1,-1 h3 l2,2 v2 h-5z" style="fill:var(--card)"/></g>`;
  }).join("");
  const hubs = d.hubs.map((h) => `<g transform="translate(${X(h.lon)},${Y(h.lat)})"><rect x="-9" y="-9" width="18" height="18" rx="4" style="fill:var(--brand)"/>
    <text x="14" y="4" style="font-size:13px;font-weight:700;fill:var(--ink)">${esc(cityName(h.city))}</text>
    <text x="14" y="18" style="font-size:10.5px">${t("map.hub")} · ${esc(h.hub_name)}</text></g>`).join("");
  const sups = d.suppliers.map((s) => `<g transform="translate(${X(s.lon)},${Y(s.lat)})"><circle r="6" style="fill:var(--card);stroke:var(--muted)" stroke-width="2.5"/>
    <text x="10" y="4" style="font-size:12px;font-weight:600;fill:var(--ink)">${esc(cityName(s.origin_city))}</text>
    <text x="10" y="17" style="font-size:10px">${esc(s.name)}</text></g>`).join("");
  let weatherSvg = "";
  const sel = curves.find((c) => c.s.shipment_id === state.mapSel);
  const w = state.weather && state.mapSel ? state.weather[state.mapSel] : null;
  if (sel && w && w.available) {
    weatherSvg = `<g transform="translate(${sel.mid[0]},${sel.mid[1] - 18})"><rect x="-34" y="-12" width="68" height="22" rx="11" style="fill:var(--card);stroke:var(--line)"/>
      <text text-anchor="middle" y="4" style="font-size:11.5px;font-weight:700;fill:var(--ink)">${w.checkpoints[1].temp_c}°C</text></g>`;
  }

  view().innerHTML = `<div class="map-wrap">
    <div class="card map" style="padding:10px">
      <svg class="chart" viewBox="0 0 ${W} ${H}" role="img" aria-label="${t("page.map")}">${grid}${routesSvg}${hubs}${sups}${weatherSvg}${trucks}</svg>
      <div class="legend" style="padding:6px 8px 2px">
        <span><i style="background:var(--ok)"></i>${t("map.ok")}</span><span><i style="background:var(--high)"></i>${t("map.lateL")} / ${t("map.blip")}</span>
        <span><i style="background:var(--crit)"></i>${t("map.warm")}</span><span><i style="background:var(--hist)"></i>${t("st.arrived")}</span>
        <span><i style="background:var(--brand);height:10px;width:10px;border-radius:3px"></i>${t("map.hub")}</span></div>
      <p class="muted" style="font-size:12px;margin:6px 8px 4px">${t("map.note")}</p>
    </div>
    <div class="card"><h3>${t("map.list")}</h3><div class="muted" style="font-size:12.5px;margin-bottom:6px">${t("map.click")}</div>
      ${ships.map((s) => {
        const wx = state.weather && state.weather[s.shipment_id];
        const wtext = wx ? (wx.available ? t("map.weatherOn", { w: t("risk." + wx.route_risk) }) : "") : (s.status === "IN_TRANSIT" ? t("map.weatherLoading") : "");
        const line = s.status === "DELIVERED" ? t("map.delivered", { d: niceDate(s.expected_arrival) })
          : s.late_days > 0 ? t("map.late", { n: dayWord(s.late_days), d: niceDate(s.expected_arrival) })
          : t("map.progress", { p: Math.round(s.progress * 100), d: niceDate(s.expected_arrival) });
        return `<div class="ship-row ${s.shipment_id === state.mapSel ? "on" : ""}" data-id="${s.shipment_id}" data-kbd>
          <span class="dot" style="background:${mapColor(s)}"></span>
          <div style="flex:1"><b>${esc(short(s.sku_name))}</b> <span class="muted" style="font-size:12px">${s.shipment_id}</span>
            <div class="muted" style="font-size:12.5px">${esc(cityName(s.from.city))} → ${esc(cityName(s.to.city))} · ${line}</div>
            ${s.shipment_id === state.mapSel ? `<div style="margin-top:6px;display:flex;gap:6px;flex-wrap:wrap">${tempChip(s.cold_verdict)} <span class="chip neutral">${s.qty} ${t("units")}</span>
              ${wtext ? `<span class="chip ${wx && wx.route_risk === "ELEVATED" ? "warn" : "cold"}">${wtext}</span>` : ""}
              <button class="link" data-open="${s.shipment_id}">${t("viewDetails")}</button></div>` : ""}
          </div><span class="chip ${s.cold_verdict === "QUARANTINE" ? "bad" : s.late_days > 0 ? "warn" : s.status === "DELIVERED" ? "neutral" : "good"}">${mapLabel(s)}</span></div>`;
      }).join("")}</div></div>`;

  $$(".truck, .ship-row").forEach((el) => el.addEventListener("click", (e) => {
    if (e.target.dataset.open) { go("shipments", e.target.dataset.open); return; }
    state.mapSel = el.dataset.id; renderMap();
  }));
  if (!state.weather) {
    api("/api/routes/weather").then((wx) => { state.weather = wx; if (state.tab === "map") renderMap(); }).catch(() => { state.weather = {}; });
  }
}

/* ------------------------------------------------------------------ */
/* Stock                                                               */
/* ------------------------------------------------------------------ */
function lastsText(it) {
  if (it.days_until_stockout === 0) return t("last.out");
  if (it.days_until_stockout == null) return t("last.none");
  return t("last.days", { n: dayWord(it.days_until_stockout) });
}
const urgColor = (u) => (u === "CRITICAL" ? "var(--crit)" : u === "HIGH" ? "var(--high)" : "var(--ok)");

async function renderStock() {
  const [{ items }, ov] = await Promise.all([api("/api/inventory"), api("/api/overview")]);
  const transfers = {};
  ov.cards.filter((c) => c.type === "TRANSFER_SUGGESTED").forEach((c) => { transfers[c.ref] = c; });
  const sel = state.selected.stock && items.some((i) => i.sku_id === state.selected.stock) ? state.selected.stock : items[0].sku_id;
  state.selected.stock = sel;
  view().innerHTML = `
    <div class="card list"><div class="table-wrap"><table data-sortable>
      <thead><tr><th>${t("th.product")}</th><th class="num">${t("th.inStock")}</th><th class="num">${tt("th.buffer")}</th><th class="num">${t("th.perDay")}</th>
        <th>${t("th.runsOut")}</th><th>${t("th.statusW")}</th><th>${t("th.next")}</th></tr></thead>
      <tbody>${items.map((it) => `<tr class="clickable stock-row ${it.sku_id === sel ? "selected" : ""}" data-id="${it.sku_id}" data-kbd>
        <td><b style="font-weight:500">${esc(short(it.sku_name))}</b><span class="sub">${it.sku_id}</span></td>
        <td class="num" data-v="${it.on_hand}">${it.on_hand}${it.on_hand < it.safety_stock ? ` <span class="up">↓</span>` : ""}</td>
        <td class="num">${it.safety_stock}</td><td class="num">${it.avg_daily}</td>
        <td data-v="${it.days_until_stockout ?? 999}" style="color:${urgColor(it.urgency)};font-weight:500">${lastsText(it)}</td>
        <td data-v="${{ CRITICAL: 0, HIGH: 1, OK: 2 }[it.urgency]}"><span class="chip ${it.urgency}">${t("urg." + it.urgency)}</span></td>
        <td>${transfers[it.sku_id] ? `<span class="transfer-note" style="margin:0">${icon("swap")}<span>${t("next.move")}</span></span>` : it.suggested_qty ? t("next.order", { q: it.suggested_qty }) : `<span class="muted">${t("next.none")}</span>`}</td>
      </tr>`).join("")}</tbody></table></div>
      <div class="table-foot"><span>${t("tf.products", { n: items.length })}</span><span>${t("tf.click")}</span></div></div>
    <div class="card" id="stock-detail" style="margin-top:14px"><div class="loading">${t("loading")}</div></div>`;
  actions(`<button class="btn primary" id="po-new">${icon("plus")}${t("np.btnShort")}</button>`);
  $("#po-new").addEventListener("click", async () => newPurchaseOrder(await api(`/api/inventory/${encodeURIComponent(state.selected.stock)}`)));
  $$(".stock-row").forEach((c) => c.addEventListener("click", (e) => {
    if (e.target.closest(".term")) return;
    $$(".stock-row").forEach((x) => x.classList.toggle("selected", x === c));
    state.selected.stock = c.dataset.id;
    history.replaceState(null, "", `#stock/${c.dataset.id}`);
    loadStock(c.dataset.id).then(() => $("#stock-detail").scrollIntoView({ behavior: "smooth", block: "start" }));
  }));
  await loadStock(sel);
}

async function loadStock(id) {
  const box = $("#stock-detail");
  const f = await api(`/api/inventory/${encodeURIComponent(id)}`);
  if (state.selected.stock !== id || !box.isConnected) return;
  const r = f.replenishment, p = f.projection, fc = f.demand_forecast;
  const notes = [
    ...f.stock.inbound_excluded.map((x) => t("inb.excluded", { id: x.shipment_id, q: x.qty })),
    ...f.stock.inbound_counted.map((x) => t("inb.counted", { id: x.shipment, q: x.qty, d: niceDate(x.arrives) })),
    ...f.stock.on_order.map((x) => t("inb.onOrder", { id: x.po_number.replace("PO-DRAFT-", "PO "), q: x.qty, d: niceDate(x.arrives) })),
  ];
  const hubs = f.hubs.map((h) => {
    const cover = h.cover_days == null ? t("hub.none") : tt("hub.cover", { n: dayWord(h.cover_days) });
    const low = h.cover_days != null && h.cover_days < 4;
    const shifted = h.plan_share != null && Math.abs(h.demand_share - h.plan_share) >= 0.05;
    return `<div class="hub-box"><div style="display:flex;justify-content:space-between;gap:8px"><b>${esc(cityName(h.city))}</b>
      <span class="chip ${low ? "bad" : "good"}">${cover}</span></div>
      <div class="muted" style="font-size:12.5px;margin-top:4px">${t("hub.line", { a: h.on_hand, inb: h.inbound_soon ? t("hub.inb", { n: h.inbound_soon }) : "", b: h.daily_demand })}</div>
      <div class="hub-share">${t(h.share_source === "learned" ? "hub.share" : "hub.sharePlan", { p: Math.round(h.demand_share * 100) })}
        ${shifted ? `<span class="chip warn">${t("hub.shift", { p: Math.round(h.plan_share * 100) })}</span>` : ""}</div></div>`;
  }).join("");
  const trs = f.transfers.map((x, i) => `<div class="transfer"><span class="arrow">${icon("swap")}</span><div style="flex:1">
      <b>${t("tr.title", { q: x.qty, f: esc(cityName(x.from_city)), t: esc(cityName(x.to_city)) })}</b>
      <div class="muted" style="font-size:13px">${t("tr.sub", { d: niceDate(x.arrives), t: esc(cityName(x.to_city)), a: dayWord(x.receiver_cover_days_now), b: dayWord(x.receiver_cover_days_after) })}
        ${t("tr.batches", { b: x.batches.map((b) => b.batch_id).join(", ") })} ${x.needs_refrigerated_truck ? t("tr.cold") : ""}</div></div>
      <button class="btn ghost small" data-trmsg="${i}">${icon("copy")}${t("msg.trL")}</button></div>`).join("")
    || `<p class="muted" style="margin:8px 0 0">${(() => { const low = f.hubs.filter((h) => h.cover_days != null && h.cover_days < 4);
      return low.length ? t("tr.noSpare", { c: low.map((h) => esc(cityName(h.city))).join(", ") }) : t("tr.noNeed"); })()}</p>`;

  box.innerHTML = `
    <div style="display:flex;justify-content:space-between;gap:12px;flex-wrap:wrap">
      <div><h3 style="font-size:18px;margin:0">${esc(f.sku_name)}</h3><div class="muted">${fc.method === "ml_model" ? tt("st.ml") : t("st.ma")}</div>
        ${f.accuracy ? `<div class="trust-line"><span class="chip ${{ high: "good", medium: "warn", low: "bad" }[f.accuracy.trust]}">${t("acc.trust." + f.accuracy.trust)}</span>
          ${t("acc.within", { n: Math.round(f.accuracy.model_err_pct) })}${Math.abs(f.accuracy.bias_pct) >= 5 ? " " + t(f.accuracy.bias_pct < 0 ? "acc.low" : "acc.high", { n: Math.abs(Math.round(f.accuracy.bias_pct)) }) : ""}
          <button class="link" data-link-tab="accuracy" data-link-id="${esc(f.sku_id)}">${t("acc.see")}</button></div>` : ""}</div>
      <span class="chip ${r.urgency}">${t("urg." + r.urgency)}</span></div>
    ${f.hub_view ? `<div class="seg-tabs" id="fc-hubs" role="tablist"><button class="on" data-hv="">${t("hv.all")}</button>${f.hubs.map((h) => `<button data-hv="${esc(h.hub)}">${esc(cityName(h.city))}</button>`).join("")}</div>` : ""}
    <div id="fc-chart">${demandChart(f.history, f.forecast)}</div>
    <div class="legend"><span><i style="background:var(--hist)"></i>${t("lg.actual")}</span><span><i style="background:var(--brand)"></i>${t("lg.forecast")}</span>${f.forecast[0] && f.forecast[0].hi != null ? `<span><i style="background:var(--brand);opacity:.25"></i>${t("lg.range")}</span>` : ""}</div>
    <div class="facts" style="grid-template-columns:repeat(auto-fit,minmax(150px,1fr))">
      <div class="fact"><div class="k">${t("f.usable")}</div><div class="v num">${f.stock.on_hand_usable}</div></div>
      <div class="fact"><div class="k">${t("f.runsOut")}</div><div class="v">${p.stockout_date ? niceDate(p.stockout_date) : t("f.not60")}</div></div>
      <div class="fact"><div class="k">${t("f.wasteHub")}</div><div class="v num" style="color:${f.clearance.units_at_risk >= 1 ? "var(--crit)" : "inherit"}">${f.clearance.units_at_risk} ${t("units")}</div>
        ${f.clearance.recoverable_inr ? `<button class="link" data-link-tab="clearance" data-link-id="${esc(f.sku_id)}">${t("f.wasteSave", { v: money(f.clearance.recoverable_inr) })}</button>` : ""}</div>
      <div class="fact"><div class="k">${t("f.best")}</div><div class="v">${esc(r.recommended_supplier.name)}</div><div class="k">${tt("f.delivery", { n: r.recommended_supplier.lead_time_days })}</div></div>
    </div>
    <div class="order-row"><div class="reason" style="flex:1;margin:0">${r.suggested_order_qty ? t("sug.order", { q: r.suggested_order_qty, v: money(r.suggested_order_value_inr), s: esc(r.recommended_supplier.name), d: niceDate(r.if_ordered_today_arrives) }) : t("sug.none")}</div>
      <button class="btn primary" id="new-po">${icon("stamp")}${t("np.btn")}</button></div>
    ${notes.length ? `<ul class="actions" style="margin-top:10px">${notes.map((n) => `<li>${esc(n)}</li>`).join("")}</ul>` : ""}
    ${r.recommended_buffer ? (() => { const b = r.recommended_buffer, diff = b.units - b.current;
      return `<div class="buffer-row ${Math.abs(diff) >= Math.max(5, b.current * 0.15) ? (diff > 0 ? "buf-up" : "buf-down") : ""}">${icon("shield")}<div style="flex:1">
        <b>${t("bf.t", { n: b.units, c: b.current })}</b><div class="muted">${tt("bf.h", { d: b.covers_days, s: b.service_level_pct, sd: Math.round(b.forecast_error_sd) })}
        ${Math.abs(diff) >= Math.max(5, b.current * 0.15) ? " " + t(diff > 0 ? "bf.more" : "bf.less", { n: Math.abs(diff) }) : " " + t("bf.ok")}</div></div>
        ${b.units !== b.current && can("manager") ? `<button class="btn small" id="bf-use">${t("bf.use", { n: b.units })}</button>` : ""}</div>`; })() : ""}
    <h3 style="margin-top:18px">${tt("hubs.title")}</h3><div class="hubs">${hubs}</div>${f.hub_mix && f.hub_mix.source === "learned" ? `<p class="muted" style="font-size:12.5px;margin:6px 0 0">${f.hub_mix.backtest ? t(f.hub_mix.backtest.improvement_pct > 0 ? "hub.mixBetter" : "hub.mixSame", { a: f.hub_mix.backtest.learned_wape_pct, b: f.hub_mix.backtest.plan_wape_pct }) : t("hub.mixNote")}</p>` : ""}${trs}
    <h3 style="margin-top:18px">${tt("bt.title")}</h3>
    <div class="table-wrap"><table data-sortable data-export="batches-${esc(f.sku_id)}"><thead><tr><th>${t("th.batch")}</th><th>${t("th.where")}</th><th class="num">${t("th.qty")}</th><th>${t("th.expires")}</th><th class="num">${t("th.willSell")}</th><th class="num">${t("th.waste")}</th></tr></thead>
    <tbody>${f.fefo_sequence.map((b) => `<tr>
      <td><b>${esc(b.lot.replace("PO-DRAFT-", "PO "))}</b>${b.source !== "on_hand" ? `<span class="sub">${b.source === "on_order" ? t("bt.approved") : ""}${t("bt.arriving", { d: niceDate(b.available_from) })}</span>` : ""}</td>
      <td>${esc(b.location)}</td><td class="num">${b.qty}</td>
      <td>${niceDate(b.expiry_date)}<span class="sub">${t("bt.in", { n: dayWord(b.days_to_expiry) })}</span></td>
      <td class="num">${Math.round(b.projected_sold)}</td>
      <td class="num" data-v="${wasteOf(b).u}">${wasteOf(b).u >= 1 ? `<span class="chip bad">${Math.round(wasteOf(b).u)} · ${money(wasteOf(b).v)}</span>` : "—"}</td></tr>`).join("")}</tbody></table></div>
    <p class="muted" style="font-size:12.5px;margin:8px 0 0">${t("bt.hubNote")}</p>`;
  $("#new-po", box).addEventListener("click", () => newPurchaseOrder(f));
  const bf = $("#bf-use", box);
  if (bf) bf.addEventListener("click", async () => {
    const b = f.replenishment.recommended_buffer;
    const ok = await modal({ title: t("bf.useT", { p: esc(short(f.sku_name)) }), body: `<p>${t("bf.useD", { a: b.current, b: b.units })}</p>${nameField()}`,
      confirm: t("bf.use", { n: b.units }), submit: async (v) => { if (!v.who) return t("st.nameNeeded"); const r = await post(`/api/sku/${encodeURIComponent(f.sku_id)}/buffer`, { units: b.units, by: v.who }); return r.ok ? null : r.error; } });
    if (ok) { toast(t("bf.done", { n: b.units })); loadStock(f.sku_id); }
  });
  $$("#fc-hubs button", box).forEach((b) => b.addEventListener("click", () => {
    $$("#fc-hubs button", box).forEach((x) => x.classList.toggle("on", x === b));
    const v = b.dataset.hv && f.hub_view[b.dataset.hv];
    $("#fc-chart", box).innerHTML = v ? demandChart(v.history, v.forecast) : demandChart(f.history, f.forecast);
  }));
  $$("[data-trmsg]", box).forEach((b) => b.addEventListener("click", () => {
    const x = f.transfers[+b.dataset.trmsg];
    openMessage(t("msg.trL"), t("msg.tr", { q: x.qty, p: short(f.sku_name), b: x.batches.map((y) => `${y.batch_id} (${y.bin_id}, ${y.qty})`).join(", "),
      f: cityName(x.from_city), to: cityName(x.to_city), d: niceDate(x.arrives), cold: x.needs_refrigerated_truck ? t("msg.trCold") : "", n: me() || t("msg.team") }), t("msg.trS", { p: short(f.sku_name) }));
  }));
  enhanceTables(box);
}

/* A person drafts an order. Same guardrails as the AI; it still needs approval. */
async function newPurchaseOrder(f) {
  const { options } = await api(`/api/suppliers-for/${encodeURIComponent(f.sku_id)}`);
  const rules = await api("/api/settings");
  const rv = (k) => rules.groups.flatMap((g) => g.rules).find((r) => r.key === k).value;
  const r = f.replenishment, p = f.projection;
  const qty0 = r.suggested_order_qty || options[0].moq_units;
  const reason0 = p.stockout_date ? t("np.reasonOut", { d: niceDate(p.stockout_date), s: f.stock.on_hand_usable }) : t("np.reasonTop", { s: f.stock.on_hand_usable });
  const ok = await modal({
    title: t("np.t", { p: esc(short(f.sku_name)) }), wide: true,
    body: `<label class="flabel" for="m-sup">${t("np.sup")}</label>
      <select id="m-sup">${options.map((o, i) => `<option value="${o.supplier_id}">${esc(o.name)}: ${inr(o.unit_cost_inr)} ${t("np.each")}, ${t("np.lead", { n: o.lead_time_days })}, ${t("np.grade", { g: o.grade })}${i === 0 ? ` (${t("np.best")})` : ""}</option>`).join("")}</select>
      <label class="flabel" for="m-qty">${t("np.qty")}</label><input id="m-qty" type="number" min="1" value="${qty0}" inputmode="numeric">
      <div class="np-live" id="np-live"></div>
      <label class="flabel" for="m-reason">${t("np.reason")}</label><textarea id="m-reason" rows="2">${esc(reason0)}</textarea>
      ${nameField()}`,
    confirm: t("np.save"),
    onOpen: (box) => {
      const live = () => {
        const o = options.find((x) => x.supplier_id === $("#m-sup", box).value);
        const q = parseInt($("#m-qty", box).value, 10) || 0, v = q * o.unit_cost_inr;
        const arr = parseDate(state.lastToday || f.as_of); arr.setDate(arr.getDate() + o.lead_time_days);
        const late = p.stockout_date && arr > parseDate(p.stockout_date);
        $("#np-live", box).innerHTML = `<b>${money(v)}</b> · ${tt("po." + (v > rv("PO_DIRECTOR_APPROVAL_INR") ? "DIRECTOR" : "MANAGER"))} · ${t("np.arrives", { d: niceDate(arr.toISOString()) })}
          ${q && q < o.moq_units ? `<div class="m-warn">${t("np.moq", { m: o.moq_units })}</div>` : ""}
          ${late ? `<div class="m-warn">${t("np.late", { d: niceDate(p.stockout_date) })}</div>` : ""}`;
      };
      $("#m-sup", box).addEventListener("change", live); $("#m-qty", box).addEventListener("input", live); live();
    },
    submit: async (v) => {
      if (!v.who) return t("st.nameNeeded");
      const res = await post("/api/purchase-orders", { supplier_id: v.sup, sku_id: f.sku_id, quantity: parseInt(v.qty, 10), reason: v.reason, by: v.who });
      return res.ok ? null : res.error;
    },
  });
  if (ok) {
    toast(t("np.done"), state.tab === "orders" ? null : { label: t("toast.review"), run: () => go("orders") }, 8000);
    if (state.tab === "orders") { state.poTab = "PENDING_APPROVAL"; renderOrders().then(() => afterRender(view())); }
  }
}

// Batches on the shelf use the hub-by-hub check (same as Expiry clearance); inbound lots use the network projection.
function wasteOf(b) {
  return b.hub_waste_units != null ? { u: b.hub_waste_units, v: b.hub_waste_value_inr } : { u: b.projected_waste_units, v: b.projected_waste_value_inr };
}

function demandChart(hist, fc) {
  const W = 900, H = 250, L = 34, R = 14, T = 14, B = 28;
  const pts = [...hist.map((h) => ({ d: h.d, u: h.u, f: false })), ...fc.map((x) => ({ d: x.d, u: x.u, f: true }))];
  const max = Math.max(...pts.map((p) => p.u), ...fc.map((p) => p.hi || 0), 1) * 1.12;
  const x = (i) => L + (i / Math.max(pts.length - 1, 1)) * (W - L - R);
  const y = (v) => T + (1 - v / max) * (H - T - B);
  const hPath = pts.map((p, i) => (p.f ? "" : `${i ? "L" : "M"}${x(i).toFixed(1)},${y(p.u).toFixed(1)}`)).join("");
  const s = hist.length;
  const fPath = pts.slice(Math.max(s - 1, 0)).map((p, j) => `${j ? "L" : "M"}${x(s - 1 + j).toFixed(1)},${y(p.u).toFixed(1)}`).join("");
  const area = `${fPath}L${x(pts.length - 1)},${y(0)}L${x(s - 1)},${y(0)}Z`;
  const hasBand = fc.length && fc[0].hi != null;
  const band = hasBand ? `M${fc.map((p, j) => `${x(s + j).toFixed(1)},${y(p.hi).toFixed(1)}`).join("L")}L${fc.slice().reverse().map((p, j) => `${x(s + fc.length - 1 - j).toFixed(1)},${y(p.lo).toFixed(1)}`).join("L")}Z` : "";
  const ticks = pts.map((p, i) => (parseDate(p.d).getDay() === 1 && i % 14 < 7 ? i : -1)).filter((i) => i >= 0);
  const step = Math.ceil(max / 4 / 5) * 5 || 5;
  const yt = []; for (let v = 0; v <= max; v += step) yt.push(v);
  return `<svg class="chart" viewBox="0 0 ${W} ${H}" style="margin-top:12px" role="img" aria-label="${t("lg.forecast")}">
    ${yt.map((v) => `<line x1="${L}" x2="${W - R}" y1="${y(v)}" y2="${y(v)}" style="stroke:var(--grid)"/><text x="${L - 6}" y="${y(v) + 4}" text-anchor="end">${v}</text>`).join("")}
    ${ticks.map((i) => `<text x="${x(i)}" y="${H - 8}" text-anchor="middle">${niceDate(pts[i].d, false)}</text>`).join("")}
    <rect x="${x(s - 1)}" y="${T}" width="${W - R - x(s - 1)}" height="${H - T - B}" style="fill:var(--brand-soft)" opacity=".5"/>
    ${hasBand ? `<path d="${band}" style="fill:var(--brand)" opacity=".16"><title>${t("lg.range")}</title></path>` : `<path d="${area}" style="fill:var(--brand)" opacity=".08"/>`}
    <path d="${hPath}" fill="none" style="stroke:var(--hist)" stroke-width="1.6" stroke-linejoin="round"/>
    <path d="${fPath}" fill="none" style="stroke:var(--brand)" stroke-width="2.4" stroke-linejoin="round"/>
    <line x1="${x(s - 1)}" x2="${x(s - 1)}" y1="${T}" y2="${H - B}" style="stroke:var(--brand)" stroke-dasharray="4 3"/>
    <text x="${x(s - 1) + 6}" y="${T + 12}" style="fill:var(--brand);font-weight:700">${t("chart.today")}</text>
  </svg>`;
}

/* ------------------------------------------------------------------ */
/* What-if simulator                                                   */
/* ------------------------------------------------------------------ */
const PRESETS = [["p.monsoon", 0.8], ["p.normal", 1], ["p.wedding", 1.3], ["p.diwali", 1.6], ["p.double", 2]];

async function renderWhatif() {
  const w = state.whatif;
  if (!$("#wi-root")) {
    const { items } = await api("/api/inventory");
    view().innerHTML = `<div id="wi-root">
      <div class="card whatif-controls">
        <div><h3 style="margin-bottom:4px">${t("wi.q")}</h3><div class="muted" style="font-size:13px;margin-bottom:10px">${t("wi.hint")}</div>
          <div class="slider-row"><span class="muted">0.5×</span><input type="range" id="wi-mult" min="0.5" max="2.5" step="0.05" value="${w.mult}"><span class="muted">2.5×</span>
            <span class="mult num" id="wi-val"></span></div>
          <div class="muted" style="font-size:12px;margin-top:6px">${t("wi.hint2")}</div></div>
        <div><div class="presets" id="wi-presets">${PRESETS.map(([k, m]) => `<button data-m="${m}">${t(k)}</button>`).join("")}</div>
          <div style="margin-top:12px;display:flex;gap:8px;align-items:center;flex-wrap:wrap"><span class="muted">${t("wi.apply")}</span>
            <select id="wi-sku"><option value="">${t("wi.all")}</option>${items.map((i) => `<option value="${i.sku_id}">${esc(short(i.sku_name))}</option>`).join("")}</select></div></div>
      </div>
      <div id="wi-out"><div class="loading">${t("loading")}</div></div></div>`;
    $("#wi-sku").value = w.sku;
    let timer;
    const update = (refetch) => {
      w.mult = parseFloat($("#wi-mult").value);
      const pct = Math.round((w.mult - 1) * 100);
      $("#wi-val").textContent = `${pct > 0 ? "+" : ""}${pct}%`;
      $$("#wi-presets button").forEach((b) => b.classList.toggle("on", Math.abs(parseFloat(b.dataset.m) - w.mult) < 0.001));
      if (refetch) { clearTimeout(timer); timer = setTimeout(loadWhatif, 220); }
    };
    $("#wi-mult").addEventListener("input", () => update(true));
    $$("#wi-presets button").forEach((b) => b.addEventListener("click", () => { $("#wi-mult").value = b.dataset.m; update(true); }));
    $("#wi-sku").addEventListener("change", (e) => { w.sku = e.target.value; loadWhatif(); });
    update(false);
  }
  await loadWhatif();
}

async function loadWhatif() {
  const w = state.whatif;
  const d = await api(`/api/whatif?mult=${w.mult}${w.sku ? `&sku=${w.sku}` : ""}`);
  if (!$("#wi-out")) return;
  const first = d.rows.filter((r) => r.scenario.days_until_stockout != null).sort((a, b) => a.scenario.days_until_stockout - b.scenario.days_until_stockout)[0];
  const extra = d.totals.extra_order_value;
  const days = (n) => (n == null ? t("wi.never") : t("wi.inDays", { n: dayWord(n) }));
  // Compare the numbers, not the display text; show the text.
  const cmp = (a, b, worseIfLower, fmt = (x) => x) => {
    if (a === b) return `${fmt(a)}`;
    const worse = worseIfLower ? (b ?? 1e9) < (a ?? 1e9) : (b ?? 0) > (a ?? 0);
    return `<span class="muted">${fmt(a)}</span> → <span class="${worse ? "up" : "down"}">${fmt(b)}</span>`;
  };
  $("#wi-out").innerHTML = `
    <div class="grid kpis three">
      ${kpi(d.totals.at_risk ? "high" : "", t("wi.atRisk"), `${d.totals.at_risk} / ${d.rows.length}`, t("wi.atRiskHint"))}
      ${kpi(extra > 0 ? "crit" : "", t("wi.extra"), `${extra >= 0 ? "+" : "−"}${money(Math.abs(extra))}`, t("wi.extraHint"))}
      ${kpi("", t("wi.first"), first ? esc(short(first.sku_name)) : t("wi.none"), first ? days(first.scenario.days_until_stockout) : "")}
    </div>
    <div class="card table-wrap" style="margin-top:14px;padding:8px 10px"><table data-sortable data-export="what-if-${Math.round(w.mult * 100)}pct">
      <thead><tr><th>${t("th.product")}</th><th>${t("th.perDay")}</th><th>${t("th.runsOut")}</th><th>${t("th.statusW")}</th><th class="num">${t("th.order")}</th></tr></thead>
      <tbody>${d.rows.map((r) => `<tr>
        <td><b>${esc(short(r.sku_name))}</b>${r.multiplier !== 1 ? `<span class="sub">${r.multiplier > 1 ? "+" : ""}${Math.round((r.multiplier - 1) * 100)}%</span>` : ""}</td>
        <td class="num" data-v="${r.scenario.avg_daily}">${cmp(r.base.avg_daily, r.scenario.avg_daily, false)}</td>
        <td data-v="${r.scenario.days_until_stockout ?? 999}">${cmp(r.base.days_until_stockout, r.scenario.days_until_stockout, true, days)}</td>
        <td data-v="${{ CRITICAL: 0, HIGH: 1, OK: 2 }[r.scenario.urgency]}"><span class="chip ${r.scenario.urgency}">${t("urg." + r.scenario.urgency)}</span></td>
        <td class="num" data-v="${r.scenario.order_value}">${r.scenario.order_value ? money(r.scenario.order_value) : "—"}${r.scenario.order_value !== r.base.order_value ? `<span class="sub">${r.scenario.order_value > r.base.order_value ? "+" : "−"}${money(Math.abs(r.scenario.order_value - r.base.order_value))}</span>` : ""}</td></tr>`).join("")}
      </tbody></table></div>
    <p class="muted" style="font-size:12.5px">${t("wi.explain")}</p>`;
  enhanceTables($("#wi-out"));
}

/* ------------------------------------------------------------------ */
/* Warehouse                                                           */
/* ------------------------------------------------------------------ */
async function renderWarehouse() {
  const qs = new URLSearchParams();
  if (state.orders && state.orders.length) qs.set("orders", state.orders.join(","));
  qs.set("cold_last", state.coldLast ? "1" : "0");
  const d = await api(`/api/warehouse?${qs}`);
  const pending = d.pending.orders;
  if (!pending.length) { view().innerHTML = `<div class="card empty">${t("wh.noOrders")}</div>`; return; }
  const chosen = state.orders && state.orders.length ? state.orders : pending.map((o) => o.order_id);
  const routes = d.plan.routes || [];
  if (!state.hub || !routes.some((r) => r.hub === state.hub)) state.hub = routes[0] ? routes[0].hub : null;
  const route = routes.find((r) => r.hub === state.hub);
  view().innerHTML = `<div class="wh">
    <div class="card"><h3>${t("wh.orders")}</h3><div class="muted" style="font-size:12.5px;margin-bottom:10px">${t("wh.tick")}</div>
      <div class="order-pick">${pending.map((o) => `<label><input type="checkbox" value="${o.order_id}" ${chosen.includes(o.order_id) ? "checked" : ""}>
        <div><b>${esc(o.customer)}</b> <span class="muted" style="font-size:12px">${o.order_id} · ${esc(o.hub)}</span>
          <div class="lines">${o.lines.map((l) => `${l.quantity} × ${esc(short(l.sku_name))}`).join(", ")}</div></div></label>`).join("")}</div>
      <label class="toggle"><input type="checkbox" id="cold-last" ${state.coldLast ? "checked" : ""}> ${t("wh.coldLast")}</label></div>
    <div class="card" id="route-card">${route ? routeView(route, routes, d.layout[route.hub], d.names) : `<div class="empty">${t("wh.selectOne")}</div>`}</div></div>`;
  $$(".order-pick input").forEach((cb) => cb.addEventListener("change", () => {
    state.orders = $$(".order-pick input:checked").map((x) => x.value);
    if (!state.orders.length) { toast(t("wh.atLeastOne")); cb.checked = true; state.orders = [cb.value]; return; }
    renderWarehouse().then(() => afterRender(view()));
  }));
  $("#cold-last").addEventListener("change", (e) => { state.coldLast = e.target.checked; renderWarehouse(); });
  if (route) {
    $("#wh-print").addEventListener("click", () => printSheet(`Pick list ${route.hub}`, `<h1>${t("ps.title", { h: esc(route.hub) })}</h1>
      <div class="meta">${niceDate(state.lastToday || new Date().toISOString())} · ${t("ps.meta", { o: route.orders.join(", "), m: route.distance_m, n: route.total_stops })}</div>
      <table><thead><tr><th>#</th><th>${t("th.bin")}</th><th>${t("th.pick")}</th><th>${t("ps.batch")}</th><th>${t("ps.done")}</th></tr></thead><tbody>
      ${route.route.map((st) => st.picks.map((pk, i) => `<tr>${i === 0 ? `<td rowspan="${st.picks.length}" class="big">${st.step}</td><td rowspan="${st.picks.length}"><b>${st.bin_id}</b><br>${st.zone === "cold room" ? t("wh.coldZone") : t("wh.ambient")}</td>` : ""}
        <td>${pk.qty} × ${esc(short(d.names.skus[pk.sku_id]))}<br><span style="color:#555">${t("ps.for", { o: pk.order_id })}</span></td><td>${pk.batch_id}<br><span style="color:#555">${t("ps.exp", { d: niceDate(pk.expiry_date) })}</span></td><td><span class="box"></span></td></tr>`).join("")).join("")}
      </tbody></table>${route.shortfalls.length ? `<p><b>${t("ps.short")}</b> ${route.shortfalls.map((x) => `${x.order_id}: ${x.short_by} × ${esc(short(d.names.skus[x.sku_id]))}`).join("; ")}</p>` : ""}
      <div class="sign"><div>${t("ps.picker")}</div><div>${t("ps.checker")}</div></div>`));
    $("#wh-done").addEventListener("click", async () => {
      const ok = await modal({
        title: t("wh.doneT"), body: `<p>${t("wh.doneD", { n: chosen.length, o: chosen.join(", ") })}</p>${nameField()}`, confirm: t("wh.done"),
        submit: async (v) => {
          if (!v.who) return t("st.nameNeeded");
          const r = await post("/api/warehouse/picked", { orders: chosen, cold_last: state.coldLast, by: v.who });
          if (!r.ok) return r.error;
          toast(t("wh.doneToast", { n: r.data.picked_orders.length, u: r.data.units_taken }), null, 6000);
          return null;
        },
      });
      if (ok) { state.orders = null; state.searchIndex = null; renderWarehouse().then(() => afterRender(view())); }
    });
  }
  $$(".hub-tabs button").forEach((b) => b.addEventListener("click", () => { state.hub = b.dataset.hub; renderWarehouse(); }));
  const line = $(".route-line");
  if (line) {
    const len = line.getTotalLength();
    line.style.strokeDasharray = `${len}`; line.style.strokeDashoffset = `${len}`;
    line.getBoundingClientRect();
    line.style.transition = "stroke-dashoffset 2s ease-in-out"; line.style.strokeDashoffset = "0";
  }
}

function routeView(route, routes, layout, names) {
  const hubTabs = routes.length > 1 ? `<div class="hub-tabs">${routes.map((r) => `<button data-hub="${r.hub}" class="${r.hub === route.hub ? "active" : ""}">${r.hub}</button>`).join("")}</div>` : "";
  const shortfalls = route.shortfalls.map((s) => `<div class="warning">${icon("alert")}<span>${t("wh.short", { o: esc(s.order_id), r: s.requested, p: esc(short(names.skus[s.sku_id])), a: s.requested - s.short_by, s: s.short_by })}</span></div>`).join("");
  return `${hubTabs}
    <div class="stat-row">
      <div><div class="v num">${route.distance_m} m</div><div class="k">${t("wh.walk")}</div></div>
      <div><div class="v num" style="color:var(--ok)">${route.saving_vs_s_shape_pct}%</div><div class="k">${tt("wh.shorter", { m: route.baseline_s_shape_m })}</div></div>
      <div><div class="v num">${route.total_stops}</div><div class="k">${t("wh.stops")}</div></div>
      <div><div class="v num">${route.orders.length}</div><div class="k">${t("wh.ordersN")}</div></div></div>
    ${floorPlan(route, layout)}
    <div class="legend"><span><i style="background:var(--cold-cell);height:10px"></i>${t("wh.cold")}</span><span><i style="background:var(--brand)"></i>${t("wh.route")}</span><span>● ${t("wh.numbered")}</span></div>
    ${shortfalls}
    <div class="order-row" style="margin-top:16px"><h3 style="margin:0;flex:1">${t("wh.pickList")}</h3>
      <button class="btn ghost" id="wh-print">${icon("print")}${t("wh.print")}</button>
      <button class="btn primary" id="wh-done">${icon("stamp")}${t("wh.done")}</button></div>
    <div class="table-wrap"><table data-export="pick-list-${esc(route.hub)}"><thead><tr><th>#</th><th>${t("th.bin")}</th><th>${t("th.pick")}</th></tr></thead><tbody>
    ${route.route.map((s) => `<tr><td><b>${s.step}</b></td><td>${s.bin_id}<span class="sub">${s.zone === "cold room" ? t("wh.coldZone") : t("wh.ambient")}</span></td>
      <td>${s.picks.map((p) => `${p.qty} × ${esc(short(names.skus[p.sku_id]))} <span class="muted">${t("wh.for", { o: p.order_id, b: p.batch_id })}</span>`).join("<br>")}</td></tr>`).join("")}
    </tbody></table></div>
    <p class="muted" style="font-size:12.5px;margin:10px 0 0">${t("wh.method", { m: esc(route.algorithm) })}</p>`;
}

function floorPlan(route, layout) {
  const A = layout.aisles, Rk = layout.racks;
  const colW = 78, cellH = 24, L = 24, top = 46, W = L * 2 + A * colW, H = top + (Rk + 1) * cellH + 70;
  const cx = (a) => L + (a - 0.5) * colW;
  const cy = (r) => top + (Rk + 1 - r) * cellH;
  const stops = {};
  route.route.forEach((s) => { stops[`${s.aisle}-${s.rack}`] = s.step; });
  let shelves = "";
  for (let a = 1; a <= A; a++) {
    const cold = layout.cold_aisles.includes(a);
    shelves += `<rect x="${cx(a) - colW / 2 + 6}" y="${cy(Rk) - cellH / 2}" width="${colW - 12}" height="${Rk * cellH}" rx="6" style="fill:${cold ? "var(--cold-soft)" : "var(--shelf)"};stroke:${cold ? "var(--cold-line)" : "var(--shelf-line)"}"/>`;
    for (let r = 1; r <= Rk; r++) {
      const fill = stops[`${a}-${r}`] ? "var(--brand)" : cold ? "var(--cold-cell)" : "var(--cell)";
      shelves += `<rect x="${cx(a) - colW / 2 + 11}" y="${cy(r) - cellH / 2 + 3}" width="${colW / 2 - 15}" height="${cellH - 6}" rx="3" style="fill:${fill}"/>`;
      shelves += `<rect x="${cx(a) + 4}" y="${cy(r) - cellH / 2 + 3}" width="${colW / 2 - 15}" height="${cellH - 6}" rx="3" style="fill:${fill}"/>`;
    }
    shelves += `<text x="${cx(a)}" y="${cy(0) + 32}" text-anchor="middle" style="font-size:12px;font-weight:700;fill:${cold ? "var(--cold)" : "var(--muted)"}">${t("wh.aisle", { n: a })}${cold ? " ❄" : ""}</text>`;
  }
  const pts = [[1, 0], ...route.route.map((s) => [s.aisle, s.rack]), [1, 0]];
  let d = `M${cx(1)},${cy(0)}`;
  for (let i = 1; i < pts.length; i++) {
    const [a1, r1] = pts[i - 1], [a2, r2] = pts[i];
    if (a1 === a2) { d += `L${cx(a2)},${cy(r2)}`; continue; }
    const back = Rk + 1, yc = cy(r1 + r2 <= (back - r1) + (back - r2) ? 0 : back);
    d += `L${cx(a1)},${yc}L${cx(a2)},${yc}L${cx(a2)},${cy(r2)}`;
  }
  const markers = route.route.map((s) => `<g><circle cx="${cx(s.aisle)}" cy="${cy(s.rack)}" r="11" style="fill:var(--card);stroke:var(--brand)" stroke-width="2.5"/>
    <text x="${cx(s.aisle)}" y="${cy(s.rack) + 4}" text-anchor="middle" style="font-size:11.5px;font-weight:800;fill:var(--brand)">${s.step}</text></g>`).join("");
  return `<svg class="chart" viewBox="0 0 ${W} ${H}" style="max-height:470px" role="img" aria-label="${t("wh.route")}">
    <text x="${W / 2}" y="${cy(Rk + 1) - 8}" text-anchor="middle" style="font-size:11px;letter-spacing:1px">${t("wh.back")}</text>
    <text x="${W / 2}" y="${cy(0) + 56}" text-anchor="middle" style="font-size:11px;letter-spacing:1px">${t("wh.front")}</text>
    ${shelves}
    <path class="route-line" d="${d}" fill="none" style="stroke:var(--brand)" stroke-width="3.2" stroke-linejoin="round" stroke-linecap="round" opacity=".9"/>
    <g><rect x="${cx(1) - 30}" y="${cy(0) - 11}" width="60" height="22" rx="11" style="fill:var(--ink)"/>
      <text x="${cx(1)}" y="${cy(0) + 4}" text-anchor="middle" style="font-size:11px;font-weight:700;fill:var(--card)">${t("wh.start")}</text></g>
    ${markers}</svg>`;
}

/* ------------------------------------------------------------------ */
/* Suppliers                                                           */
/* ------------------------------------------------------------------ */
function issueText(f, skuNames) {
  const parts = f.issues.map((i) => {
    let m;
    if ((m = i.match(/^late (\d+)d$/))) return t("is.late", { n: dayWord(+m[1]) });
    if ((m = i.match(/^short (\d+) units$/))) return t("is.short", { n: m[1] });
    if (i.includes("quarantine")) return t("is.warm");
    if (i.includes("inspect")) return t("is.blip");
    return i;
  });
  return `${esc(short(skuNames[f.sku_id] || f.sku_id))}, ${niceDate(f.arrived)}: ${esc(parts.join(", "))}`;
}

async function renderSuppliers() {
  const { suppliers } = await api("/api/suppliers");
  const skuNames = {};
  suppliers.forEach((s) => s.catalogue.forEach((c) => { skuNames[c.sku_id] = c.sku_name; }));
  const bar = (label, v, strong) => (v == null ? "" : `<div class="bar-row" ${strong ? 'style="font-weight:700"' : ""}>
      <span>${label}</span><div class="bar-track"><div class="bar-fill" style="width:${v}%;background:${v >= 95 ? "var(--ok)" : v >= 85 ? "var(--high)" : "var(--crit)"}"></div></div><span class="num">${v}%</span></div>`);
  const focus = state.selected.suppliers;
  view().innerHTML = `<div class="toolbar"><button class="btn ghost small" id="sup-export">${icon("download")}${t("export")}</button></div>
    <div class="grid sup-grid">${suppliers.map((s) => `<div class="card ${s.supplier.supplier_id === focus ? "flash" : ""}" id="sup-${s.supplier.supplier_id}">
      <div class="sup-head"><div><h3 style="margin:0">${esc(s.supplier.name)}</h3>
        <div class="muted" style="font-size:13px">${t("su.deliveries", { c: esc(cityName(s.supplier.origin_city)), n: s.delivered_shipments })}</div></div>
        <div class="grade ${s.grade}">${s.grade}</div></div>
      <div style="margin-top:12px">${bar(t("su.onTime"), s.on_time_pct)}${bar(t("su.full"), s.in_full_pct)}${bar(t("su.cold"), s.cold_chain_compliance_pct)}${bar(tt("su.otif"), s.otif_pct, true)}</div>
      <div class="muted" style="font-size:12.5px;margin-top:6px">${t("su.sells", { x: s.catalogue.map((c) => esc(short(c.sku_name))).join(", ") })}${s.avg_delay_days_when_late ? t("su.whenLate", { n: s.avg_delay_days_when_late }) : ""}</div>
      ${trendBlock(s.trend)}
      ${s.recent_failures.length ? `<ul class="issues">${s.recent_failures.slice(-3).reverse().map((f) => `<li>${issueText(f, skuNames)}</li>`).join("")}</ul>` : `<p class="muted" style="font-size:13px">${t("su.none")}</p>`}
      <div class="sup-actions"><button class="btn ghost small" data-review="${s.supplier.supplier_id}">${icon("doc")}${t("rv.btn")}</button></div>
    </div>`).join("")}</div><p class="muted" style="font-size:12.5px;margin-top:12px">${t("su.grades")}</p>`;
  $("#sup-export").addEventListener("click", () => downloadCSV("suppliers",
    ["Supplier", "ID", "City", "Grade", "On time %", "In full %", "Cold chain %", "OTIF %", "Deliveries"],
    suppliers.map((s) => [s.supplier.name, s.supplier.supplier_id, s.supplier.origin_city, s.grade, s.on_time_pct, s.in_full_pct,
      s.cold_chain_compliance_pct, s.otif_pct, s.delivered_shipments])));
  $$("[data-review]").forEach((b) => b.addEventListener("click", () => openReview(b.dataset.review)));
  if (focus && $(`#sup-${focus}`)) $(`#sup-${focus}`).scrollIntoView({ behavior: "smooth", block: "center" });
}

const monthName = (ym, long = false) => { const d = parseDate(ym + "-01"); return `${(LANG === "hi" ? MONTHS_HI : MONTHS)[d.getMonth()]}${long ? " " + d.getFullYear() : ""}`; };

/* Six months of OTIF as small bars, and whether the supplier is getting better or worse. */
function trendBlock(tr) {
  if (!tr) return "";
  const W = 260, H = 54, n = tr.months.length, bw = W / n;
  const col = (v) => (v == null ? "var(--line)" : v >= 95 ? "var(--ok)" : v >= 85 ? "var(--high)" : "var(--crit)");
  const bars = tr.months.map((m, i) => { const v = m.otif_pct ?? 0, h = Math.max(2, (v / 100) * (H - 16));
    return `<rect x="${(i * bw + bw * 0.18).toFixed(1)}" y="${(H - 14 - h).toFixed(1)}" width="${(bw * 0.64).toFixed(1)}" height="${h.toFixed(1)}" rx="2" style="fill:${col(m.otif_pct)}" opacity="${m.partial ? 0.45 : 1}"><title>${monthName(m.month)}: ${m.otif_pct == null ? "—" : m.otif_pct + "%"} (${m.delivered})</title></rect>
      <text x="${(i * bw + bw / 2).toFixed(1)}" y="${H - 2}" text-anchor="middle">${monthName(m.month)}</text>`; }).join("");
  const dir = { better: ["good", "rv.better"], worse: ["bad", "rv.worse"], steady: ["neutral", "rv.steady"], not_enough_data: ["neutral", "rv.nodata"] }[tr.direction];
  return `<div class="trend"><div class="trend-head"><span class="muted">${t("rv.trendT")}</span><span class="chip ${dir[0]}">${t(dir[1], { n: Math.abs(tr.change_points ?? 0) })}</span></div>
    <svg viewBox="0 0 ${W} ${H}" class="spark" role="img" aria-label="${t("rv.trendT")}">${bars}</svg></div>`;
}

async function openReview(id) {
  const r = await api(`/api/suppliers/${encodeURIComponent(id)}/review`);
  const name = r.supplier.name, mo = monthName(r.month, true), pm = monthName(r.previous_month);
  const row = (k, label) => { const a = r.this_month[k], b = r.previous[k];
    const diff = a != null && b != null ? Math.round(a - b) : null;
    return `<tr><td>${label}</td><td class="num"><b>${a == null ? "—" : a + "%"}</b></td><td class="num">${b == null ? "—" : b + "%"}</td>
      <td class="num" style="color:${diff == null || diff === 0 ? "inherit" : diff > 0 ? "var(--ok)" : "var(--crit)"}">${diff == null ? "" : (diff > 0 ? "+" : "") + diff}</td></tr>`; };
  const skuNames = r.names.skus || {};
  const issues = r.issues.map((f) => issueText(f, skuNames));
  const asks = r.asks.map((k) => t("rv.ask." + k));
  const table = `<table class="rv-table"><thead><tr><th></th><th class="num">${mo}</th><th class="num">${pm}</th><th class="num">${t("rv.change")}</th></tr></thead><tbody>
    ${row("otif_pct", t("su.otif"))}${row("on_time_pct", t("su.onTime"))}${row("in_full_pct", t("su.full"))}${row("cold_chain_pct", t("su.cold"))}
    <tr><td>${t("rv.deliveries")}</td><td class="num"><b>${r.this_month.delivered}</b></td><td class="num">${r.previous.delivered}</td><td></td></tr></tbody></table>`;
  const body = `<p class="muted" style="margin-top:0">${t("rv.intro", { s: esc(name), m: mo })}</p>${table}
    <h4 style="margin:14px 0 4px">${t("rv.issuesT")}</h4>${issues.length ? `<ul class="actions">${issues.map((i) => `<li>${i}</li>`).join("")}</ul>` : `<p class="muted">${t("rv.noIssues")}</p>`}
    ${asks.length ? `<h4 style="margin:14px 0 4px">${t("rv.asksT")}</h4><ul class="actions">${asks.map((a) => `<li>${a}</li>`).join("")}</ul>` : ""}
    <div class="em-actions" style="border:0;padding-top:6px"><button class="btn ghost small" id="rv-print">${icon("print")}${t("rv.print")}</button><button class="btn ghost small" id="rv-msg">${icon("copy")}${t("rv.msg")}</button></div>`;
  const plain = (h) => { const d = document.createElement("div"); d.innerHTML = h; return d.textContent; };
  const msg = () => t("rv.message", { s: name, m: mo, o: r.this_month.otif_pct ?? "—", p: r.previous.otif_pct ?? "—", pm,
    issues: issues.length ? issues.map((i) => "- " + plain(i)).join("\n") : t("rv.noIssues"),
    asks: asks.length ? "\n\n" + t("rv.asksT") + ":\n" + asks.map((a) => "- " + a).join("\n") : "", n: me() || t("msg.team") });
  modal({ title: t("rv.title", { s: esc(name), m: mo }), body, confirm: t("close"), noCancel: true, wide: true, onOpen: (box) => {
    $("#rv-print", box).addEventListener("click", () => printSheet(t("rv.title", { s: name, m: mo }),
      `<h1>${esc(t("rv.title", { s: name, m: mo }))}</h1><div class="meta">OmniChain Foods Pvt. Ltd. · ${esc(cityName(r.supplier.origin_city))}</div>${table}
       <h3>${t("rv.issuesT")}</h3>${issues.length ? `<ul>${issues.map((i) => `<li>${i}</li>`).join("")}</ul>` : `<p>${t("rv.noIssues")}</p>`}
       ${asks.length ? `<h3>${t("rv.asksT")}</h3><ul>${asks.map((a) => `<li>${esc(a)}</li>`).join("")}</ul>` : ""}
       <div class="sign"><div>${t("rv.signUs")}</div><div>${t("rv.signThem")}</div></div>`));
    $("#rv-msg", box).addEventListener("click", () => openMessage(t("rv.msg"), msg(), t("rv.title", { s: name, m: mo })));
  } });
}

/* ------------------------------------------------------------------ */
/* Purchase orders                                                     */
/* ------------------------------------------------------------------ */
async function renderOrders() {
  const [{ drafts }, rules] = await Promise.all([api("/api/purchase-orders"), api("/api/settings")]);
  const rule = (k) => rules.groups.flatMap((g) => g.rules).find((r) => r.key === k).value;
  const pending = drafts.filter((d) => d.status === "PENDING_APPROVAL");
  const decided = drafts.filter((d) => d.status !== "PENDING_APPROVAL");
  setPill("#nav-orders", pending.length);
  const savedName = me();
  const POTABS = { PENDING_APPROVAL: pending, APPROVED: decided.filter((d) => d.status === "APPROVED"), REJECTED: decided.filter((d) => d.status === "REJECTED"), ALL: drafts };
  if (state.selected.orders && drafts.some((d) => d.po_number === state.selected.orders)) {
    const st = drafts.find((d) => d.po_number === state.selected.orders).status;
    if (!POTABS[state.poTab || "ALL"].some((d) => d.po_number === state.selected.orders)) state.poTab = st;
  }
  if (!state.poTab) state.poTab = pending.length ? "PENDING_APPROVAL" : "ALL";
  const rows = POTABS[state.poTab];
  if (!rows.some((d) => d.po_number === state.selected.orders)) state.selected.orders = rows[0] ? rows[0].po_number : null;
  const focus = state.selected.orders;
  const cur = drafts.find((d) => d.po_number === focus);
  const pendingHtml = cur && cur.status === "PENDING_APPROVAL" ? [cur].map((p) => `<div class="card po" data-po="${esc(p.po_number)}" id="po-${esc(p.po_number)}">
      <div><div class="muted" style="font-size:12.5px">${p.requested_by && !p.requested_by.startsWith("AI") ? t("po.draftedBy", { po: esc(p.po_number), t: niceTime(p.created_at), n: esc(p.requested_by) }) : t("po.drafted", { po: esc(p.po_number), t: niceTime(p.created_at) })}</div>
        <h3 style="margin-top:6px">${p.quantity} × ${esc(short(p.sku_name))}</h3>
        <div class="muted">${t("po.from", { s: esc(p.supplier_name), c: inr(p.unit_cost_inr), d: niceDate(p.expected_delivery) })}</div>
        <div class="value num" style="margin-top:8px">${money(p.total_value_inr)}</div>
        <div class="reason"><b>${t(p.requested_by && !p.requested_by.startsWith("AI") ? "po.whyPerson" : "po.why")}</b> ${esc(p.reason)}</div>
        ${p.context ? `<dl class="ctx">
          <div><dt>${t("ctx.stock")}</dt><dd>${p.context.on_hand} <span class="muted">${t("ctx.buffer", { b: p.context.safety_stock })}</span></dd></div>
          <div><dt>${t("ctx.sells")}</dt><dd>~${p.context.avg_daily}/${t("ctx.day")}</dd></div>
          <div><dt>${t("ctx.out")}</dt><dd>${p.context.stockout_date ? niceDate(p.context.stockout_date) : t("ctx.notSoon")}</dd></div>
          <div><dt>${t("ctx.arrives")}</dt><dd class="${p.context.arrives_after_stockout ? "up" : ""}">${niceDate(p.expected_delivery)}</dd></div>
        </dl>${p.context.arrives_after_stockout ? `<div class="warning">${icon("alert")}<span>${t("ctx.late")}</span></div>` : ""}
        ${p.context.suggested_qty && p.context.suggested_qty !== p.quantity ? `<p class="muted" style="margin-top:8px">${t("ctx.suggest", { q: p.context.suggested_qty })}</p>` : ""}` : ""}
        ${p.warnings.map((w) => `<div class="warning">${icon("alert")}<span>${esc(w)}</span></div>`).join("")}</div>
      <div class="decide">
        <span class="chip ${p.approval_level === "DIRECTOR" ? "warn" : "neutral"}" style="align-self:flex-start">${tt("po." + p.approval_level)}</span>
        <label class="muted" style="font-size:12.5px" for="qty-${esc(p.po_number)}">${t("po.qty", { m: p.moq_units })}</label>
        <input class="qty" id="qty-${esc(p.po_number)}" type="number" min="${p.moq_units || 1}" value="${p.quantity}" inputmode="numeric">
        <div class="qty-live muted"></div>
        <label class="muted" style="font-size:12.5px" for="who-${esc(p.po_number)}">${t("po.name")}</label><input class="who" id="who-${esc(p.po_number)}" value="${esc(savedName)}" placeholder="${t("po.namePh")}" autocomplete="name" ${AUTH.user ? "readonly" : ""}>
        <label class="muted" style="font-size:12.5px" for="cm-${esc(p.po_number)}">${t("po.comment")}</label><textarea class="comment" id="cm-${esc(p.po_number)}" placeholder="${t("po.commentPh")}"></textarea>
        ${can("manager") ? `<div class="row"><button class="btn reject" data-act="reject">${t("po.reject")}</button><button class="btn approve" data-act="approve">${t("po.approve")}</button></div>`
          : `<p class="muted" style="font-size:12.5px">${t("au.needRole", { r: t("role.manager") })}</p>`}
      </div></div>`).join("") : "";
  const stChip = (d) => `<span class="chip ${d.status === "APPROVED" ? "good" : d.status === "REJECTED" ? "bad" : "warn"}">${t("po." + d.status)}</span>`;
  const decidedHtml = cur && cur.status !== "PENDING_APPROVAL" ? `<div class="card">
      <div class="detail-head"><div><div class="muted" style="font-size:13px">${esc(cur.po_number)}</div><h2>${cur.quantity} × ${esc(short(cur.sku_name))}</h2>
        <div class="muted">${t("po.from", { s: esc(cur.supplier_name), c: inr(cur.unit_cost_inr), d: niceDate(cur.expected_delivery) })}</div></div>
        <div class="actionbar">${cur.status === "APPROVED" ? `<button class="btn" data-print="${esc(cur.po_number)}">${icon("print")}${t("po.print")}</button>
          <button class="btn primary" data-supmsg="${esc(cur.po_number)}">${icon("copy")}${t("po.msg")}</button>` : ""}</div></div>
      <div class="facts"><div class="fact"><div class="k">${t("th.value")}</div><div class="v">${money(cur.total_value_inr)}</div></div>
        <div class="fact"><div class="k">${t("th.decision")}</div><div class="v">${stChip(cur)}</div><div class="k">${t("po.by", { n: esc(cur.decided_by), t: niceTime(cur.decided_at) })}</div></div>
        <div class="fact"><div class="k">${t("th.comment")}</div><div class="v" style="font-weight:400">${esc(cur.comment || "—")}</div>${cur.original_quantity ? `<div class="k">${t("po.qtyChanged", { a: cur.original_quantity, b: cur.quantity })}</div>` : ""}</div></div>
      <div class="reason"><b>${t("po.whyPerson")}</b> ${esc(cur.reason)}</div></div>` : "";
  view().innerHTML = `
    <div class="guard"><span class="shield">${icon("shield")}</span><div><b>${t("po.guardT")}</b> ${t("po.guard")}
      ${t("po.limits", { max: money(rule("PO_MAX_VALUE_INR")), dir: money(rule("PO_DIRECTOR_APPROVAL_INR")) })}
      <button class="link" data-link-tab="settings" data-link-id="PO_DIRECTOR_APPROVAL_INR">${t("po.changeLimits")}</button></div></div>
    <div class="card list">
      <div class="tabs" role="tablist">${Object.keys(POTABS).map((k) => `<button role="tab" data-pt="${k}" class="${k === state.poTab ? "on" : ""}">${t("pt." + k)}<span class="n">${POTABS[k].length}</span></button>`).join("")}</div>
      ${rows.length ? `<div class="table-wrap"><table data-sortable><thead><tr><th>${t("th.po")}</th><th>${t("th.date")}</th><th>${t("th.supplier")}</th><th>${t("th.product")}</th>
        <th class="num">${t("th.qty")}</th><th class="num">${t("th.value")}</th><th>${t("th.by")}</th><th>${t("th.statusW")}</th></tr></thead>
        <tbody>${rows.map((d) => `<tr class="clickable po-row ${d.po_number === focus ? "selected" : ""}" data-po-row="${esc(d.po_number)}" data-kbd>
          <td><span class="idlink">${esc(d.po_number.replace("PO-DRAFT-", "PO-"))}</span></td><td data-v="${esc(d.created_at)}">${niceTime(d.created_at)}</td>
          <td>${esc(d.supplier_name)}</td><td>${esc(short(d.sku_name))}</td><td class="num">${d.quantity}</td>
          <td class="num" data-v="${d.total_value_inr}">${money(d.total_value_inr)}</td>
          <td>${d.requested_by && !d.requested_by.startsWith("AI") ? esc(d.requested_by) : `<span class="chip cold">${t("ac.ai.name")}</span>`}</td><td>${stChip(d)}</td></tr>`).join("")}</tbody></table></div>
        <div class="table-foot"><span>${t("tf.showing", { a: rows.length, b: drafts.length })}</span><span>${t("tf.click")}</span></div>` : `<div class="empty">${t("po.nothing")}</div>`}
    </div>
    <div style="margin-top:14px" id="po-detail">${pendingHtml}${decidedHtml}</div>`;
  actions(`<button class="btn" id="po-export">${icon("download")}${t("export")}</button><button class="btn primary" id="po-new">${icon("plus")}${t("np.btnShort")}</button>`);
  $("#po-export").addEventListener("click", () => downloadCSV("purchase-orders", ["PO", "Created", "Supplier", "Product", "Qty", "Value (Rs)", "Requested by", "Status", "Decided by", "Comment"],
    drafts.map((d) => [d.po_number, d.created_at, d.supplier_name, short(d.sku_name), d.quantity, d.total_value_inr, d.requested_by, d.status, d.decided_by || "", d.comment || ""])));
  $("#po-new").addEventListener("click", pickProductForPO);
  $$("[data-pt]").forEach((b) => b.addEventListener("click", () => { state.poTab = b.dataset.pt; state.selected.orders = null; renderOrders().then(() => afterRender(view())); }));
  $$(".po-row").forEach((r) => r.addEventListener("click", () => {
    state.selected.orders = r.dataset.poRow; history.replaceState(null, "", `#orders/${r.dataset.poRow}`);
    renderOrders().then(() => { afterRender(view()); $("#po-detail").scrollIntoView({ behavior: "smooth", block: "nearest" }); });
  }));

  $$(".po").forEach((card) => $$("[data-act]", card).forEach((btn) => btn.addEventListener("click", async () => {
    const p = pending.find((x) => x.po_number === card.dataset.po);
    const approve = btn.dataset.act === "approve";
    const whoEl = $(".who", card), cmEl = $(".comment", card);
    const who = whoEl.value.trim(), comment = cmEl.value.trim();
    if (!who) { toast(t("po.enterName")); whoEl.focus(); whoEl.classList.add("bad"); return; }
    if (!approve && comment.length < 3) { toast(t("po.reasonNeeded")); cmEl.focus(); cmEl.classList.add("bad"); return; }
    const qty = parseInt($(".qty", card).value, 10);
    if (approve && (!qty || qty < (p.moq_units || 1))) { toast(t("po.qtyBad", { m: p.moq_units })); $(".qty", card).focus(); return; }
    const value = approve ? qty * p.unit_cost_inr : p.total_value_inr;
    const director = value > rule("PO_DIRECTOR_APPROVAL_INR");
    const vars = { q: approve ? qty : p.quantity, p: esc(short(p.sku_name)), s: esc(p.supplier_name), v: money(value), d: niceDate(p.expected_delivery) };
    const ok = await modal({
      title: t(approve ? "po.confirmA.t" : "po.confirmR.t"),
      body: `<p>${t(approve ? "po.confirmA.d" : "po.confirmR.d", vars)}</p>
        ${comment ? `<div class="reason">“${esc(comment)}”</div>` : ""}
        ${approve && director ? `<label class="ack"><input type="checkbox" id="ack"> ${t("po.ack", { v: money(rule("PO_DIRECTOR_APPROVAL_INR")) })}</label>` : ""}`,
      confirm: t(approve ? "po.yesA" : "po.yesR"), danger: !approve,
      check: () => (approve && director && !$("#ack").checked ? t("po.ackNeeded") : null),
    });
    if (!ok) return;
    memory.set("omnichain-approver", who);
    $$("button", card).forEach((b) => { b.disabled = true; });
    try {
      const res = await api(`/api/purchase-orders/${encodeURIComponent(p.po_number)}/decision`, {
        method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ decision: btn.dataset.act, by: who, comment, quantity: approve && qty !== p.quantity ? qty : null }),
      });
      state.selected.orders = res.po.po_number;
      toast(t(res.po.status === "APPROVED" ? "po.doneA" : "po.doneR", { q: res.po.line_item.quantity, p: short(res.po.line_item.sku_name) }),
        { label: t("po.undo"), run: () => undoDecision(p.po_number, who) }, 15000);
      await renderOrders(); afterRender(view());
    } catch (err) {
      toast(err.message);
      $$("button", card).forEach((b) => { b.disabled = false; });
    }
  })));
  $$(".who, .comment").forEach((el) => el.addEventListener("input", () => el.classList.remove("bad")));
  $$(".po").forEach((card) => {
    const p = pending.find((x) => x.po_number === card.dataset.po);
    const inp = $(".qty", card), live = $(".qty-live", card);
    const upd = () => {
      const q = parseInt(inp.value, 10) || 0, v = q * p.unit_cost_inr;
      live.innerHTML = q === p.quantity ? "" : `${money(v)} · ${tt("po." + (v > rule("PO_DIRECTOR_APPROVAL_INR") ? "DIRECTOR" : "MANAGER"))}`;
    };
    inp.addEventListener("input", upd);
  });
  $$("[data-print]").forEach((b) => b.addEventListener("click", () => printPO(drafts.find((d) => d.po_number === b.dataset.print))));
  $$("[data-supmsg]").forEach((b) => b.addEventListener("click", () => {
    const d = drafts.find((x) => x.po_number === b.dataset.supmsg);
    openMessage(t("po.msg"), t("msg.po", { s: d.supplier_name, po: d.po_number, q: d.quantity, p: short(d.sku_name), c: inr(d.unit_cost_inr),
      v: inr(d.total_value_inr), d: niceDate(d.expected_delivery), a: d.decided_by, n: me() || t("msg.team") }), t("msg.poS", { po: d.po_number }));
  }));
}

/* "+ New purchase order" from the Orders page: choose the product first. */
async function pickProductForPO() {
  const { items } = await api("/api/inventory");
  let chosen = null;
  const ok = await modal({
    title: t("np.pickT"), confirm: t("np.next"),
    body: `<label class="flabel" for="m-sku">${t("th.product")}</label><select id="m-sku">${items.map((i) => `<option value="${i.sku_id}">${esc(short(i.sku_name))} (${t("urg." + i.urgency)})</option>`).join("")}</select>`,
    submit: async (v) => { chosen = v.sku; return null; },
  });
  if (ok && chosen) newPurchaseOrder(await api(`/api/inventory/${encodeURIComponent(chosen)}`));
}

function printPO(d) {
  printSheet(d.po_number, `<h1>${t("pp.title")}</h1><div class="meta">${esc(d.po_number)} · ${niceTime(d.decided_at)}</div>
    <p><b>${t("pp.to")}</b> ${esc(d.supplier_name)} (${esc(d.supplier_id)})<br><b>${t("pp.from")}</b> OmniChain Distribution</p>
    <table><thead><tr><th>${t("th.product")}</th><th class="num">${t("th.qty")}</th><th class="num">${t("pp.rate")}</th><th class="num">${t("th.value")}</th></tr></thead>
    <tbody><tr><td>${esc(d.sku_name)}<br><span style="color:#555">${esc(d.sku_id)}</span></td><td class="num">${d.quantity}</td><td class="num">${inr(d.unit_cost_inr)}</td><td class="num big">${inr(d.total_value_inr)}</td></tr></tbody></table>
    <p><b>${t("pp.deliver")}</b> ${niceDate(d.expected_delivery)}</p><p><b>${t("po.why")}</b> ${esc(d.reason)}</p>
    <div class="sign"><div>${t("pp.approved", { n: esc(d.decided_by) })}</div><div>${t("pp.supplier")}</div></div>`);
}

async function undoDecision(po, who) {
  try {
    await api(`/api/purchase-orders/${encodeURIComponent(po)}/undo`, {
      method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ by: who }) });
    toast(t("po.undone"));
    if (state.tab === "orders") { await renderOrders(); afterRender(view()); }
  } catch (err) { toast(err.message); }
}

/* ------------------------------------------------------------------ */
/* Activity log                                                        */
/* ------------------------------------------------------------------ */
async function renderActivity() {
  const { events } = await api("/api/activity");
  const f = state.activityFilter;
  const isAI = (e) => e.actor === "AI assistant";
  const shown = events.filter((e) => f === "all" || (f === "ai" && isAI(e)) || (f === "people" && !isAI(e) && e.actor !== "System") || (f === "refused" && !e.ok));
  let lastDay = "";
  const items = shown.map((e) => {
    const day = e.at.slice(0, 10);
    const header = day !== lastDay ? `<li class="day-head">${niceDate(day)}</li>` : "";
    lastDay = day;
    const cls = !e.ok ? "refused" : isAI(e) ? "ai" : e.actor === "System" ? "system" : "person";
    const mark = !e.ok ? icon("block") : isAI(e) ? "AI" : e.actor === "System" ? icon("gear") : esc(e.actor.slice(0, 1).toUpperCase());
    const who = isAI(e) ? t("ac.ai.name") : e.actor === "System" ? t("ac.system") : esc(e.actor);
    const chip = e.kind === "po_approved" ? `<span class="chip good">${t("po.APPROVED")}</span>` : e.kind === "po_rejected" ? `<span class="chip bad">${t("po.REJECTED")}</span>`
      : e.kind === "po_drafted" ? `<span class="chip warn">PO</span>` : e.kind === "settings_changed" ? `<span class="chip cold">${t("ac.rules")}</span>`
      : e.kind === "po_undone" ? `<span class="chip neutral">${t("ac.undone")}</span>`
      : e.kind === "backup" || e.kind === "restore" ? `<span class="chip neutral">${t("ac.backup")}</span>`
      : e.kind === "data_imported" ? `<span class="chip cold">${t("ac.import")}</span>`
      : ["user_added", "user_changed", "signed_in"].includes(e.kind) ? `<span class="chip neutral">${t("ac.people")}</span>`
      : e.kind.startsWith("model_") || e.kind === "buffer_changed" ? `<span class="chip ${e.ok ? "neutral" : "bad"}">${t("ac.model")}</span>`
      : e.kind.startsWith("whatsapp") ? `<span class="chip ${e.ok ? "cold" : "bad"}">${t("ac.wa")}</span>`
      : e.kind === "order_promised" ? `<span class="chip good">${t("nav.promise")}</span>`
      : e.kind === "received" ? `<span class="chip neutral">${t("nav.receive")}</span>`
      : e.kind.startsWith("email") ? `<span class="chip ${e.ok ? "cold" : "bad"}">${t("ac.email")}</span>` : "";
    return `${header}<li><span class="time">${e.at.slice(11, 16)}</span><span class="avatar ${cls}">${mark}</span>
      <div><b>${who}</b> ${chip}<div style="color:var(--ink-2)">${esc(e.summary)}</div></div></li>`;
  }).join("");
  view().innerHTML = `<div class="card">
    <div class="filters">${["all", "ai", "people", "refused"].map((k) => `<button class="btn small ${f === k ? "primary" : "ghost"}" data-f="${k}">${t("ac." + k)}</button>`).join("")}
      <span class="muted" style="margin-left:auto;font-size:12.5px;align-self:center">${t("ac.count", { n: shown.length })}</span>
      <button class="btn ghost small" id="ac-export">${icon("download")}${t("export")}</button></div>
    ${shown.length ? `<ul class="timeline">${items}</ul>` : `<div class="empty">${t("ac.empty")}</div>`}</div>`;
  $$("[data-f]").forEach((b) => b.addEventListener("click", () => { state.activityFilter = b.dataset.f; renderActivity(); }));
  $("#ac-export").addEventListener("click", () => downloadCSV(`activity-${f}`, ["Time", "Who", "What", "Reference", "Allowed"],
    shown.map((e) => [e.at.replace("T", " "), e.actor, e.summary, e.ref || "", e.ok ? "yes" : "refused"])));
}

/* ------------------------------------------------------------------ */
/* Daily report                                                        */
/* ------------------------------------------------------------------ */
async function renderReport() {
  const d = await api("/api/report");
  const crit = d.cards.filter((c) => c.severity !== "MEDIUM");
  const med = d.cards.filter((c) => c.severity === "MEDIUM");
  const poRow = (p) => `<li><b>${p.quantity} × ${esc(short(p.sku_name))}</b> · ${esc(p.supplier_name)} · ${money(p.total_value_inr)}${p.status !== "PENDING_APPROVAL" ? ` · ${t("po." + p.status)} (${esc(p.decided_by)})` : ` · ${t("po." + p.approval_level)}`}</li>`;
  view().innerHTML = `<div class="report">
    <div class="card">
      <div style="display:flex;justify-content:space-between;gap:12px;align-items:flex-start;flex-wrap:wrap">
        <div><h2>${t("rp.title")}</h2><div class="muted">${t("rp.generated", { d: new Date(d.date).toLocaleDateString(LANG === "hi" ? "hi-IN" : "en-IN", { weekday: "long", day: "numeric", month: "long", year: "numeric" }) })}</div></div>
        <div class="no-print" style="display:flex;gap:8px"><button class="btn ghost" id="rp-msg">${icon("copy")}${t("rp.msg")}</button>
        <button class="btn primary" id="print">${icon("print")}${t("rp.print")}</button></div></div>
      <div class="grid kpis" style="margin-top:14px">
        ${kpi("crit", t("kpi.act"), d.summary.CRITICAL, t("kpi.actHint"))}${kpi("high", t("kpi.today"), d.summary.HIGH, t("kpi.todayHint"))}
        ${kpi("", t("rp.ai"), d.ai_actions_today, "")}${kpi("", t("rp.people"), d.people_decisions_today, "")}</div>
      <h3 style="margin-top:20px">${t("rp.needs")}</h3>
      ${crit.length ? `<ol>${crit.map((c) => `<li><b>${esc(c.title)}</b> <span class="chip ${c.severity}">${esc(c.level)}</span><div style="color:var(--ink-2)">${esc(c.text)}</div></li>`).join("")}</ol>` : `<p class="muted">${t("rp.none")}</p>`}
      ${med.length ? `<h3 style="margin-top:16px">${t("rp.alsoWatch")}</h3><ul>${med.map((c) => `<li>${esc(c.title)}</li>`).join("")}</ul>` : ""}
      <h3 style="margin-top:16px">${t("rp.pending")}</h3>${d.pending_pos.length ? `<ul>${d.pending_pos.map(poRow).join("")}</ul>` : `<p class="muted">${t("rp.none")}</p>`}
      ${d.handled_today.length ? `<h3 style="margin-top:16px">${t("rp.handled")}</h3><ul>${d.handled_today.map((h) => `<li>${esc(h.title || h.key)}: ${esc(h.by)}${h.note ? `, “${esc(h.note)}”` : ""}</li>`).join("")}</ul>` : ""}
      <h3 style="margin-top:16px">${t("rp.decided")}</h3>${d.decided_today.length ? `<ul>${d.decided_today.map(poRow).join("")}</ul>` : `<p class="muted">${t("rp.none")}</p>`}
      ${d.clearance.units_at_risk ? `<h3 style="margin-top:16px">${t("rp.clear")}</h3><p>${t("rp.clearLine", { u: d.clearance.units_at_risk, v: money(d.clearance.value_at_risk_inr), r: money(d.clearance.recoverable_inr), d: d.clearance.units_to_donate ? t("rp.clearDonate", { n: d.clearance.units_to_donate }) : "" })}</p>` : ""}
      ${d.model ? `<h3 style="margin-top:16px">${t("rp.model")}</h3><p>${tt("rp.modelLine", { a: (d.model.wape_model * 100).toFixed(1), b: (d.model.wape_baseline * 100).toFixed(1), c: d.model.improvement_pct })}</p>` : ""}
      <p class="muted" style="font-size:12px;margin-top:18px">${t("rp.footer")}</p>
    </div></div>`;
  $("#print").addEventListener("click", () => window.print());
  $("#rp-msg").addEventListener("click", () => {
    const lines = [t("rm.head", { d: niceDate(d.date) }), "", t("rm.counts", { c: d.summary.CRITICAL, h: d.summary.HIGH })];
    crit.forEach((c) => lines.push(`• ${c.title}`));
    if (d.pending_pos.length) { lines.push("", t("rm.pending")); d.pending_pos.forEach((p) => lines.push(`• ${p.quantity} × ${short(p.sku_name)}, ${p.supplier_name}, ${money(p.total_value_inr)}`)); }
    if (d.clearance.units_at_risk) lines.push("", t("rm.clear", { u: d.clearance.units_at_risk, r: money(d.clearance.recoverable_inr) }));
    if (d.handled_today.length) lines.push("", t("rm.handled", { n: d.handled_today.length }));
    lines.push("", `${me() || t("msg.team")}`);
    openMessage(t("rp.msg"), lines.join("\n"), t("rm.head", { d: niceDate(d.date) }));
  });
}

/* ------------------------------------------------------------------ */
/* Expiry clearance                                                    */
/* ------------------------------------------------------------------ */
function clearanceAction(o, prod) {
  const vars = { pct: o.discount_pct, lift: o.sales_lift_pct, u: o.units_moved || o.units || o.units_cleared, r: money(o.extra_revenue_inr || 0),
    c: esc(cityName(o.to_city || "")), d: o.arrives ? niceDate(o.arrives) : "" };
  return `<b>${t("cl." + o.type, vars)}</b><div class="muted" style="font-size:13px">${t("cl." + o.type + ".d", vars)}</div>`;
}

async function renderClearance() {
  const d = await api("/api/clearance");
  setPill("#nav-clearance", d.products.filter((p) => p.batches_at_risk.length).length);
  const tot = d.totals;
  const focus = state.selected.clearance;
  const rules = await api("/api/settings");
  const rv = (k) => rules.groups.flatMap((g) => g.rules).find((r) => r.key === k).value;
  const cards = d.products.flatMap((p) => p.batches_at_risk.map((b) => {
    const rec = b.recommended;
    const others = b.options.filter((o) => !rec || o.type !== rec.type);
    const done = b.done;
    return `<div class="card cl-card ${p.sku_id === focus ? "flash" : ""} ${done ? "is-done" : ""}" data-sku="${p.sku_id}">
      <div class="cl-head"><div><h3 style="margin:0">${esc(short(p.sku_name))}</h3>
        <div class="muted" style="font-size:12.5px">${t("cl.batch", { b: esc(b.batch_id), c: esc(cityName(b.city)), bin: esc(b.bin_id) })}</div></div>
        <div style="text-align:right"><span class="chip ${b.days_left <= 2 ? "bad" : "warn"}">${t("cl.atRisk", { r: b.units_at_risk })}</span>
        <div class="muted" style="font-size:12px;margin-top:4px">${t("cl.atRiskV", { v: money(b.value_at_risk_inr) })}</div></div></div>
      <div class="muted" style="font-size:13px;margin-top:6px">${t("cl.line", { q: b.qty, d: niceDate(b.expiry_date), n: dayWord(b.days_left), s: b.will_sell })}</div>
      <div class="meter" style="margin-top:8px"><div class="fill" style="width:${Math.min(100, b.will_sell / b.qty * 100)}%;background:var(--ok)"></div></div>
      ${p.is_medicine ? `<span class="chip cold" style="margin-top:8px">${t("cl.medicine")}</span>` : ""}
      ${rec ? `<div class="cl-best"><div class="tag">${t("cl.best")}</div>${clearanceAction(rec, p)}
        ${b.then ? `<div class="cl-then">${t("cl.then." + b.then.type, { u: b.then.units })}</div>` : ""}</div>` : ""}
      ${others.length && !done ? `<div class="cl-other"><span class="muted" style="font-size:12px">${t("cl.other")}:</span> ${others.map((o) => `<div>${clearanceAction(o, p)}</div>`).join("")}</div>` : ""}
      <div class="cl-foot">${done ? `<span class="chip good">${t("cl.doneBy", { n: esc(done.by), t: done.at.slice(11, 16) })}</span>${done.note ? ` <span class="muted">“${esc(done.note)}”</span>` : ""}
          <button class="link" data-cl-undo="CLEARANCE:${esc(b.batch_id)}">${t("is.reopen")}</button>`
        : `<button class="btn ghost small" data-cl-done="${esc(b.batch_id)}" data-title="${esc(short(p.sku_name))} ${esc(b.batch_id)}">${icon("stamp")}${t("cl.markDone")}</button>`}</div>
    </div>`;
  }));
  const expired = d.products.flatMap((p) => p.expired_on_shelf.map((e) => `<li>${t("cl.expiredL", { q: e.qty, p: esc(short(p.sku_name)), c: esc(cityName(e.city)), bin: esc(e.bin_id), d: niceDate(e.expired_on), v: money(e.write_off_value_inr) })}</li>`));
  view().innerHTML = `
    <div class="grid kpis four">
      ${kpi(tot.units_at_risk ? "high" : "", t("cl.kpi.risk"), `${tot.units_at_risk} ${t("units")}`, t("cl.kpi.riskHint", { n: tot.batches_at_risk, v: money(tot.value_at_risk_inr) }))}
      ${kpi("", t("cl.kpi.save"), money(tot.recoverable_inr), t("cl.kpi.saveHint"))}
      ${kpi("", t("cl.kpi.donate"), tot.units_to_donate, t("cl.kpi.donateHint"))}
      ${kpi(tot.expired_units_on_shelf ? "crit" : "", t("cl.kpi.expired"), tot.expired_units_on_shelf, t("cl.kpi.expiredHint"))}
    </div>
    ${expired.length ? `<div class="card" style="margin-top:16px;border-left:4px solid var(--crit)"><h3>${t("cl.expiredT")}</h3><ul class="actions">${expired.join("")}</ul></div>` : ""}
    ${cards.length ? `<div class="toolbar" style="margin-top:16px"><button class="btn ghost small" id="cl-copy">${icon("copy")}${t("copy")}</button>
        <button class="btn ghost small" id="cl-export">${icon("download")}${t("export")}</button></div>
      <div class="grid cl-grid">${cards.join("")}</div>` : `<div class="card empty" style="margin-top:16px">${t("cl.none")}</div>`}
    <p class="muted" style="font-size:12.5px;margin-top:14px">${tt("cl.method", { m: rv("GROSS_MARGIN_PCT"), x: rv("CLEARANCE_MAX_DISCOUNT_PCT"), e: Math.round(rv("CLEARANCE_PRICE_ELASTICITY") * 100) / 100 })}</p>`;
  const rows = d.products.flatMap((p) => p.batches_at_risk.map((b) => ({ p, b })));
  if ($("#cl-export")) {
    $("#cl-export").addEventListener("click", () => downloadCSV("expiry-clearance",
      ["Product", "Batch", "Hub city", "Bin", "Units", "Expires", "Will sell", "At risk", "Value at risk (Rs)", "Best plan", "Units cleared", "Extra revenue (Rs)", "Then"],
      rows.map(({ p, b }) => [short(p.sku_name), b.batch_id, b.city, b.bin_id, b.qty, b.expiry_date, b.will_sell, b.units_at_risk, b.value_at_risk_inr,
        b.recommended ? b.recommended.type + (b.recommended.discount_pct ? ` ${b.recommended.discount_pct}%` : "") + (b.recommended.to_city ? ` to ${b.recommended.to_city}` : "") : "",
        b.recommended ? b.recommended.units_cleared : "", b.recommended ? b.recommended.extra_revenue_inr || 0 : "", b.then ? `${b.then.type} ${b.then.units}` : ""])));
    $("#cl-copy").addEventListener("click", async () => {
      const lines = [t("cl.taskHead", { d: niceDate(d.as_of) })];
      rows.forEach(({ p, b }) => {
        const add = (o) => {
          const v = { p: short(p.sku_name), b: b.batch_id, c: cityName(b.city), pct: o.discount_pct, u: o.units_moved || o.units || o.units_cleared, to: cityName(o.to_city || "") };
          const key = { DISCOUNT: "cl.taskDiscount", TRANSFER: "cl.taskTransfer", DONATE: "cl.taskDonate", SUPPLIER_RETURN: "cl.taskReturn" }[o.type];
          lines.push("• " + t(key, v));
        };
        if (b.recommended) add(b.recommended);
        if (b.then) add(b.then);
      });
      try { await navigator.clipboard.writeText(lines.join("\n")); toast(t("copied")); }
      catch { await modal({ title: t("copy"), body: `<textarea class="copybox" readonly>${esc(lines.join("\n"))}</textarea>`, confirm: t("close"), noCancel: true }); }
    });
  }
  $$("[data-cl-done]").forEach((btn) => btn.addEventListener("click", async () => {
    const ok = await modal({
      title: t("cl.doneT"), body: `<p><b>${esc(btn.dataset.title)}</b></p><label class="flabel" for="m-note">${t("cl.doneNote")}</label><textarea id="m-note" rows="2"></textarea>${nameField()}`,
      confirm: t("cl.markDone"),
      submit: async (v) => {
        if (!v.who) return t("st.nameNeeded");
        const r = await post("/api/handled", { key: `CLEARANCE:${btn.dataset.clDone}`, kind: "done", by: v.who, note: v.note, title: btn.dataset.title });
        return r.ok ? null : r.error;
      },
    });
    if (ok) { toast(t("cl.doneToast")); renderClearance().then(() => afterRender(view())); }
  }));
  $$("[data-cl-undo]").forEach((btn) => btn.addEventListener("click", async () => {
    const r = await post("/api/handled/undo", { key: btn.dataset.clUndo, by: me() });
    toast(r.ok ? t("is.reopened") : r.error); renderClearance().then(() => afterRender(view()));
  }));
  const f = focus && $(`.cl-card[data-sku="${CSS.escape(focus)}"]`);
  if (f) f.scrollIntoView({ behavior: "smooth", block: "center" });
}

/* ------------------------------------------------------------------ */
/* Settings                                                            */
/* ------------------------------------------------------------------ */
function fmtRule(r, v) {
  if (r.unit === "onoff") return t(+v ? "st.on" : "st.off");
  if (r.unit === "inr") return money(v);
  if (r.unit === "pct") return `${v}%`;
  if (r.unit === "x") return `${v}×`;
  if (r.unit === "c") return `${v} °C`;
  if (r.unit === "days") return dayWord(v);
  return `${Number(v).toLocaleString("en-IN")} ${t("unit." + r.unit)}`;
}

async function renderSettings() {
  const d = await api("/api/settings");
  const draft = state.settingsDraft;
  const all = d.groups.flatMap((g) => g.rules);
  const savedName = me();
  view().innerHTML = `
    <div class="guard"><span class="shield">${icon("shield")}</span><div>${t("st.intro")} <b>${t("st.ai")}</b>
      <div class="muted" style="margin-top:6px;font-size:12.5px">${d.updated_by && d.changed_count ? t("st.last", { n: esc(d.updated_by), t: niceTime(d.updated_at) }) : t("st.never")}</div></div></div>
    <div class="settings">${d.groups.map((g) => `<div class="card"><h3>${t("st.g." + g.group)}</h3>
      ${g.rules.map((r) => {
        const val = r.key in draft ? draft[r.key] : r.value;
        const changed = r.value !== r.default;
        return `<div class="rule ${state.selected.settings === r.key ? "flash" : ""}" id="rule-${r.key}">
          <div class="rule-text"><label for="in-${r.key}"><b>${t("r." + r.key)}</b></label>
            ${changed ? `<span class="chip warn">${t("st.changed")}</span>` : ""}
            <div class="muted" style="font-size:12.5px">${t("r." + r.key + ".h")}</div>
            <div class="muted" style="font-size:11.5px">${t("st.default", { v: fmtRule(r, r.default) })} · ${t("st.range", { a: fmtRule(r, r.min), b: fmtRule(r, r.max) })}</div></div>
          <div class="rule-input"><span class="unit-pre">${r.unit === "inr" ? "₹" : ""}</span>
            ${r.unit === "onoff" ? `<select id="in-${r.key}" data-key="${r.key}" class="${r.key in draft ? "dirty" : ""}" aria-describedby="rule-${r.key}">
              <option value="1" ${+val ? "selected" : ""}>${t("st.on")}</option><option value="0" ${+val ? "" : "selected"}>${t("st.off")}</option></select>`
            : `<input type="number" id="in-${r.key}" data-key="${r.key}" value="${val}" min="${r.min}" max="${r.max}" step="${r.step}" inputmode="decimal"
              class="${r.key in draft ? "dirty" : ""}" aria-describedby="rule-${r.key}">`}
            <span class="unit">${r.unit === "inr" || r.unit === "onoff" ? "" : r.unit === "pct" ? "%" : r.unit === "x" ? "×" : r.unit === "c" ? "°C" : t("unit." + r.unit)}</span>
            <span class="preview" id="pv-${r.key}">${r.unit === "inr" || r.unit === "units" ? fmtRule(r, val) : ""}</span></div>
        </div>`;
      }).join("")}</div>`).join("")}</div>
    <div class="savebar" id="savebar" hidden>
      <span id="unsaved"></span>
      <input class="who" id="st-who" placeholder="${t("st.name")}" value="${esc(savedName)}" aria-label="${t("st.name")}" autocomplete="name" ${AUTH.user ? "readonly" : ""}>
      <button class="btn ghost small" id="st-discard">${t("st.discard")}</button>
      <button class="btn primary small" id="st-save">${t("st.save")}</button></div>
    <div style="margin-top:16px"><button class="btn ghost small" id="st-reset" ${d.changed_count ? "" : "disabled"}>${t("st.reset")}</button></div>`;

  const refreshBar = () => {
    const n = Object.keys(draft).length;
    $("#savebar").hidden = n === 0;
    $("#unsaved").textContent = t("st.unsaved", { n });
  };
  $$(".rule-input input, .rule-input select").forEach((inp) => inp.addEventListener("input", () => {
    const r = all.find((x) => x.key === inp.dataset.key);
    const v = parseFloat(inp.value);
    inp.classList.toggle("bad", Number.isNaN(v) || v < r.min || v > r.max);
    if (r.unit === "inr" || r.unit === "units") $(`#pv-${r.key}`).textContent = Number.isNaN(v) ? "" : fmtRule(r, v);
    if (!Number.isNaN(v) && v !== r.value) { draft[r.key] = v; inp.classList.add("dirty"); } else { delete draft[r.key]; inp.classList.remove("dirty"); }
    refreshBar();
  }));
  $("#st-discard").addEventListener("click", () => { state.settingsDraft = {}; renderSettings().then(() => afterRender(view())); });
  $("#st-save").addEventListener("click", async () => {
    const who = $("#st-who").value.trim();
    if (!who) { toast(t("st.nameNeeded")); $("#st-who").focus(); return; }
    if ($(".rule-input .bad")) { toast(t("st.bad")); $(".rule-input .bad").focus(); return; }
    const changes = Object.entries(draft).map(([k, v]) => { const r = all.find((x) => x.key === k); return `<li><b>${t("r." + k)}</b>: ${fmtRule(r, r.value)} → <b>${fmtRule(r, v)}</b></li>`; });
    const ok = await modal({ title: t("st.confirm.t", { n: changes.length }), body: `<ul class="actions">${changes.join("")}</ul><p class="muted">${t("st.confirm.d")}</p>`, confirm: t("st.save") });
    if (!ok) return;
    memory.set("omnichain-approver", who);
    try {
      await api("/api/settings", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ values: draft, by: who }) });
      state.settingsDraft = {};
      toast(t("st.saved"));
      await renderSettings(); afterRender(view());
    } catch (err) { toast(err.message, null, 6000); }
  });
  $("#st-reset").addEventListener("click", async () => {
    const who = ($("#st-who").value || me() || "").trim();
    const ok = await modal({ title: t("st.confirmReset.t"), body: `<p>${t("st.confirmReset.d", { n: d.changed_count })}</p>
      <label class="muted" for="rs-who">${t("st.name")}</label><input class="who" id="rs-who" value="${esc(who)}" autocomplete="name">`,
      confirm: t("st.reset"), danger: true, check: () => ($("#rs-who").value.trim() ? null : t("st.nameNeeded")) });
    if (!ok) return;
    try {
      await api("/api/settings/reset", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ by: ok.who }) });
      state.settingsDraft = {}; toast(t("st.resetDone")); await renderSettings(); afterRender(view());
    } catch (err) { toast(err.message); }
  });
  refreshBar();
  if (!can("admin")) {
    $$(".rule-input input", view()).forEach((i) => { i.disabled = true; });
    view().insertAdjacentHTML("afterbegin", `<div class="card note-card">${icon("shield")}${t("au.readonly", { r: esc(AUTH.user.role_label) })}</div>`);
  } else {
    await renderPeople(view());
    await renderAlertSettings();
  }
  if (state.selected.settings === "email" && $("#alerts-card")) { $("#alerts-card").scrollIntoView({ behavior: "smooth", block: "start" }); state.selected.settings = null; return; }
  const focus = state.selected.settings && $(`#rule-${state.selected.settings}`);
  if (focus) { focus.scrollIntoView({ behavior: "smooth", block: "center" }); $("input", focus).focus({ preventScroll: true }); }
}

/* Email + desktop alerts (bottom of Settings). The password never comes back from the server. */
const MAIL_PRESETS = { gmail: ["smtp.gmail.com", 587, "starttls"], outlook: ["smtp.office365.com", 587, "starttls"], zoho: ["smtp.zoho.in", 465, "ssl"] };
async function renderAlertSettings() {
  const e = await api("/api/email");
  const host = document.createElement("div");
  host.className = "card alerts-card"; host.id = "alerts-card";
  const desk = deskAlerts.status();
  host.innerHTML = `<h3>${icon("bell")}${t("al.t")}</h3>
    <div class="al-row"><div><b>${t("al.desk")}</b><div class="muted">${t("al.deskH")}</div></div>
      <div>${desk === "on" ? `<span class="chip good">${t("al.on")}</span> <button class="btn ghost small" id="al-desk-off">${t("al.turnOff")}</button>`
        : desk === "blocked" ? `<span class="chip bad">${t("al.blocked")}</span>` : desk === "unsupported" ? `<span class="chip neutral">${t("al.unsupported")}</span>`
        : `<button class="btn primary small" id="al-desk-on">${t("al.turnOn")}</button>`}</div></div>
    ${desk === "blocked" ? `<p class="muted al-hint">${t("al.blockedH")}</p>` : ""}
    <div class="al-row top"><div><b>${t("al.email")}</b><div class="muted">${t("al.emailH")}</div>
      ${e.last_error ? `<div class="al-err">${icon("alert")}${t("al.lastErr")} ${esc(e.last_error)}</div>` : e.last_sent_at ? `<div class="muted al-hint">${t("al.lastSent", { t: niceTime(e.last_sent_at) })}</div>` : ""}</div>
      <label class="switch"><input type="checkbox" id="em-enabled" ${e.enabled ? "checked" : ""}><span>${t("al.emailOn")}</span></label></div>
    <div class="em-grid">
      <div class="em-presets"><span class="muted">${t("al.preset")}</span>${Object.keys(MAIL_PRESETS).map((k) => `<button class="btn ghost small" data-preset="${k}">${t("al.p." + k)}</button>`).join("")}</div>
      <label class="flabel" for="em-host">${t("al.host")}</label><input id="em-host" value="${esc(e.host)}" placeholder="smtp.gmail.com" autocomplete="off">
      <div class="em-two"><div><label class="flabel" for="em-port">${t("al.port")}</label><input id="em-port" type="number" value="${e.port}" min="1" max="65535"></div>
        <div><label class="flabel" for="em-security">${t("al.sec")}</label><select id="em-security">${["starttls", "ssl", "none"].map((v) => `<option value="${v}" ${e.security === v ? "selected" : ""}>${t("al.sec." + v)}</option>`).join("")}</select></div></div>
      <label class="flabel" for="em-username">${t("al.user")}</label><input id="em-username" value="${esc(e.username)}" autocomplete="off">
      <label class="flabel" for="em-password">${t("al.pass")}</label><input id="em-password" type="password" placeholder="${e.has_password ? t("al.passKeep") : ""}" autocomplete="new-password">
      <div class="muted al-hint">${t("al.passH")}</div>
      <label class="flabel" for="em-sender">${t("al.from")}</label><input id="em-sender" value="${esc(e.sender)}" placeholder="alerts@yourcompany.in" autocomplete="off">
      <label class="flabel" for="em-recipients">${t("al.to")}</label><textarea id="em-recipients" rows="2" placeholder="manager@yourcompany.in, director@yourcompany.in">${esc(e.recipients.join(", "))}</textarea>
      <div class="em-two"><div><label class="flabel" for="em-daily_time">${t("al.time")}</label><input id="em-daily_time" type="time" value="${e.daily_time}"></div>
        <div style="align-self:end"><label class="switch"><input type="checkbox" id="em-instant_critical" ${e.instant_critical ? "checked" : ""}><span>${t("al.instant")}</span></label></div></div>
    </div>
    <div class="em-actions"><button class="btn primary small" id="em-save">${t("al.save")}</button>
      <button class="btn ghost small" id="em-test">${icon("mail")}${t("al.test")}</button>
      <a class="btn ghost small" href="/email-preview" target="_blank" rel="noopener">${t("al.preview")}</a>
      <button class="btn ghost small" id="em-digest">${t("al.digestNow")}</button></div>`;
  view().appendChild(host);
  const on = $("#al-desk-on"), off = $("#al-desk-off");
  if (on) on.addEventListener("click", async () => { const r = await deskAlerts.enable(); toast(t(r === "on" ? "al.deskOnT" : "al.blocked")); renderSettings().then(() => afterRender(view())); });
  if (off) off.addEventListener("click", () => { deskAlerts.disable(); toast(t("al.deskOffT")); renderSettings().then(() => afterRender(view())); });
  $$("[data-preset]", host).forEach((b) => b.addEventListener("click", () => {
    const [h, port, sec] = MAIL_PRESETS[b.dataset.preset];
    $("#em-host").value = h; $("#em-port").value = port; $("#em-security").value = sec;
    if (!$("#em-username").value && $("#em-sender").value) $("#em-username").value = $("#em-sender").value;
  }));
  $("#em-sender").addEventListener("change", () => { if (!$("#em-username").value.trim()) $("#em-username").value = $("#em-sender").value.trim(); });
  const values = () => {
    const v = {};
    ["host", "port", "security", "username", "password", "sender", "recipients", "daily_time"].forEach((k) => { v[k] = $(`#em-${k}`).value.trim(); });
    v.enabled = $("#em-enabled").checked; v.instant_critical = $("#em-instant_critical").checked;
    if (!v.password) delete v.password;
    return v;
  };
  const who = async () => {
    if (me()) return me();
    const ok = await modal({ title: t("st.name"), body: nameField(), confirm: t("st.save"), check: () => ($("#m-who").value.trim() ? null : t("st.nameNeeded")) });
    if (!ok) return null;
    memory.set("omnichain-approver", ok.who); applyChrome(); return ok.who;
  };
  const save = async (quiet) => {
    const by = await who(); if (!by) return false;
    const r = await post("/api/email", { values: values(), by });
    if (!r.ok) { toast(r.error, null, 7000); return false; }
    if (!quiet) toast(t("al.saved"));
    return true;
  };
  $("#em-save").addEventListener("click", async () => { if (await save()) renderSettings().then(() => afterRender(view())); });
  const send = async (what, btn) => {
    if (!(await save(true))) return;
    btn.disabled = true; const old = btn.innerHTML; btn.textContent = t("al.sending");
    const r = await post("/api/email/test", { what, by: me() });
    btn.disabled = false; btn.innerHTML = old;
    toast(r.ok ? t(what === "digest" ? "al.digestSent" : "al.testSent") : r.error, null, r.ok ? 4000 : 9000);
  };
  $("#em-test").addEventListener("click", (ev) => send("test", ev.currentTarget));
  $("#em-digest").addEventListener("click", (ev) => send("digest", ev.currentTarget));
  await renderWhatsAppSettings(host, who);
}

async function renderWhatsAppSettings(host, who) {
  const w = await api("/api/whatsapp");
  const sec = document.createElement("div");
  sec.id = "wa-section";
  const meta = (w.provider || "meta") === "meta";
  sec.innerHTML = `<div class="al-row top"><div><b>${t("wa.t")}</b><div class="muted">${t("wa.h")}</div>
      ${w.last_error ? `<div class="al-err">${icon("alert")}${t("al.lastErr")} ${esc(w.last_error)}</div>` : w.last_sent_at ? `<div class="muted al-hint">${t("al.lastSent", { t: niceTime(w.last_sent_at) })}</div>` : ""}</div>
      <label class="switch"><input type="checkbox" id="wa-enabled" ${w.enabled ? "checked" : ""}><span>${t("wa.on")}</span></label></div>
    <div class="em-grid">
      <label class="flabel" for="wa-provider">${t("wa.provider")}</label>
      <select id="wa-provider"><option value="meta" ${meta ? "selected" : ""}>${t("wa.meta")}</option><option value="callmebot" ${!meta ? "selected" : ""}>${t("wa.cmb")}</option></select>
      <div class="muted al-hint" id="wa-provider-h">${t(meta ? "wa.metaH" : "wa.cmbH")}</div>
      <div id="wa-meta" ${meta ? "" : "hidden"}>
        <label class="flabel" for="wa-phone_number_id">${t("wa.pnid")}</label><input id="wa-phone_number_id" value="${esc(w.phone_number_id)}" inputmode="numeric" autocomplete="off">
        <label class="flabel" for="wa-token">${t("wa.token")}</label><input id="wa-token" type="password" placeholder="${w.has_token ? t("al.passKeep") : ""}" autocomplete="new-password">
        <div class="em-two"><div><label class="flabel" for="wa-template">${t("wa.tpl")}</label><input id="wa-template" value="${esc(w.template)}" placeholder="omnichain_alert" autocomplete="off"></div>
          <div><label class="flabel" for="wa-template_lang">${t("wa.tplLang")}</label><input id="wa-template_lang" value="${esc(w.template_lang || "en")}" autocomplete="off"></div></div>
        <div class="muted al-hint">${t("wa.tplH")}</div></div>
      <label class="flabel" for="wa-recipients">${t(meta ? "wa.to" : "wa.toCmb")}</label>
      <textarea id="wa-recipients" rows="3" placeholder="${meta ? "98765 43210, +91 91234 56789" : "98765 43210, 123456"}">${esc(w.recipients.map((r) => r.phone + (meta ? "" : ", ")).join(meta ? ", " : "\n"))}</textarea>
      ${!meta && w.recipients.length ? `<div class="muted al-hint">${t("wa.keysKept")}</div>` : ""}
      <div class="em-two"><div><label class="flabel" for="wa-daily_time">${t("al.time")}</label><input id="wa-daily_time" type="time" value="${w.daily_time}"></div>
        <div style="align-self:end"><label class="switch"><input type="checkbox" id="wa-instant_critical" ${w.instant_critical ? "checked" : ""}><span>${t("wa.instant")}</span></label></div></div>
      <details class="wa-preview"><summary>${t("wa.preview")}</summary><pre>${esc(w.preview)}</pre></details>
      <div class="muted al-hint">${t("wa.groups")}</div>
    </div>
    <div class="em-actions"><button class="btn primary small" id="wa-save">${t("wa.save")}</button>
      <button class="btn ghost small" id="wa-test">${t("wa.test")}</button><button class="btn ghost small" id="wa-digest">${t("al.digestNow")}</button></div>`;
  host.appendChild(sec);
  $("#wa-provider").addEventListener("change", (e) => {
    const m = e.target.value === "meta";
    $("#wa-meta").hidden = !m; $("#wa-provider-h").textContent = t(m ? "wa.metaH" : "wa.cmbH");
    $("label[for=wa-recipients]").textContent = t(m ? "wa.to" : "wa.toCmb");
  });
  const values = () => {
    const v = { provider: $("#wa-provider").value, enabled: $("#wa-enabled").checked, instant_critical: $("#wa-instant_critical").checked,
      daily_time: $("#wa-daily_time").value, recipients: $("#wa-recipients").value.trim() };
    if (v.provider === "meta") { v.phone_number_id = $("#wa-phone_number_id").value.trim(); v.template = $("#wa-template").value.trim(); v.template_lang = $("#wa-template_lang").value.trim(); if ($("#wa-token").value.trim()) v.token = $("#wa-token").value.trim(); }
    return v;
  };
  const save = async (quiet) => {
    const by = await who(); if (!by) return false;
    const r = await post("/api/whatsapp", { values: values(), by });
    if (!r.ok) { toast(r.error, null, 8000); return false; }
    if (!quiet) toast(t("wa.saved"));
    return true;
  };
  $("#wa-save").addEventListener("click", async () => { if (await save()) renderSettings().then(() => afterRender(view())); });
  const send = async (what, btn) => {
    if (!(await save(true))) return;
    btn.disabled = true; const old = btn.innerHTML; btn.textContent = t("al.sending");
    const r = await post("/api/whatsapp/test", { what, by: me() });
    btn.disabled = false; btn.innerHTML = old;
    toast(r.ok ? t("wa.sent") : r.error, null, r.ok ? 4000 : 10000);
  };
  $("#wa-test").addEventListener("click", (ev) => send("test", ev.currentTarget));
  $("#wa-digest").addEventListener("click", (ev) => send("digest", ev.currentTarget));
}

/* Desktop pop-ups (browser notifications). Stored per browser; they show even when this tab is in the background. */
const deskAlerts = {
  supported: () => "Notification" in window,
  status() {
    if (!this.supported()) return "unsupported";
    if (Notification.permission === "denied") return "blocked";
    return Notification.permission === "granted" && memory.get("omnichain-desk") === "on" ? "on" : "off";
  },
  async enable() {
    if (!this.supported()) return "unsupported";
    const p = Notification.permission === "granted" ? "granted" : await Notification.requestPermission();
    if (p !== "granted") return "blocked";
    memory.set("omnichain-desk", "on");
    this.show(t("al.deskTestT"), t("al.deskTestB"), null, "omnichain-test");
    return "on";
  },
  disable() { memory.set("omnichain-desk", "off"); },
  show(title, body, link, tag) {
    if (this.status() !== "on") return;
    try {
      const n = new Notification(title, { body, tag, requireInteraction: false });
      n.onclick = () => { window.focus(); if (link) go(link.tab, link.id); n.close(); };
    } catch (e) { /* some browsers only allow notifications from a service worker */ }
  },
};

/* ------------------------------------------------------------------ */
/* Receive a truck (made for a phone): scan, count, put away           */
/* ------------------------------------------------------------------ */
const loaded = {};
function loadScript(src) {
  if (!loaded[src]) loaded[src] = new Promise((res, rej) => { const el = document.createElement("script"); el.src = src; el.onload = res; el.onerror = () => rej(new Error("Couldn't load " + src)); document.head.appendChild(el); });
  return loaded[src];
}

/* Read a QR code from a photo (works on any phone browser, even over plain http). */
async function decodePhoto(file) {
  await loadScript("/static/vendor/jsQR.js");
  let src;
  try { src = await createImageBitmap(file); } catch {
    src = await new Promise((res, rej) => { const i = new Image(); i.onload = () => res(i); i.onerror = rej; i.src = URL.createObjectURL(file); });
  }
  for (const max of [1400, 900, 2000]) {
    const k = Math.min(1, max / Math.max(src.width, src.height));
    const c = document.createElement("canvas"); c.width = Math.round(src.width * k); c.height = Math.round(src.height * k);
    const ctx = c.getContext("2d"); ctx.drawImage(src, 0, 0, c.width, c.height);
    const r = window.jsQR(ctx.getImageData(0, 0, c.width, c.height).data, c.width, c.height, { inversionAttempts: "attemptBoth" });
    if (r && r.data) return r.data;
  }
  return null;
}

/* Live camera scanning where the browser allows it (localhost or https). */
async function scanLive() {
  await loadScript("/static/vendor/jsQR.js");
  let stream;
  try { stream = await navigator.mediaDevices.getUserMedia({ video: { facingMode: "environment" } }); }
  catch { toast(t("rc.camDenied"), null, 6000); return null; }
  let found = null, stop = false;
  await modal({ title: t("rc.camT"), body: `<video id="cam" playsinline muted style="width:100%;border-radius:8px;background:#000"></video><p class="muted">${t("rc.camH")}</p>`,
    confirm: t("cancel"), noCancel: true, onOpen: (box) => {
      const v = $("#cam", box); v.srcObject = stream; v.play();
      const c = document.createElement("canvas"), ctx = c.getContext("2d", { willReadFrequently: true });
      const tick = () => {
        if (stop || !v.isConnected) return;
        if (v.readyState >= 2) {
          c.width = v.videoWidth; c.height = v.videoHeight; ctx.drawImage(v, 0, 0);
          const r = window.jsQR(ctx.getImageData(0, 0, c.width, c.height).data, c.width, c.height);
          if (r && r.data) { found = r.data; if (navigator.vibrate) navigator.vibrate(80); $("[data-m='yes']", box).click(); return; }
        }
        setTimeout(tick, 180);
      };
      tick();
    } });
  stop = true;
  stream.getTracks().forEach((tr) => tr.stop());
  return found;
}

/* One scan button = live camera when possible, otherwise take a photo. */
function scanButton(id, label) {
  const live = !!(navigator.mediaDevices && navigator.mediaDevices.getUserMedia && window.isSecureContext);
  return `<button class="btn primary big" id="${id}" data-live="${live ? 1 : 0}">${icon("search")}${label}</button>
    <input type="file" accept="image/*" capture="environment" id="${id}-file" hidden>`;
}
function bindScan(id, onCode) {
  const b = $("#" + id), f = $("#" + id + "-file");
  if (!b) return;
  b.addEventListener("click", async () => {
    if (b.dataset.live === "1") { const code = await scanLive(); if (code) onCode(code); return; }
    f.click();
  });
  f.addEventListener("change", async () => {
    if (!f.files[0]) return;
    b.disabled = true; const old = b.innerHTML; b.textContent = t("rc.reading");
    try { const code = await decodePhoto(f.files[0]); if (code) onCode(code); else toast(t("rc.noCode"), null, 6000); }
    catch (err) { toast(err.message); }
    b.disabled = false; b.innerHTML = old; f.value = "";
  });
}

async function renderReceive() {
  const rc = state.receive || (state.receive = { step: 1 });
  const [{ incoming }, lan] = await Promise.all([api("/api/bins"), api("/api/lan")]);
  const steps = [t("rc.s1"), t("rc.s2"), t("rc.s3")];
  const head = `<ol class="rc-steps">${steps.map((x, i) => `<li class="${rc.step === i + 1 ? "on" : rc.step > i + 1 ? "done" : ""}">${x}</li>`).join("")}</ol>`;
  let body = "";
  if (rc.step === 1) {
    body = `<div class="card rc-card"><h3>${t("rc.scanTruck")}</h3><p class="muted">${t("rc.scanTruckH")}</p>
      ${scanButton("rc-scan", t("rc.scanBtn"))}
      <div class="rc-or">${t("rc.or")}</div>
      <div class="rc-type"><input id="rc-code" placeholder="SHP-505" autocapitalize="characters" autocomplete="off"><button class="btn" id="rc-go">${t("rc.open")}</button></div>
      ${incoming.length ? `<h4 class="pr-why">${t("rc.due")}</h4><div class="rc-list">${incoming.map((x) => `<button class="rc-truck" data-shp="${x.shipment_id}">
        <b>${x.shipment_id}</b><span>${esc(short(x.sku_name))} · ${x.qty_ordered}</span><span class="muted">${esc(x.supplier)} → ${esc(x.destination_hub)} · ${niceDate(x.expected_arrival)}</span></button>`).join("")}</div>` : `<p class="muted">${t("rc.noneDue")}</p>`}</div>`;
  } else if (rc.step === 2) {
    const s = rc.ship, v = s.cold_chain.verdict, spoiled = v === "QUARANTINE";
    rc.qty = rc.qty ?? s.qty_ordered; rc.outcome = rc.outcome || (spoiled ? "QUARANTINE" : "ACCEPT");
    body = `<div class="card rc-card"><div class="rc-ship"><b>${s.shipment_id}</b><span class="chip ${spoiled ? "bad" : v === "INSPECT" ? "warn" : "good"}">${t("rc.v." + v)}</span></div>
      <h3 style="margin:6px 0 2px">${esc(short(s.sku_name))}</h3><div class="muted">${esc(s.supplier)} → ${esc(s.hub)} · ${t("rc.ordered", { n: s.qty_ordered })}</div>
      ${spoiled ? `<div class="rc-warn">${icon("alert")}${t("rc.spoiled", { c: s.cold_chain.peak_c, m: s.cold_chain.minutes_outside_range })}</div>` : ""}
      <label class="flabel">${t("rc.count")}</label>
      <div class="stepper"><button class="btn" id="rc-minus" aria-label="-1">−</button><input id="rc-qty" type="number" inputmode="numeric" min="0" max="${s.qty_ordered}" value="${rc.qty}"><button class="btn" id="rc-plus" aria-label="+1">+</button></div>
      <div class="muted" id="rc-short" style="margin-top:4px"></div>
      <label class="flabel">${t("rc.what")}</label>
      <div class="seg-tabs rc-seg"><button data-out="ACCEPT" class="${rc.outcome === "ACCEPT" ? "on" : ""}">${t("rc.accept")}</button><button data-out="QUARANTINE" class="${rc.outcome === "QUARANTINE" ? "on" : ""}">${t("rc.quar")}</button></div>
      <label class="flabel" for="rc-note">${t(spoiled ? "rc.noteQA" : "rc.note")}</label><textarea id="rc-note" rows="2">${esc(rc.note || "")}</textarea>
      <div class="rc-nav"><button class="btn ghost" id="rc-back">${t("rc.back")}</button><button class="btn primary big" id="rc-next">${t(rc.outcome === "ACCEPT" ? "rc.next" : "rc.finish")}</button></div></div>`;
  } else if (rc.step === 3) {
    const s = rc.ship;
    rc.bin = rc.bin || s.suggested_bin;
    body = `<div class="card rc-card"><h3>${t("rc.putT")}</h3><p class="muted">${t("rc.putH", { n: rc.qty, p: esc(short(s.sku_name)) })}</p>
      <div class="rc-bin">${rc.bin ? esc(rc.bin) : "—"}</div>${s.bin_problem ? `<div class="rc-warn">${icon("alert")}${esc(s.bin_problem)}</div>` : ""}
      ${rc.binScanned ? `<div class="rc-ok">${icon("check")}${t("rc.binOk")}</div>` : `<p class="muted" style="text-align:center">${t("rc.scanBinH")}</p>`}
      ${scanButton("rc-scanbin", t(rc.binScanned ? "rc.scanOther" : "rc.scanBin"))}
      <div class="rc-nav"><button class="btn ghost" id="rc-back">${t("rc.back")}</button><button class="btn primary big" id="rc-confirm">${t("rc.finish")}</button></div></div>`;
  } else {
    body = `<div class="card rc-card rc-done">${icon("check")}<h3>${t("rc.doneT")}</h3><p>${esc(rc.result.summary)}</p>
      <button class="btn primary big" id="rc-again">${t("rc.again")}</button></div>`;
  }
  const side = `<div class="card rc-side"><h3>${t("rc.phoneT")}</h3>
      ${lan.on && lan.url ? `<div id="rc-lanqr" class="rc-qr"></div><p class="muted">${t("rc.phoneOn", { u: esc(lan.url) })}</p>` : `<p class="muted">${t("rc.phoneOff")}</p><pre class="cmd">omnichain-dashboard --lan</pre>`}
      <h3 style="margin-top:16px">${t("rc.labelsT")}</h3><p class="muted">${t("rc.labelsH")}</p>
      <div class="em-actions" style="border:0;padding-top:0"><button class="btn ghost small" id="rc-lbl-trucks">${icon("print")}${t("rc.lblTrucks")}</button>
        <button class="btn ghost small" id="rc-lbl-central">${icon("print")}${t("rc.lblBins", { h: cityName("Nagpur") })}</button>
        <button class="btn ghost small" id="rc-lbl-north">${icon("print")}${t("rc.lblBins", { h: cityName("Gurugram") })}</button></div></div>`;
  view().innerHTML = `<div class="receive">${head}<div class="rc-grid">${body}${side}</div></div>`;

  const open = async (code) => {
    try {
      const r = await api(`/api/scan?code=${encodeURIComponent(code)}`);
      if (rc.step === 3) {
        if (r.kind !== "bin") { toast(t("rc.notBin", { c: r.id })); return; }
        rc.bin = r.id; rc.binScanned = true; renderReceive(); return;
      }
      if (r.kind !== "shipment") { toast(t("rc.notTruck", { c: r.id })); return; }
      const ship = await api(`/api/receive/${encodeURIComponent(r.id)}`);
      if (ship.status !== "IN_TRANSIT") { toast(t("rc.already", { id: ship.shipment_id, d: niceDate(ship.received_on) }), null, 6000); return; }
      if (navigator.vibrate) navigator.vibrate(60);
      Object.assign(rc, { step: 2, ship, qty: null, outcome: null, note: "", bin: null, binScanned: false });
      renderReceive();
    } catch (err) { toast(err.message, null, 6000); }
  };
  bindScan("rc-scan", open); bindScan("rc-scanbin", open);
  const go = $("#rc-go"); if (go) { go.addEventListener("click", () => open($("#rc-code").value)); $("#rc-code").addEventListener("keydown", (e) => { if (e.key === "Enter") open(e.target.value); }); }
  $$("[data-shp]").forEach((b) => b.addEventListener("click", () => open(b.dataset.shp)));
  const back = $("#rc-back"); if (back) back.addEventListener("click", () => { rc.step -= 1; renderReceive(); });
  if (rc.step === 2) {
    const q = $("#rc-qty"), max = rc.ship.qty_ordered;
    const upd = () => { rc.qty = Math.max(0, Math.min(max, parseInt(q.value, 10) || 0)); const sh = max - rc.qty; $("#rc-short").textContent = sh ? t("rc.short", { n: sh }) : t("rc.full"); };
    $("#rc-minus").addEventListener("click", () => { q.value = Math.max(0, (parseInt(q.value, 10) || 0) - 1); upd(); });
    $("#rc-plus").addEventListener("click", () => { q.value = Math.min(max, (parseInt(q.value, 10) || 0) + 1); upd(); });
    q.addEventListener("input", upd); upd();
    $("#rc-note").addEventListener("input", (e) => { rc.note = e.target.value; });
    $$("[data-out]").forEach((b) => b.addEventListener("click", () => { rc.outcome = b.dataset.out; rc.note = $("#rc-note").value; renderReceive(); }));
    $("#rc-next").addEventListener("click", () => {
      rc.note = $("#rc-note").value; upd();
      if (rc.outcome === "ACCEPT" && rc.qty > 0) { rc.step = 3; renderReceive(); } else submit();
    });
  }
  const conf = $("#rc-confirm"); if (conf) conf.addEventListener("click", submit);
  const again = $("#rc-again"); if (again) again.addEventListener("click", () => { state.receive = { step: 1 }; renderReceive(); });
  async function submit() {
    let who = me();
    if (!who) {
      const ok = await modal({ title: t("st.name"), body: nameField(), confirm: t("st.save"), check: () => ($("#m-who").value.trim() ? null : t("st.nameNeeded")) });
      if (!ok) return; who = ok.who; memory.set("omnichain-approver", who); applyChrome();
    }
    const r = await post(`/api/shipments/${encodeURIComponent(rc.ship.shipment_id)}/receive`, { qty: rc.qty, outcome: rc.outcome, note: rc.note, by: who, bin: rc.outcome === "ACCEPT" ? rc.bin : null });
    if (!r.ok) { toast(r.error, null, 8000); return; }
    rc.result = r.data; rc.step = 4; state.searchIndex = null; renderReceive();
  }
  // Labels and the phone QR
  if (lan.on && lan.url && $("#rc-lanqr")) { await loadScript("/static/vendor/qrcode.js"); $("#rc-lanqr").innerHTML = qrSvg(lan.url, 5); }
  $("#rc-lbl-trucks").addEventListener("click", () => printLabels(incoming.map((x) => ({ code: `OMNI:SHP:${x.shipment_id}`, big: x.shipment_id,
    lines: [short(x.sku_name), `${x.qty_ordered} ${t("units")} · ${x.supplier}`, `→ ${x.destination_hub}, ${niceDate(x.expected_arrival)}`] })), t("rc.lblTrucks")));
  const binLabels = async (hub) => { const { bins } = await api(`/api/bins?hub=${encodeURIComponent(hub)}`);
    printLabels(bins.map((b) => ({ code: `OMNI:BIN:${b.bin_id}`, big: b.bin_id, lines: [`${hub} · ${t("rc.aisle")} ${b.aisle} · ${t("rc.rack")} ${b.rack}`, b.is_cold_storage ? t("rc.coldRoom") : t("rc.ambient")] })), t("rc.lblBins", { h: hub })); };
  $("#rc-lbl-central").addEventListener("click", () => binLabels("Central-Hub"));
  $("#rc-lbl-north").addEventListener("click", () => binLabels("North-Hub"));
}

function qrSvg(text, cell = 4) {
  const q = window.qrcode(0, "M"); q.addData(text); q.make();
  return q.createSvgTag({ cellSize: cell, margin: 2, scalable: true });
}
async function printLabels(items, title) {
  if (!items.length) { toast(t("rc.noLabels")); return; }
  await loadScript("/static/vendor/qrcode.js");
  printSheet(title, `<style>.lbls{display:grid;grid-template-columns:repeat(3,1fr);gap:10px}.lbl{border:1px dashed #999;padding:10px;display:flex;gap:10px;align-items:center;break-inside:avoid}
    .lbl svg{width:96px;height:96px;flex:none}.lbl b{font-size:17px;display:block}.lbl span{display:block;font-size:12px;color:#333}</style>
    <h1>${esc(title)}</h1><div class="meta">${t("rc.lblPrintH")}</div>
    <div class="lbls">${items.map((x) => `<div class="lbl">${qrSvg(x.code, 3)}<div><b>${esc(x.big)}</b>${x.lines.map((l) => `<span>${esc(l)}</span>`).join("")}</div></div>`).join("")}</div>`);
}

/* ------------------------------------------------------------------ */
/* Forecast accuracy over time                                         */
/* ------------------------------------------------------------------ */
async function renderAccuracy() {
  const d = await api("/api/accuracy");
  const b = d.backtest;
  if (!b || b.needs_retrain) {
    view().innerHTML = `<div class="card empty">${t(b ? "acc.retrain" : "acc.untrained")}</div>`;
    return;
  }
  const skus = Object.keys(b.per_sku);
  const sel = state.selected.accuracy && b.per_sku[state.selected.accuracy] ? state.selected.accuracy : "";
  const weeks = sel ? b.per_sku[sel].weeks.map((w) => ({ ...w })) : b.weeks;
  const tone = { high: "good", medium: "warn", low: "bad", unknown: "neutral" };
  const live = d.live;
  view().innerHTML = `
    <div class="tiles acc-tiles">
      <div class="tile"><div class="k">${t("acc.model")}</div><div class="v">${b.model_err_pct}%</div><div class="muted">${t("acc.modelS")}</div></div>
      <div class="tile"><div class="k">${t("acc.avg")}</div><div class="v">${b.avg_err_pct}%</div><div class="muted">${t("acc.avgS")}</div></div>
      <div class="tile"><div class="k">${t("acc.better")}</div><div class="v" style="color:var(--ok)">${Math.round((1 - b.model_err_pct / b.avg_err_pct) * 100)}%</div><div class="muted">${t("acc.betterS")}</div></div>
    </div>
    <div class="card"><div style="display:flex;justify-content:space-between;gap:12px;flex-wrap:wrap;align-items:center">
      <h3 style="margin:0">${t(sel ? "acc.chartOne" : "acc.chartAll", { p: sel ? esc(short(d.names[sel])) : "" })}</h3>
      <select id="acc-sku" class="small-select"><option value="">${t("acc.allProducts")}</option>${skus.map((k) => `<option value="${k}" ${k === sel ? "selected" : ""}>${esc(short(d.names[k]))}</option>`).join("")}</select></div>
      ${accuracyChart(weeks)}
      <div class="legend"><span><i style="background:var(--hist)"></i>${t("acc.lg.actual")}</span><span><i style="background:var(--brand)"></i>${t("acc.lg.model")}</span><span><i style="background:var(--high)"></i>${t("acc.lg.avg")}</span></div>
      <p class="muted" style="font-size:12.5px;margin:8px 0 0">${t("acc.chartNote")}</p></div>
    <div class="card list" style="margin-top:14px"><div class="table-wrap"><table data-sortable data-export="forecast-accuracy">
      <thead><tr><th>${t("th.product")}</th><th>${t("acc.th.trust")}</th><th class="num">${t("acc.th.model")}</th><th class="num">${t("acc.th.avg")}</th><th class="num">${t("acc.th.recent")}</th><th>${t("acc.th.lean")}</th><th class="num">${t("acc.th.live")}</th></tr></thead>
      <tbody>${skus.map((k) => { const v = b.per_sku[k]; const lv = live.per_sku[k];
        return `<tr class="clickable ${k === sel ? "selected" : ""}" data-acc="${k}" data-kbd><td><b style="font-weight:500">${esc(short(d.names[k]))}</b><span class="sub">${k}</span></td>
        <td><span class="chip ${tone[v.trust]}">${t("acc.trust." + v.trust)}</span></td>
        <td class="num">${v.model_err_pct}%</td><td class="num">${v.avg_err_pct}%</td><td class="num">${v.recent_err_pct ?? "—"}%</td>
        <td>${Math.abs(v.bias_pct) < 5 ? `<span class="muted">${t("acc.lean.ok")}</span>` : t(v.bias_pct < 0 ? "acc.lean.low" : "acc.lean.high", { n: Math.abs(Math.round(v.bias_pct)) })}</td>
        <td class="num">${lv && lv.err_pct != null ? lv.err_pct + "%" : "—"}</td></tr>`; }).join("")}</tbody></table></div>
      <div class="table-foot"><span>${t("acc.rule")}</span><span>${t("tf.click")}</span></div></div>
    <div class="card" style="margin-top:14px" id="acc-model"><div class="loading">${t("loading")}</div></div>
    <div class="card" style="margin-top:14px"><h3>${t("acc.liveT")}</h3>
      <p class="muted" style="margin:0">${live.started_on ? (live.weeks.length ? t("acc.liveSome", { d: niceDate(live.started_on), n: live.weeks.length }) : t("acc.liveWait", { d: niceDate(live.started_on) })) : t("acc.liveOff")}</p>
      ${live.weeks.length ? `<div class="table-wrap"><table><thead><tr><th>${t("acc.th.week")}</th><th class="num">${t("acc.lg.actual")}</th><th class="num">${t("acc.lg.model")}</th><th class="num">${t("acc.th.err")}</th></tr></thead>
        <tbody>${live.weeks.map((w) => `<tr><td>${niceDate(w.week)}</td><td class="num">${w.actual}</td><td class="num">${Math.round(w.forecast)}</td><td class="num">${w.err_pct ?? "—"}%</td></tr>`).join("")}</tbody></table></div>` : ""}</div>`;
  modelCard();
  $("#acc-sku").addEventListener("change", (e) => { state.selected.accuracy = e.target.value; history.replaceState(null, "", `#accuracy${e.target.value ? "/" + e.target.value : ""}`); renderAccuracy().then(() => afterRender(view())); });
  $$("[data-acc]").forEach((r) => r.addEventListener("click", () => { state.selected.accuracy = r.dataset.acc; history.replaceState(null, "", `#accuracy/${r.dataset.acc}`); renderAccuracy().then(() => afterRender(view())); }));
}

async function modelCard() {
  const box = $("#acc-model");
  if (!box) return;
  const m = await api("/api/model");
  const tm = m.tournament, st = m.status;
  const fam = (n) => t("ml." + (n.startsWith("gbm") ? "gbm" : n));
  box.innerHTML = `<div style="display:flex;justify-content:space-between;gap:12px;flex-wrap:wrap;align-items:flex-start">
      <div><h3 style="margin:0">${t("ml.t")}</h3><p class="muted" style="margin:4px 0 0">${tm ? t("ml.h", { n: tm.candidates_tried, c: esc(tm.chosen.blend.map(fam).join(" + ")) }) : t("ml.none")}</p></div>
      ${can("manager") ? `<button class="btn small" id="ml-retrain" ${st.running ? "disabled" : ""}>${icon("refresh")}${st.running ? t("ml.running", { s: st.running_for_s || 0 }) : t("ml.retrain")}</button>` : ""}</div>
    ${tm ? `<div class="table-wrap"><table><thead><tr><th>${t("ml.algo")}</th><th class="num">${t("ml.val")}</th><th class="num">${t("ml.test")}</th></tr></thead><tbody>
      ${tm.leaderboard.map((r) => `<tr class="${r.family === "chosen" ? "selected" : ""}"><td>${r.family === "chosen" ? `<b>${t("ml.chosen")}</b>: ${esc(tm.chosen.blend.map(fam).join(" + "))}` : r.family === "baseline" ? `<span class="muted">${t("ml." + r.name)}</span>` : fam(r.name)}</td>
        <td class="num">${(r.validation_wape * 100).toFixed(1)}%</td><td class="num">${(r.test_wape * 100).toFixed(1)}%</td></tr>`).join("")}</tbody></table></div>
      <ul class="actions" style="margin-top:10px">
        <li>${t("ml.fair")}</li>
        ${Object.keys(tm.chosen.routes || {}).length ? `<li>${t("ml.routes", { r: Object.entries(tm.chosen.routes).map(([k, v]) => `${k} → ${fam(v)}`).join(", ") })}</li>` : ""}
        ${m.interval ? `<li>${t("ml.range", { p: m.interval.coverage_pct })}</li>` : ""}
        <li>${t("ml.auto", { d: st.auto_after_days, t: m.trained_through ? niceDate(m.trained_through) : "—", s: m.train_seconds })}</li>
        <li>${t("ml.noise")}</li></ul>` : ""}
    ${st.last_error ? `<div class="al-err">${icon("alert")}${esc(st.last_error)}</div>` : ""}`;
  const b = $("#ml-retrain");
  if (b) b.addEventListener("click", async () => {
    const r = await post("/api/model/retrain", { by: me() });
    if (!r.ok) { toast(r.error); return; }
    toast(t(r.data.started ? "ml.started" : "ml.already"));
    const wait = async () => { const s = (await api("/api/model")).status; if (s.running) { modelCard(); setTimeout(wait, 2000); } else { toast(s.last_error ? s.last_error : t("ml.done")); renderAccuracy().then(() => afterRender(view())); } };
    setTimeout(wait, 1500);
  });
}

function accuracyChart(weeks) {
  const W = 900, H = 260, L = 44, R = 14, T = 14, B = 30;
  const max = Math.max(...weeks.flatMap((w) => [w.actual, w.model, w.moving_avg_28]), 1) * 1.12;
  const n = weeks.length, bw = (W - L - R) / n;
  const x = (i) => L + bw * i + bw / 2, y = (v) => T + (1 - v / max) * (H - T - B);
  const line = (k) => weeks.map((w, i) => `${i ? "L" : "M"}${x(i).toFixed(1)},${y(w[k]).toFixed(1)}`).join("");
  const step = Math.pow(10, Math.floor(Math.log10(max / 4))) * ([1, 2, 5].find((m) => Math.pow(10, Math.floor(Math.log10(max / 4))) * m * 4 >= max / 1.6) || 5);
  const yt = []; for (let v = 0; v <= max; v += step) yt.push(v);
  return `<svg class="chart" viewBox="0 0 ${W} ${H}" style="margin-top:12px" role="img" aria-label="${t("acc.chartAll")}">
    ${yt.map((v) => `<line x1="${L}" x2="${W - R}" y1="${y(v)}" y2="${y(v)}" style="stroke:var(--grid)"/><text x="${L - 6}" y="${y(v) + 4}" text-anchor="end">${Math.round(v)}</text>`).join("")}
    ${weeks.map((w, i) => `<rect x="${(x(i) - bw * 0.3).toFixed(1)}" y="${y(w.actual).toFixed(1)}" width="${(bw * 0.6).toFixed(1)}" height="${(y(0) - y(w.actual)).toFixed(1)}" rx="3" style="fill:var(--hist)" opacity=".55"><title>${niceDate(w.week)}: ${w.actual} sold, forecast ${Math.round(w.model)}</title></rect>`).join("")}
    ${weeks.map((w, i) => (i % 2 === 0 ? `<text x="${x(i)}" y="${H - 9}" text-anchor="middle">${niceDate(w.week, false)}</text>` : "")).join("")}
    <path d="${line("moving_avg_28")}" fill="none" style="stroke:var(--high)" stroke-width="1.6" stroke-dasharray="5 4"/>
    <path d="${line("model")}" fill="none" style="stroke:var(--brand)" stroke-width="2.2" stroke-linejoin="round"/>
    ${weeks.map((w, i) => `<circle cx="${x(i)}" cy="${y(w.model)}" r="3" style="fill:var(--brand)"/>`).join("")}
  </svg>`;
}

/* ------------------------------------------------------------------ */
/* Order promising: "can we deliver N units to a hub by a date?"       */
/* ------------------------------------------------------------------ */
async function renderPromise() {
  const [{ items, today }, routes] = await Promise.all([api("/api/inventory"), api("/api/routes")]);
  const hubs = routes.hubs.map((h) => ({ hub: h.hub_name, city: h.city }));
  const pf = state.promiseForm || (state.promiseForm = { sku: state.selected.promise || items[0].sku_id, qty: 50, hub: hubs[hubs.length - 1].hub, by: addDays(today, 4) });
  if (state.selected.promise && items.some((i) => i.sku_id === state.selected.promise)) pf.sku = state.selected.promise;
  view().innerHTML = `<div class="promise">
    <div class="card"><h3>${t("pr.ask")}</h3>
      <label class="flabel" for="pr-sku">${t("pr.product")}</label>
      <select id="pr-sku">${items.map((i) => `<option value="${i.sku_id}" ${i.sku_id === pf.sku ? "selected" : ""}>${esc(short(i.sku_name))}</option>`).join("")}</select>
      <div class="em-two"><div><label class="flabel" for="pr-qty">${t("pr.qty")}</label><input id="pr-qty" type="number" min="1" value="${pf.qty}" inputmode="numeric"></div>
        <div><label class="flabel" for="pr-by">${t("pr.by")}</label><input id="pr-by" type="date" value="${pf.by}" min="${today}"></div></div>
      <label class="flabel">${t("pr.hub")}</label>
      <div class="seg-tabs" id="pr-hub">${hubs.map((h) => `<button data-hub="${esc(h.hub)}" class="${h.hub === pf.hub ? "on" : ""}">${esc(cityName(h.city))}</button>`).join("")}</div>
      <p class="muted" style="font-size:12.5px;margin:14px 0 0">${t("pr.how")}</p></div>
    <div class="card" id="pr-result"><div class="loading">${t("loading")}</div></div></div>`;
  let timer;
  const run = async () => {
    pf.sku = $("#pr-sku").value; pf.qty = parseInt($("#pr-qty").value, 10) || 0; pf.by = $("#pr-by").value;
    state.selected.promise = pf.sku;
    const box = $("#pr-result");
    if (!box) return;
    try {
      const r = await api(`/api/promise?sku=${encodeURIComponent(pf.sku)}&qty=${pf.qty}&hub=${encodeURIComponent(pf.hub)}&by=${pf.by}`);
      showPromise(r, hubs);
    } catch (err) { box.innerHTML = `<div class="empty error-box"><b>${t("pr.cant")}</b><div class="muted">${esc(err.message)}</div></div>`; }
  };
  const later = () => { clearTimeout(timer); timer = setTimeout(run, 250); };
  $("#pr-sku").addEventListener("change", run); $("#pr-by").addEventListener("change", run); $("#pr-qty").addEventListener("input", later);
  $$("#pr-hub button").forEach((b) => b.addEventListener("click", () => { pf.hub = b.dataset.hub; $$("#pr-hub button").forEach((x) => x.classList.toggle("on", x === b)); run(); }));
  await run();
}

function addDays(iso, n) { const d = parseDate(iso || new Date().toISOString().slice(0, 10)); d.setDate(d.getDate() + n); return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`; }

function showPromise(r, hubs) {
  const box = $("#pr-result");
  const city = (h) => cityName((hubs.find((x) => x.hub === h) || { city: h }).city);
  const p = r.plan, hp = r.hub_position, name = short(r.sku_name);
  const ok = ["YES", "YES_WITH_TRANSFER"].includes(r.status);
  const tone = { YES: "good", YES_WITH_TRANSFER: "good", YES_IF_ORDERED_TODAY: "warn", PARTIAL: "warn", NO: "bad" }[r.status];
  const head = t("pr.h." + r.status, { q: r.quantity, p: esc(name), c: esc(city(r.hub)), d: niceDate(r.need_by), n: p.from_stock + p.transfer, f: esc(city(p.transfer_from)), t: p.transfer });
  const parts = [["stock", p.from_stock, "var(--ok)"], ["transfer", p.transfer, "var(--cold)"], ["order", p.new_order ? Math.min(p.new_order, r.quantity - p.from_stock - p.transfer) : 0, "var(--high)"], ["short", p.short, "var(--crit)"]].filter((x) => x[1] > 0);
  const bar = `<div class="pbar">${parts.map(([k, v, c]) => `<span style="flex:${v};background:${c}" title="${t("pr.p." + k)}: ${v}"></span>`).join("")}</div>
    <div class="plegend">${parts.map(([k, v, c]) => `<span><i style="background:${c}"></i>${t("pr.p." + k)} <b>${v}</b></span>`).join("")}</div>`;
  const why = [
    t("pr.w.stock", { c: esc(city(r.hub)), a: hp.on_hand, d: niceDate(r.need_by, false) }) + (hp.inbound ? " " + t("pr.w.inbound", { n: hp.inbound }) : ""),
    hp.quarantined_inbound ? t("pr.w.quar", { n: hp.quarantined_inbound }) : "",
    hp.committed ? t("pr.w.committed", { n: hp.committed }) : "",
    t("pr.w.demand", { n: hp.regular_demand, s: hp.safety_share, pct: Math.round(r.demand_share * 100) }),
    t("pr.w.free", { n: r.free_to_promise_at_hub }),
    p.transfer ? t("pr.w.transfer", { n: p.transfer, f: esc(city(p.transfer_from)) }) : "",
    p.new_order ? t("pr.w.order", { n: p.new_order, s: esc(r.best_supplier.name), d: niceDate(p.new_order_arrives) }) : "",
  ].filter(Boolean);
  const e = r.earliest_full_date;
  const earliest = e ? t(e.date <= r.need_by && r.ship_early ? "pr.early" : "pr.earliest", { d: niceDate(e.date), how: t("pr.how." + e.how) }) : t("pr.never");
  box.innerHTML = `<div class="pr-verdict ${tone}"><span class="chip ${tone}">${t("pr.s." + r.status)}</span><h3>${head}</h3></div>
    ${bar}
    <div class="pr-earliest">${icon("clock")}<span>${earliest}</span></div>
    <h4 class="pr-why">${t("pr.why")}</h4><ul class="actions">${why.map((w) => `<li>${w}</li>`).join("")}</ul>
    <div class="em-actions">
      ${ok ? `<button class="btn primary" id="pr-save">${icon("check")}${t("pr.save")}</button>` : ""}
      ${r.status === "YES_IF_ORDERED_TODAY" || (r.status !== "YES" && r.status !== "YES_WITH_TRANSFER" && e && e.how === "new_order") ? `<button class="btn" id="pr-po">${icon("stamp")}${t("np.btnShort")}</button>` : ""}
      <button class="btn ghost" id="pr-reply">${icon("copy")}${t("pr.reply")}</button></div>`;
  const save = $("#pr-save");
  if (save) save.addEventListener("click", async () => {
    const okm = await modal({ title: t("pr.saveT"), body: `<p>${t("pr.saveD", { q: r.quantity, p: esc(name), c: esc(city(r.hub)), d: niceDate(r.need_by) })}</p>
      <label class="flabel" for="m-customer">${t("pr.customer")}</label><input id="m-customer" autocomplete="organization" placeholder="${t("pr.customerPh")}">${nameField()}`,
      confirm: t("pr.save"), submit: async (v) => {
        if (!v.who) return t("st.nameNeeded");
        const res = await post("/api/promise", { sku: r.sku_id, qty: r.quantity, hub: r.hub, by_date: r.need_by, customer: v.customer, by: v.who });
        if (!res.ok) return res.error;
        toast(t("pr.saved", { id: res.data.order_id }), { label: t("pr.openPick"), run: () => go("warehouse") }, 8000);
        return null;
      } });
    if (okm) { applyChrome(); renderPromise().then(() => afterRender(view())); }
  });
  const po = $("#pr-po");
  if (po) po.addEventListener("click", async () => newPurchaseOrder(await api(`/api/inventory/${encodeURIComponent(r.sku_id)}`)));
  $("#pr-reply").addEventListener("click", () => {
    const msg = ok || r.status === "YES_IF_ORDERED_TODAY" ? t("pr.msg.yes", { q: r.quantity, p: name, c: city(r.hub), d: niceDate(r.need_by), n: me() || t("msg.team") })
      : r.status === "PARTIAL" && e ? t("pr.msg.part", { q: r.quantity, p: name, c: city(r.hub), d: niceDate(r.need_by), a: p.from_stock + p.transfer, e: niceDate(e.date), n: me() || t("msg.team") })
      : e ? t("pr.msg.later", { q: r.quantity, p: name, c: city(r.hub), e: niceDate(e.date), n: me() || t("msg.team") }) : t("pr.msg.no", { q: r.quantity, p: name, n: me() || t("msg.team") });
    openMessage(t("pr.reply"), msg, t("pr.msg.s", { p: name }));
  });
}

/* ------------------------------------------------------------------ */
/* Management view                                                     */
/* ------------------------------------------------------------------ */
const lakh = (v) => money(v);
async function renderManagement() {
  const d = await api("/api/management");
  const k = d.kpis;
  const delta = (v, good = "up") => (v == null ? "" : `<span class="delta ${(v >= 0) === (good === "up") ? "good" : "bad"}">${v > 0 ? "+" : ""}${v}%</span>`);
  const otifChange = k.otif_last_full_month != null && k.otif_month_before != null ? Math.round(k.otif_last_full_month - k.otif_month_before) : null;
  const bufDiff = k.buffer_value_suggested - k.buffer_value_now;
  view().innerHTML = `
    <div class="mg-tiles">
      <div class="tile"><div class="k">${t("mg.sales")}</div><div class="v">${lakh(k.sales_30d)}</div><div class="muted">${delta(k.sales_change_pct)} ${t("mg.vsPrev")} · ${delta(k.sales_vs_last_year_pct)} ${t("mg.vsLy")}</div></div>
      <div class="tile"><div class="k">${t("mg.stock")}</div><div class="v">${lakh(k.stock_value)}</div><div class="muted">${t("mg.stockDays", { n: k.stock_days ?? "—" })}</div></div>
      <div class="tile"><div class="k">${tt("mg.otif")}</div><div class="v">${k.otif_last_full_month ?? "—"}%</div><div class="muted">${otifChange == null ? "" : `<span class="delta ${otifChange >= 0 ? "good" : "bad"}">${otifChange > 0 ? "+" : ""}${otifChange} ${t("mg.pts")}</span> ${t("mg.vsMonth")}`}</div></div>
      <div class="tile"><div class="k">${t("mg.waste")}</div><div class="v" style="color:var(--crit)">${lakh(k.expiry_value_at_risk)}</div><div class="muted">${t("mg.wasteSave", { v: lakh(k.expiry_recoverable) })}</div></div>
      <div class="tile"><div class="k">${t("mg.runout")}</div><div class="v">${k.products_running_out_14d} / ${k.products}</div><div class="muted">${t("mg.runoutS")}</div></div>
      <div class="tile"><div class="k">${t("mg.fc")}</div><div class="v">${k.forecast_weekly_error_pct ?? "—"}%</div><div class="muted">${t("mg.fcS", { b: k.baseline_weekly_error_pct ?? "—" })}</div></div>
    </div>
    ${Math.abs(bufDiff) > 5000 ? `<div class="card buffer-row ${bufDiff < 0 ? "buf-down" : "buf-up"}" style="margin:0 0 14px">${icon("shield")}<div>${t(bufDiff < 0 ? "mg.bufFree" : "mg.bufAdd", { v: lakh(Math.abs(bufDiff)) })}</div>
      <button class="btn small" data-link-tab="stock">${t("mg.bufSee")}</button></div>` : ""}
    <div class="mg-two">
      <div class="card"><h3>${t("mg.revT")}</h3>${barChart(d.revenue_by_month.map((m) => ({ label: monthName(m.month), v: m.value, faint: m.partial })), shortMoney)}<p class="muted al-hint">${t("mg.revH")}</p></div>
      <div class="card"><h3>${tt("mg.otifT")}</h3>${barChart(d.otif_by_month.map((m) => ({ label: monthName(m.month), v: m.otif_pct ?? 0, faint: m.month === d.as_of.slice(0, 7), color: m.otif_pct >= 95 ? "var(--ok)" : m.otif_pct >= 85 ? "var(--high)" : "var(--crit)" })), (v) => v + "%", 100)}<p class="muted al-hint">${t("mg.otifH")}</p></div>
    </div>
    <div class="card" style="margin-top:14px"><h3>${t("mg.spendT")}</h3>${barChart(d.spend_by_month.map((m, i, a) => ({ label: monthName(m.month), v: m.value, faint: i === a.length - 1 })), shortMoney, null, 1300)}</div>
    <div class="card list" style="margin-top:14px"><div class="table-wrap"><table data-sortable data-export="management-products">
      <thead><tr><th>${t("th.product")}</th><th class="num">${t("mg.th.value")}</th><th class="num">${t("mg.th.days")}</th><th class="num">${t("mg.th.sales")}</th><th class="num">${t("mg.th.change")}</th><th>${t("th.runsOut")}</th><th class="num">${t("mg.th.buffer")}</th></tr></thead>
      <tbody>${d.products.map((p) => `<tr class="clickable" data-link-tab="stock" data-link-id="${p.sku_id}"><td><b style="font-weight:500">${esc(short(p.sku_name))}</b><span class="sub">${p.sku_id}</span></td>
        <td class="num" data-v="${p.stock_value}">${lakh(p.stock_value)}</td><td class="num">${p.cover_days ?? "—"}</td><td class="num" data-v="${p.sales_30d_value}">${lakh(p.sales_30d_value)}</td>
        <td class="num">${delta(p.sales_change_pct)}</td><td>${p.runs_out ? niceDate(p.runs_out) : "—"}</td>
        <td class="num">${p.buffer}${p.suggested_buffer != null && p.suggested_buffer !== p.buffer ? ` → <b>${p.suggested_buffer}</b>` : ""}</td></tr>`).join("")}</tbody></table></div>
      <div class="table-foot"><span>${esc(t("mg.note", { m: d.margin_pct }))}</span><span>${t("tf.click")}</span></div></div>`;
}

const shortMoney = (v) => (v >= 1e7 ? `₹${(v / 1e7).toFixed(1)}Cr` : v >= 1e5 ? `₹${Math.round(v / 1e5)}L` : `₹${Math.round(v / 1e3)}k`);
function barChart(items, fmt, fixedMax, W = 640) {
  const H = 200, L = 8, R = 8, T = 18, B = 26, n = items.length, bw = (W - L - R) / n;
  const max = fixedMax || Math.max(...items.map((i) => i.v), 1) * 1.15;
  const y = (v) => T + (1 - v / max) * (H - T - B);
  return `<svg class="chart" viewBox="0 0 ${W} ${H}" role="img">${items.map((it, i) => { const x = L + i * bw;
    return `<rect x="${(x + bw * 0.16).toFixed(1)}" y="${y(it.v).toFixed(1)}" width="${(bw * 0.68).toFixed(1)}" height="${(y(0) - y(it.v)).toFixed(1)}" rx="3" style="fill:${it.color || "var(--brand)"}" opacity="${it.faint ? 0.4 : 0.85}"><title>${it.label}: ${fmt(it.v)}</title></rect>
      <text x="${(x + bw / 2).toFixed(1)}" y="${(y(it.v) - 5).toFixed(1)}" text-anchor="middle" class="bar-val">${fmt(it.v)}</text>
      <text x="${(x + bw / 2).toFixed(1)}" y="${H - 8}" text-anchor="middle">${it.label}</text>`; }).join("")}</svg>`;
}

/* ------------------------------------------------------------------ */
/* Import your own data                                                */
/* ------------------------------------------------------------------ */
async function renderImport() {
  const d = await api("/api/import");
  const st = state.imp || (state.imp = { kind: "products" });
  const admin = can("admin");
  view().innerHTML = `
    <div class="card"><h3>${t("im.now")}</h3><div class="im-counts">${d.kinds.map((k) => `<div><b>${(d.counts[k.kind] ?? 0).toLocaleString("en-IN")}</b><span>${t("im.k." + k.kind)}</span></div>`).join("")}</div>
      <p class="muted al-hint">${d.sales_from ? t("im.salesRange", { a: `${niceDate(d.sales_from, false)} ${d.sales_from.slice(0, 4)}`, b: `${niceDate(d.sales_to, false)} ${d.sales_to.slice(0, 4)}` }) : ""}</p></div>
    <div class="im-grid">
      <div class="card"><h3>${t("im.steps")}</h3><ol class="im-order">${d.kinds.map((k) => `<li class="${k.kind === st.kind ? "on" : ""}"><button data-kind="${k.kind}">${t("im.k." + k.kind)}</button>
        <span class="im-links"><a href="/api/import/template/${k.kind}">${t("im.template")}</a> · <a href="/api/import/export/${k.kind}">${t("im.export")}</a></span></li>`).join("")}</ol>
        <p class="muted al-hint">${t("im.orderH")}</p></div>
      <div class="card" id="im-box"><h3>${t("im.upload", { k: t("im.k." + st.kind) })}</h3>
        <p class="muted">${t("im.cols")}: ${d.kinds.find((k) => k.kind === st.kind).columns.map((c) => d.kinds.find((k) => k.kind === st.kind).required.includes(c) ? `<b>${c}</b>` : c).join(", ")}</p>
        ${admin ? `<label class="drop" id="im-drop"><input type="file" id="im-file" accept=".csv,.xlsx,.xlsm,.txt" hidden>${icon("download")}<span>${t("im.drop")}</span></label>` : `<p class="note-card">${icon("shield")}${t("im.adminOnly")}</p>`}
        <div id="im-result"></div></div></div>`;
  $$("[data-kind]").forEach((b) => b.addEventListener("click", () => { st.kind = b.dataset.kind; st.file = null; renderImport().then(() => afterRender(view())); }));
  const input = $("#im-file"), drop = $("#im-drop");
  if (!input) return;
  const take = async (file) => {
    if (!file) return;
    if (file.size > 10 * 1024 * 1024) { toast(t("im.big")); return; }
    const b64 = await new Promise((res) => { const r = new FileReader(); r.onload = () => res(String(r.result).split(",")[1]); r.readAsDataURL(file); });
    st.file = { name: file.name, b64 };
    const res = $("#im-result"); res.innerHTML = `<div class="loading">${t("im.checking")}</div>`;
    const p = await post("/api/import/preview", { kind: st.kind, filename: file.name, content_b64: b64 });
    if (!p.ok) { res.innerHTML = `<div class="al-err">${icon("alert")}${esc(p.error)}</div>`; return; }
    showImportPreview(p.data);
  };
  input.addEventListener("change", () => take(input.files[0]));
  drop.addEventListener("dragover", (e) => { e.preventDefault(); drop.classList.add("over"); });
  drop.addEventListener("dragleave", () => drop.classList.remove("over"));
  drop.addEventListener("drop", (e) => { e.preventDefault(); drop.classList.remove("over"); take(e.dataTransfer.files[0]); });
}

function showImportPreview(p) {
  const st = state.imp, res = $("#im-result");
  const cols = p.columns.filter((c) => p.preview.some((r) => r[c] != null));
  res.innerHTML = `<div class="im-sum ${p.error_count ? "bad" : "good"}">${icon(p.error_count ? "alert" : "check")}<div>
      <b>${t(p.error_count ? "im.hasErr" : "im.ok", { n: p.valid, e: p.error_count, a: p.new, u: p.updates })}</b>
      <div class="muted">${t("im.matched")}: ${Object.entries(p.matched).map(([k, v]) => k === v ? esc(k) : `${esc(v)} → ${esc(k)}`).join(", ")}${p.ignored_columns.length ? `. ${t("im.ignored")}: ${p.ignored_columns.map(esc).join(", ")}` : ""}</div></div></div>
    ${p.error_count ? `<ul class="actions im-errs">${p.errors.map((e) => `<li>${t("im.row", { n: e.row })}: ${e.problems.map(esc).join("; ")}</li>`).join("")}${p.error_count > p.errors.length ? `<li>…</li>` : ""}</ul>` : ""}
    ${p.preview.length ? `<div class="table-wrap"><table><thead><tr>${cols.map((c) => `<th>${c}</th>`).join("")}</tr></thead><tbody>
      ${p.preview.map((r) => `<tr>${cols.map((c) => `<td>${esc(r[c] ?? "")}</td>`).join("")}</tr>`).join("")}</tbody></table></div>` : ""}
    <div class="em-actions">${p.error_count ? "" : `<button class="btn primary" id="im-go">${t("im.go", { n: p.valid })}</button>`}<span class="muted al-hint">${t("im.safe")}</span></div>`;
  const go = $("#im-go");
  if (go) go.addEventListener("click", async () => {
    const ok = await modal({ title: t("im.confirmT", { n: p.valid }), body: `<p>${t("im.confirmD", { a: p.new, u: p.updates })}</p>${nameField()}`, confirm: t("im.go", { n: p.valid }),
      submit: async (v) => {
        if (!v.who) return t("st.nameNeeded");
        const r = await post("/api/import/apply", { kind: st.kind, filename: st.file.name, content_b64: st.file.b64, by: v.who });
        if (!r.ok) return r.error;
        toast(t(r.data.retraining ? "im.doneRetrain" : "im.done", { n: r.data.imported, b: r.data.backup }), null, 8000);
        return null;
      } });
    if (ok) { st.file = null; state.searchIndex = null; renderImport().then(() => afterRender(view())); }
  });
}

/* ------------------------------------------------------------------ */
/* Sign-in and people                                                  */
/* ------------------------------------------------------------------ */
const AUTH = { enabled: false, user: null, roles: [] };

function showSignIn() {
  if ($("#signin")) return;
  const el = document.createElement("div");
  el.id = "signin"; el.className = "signin";
  el.innerHTML = `<form class="signin-card" autocomplete="on"><div class="brand-row">${icon("check")}<b>OmniChain</b></div>
    <h2>${t("au.t")}</h2><p class="muted">${t("au.h")}</p>
    <label class="flabel" for="si-user">${t("au.user")}</label><input id="si-user" autocomplete="username" autocapitalize="none" required>
    <label class="flabel" for="si-pw">${t("au.pass")}</label><input id="si-pw" type="password" autocomplete="current-password" required>
    <div class="m-err" id="si-err" role="alert"></div>
    <button class="btn primary big" type="submit">${t("au.in")}</button>
    <p class="muted" style="font-size:12.5px;margin-top:12px">${t("au.forgot")}</p></form>`;
  document.body.appendChild(el);
  $("#si-user").focus();
  $("form", el).addEventListener("submit", async (e) => {
    e.preventDefault();
    const res = await fetch("/api/auth/login", { method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ username: $("#si-user").value, password: $("#si-pw").value }) });
    const d = await res.json();
    if (!res.ok) { $("#si-err").textContent = d.error; $("#si-pw").select(); return; }
    location.reload();
  });
}

async function changePassword() {
  await modal({ title: t("au.pw"), body: `<label class="flabel" for="m-old">${t("au.old")}</label><input id="m-old" type="password" autocomplete="current-password">
    <label class="flabel" for="m-new">${t("au.new")}</label><input id="m-new" type="password" autocomplete="new-password">`,
    confirm: t("st.save"), submit: async (v) => { const r = await post("/api/auth/password", { old: v.old, new: v.new }); if (!r.ok) return r.error; toast(t("au.pwDone")); return null; } });
}

/* Settings > People: switch sign-in on (first admin), add people, change roles, reset passwords. */
async function renderPeople(container) {
  let d;
  try { d = await api("/api/users"); } catch { return; }
  const box = document.createElement("div");
  box.className = "card people-card"; box.id = "people-card";
  const roleSel = (id, cur) => `<select id="${id}" class="small-select">${d.roles.map((r) => `<option value="${r.role}" ${r.role === cur ? "selected" : ""}>${t("role." + r.role)}</option>`).join("")}</select>`;
  if (!d.enabled) {
    box.innerHTML = `<h3>${icon("user")}${t("pp.t")}</h3><p class="muted">${t("pp.off")}</p>
      <ul class="actions">${d.roles.map((r) => `<li><b>${t("role." + r.role)}</b>: ${t("role." + r.role + ".h")}</li>`).join("")}</ul>
      <div class="em-grid"><label class="flabel" for="pp-name">${t("pp.yourName")}</label><input id="pp-name" value="${esc(me())}" autocomplete="name">
        <label class="flabel" for="pp-user">${t("au.user")}</label><input id="pp-user" autocapitalize="none" autocomplete="username" placeholder="arpit">
        <label class="flabel" for="pp-pw">${t("au.pass")}</label><input id="pp-pw" type="password" autocomplete="new-password" placeholder="${t("pp.pwH")}"></div>
      <div class="em-actions"><button class="btn primary small" id="pp-setup">${t("pp.setup")}</button></div>`;
    container.appendChild(box);
    $("#pp-setup").addEventListener("click", async () => {
      const ok = await modal({ title: t("pp.setupT"), body: `<p>${t("pp.setupD")}</p>`, confirm: t("pp.setup") });
      if (!ok) return;
      const res = await fetch("/api/auth/setup", { method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ name: $("#pp-name").value, username: $("#pp-user").value, password: $("#pp-pw").value }) });
      const r = await res.json();
      if (!res.ok) { toast(r.error, null, 8000); return; }
      location.reload();
    });
    return;
  }
  box.innerHTML = `<h3>${icon("user")}${t("pp.t")}</h3><p class="muted">${t("pp.on")}</p>
    <div class="table-wrap"><table><thead><tr><th>${t("pp.name")}</th><th>${t("au.user")}</th><th>${t("pp.role")}</th><th>${t("pp.last")}</th><th></th></tr></thead><tbody>
    ${d.users.map((u) => `<tr class="${u.active ? "" : "muted"}"><td><b style="font-weight:500">${esc(u.name)}</b></td><td>${esc(u.username)}</td>
      <td>${roleSel("pr-" + u.username, u.role)}</td><td>${u.last_login ? niceTime(u.last_login) : "—"}</td>
      <td class="row-actions"><button class="btn ghost small" data-pw="${esc(u.username)}">${t("pp.reset")}</button>
        <button class="btn ghost small" data-act="${esc(u.username)}" data-on="${u.active ? 0 : 1}">${t(u.active ? "pp.off1" : "pp.on1")}</button></td></tr>`).join("")}</tbody></table></div>
    <h4 style="margin:14px 0 4px">${t("pp.add")}</h4>
    <div class="pp-add"><input id="pa-name" placeholder="${t("pp.name")}" autocomplete="off"><input id="pa-user" placeholder="${t("au.user")}" autocapitalize="none" autocomplete="off">
      ${roleSel("pa-role", "picker")}<input id="pa-pw" type="password" placeholder="${t("pp.tempPw")}" autocomplete="new-password"><button class="btn primary small" id="pa-go">${t("pp.addBtn")}</button></div>
    <p class="muted al-hint">${t("pp.roles")}</p>`;
  container.appendChild(box);
  $$("[id^=pr-]", box).forEach((sel) => sel.addEventListener("change", async () => {
    const r = await post(`/api/users/${encodeURIComponent(sel.id.slice(3))}`, { role: sel.value });
    toast(r.ok ? t("pp.saved") : r.error, null, r.ok ? 2600 : 7000);
    if (!r.ok) renderSettings().then(() => afterRender(view()));
  }));
  $$("[data-act]", box).forEach((b) => b.addEventListener("click", async () => {
    const r = await post(`/api/users/${encodeURIComponent(b.dataset.act)}`, { active: b.dataset.on === "1" });
    toast(r.ok ? t("pp.saved") : r.error, null, r.ok ? 2600 : 7000);
    renderSettings().then(() => afterRender(view()));
  }));
  $$("[data-pw]", box).forEach((b) => b.addEventListener("click", async () => {
    await modal({ title: t("pp.reset"), body: `<p>${t("pp.resetD", { u: esc(b.dataset.pw) })}</p><label class="flabel" for="m-npw">${t("au.new")}</label><input id="m-npw" type="password" autocomplete="new-password">`,
      confirm: t("st.save"), submit: async (v) => { const r = await post(`/api/users/${encodeURIComponent(b.dataset.pw)}`, { password: v.npw }); if (!r.ok) return r.error; toast(t("pp.saved")); return null; } });
  }));
  $("#pa-go").addEventListener("click", async () => {
    const r = await post("/api/users", { name: $("#pa-name").value, username: $("#pa-user").value, role: $("#pa-role").value, password: $("#pa-pw").value });
    if (!r.ok) { toast(r.error, null, 8000); return; }
    toast(t("pp.added", { n: r.data.name })); renderSettings().then(() => afterRender(view()));
  });
}

/* ------------------------------------------------------------------ */
/* System health                                                       */
/* ------------------------------------------------------------------ */
async function renderHealth() {
  const h = await api("/api/health");
  const ST = { ok: ["good", "check"], warn: ["warn", "alert"], fail: ["bad", "block"], info: ["neutral", "help"] };
  const fixLink = { email: ["settings", "email"], whatsapp: ["settings", "email"], backup: null };
  actions(`<button class="btn ghost small" id="hb-refresh">${icon("refresh")}${t("hl.check")}</button>
    <button class="btn primary small" id="hb-backup">${icon("download")}${t("hl.backupNow")}</button>`);
  view().innerHTML = `
    <div class="health-banner ${h.overall}">${icon(ST[h.overall][1])}<div><b>${t("hl.overall." + h.overall)}</b>
      <div class="muted">${t("hl.meta", { v: h.version, m: h.uptime_min ?? "-" })}</div></div></div>
    <div class="card"><h3>${t("hl.checks")}</h3><ul class="checks">${h.checks.map((c) => `<li>
      <span class="ck ${ST[c.status][0]}">${icon(ST[c.status][1])}</span>
      <div><b>${t("hl.c." + c.name)}</b><div class="muted">${esc(c.detail)}</div>
        ${c.fix ? `<div class="ck-fix">${fixLink[c.name] ? `<a href="#" data-link-tab="${fixLink[c.name][0]}" data-link-id="${fixLink[c.name][1]}">${esc(c.fix)}</a>` : esc(c.fix)}</div>` : ""}</div>
      <span class="chip ${ST[c.status][0]}">${t("hl.s." + c.status)}</span></li>`).join("")}</ul></div>
    <div class="health-two">
      <div class="card"><h3>${t("hl.backups")}</h3>
        ${h.backups.length ? `<div class="table-wrap"><table class="tbl"><thead><tr><th>${t("hl.when")}</th><th>${t("hl.why")}</th><th class="num">${t("hl.size")}</th></tr></thead><tbody>
          ${h.backups.map((b) => `<tr><td class="nowrap">${niceTime(b.at)}</td><td class="muted">${esc(b.reason.split(" by ")[0])}</td><td class="num nowrap">${b.size_kb.toLocaleString("en-IN")} KB</td></tr>`).join("")}</tbody></table></div>`
          : `<div class="empty">${t("hl.noBackups")}</div>`}
        <p class="muted al-hint">${t("hl.backupWhere", { p: esc(h.backups_dir) })}</p></div>
      <div class="card"><h3>${t("hl.speed")}</h3>
        ${h.speed.length ? `<div class="table-wrap"><table class="tbl"><thead><tr><th>${t("hl.page")}</th><th class="num">${t("hl.calls")}</th><th class="num">${t("hl.typical")}</th><th class="num">${t("hl.slow")}</th></tr></thead><tbody>
          ${h.speed.map((x) => `<tr><td><code>${esc(x.path)}</code></td><td class="num">${x.count}</td><td class="num nowrap">${x.p50_ms} ms</td>
            <td class="num nowrap ${x.p95_ms > 300 ? "bad-text" : ""}">${x.p95_ms} ms</td></tr>`).join("")}</tbody></table></div>`
          : `<div class="empty">${t("hl.noSpeed")}</div>`}
        <p class="muted al-hint">${t("hl.speedH")}</p></div></div>`;
  $("#hb-refresh").addEventListener("click", () => renderHealth().then(() => afterRender(view())));
  $("#hb-backup").addEventListener("click", async (ev) => {
    const by = me() || (await modal({ title: t("st.name"), body: nameField(), confirm: t("st.save"), check: () => ($("#m-who").value.trim() ? null : t("st.nameNeeded")) }) || {}).who;
    if (!by) return;
    ev.currentTarget.disabled = true;
    const r = await post("/api/backup", { by });
    toast(r.ok ? t("hl.backedUp", { n: r.data.name, k: r.data.size_kb }) : r.error, null, 6000);
    renderHealth().then(() => afterRender(view()));
  });
}

/* ------------------------------------------------------------------ */
/* Shared: confirm window, tables, CSV, tooltips                       */
/* ------------------------------------------------------------------ */
// Resolves to false (cancelled) or an object with any named inputs inside the window.
function modal({ title, body, confirm, danger = false, check = null, noCancel = false, submit = null, wide = false, onOpen = null }) {
  return new Promise((resolve) => {
    const before = document.activeElement;
    const layer = $("#layer");
    layer.innerHTML = `<div class="backdrop"><div class="modal ${wide ? "wide" : ""}" role="dialog" aria-modal="true" aria-labelledby="m-title">
      <h2 id="m-title">${title}</h2><div class="m-body">${body}</div><div class="m-err" id="m-err" role="alert"></div>
      <div class="m-actions">${noCancel ? "" : `<button class="btn ghost" data-m="no">${t("cancel")}</button>`}
        <button class="btn ${danger ? "reject" : "primary"}" data-m="yes">${confirm}</button></div></div></div>`;
    const box = $(".modal", layer);
    const close = (val) => { layer.innerHTML = ""; document.removeEventListener("keydown", onKey, true); if (before && before.focus) before.focus(); resolve(val); };
    const yes = async () => {
      const msg = check && check();
      if (msg) { $("#m-err").textContent = msg; return; }
      const vals = {};
      $$("input, textarea, select", box).forEach((i) => {
        if (i.type === "radio") { if (i.checked) vals[i.name] = i.value; return; }
        if (!i.id) return;
        vals[i.id.replace(/^(rs|m)-/, "")] = i.type === "checkbox" ? i.checked : i.value.trim();
      });
      if (submit) {
        const btn = $("[data-m='yes']", box);
        btn.disabled = true;
        const err = await submit(vals);
        btn.disabled = false;
        if (err) { $("#m-err").textContent = err; return; }
      }
      close(noCancel ? true : { ...vals, ok: true });
    };
    const onKey = (e) => {
      if (e.key === "Escape") { e.preventDefault(); close(false); }
      if (e.key === "Tab") {  // keep focus inside the window
        const f = $$("button, input, textarea, select, [tabindex='0']", box).filter((x) => !x.disabled);
        if (!f.length) return;
        if (e.shiftKey && document.activeElement === f[0]) { e.preventDefault(); f[f.length - 1].focus(); }
        else if (!e.shiftKey && document.activeElement === f[f.length - 1]) { e.preventDefault(); f[0].focus(); }
      }
      if (e.key === "Enter" && e.target.tagName === "INPUT" && e.target.type !== "checkbox") { e.preventDefault(); yes(); }
    };
    document.addEventListener("keydown", onKey, true);
    $(".backdrop", layer).addEventListener("click", (e) => { if (e.target.classList.contains("backdrop")) close(false); });
    $$("[data-m]", layer).forEach((b) => b.addEventListener("click", () => (b.dataset.m === "yes" ? yes() : close(false))));
    if (onOpen) onOpen(box);
    ($("input:not([type=radio]):not([type=checkbox]), textarea, select", box) || $("[data-m='yes']", box)).focus();
  });
}

/* Ask for a name once, remember it, and send JSON. Returns an error message or null. */
const me = () => (AUTH.user ? AUTH.user.name : memory.get("omnichain-approver") || "");
const nameField = (id = "m-who") => (AUTH.user
  ? `<input type="hidden" id="${id}" value="${esc(AUTH.user.name)}"><p class="muted signed-as">${icon("user")}${t("au.as", { n: esc(AUTH.user.name), r: esc(AUTH.user.role_label) })}</p>`
  : `<label class="flabel" for="${id}">${t("st.name")}</label><input class="who" id="${id}" value="${esc(me())}" autocomplete="name">`);
const RANKS = { picker: 0, sales: 1, manager: 2, director: 3, admin: 4 };
const can = (role) => !AUTH.enabled || (AUTH.user && RANKS[AUTH.user.role] >= RANKS[role]);
async function post(url, data) {
  try {
    if (data.by) memory.set("omnichain-approver", data.by);
    return { ok: true, data: await api(url, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(data) }) };
  } catch (err) { return { ok: false, error: err.message }; }
}

/* A ready-to-send message: edit it, then copy, open WhatsApp or open email. */
function openMessage(title, text, subject) {
  const wa = (v) => `https://wa.me/?text=${encodeURIComponent(v)}`;
  const mail = (v) => `mailto:?subject=${encodeURIComponent(subject || title)}&body=${encodeURIComponent(v)}`;
  return modal({
    title: esc(title), wide: true, confirm: t("msg.copy"),
    body: `<p class="muted">${t("msg.hint")}</p><textarea class="copybox" id="m-text">${esc(text)}</textarea>
      <div class="msg-links"><a class="btn ghost small" id="m-wa" target="_blank" rel="noopener">${t("msg.wa")}</a>
      <a class="btn ghost small" id="m-mail">${t("msg.mail")}</a></div>`,
    onOpen: (box) => {
      const ta = $("#m-text", box);
      const sync = () => { $("#m-wa", box).href = wa(ta.value); $("#m-mail", box).href = mail(ta.value); };
      ta.addEventListener("input", sync); sync();
    },
    submit: async (v) => {
      try { await navigator.clipboard.writeText(v.text); toast(t("copied")); return null; }
      catch { $("#m-text").select(); return t("msg.selectCopy"); }
    },
  });
}

/* Open a clean printable sheet (pick list, purchase order) in a new tab and print it. */
function printSheet(title, html) {
  const w = window.open("", "_blank");
  if (!w) { toast(t("print.blocked")); return; }
  w.document.write(`<!DOCTYPE html><html lang="${LANG}"><head><meta charset="utf-8"><title>${esc(title)}</title>
    <style>@font-face{font-family:Hind;src:url(${location.origin}/static/fonts/hind-latin-400-normal.woff2)}
    @font-face{font-family:Hind;font-weight:600;src:url(${location.origin}/static/fonts/hind-latin-600-normal.woff2)}
    @font-face{font-family:Hind;src:url(${location.origin}/static/fonts/hind-devanagari-400-normal.woff2);unicode-range:U+0900-097F,U+20B9}
    body{font-family:Hind,sans-serif;color:#111;margin:28px;font-size:14px}h1{font-size:22px;margin:0 0 2px}
    .meta{color:#555;margin-bottom:18px}table{width:100%;border-collapse:collapse;margin:12px 0}
    th,td{border:1px solid #999;padding:7px 8px;text-align:left;vertical-align:top}th{background:#eee}
    td.num,th.num{text-align:right}.box{display:inline-block;width:16px;height:16px;border:1.5px solid #111}
    .sign{display:flex;gap:40px;margin-top:40px}.sign div{flex:1;border-top:1px solid #111;padding-top:4px;color:#555}
    .big{font-size:18px;font-weight:600}</style></head><body>${html}</body></html>`);
  w.document.close();
  setTimeout(() => w.print(), 400);
}

function cellValue(td) {
  if (td.dataset.v !== undefined) { const n = parseFloat(td.dataset.v); return Number.isNaN(n) ? td.dataset.v : n; }
  const txt = td.textContent.trim().replace(/[₹,%]/g, "");
  const m = txt.match(/^-?\d+(\.\d+)?/);
  return m ? parseFloat(m[0]) * (/lakh/.test(td.textContent) ? 100000 : 1) : txt.toLowerCase();
}

function enhanceTables(root) {
  $$("table[data-sortable]", root).forEach((tbl) => {
    if (tbl.dataset.ready) return;
    tbl.dataset.ready = "1";
    tbl.title = t("sortHint");
    $$("thead th", tbl).forEach((th, i) => {
      th.classList.add("sortable"); th.tabIndex = 0; th.setAttribute("aria-sort", "none");
      const sort = () => {
        const dir = th.getAttribute("aria-sort") === "ascending" ? "descending" : "ascending";
        $$("thead th", tbl).forEach((x) => x.setAttribute("aria-sort", "none"));
        th.setAttribute("aria-sort", dir);
        const body = $("tbody", tbl);
        const rows = $$("tr", body);
        rows.sort((a, b) => {
          const x = cellValue(a.children[i]), y = cellValue(b.children[i]);
          const r = typeof x === "number" && typeof y === "number" ? x - y : String(x).localeCompare(String(y));
          return dir === "ascending" ? r : -r;
        });
        rows.forEach((r) => body.appendChild(r));
      };
      th.addEventListener("click", sort);
      th.addEventListener("keydown", (e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); sort(); } });
    });
  });
  $$("table[data-export]", root).forEach((tbl) => {
    if (tbl.dataset.exportReady) return;
    tbl.dataset.exportReady = "1";
    const btn = document.createElement("button");
    btn.className = "btn ghost small export-btn"; btn.innerHTML = `${icon("download")}${t("export")}`;
    btn.addEventListener("click", () => {
      const head = $$("thead th", tbl).map((th) => th.textContent.trim());
      const rows = $$("tbody tr", tbl).map((tr) => [...tr.children].map((td) => td.innerText.replace(/\s*\n\s*/g, " · ").trim()));
      downloadCSV(tbl.dataset.export, head, rows);
    });
    // The button sits inside the table's own box, so it never becomes a separate grid item
    const wrap = tbl.closest(".table-wrap");
    const bar = document.createElement("div"); bar.className = "toolbar"; bar.appendChild(btn);
    if (wrap) wrap.insertBefore(bar, wrap.firstChild); else tbl.parentNode.insertBefore(bar, tbl);
  });
}

function downloadCSV(name, head, rows) {
  const cell = (v) => { const s = String(v ?? ""); return /[",\n]/.test(s) ? `"${s.replace(/"/g, '""')}"` : s; };
  const csv = "﻿" + [head, ...rows].map((r) => r.map(cell).join(",")).join("\r\n");  // BOM so Excel shows ₹ and Hindi
  const file = `omnichain-${name}-${new Date().toISOString().slice(0, 10)}.csv`;
  const a = document.createElement("a");
  a.href = URL.createObjectURL(new Blob([csv], { type: "text/csv;charset=utf-8" }));
  a.download = file; document.body.appendChild(a); a.click(); a.remove();
  setTimeout(() => URL.revokeObjectURL(a.href), 2000);
  toast(t("exported", { f: file }));
}

function showTip(el) {
  const g = (GLOSSARY[LANG] || GLOSSARY.en)[el.dataset.term] || GLOSSARY.en[el.dataset.term];
  if (!g) return;
  const tip = $("#tip");
  tip.innerHTML = `<b>${esc(g[0])}</b><div>${esc(g[1])}</div>`;
  tip.hidden = false;
  const r = el.getBoundingClientRect(), w = Math.min(300, window.innerWidth - 16);
  tip.style.width = `${w}px`;
  tip.style.left = `${Math.max(8, Math.min(r.left, window.innerWidth - w - 8))}px`;
  const below = r.bottom + 8 + tip.offsetHeight < window.innerHeight;
  tip.style.top = `${below ? r.bottom + 8 : r.top - tip.offsetHeight - 8}px`;
  el.setAttribute("aria-describedby", "tip");
}
function hideTip() { $("#tip").hidden = true; }

/* ------------------------------------------------------------------ */
/* Search (Ctrl+K)                                                     */
/* ------------------------------------------------------------------ */
const PAGE_ICONS = { today: "today", shipments: "truck", map: "map", stock: "boxes", whatif: "sliders", clearance: "hourglass", warehouse: "route", suppliers: "factory", orders: "stamp", activity: "log", report: "doc", settings: "gear", health: "pulse", promise: "handshake", accuracy: "target", receive: "scan", management: "chart", import: "download" };
const KIND_ICONS = { product: "boxes", shipment: "truck", supplier: "factory", batch: "hourglass", order: "route", po: "stamp", rule: "gear", term: "help" };

async function openSearch() {
  if ($("#palette")) return;
  const before = document.activeElement;
  $("#layer").innerHTML = `<div class="backdrop top"><div class="palette" id="palette" role="dialog" aria-modal="true" aria-label="${t("top.search")}">
    <input id="pq" type="search" placeholder="${t("s.placeholder")}" autocomplete="off" role="combobox" aria-expanded="true" aria-controls="pres">
    <ul id="pres" role="listbox"></ul><div class="muted p-keys">${t("s.keys")}</div></div></div>`;
  const input = $("#pq"), list = $("#pres");
  let items = [], sel = 0;
  const pages = Object.keys(TABS).map((k) => ({ kind: "page", id: k, title: t("nav." + k), sub: t("sub." + k), tab: k, link: null }));
  const terms = Object.entries(GLOSSARY[LANG] || GLOSSARY.en).map(([k, [name, def]]) => ({ kind: "term", id: k, title: name, sub: def }));
  const close = () => { $("#layer").innerHTML = ""; document.removeEventListener("keydown", onKey, true); if (before && before.focus) before.focus(); };
  const open = (it) => {
    if (!it) return;
    if (it.kind === "term") { close(); modal({ title: esc(it.title), body: `<p>${esc(it.sub)}</p>`, confirm: t("close"), noCancel: true }); return; }
    close();
    if (it.kind === "rule") state.settingsDraft = state.settingsDraft || {};
    go(it.tab, it.link || undefined);
  };
  const draw = () => {
    const q = input.value.trim().toLowerCase();
    const words = q.split(/\s+/).filter(Boolean);
    const pool = [...pages, ...(state.searchIndex || []).map((i) => ({ ...i, title: i.kind === "rule" ? t("r." + i.id) : i.title })), ...terms];
    const hay = (i) => `${i.title} ${i.sub} ${i.id} ${t("s.k." + i.kind)} ${CITY_HI[i.sub] || ""}`.toLowerCase();
    items = (words.length ? pool.filter((i) => words.every((w) => hay(i).includes(w))) : pages).slice(0, 40);
    sel = Math.min(sel, Math.max(items.length - 1, 0));
    list.innerHTML = items.length ? items.map((i, n) => `<li role="option" id="po${n}" aria-selected="${n === sel}" data-n="${n}" class="${n === sel ? "on" : ""}">
        <span class="p-ico">${icon(i.kind === "page" ? PAGE_ICONS[i.id] : KIND_ICONS[i.kind])}</span>
        <div class="p-txt"><b>${esc(i.title)}</b><span class="muted">${esc(i.sub)}</span></div><span class="chip neutral">${t("s.k." + i.kind)}</span></li>`).join("")
      : `<li class="p-none">${t("s.none")}</li>`;
    input.setAttribute("aria-activedescendant", items.length ? `po${sel}` : "");
    const on = $("li.on", list); if (on) on.scrollIntoView({ block: "nearest" });
  };
  const onKey = (e) => {
    if (e.key === "Escape") { e.preventDefault(); close(); }
    else if (e.key === "ArrowDown") { e.preventDefault(); sel = Math.min(sel + 1, items.length - 1); draw(); }
    else if (e.key === "ArrowUp") { e.preventDefault(); sel = Math.max(sel - 1, 0); draw(); }
    else if (e.key === "Enter") { e.preventDefault(); open(items[sel]); }
  };
  document.addEventListener("keydown", onKey, true);
  input.addEventListener("input", () => { sel = 0; draw(); });
  list.addEventListener("click", (e) => { const li = e.target.closest("li[data-n]"); if (li) open(items[+li.dataset.n]); });
  $(".backdrop", $("#layer")).addEventListener("click", (e) => { if (e.target.classList.contains("backdrop")) close(); });
  draw();
  input.focus();
  if (!state.searchIndex) {
    try { state.searchIndex = (await api("/api/search-index")).items; draw(); } catch { state.searchIndex = []; }
  }
}

function openHelp() {
  const row = (k, d) => `<tr><td><kbd>${k}</kbd></td><td>${d}</td></tr>`;
  const g = GLOSSARY[LANG] || GLOSSARY.en;
  modal({
    title: t("help.t"),
    body: `<table class="keys">${row("Ctrl K", t("help.search"))}${row("/", t("help.search"))}${row("?", t("help.help"))}${row("Esc", t("help.close"))}${row("Tab", t("help.tab"))}</table>
      <button class="btn ghost small" id="h-tour" style="margin-top:10px">${icon("play")}${t("help.tour")}</button>
      <h3 style="margin-top:16px">${t("help.glossary")}</h3>
      <dl class="gloss">${Object.values(g).map(([n, d]) => `<dt>${esc(n)}</dt><dd>${esc(d)}</dd>`).join("")}</dl>`,
    confirm: t("close"), noCancel: true,
  });
  $("#h-tour").addEventListener("click", () => { $("#layer").innerHTML = ""; startTour(); });
}

/* ------------------------------------------------------------------ */
/* Guided tour                                                         */
/* ------------------------------------------------------------------ */
const TOUR = [
  { sel: ".logo", n: 1 }, { sel: "[data-tour=headline]", n: 2 }, { sel: "[data-tour=card]", n: 3 },
  { sel: "#nav", n: 4 }, { sel: "#nav [data-tab=orders]", n: 5 }, { sel: "#search-btn", n: 6 }, { sel: "#nav [data-tab=settings]", n: 7, alt: ".seg" },
];

async function startTour() {
  if (state.tab !== "today") { go("today"); await new Promise((r) => setTimeout(r, 900)); }
  let i = 0;
  const layer = $("#layer");
  const end = () => { layer.innerHTML = ""; memory.set("omnichain-tour-done", "1"); document.removeEventListener("keydown", onKey, true); window.removeEventListener("resize", draw); };
  const draw = () => {
    const step = TOUR[i];
    let el = $(step.sel);
    if (!el || !el.offsetParent) el = step.alt ? $(step.alt) : null;
    const r = el ? el.getBoundingClientRect() : null;
    if (el && (r.top < 60 || r.bottom > window.innerHeight)) el.scrollIntoView({ block: "center" });
    const rr = el ? el.getBoundingClientRect() : null;
    const pad = 6;
    const spot = rr ? `<div class="spot" style="left:${rr.left - pad}px;top:${rr.top - pad}px;width:${rr.width + pad * 2}px;height:${Math.min(rr.height, window.innerHeight * 0.6) + pad * 2}px"></div>` : `<div class="spot none"></div>`;
    layer.innerHTML = `<div class="tour">${spot}<div class="tour-card" role="dialog" aria-modal="true" aria-labelledby="tt-t">
      <div class="muted" style="font-size:12px">${t("tour.of", { a: i + 1, b: TOUR.length })}</div>
      <h3 id="tt-t">${t(`tour.${step.n}.t`)}</h3><p>${t(`tour.${step.n}.d`)}</p>
      <div class="m-actions"><button class="link" data-t="skip">${t("tour.skip")}</button><span style="flex:1"></span>
        ${i ? `<button class="btn ghost small" data-t="back">${t("tour.back")}</button>` : ""}
        <button class="btn primary small" data-t="next">${i === TOUR.length - 1 ? t("tour.done") : t("tour.next")}</button></div></div></div>`;
    const card = $(".tour-card", layer);
    const cw = Math.min(340, window.innerWidth - 24);
    card.style.width = `${cw}px`;
    if (rr) {
      let left = rr.right + 14, top = rr.top;
      if (left + cw > window.innerWidth - 12) { left = Math.max(12, Math.min(rr.left, window.innerWidth - cw - 12)); top = rr.bottom + 14; }
      if (top + card.offsetHeight > window.innerHeight - 12) top = Math.max(12, rr.top - card.offsetHeight - 14);
      card.style.left = `${left}px`; card.style.top = `${Math.max(12, top)}px`;
    } else { card.style.left = `${(window.innerWidth - cw) / 2}px`; card.style.top = "30%"; }
    $$("[data-t]", layer).forEach((b) => b.addEventListener("click", () => act(b.dataset.t)));
    $("[data-t=next]", layer).focus();
  };
  const act = (a) => {
    if (a === "skip" || (a === "next" && i === TOUR.length - 1)) return end();
    i += a === "next" ? 1 : -1; draw();
  };
  const onKey = (e) => {
    if (e.key === "Escape") { e.preventDefault(); end(); }
    if (e.key === "ArrowRight") { e.preventDefault(); act("next"); }
    if (e.key === "ArrowLeft" && i) { e.preventDefault(); act("back"); }
  };
  document.addEventListener("keydown", onKey, true);
  window.addEventListener("resize", draw);
  draw();
}

/* ------------------------------------------------------------------ */
/* Live updates                                                        */
/* ------------------------------------------------------------------ */
async function poll() {
  let p;
  try {
    p = await api("/api/pulse");
  } catch {
    state.offlineCount += 1;
    if (state.offlineCount >= 2) { const b = $("#offline"); b.textContent = t("offline"); b.hidden = false; }
    return;
  }
  if (state.offlineCount >= 2) { $("#offline").hidden = true; toast(t("online")); }
  state.offlineCount = 0;
  const prev = state.lastPulse;
  state.lastPulse = p;
  setPill("#nav-orders", p.pending_pos);
  if (state.lastPulse && $("#nav-today").textContent !== undefined) setBell((parseInt($("#nav-today").textContent, 10) || 0) + p.pending_pos);
  // Desktop pop-up for each "act now" issue that wasn't there on the last check
  if (prev) {
    const had = new Set((prev.critical || []).map((c) => c.key));
    (p.critical || []).filter((c) => !had.has(c.key)).slice(0, 3).forEach((c) => deskAlerts.show(`${t("al.actNow")}: ${c.title}`, c.text, c.link, c.key));
  }
  if (!prev || prev.fingerprint === p.fingerprint) return;
  state.searchIndex = null;
  // Only a PO number never seen before is new (an undo brings an old one back to pending)
  const seen = new Set(prev.all_pos || []);
  const fresh = (p.all_pos || []).filter((po) => !seen.has(po));
  const byAI = fresh.filter((po) => (p.requested_by[po] || "").startsWith("AI"));
  const byPerson = fresh.filter((po) => p.requested_by[po] && !byAI.includes(po) && p.requested_by[po] !== me());
  if (byAI.length || byPerson.length) {
    const msg = byAI.length ? t("toast.newPO") : t("toast.newPOby", { n: p.requested_by[byPerson[0]] });
    toast(msg, state.tab === "orders" ? null : { label: t("toast.review"), run: () => go("orders", (byAI[0] || byPerson[0])) });
    deskAlerts.show(msg, (byAI[0] || byPerson[0]), { tab: "orders", id: byAI[0] || byPerson[0] }, `po-${byAI[0] || byPerson[0]}`);
  }
  const busy = document.activeElement && ["INPUT", "TEXTAREA", "SELECT"].includes(document.activeElement.tagName);
  const draftText = $$(".comment").some((c) => c.value.trim()) || Object.keys(state.settingsDraft).length > 0;
  const overlay = $("#layer").children.length > 0;
  if (!busy && !draftText && !overlay && !["whatif", "report", "settings", "health", "promise", "accuracy", "receive", "management", "import", ...(window.NO_AUTO_RENDER || [])].includes(state.tab)) render();
}

/* ------------------------------------------------------------------ */
/* Boot                                                                */
/* ------------------------------------------------------------------ */
$$("#nav button").forEach((b) => b.addEventListener("click", () => go(b.dataset.tab)));
$("#refresh").addEventListener("click", () => { state.weather = null; state.searchIndex = null; go(state.tab, state.selected[state.tab]); toast(t("toast.refreshed")); });
$$(".seg button").forEach((b) => b.addEventListener("click", () => {
  LANG = b.dataset.lang; memory.set("omnichain-lang", LANG); applyChrome(); go(state.tab, state.selected[state.tab]);
}));
$("#theme").addEventListener("click", () => {
  const next = document.documentElement.dataset.theme === "dark" ? "light" : "dark";
  document.documentElement.dataset.theme = next; memory.set("omnichain-theme", next); applyChrome();
});
$("#search-btn").addEventListener("click", openSearch);
$("#bell").addEventListener("click", async (e) => {
  e.stopPropagation();
  const anchor = e.currentTarget;
  const d = await api("/api/overview");
  const crit = d.cards.filter((c) => c.severity === "CRITICAL" && !c.handled);
  popMenu(anchor, [
    ...crit.map((c) => ({ label: c.title, icon: "alert", run: () => (c.link ? go(c.link.tab, c.link.id) : go("today")) })),
    { label: t("bell.orders", { n: d.po_drafts_awaiting_approval }), icon: "doc", run: () => go("orders") },
    { label: t("bell.all"), icon: "home", run: () => go("today") },
    { html: `<div class="pop-sep"></div>` },
    deskAlerts.status() === "on" ? { label: t("bell.deskOn"), icon: "check", run: () => go("settings", "email") }
      : { label: t("bell.deskOff"), icon: "bell", run: async () => { const r = await deskAlerts.enable(); toast(t(r === "on" ? "al.deskOnT" : r === "blocked" ? "al.blockedH" : "al.unsupported"), null, 6000); } },
    { label: t("bell.email"), icon: "mail", run: () => go("settings", "email") },
  ]);
});
$("#avatar").addEventListener("click", (e) => {
  e.stopPropagation();
  popMenu(e.currentTarget, [
    { html: `<div style="padding:8px 10px 6px;border-bottom:1px solid var(--line);margin-bottom:4px"><b>${esc(me() || t("av.guest"))}</b><div class="muted" style="font-size:12.5px">${AUTH.user ? esc(AUTH.user.role_label) + " · " : ""}OmniChain Foods Pvt. Ltd.</div></div>` },
    ...(AUTH.user ? [
      { label: t("au.pw"), icon: "shield", run: changePassword },
      { label: t("au.out"), icon: "block", run: async () => { await fetch("/api/auth/logout", { method: "POST" }); location.reload(); } },
    ] : [{ label: t("av.name"), icon: "user", run: async () => {
      const ok = await modal({ title: t("av.name"), body: nameField(), confirm: t("st.save"), submit: async (v) => (v.who ? (memory.set("omnichain-approver", v.who), null) : t("st.nameNeeded")) });
      if (ok) applyChrome();
    } }]),
    { label: t("help.tour"), icon: "play", run: startTour },
    { label: t("help.t"), icon: "help", run: openHelp },
  ]);
});
$("#menu-btn").addEventListener("click", () => $("#nav").scrollIntoView({ behavior: "smooth" }));
$("#help-btn").addEventListener("click", openHelp);
document.addEventListener("click", (e) => {
  const term = e.target.closest(".term");
  if (term) { e.preventDefault(); e.stopPropagation(); showTip(term); return; }
  hideTip();
  const el = e.target.closest("[data-link-tab]");
  if (el && !$("#layer").contains(el)) go(el.dataset.linkTab, el.dataset.linkId);
}, true);
document.addEventListener("mouseover", (e) => { const term = e.target.closest(".term"); if (term) showTip(term); });
document.addEventListener("mouseout", (e) => { if (e.target.closest(".term")) hideTip(); });
document.addEventListener("focusin", (e) => { if (e.target.classList && e.target.classList.contains("term")) showTip(e.target); else hideTip(); });
window.addEventListener("scroll", hideTip, { passive: true });
document.addEventListener("keydown", (e) => {
  const typing = ["INPUT", "TEXTAREA", "SELECT"].includes(document.activeElement.tagName);
  if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "k") { e.preventDefault(); openSearch(); return; }
  if ($("#layer").children.length) return;
  if (!typing && e.key === "/") { e.preventDefault(); openSearch(); return; }
  if (!typing && e.key === "?") { e.preventDefault(); openHelp(); return; }
  if (e.key === "Escape") { hideTip(); closePop(); }
  // Enter / Space on clickable cards and rows
  const el = e.target.closest && e.target.closest("[data-kbd]");
  if (el && e.target === el && (e.key === "Enter" || e.key === " ")) { e.preventDefault(); el.click(); }
});
function fromHash() {
  const [tab, id] = location.hash.replace("#", "").split("/");
  go(TABS[tab] ? tab : "today", id ? decodeURIComponent(id) : undefined);
}
window.addEventListener("hashchange", fromHash);
(async () => {
  try { Object.assign(AUTH, await (await fetch("/api/auth/me")).json()); } catch { /* server down: the offline banner says so */ }
  if (document.readyState === "loading") await new Promise((r) => document.addEventListener("DOMContentLoaded", r));
  applyChrome();
  if (AUTH.public_demo) {
    const strip = document.getElementById("demo-strip");
    strip.hidden = false;
    strip.innerHTML = `${icon("help")}<span data-i18n="demo.strip">${t("demo.strip")}</span>`;
  }
  if (AUTH.enabled && !AUTH.user) { showSignIn(); return; }
  fromHash();
  poll();
  setInterval(poll, 6000);
})();
if (!navigator.webdriver) setTimeout(() => (window.firstRun ? window.firstRun() : !memory.get("omnichain-tour-done") && startTour()), 1400);
