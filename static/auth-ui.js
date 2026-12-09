"use strict";
/* Kirish (Google), foydalanuvchi tugmasi va admin panel. app.js dan keyin yuklanadi. */
let ME = null, CFG = { google_client_id: "", dev: false }, loginWait = null, gsiLoaded = false, adminTimer = null, adminData = null, QUOTA = null;

async function getJSON(path) { const r = await fetch(path); return r.json(); }
async function postJSON(path, body) {
  const r = await fetch(path, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body || {}) });
  let j = {}; try { j = await r.json(); } catch (e) {}
  if (!r.ok) { const e = new Error(j.error || L("e_gen", { code: r.status })); e.auth = j.auth; e.status = r.status; throw e; }
  return j;
}
const isAdmin = () => !!ME && (ME.role === "admin" || ME.role === "super");

/* ---------- foydalanuvchi tugmasi ---------- */
function renderUser() {
  $$(".user-slot").forEach(slot => {
    slot.replaceChildren();
    if (!ME) {
      slot.append(h("button", { class: "btn small", type: "button", onclick: () => askLogin().catch(() => {}) }, L("a_login")));
      return;
    }
    const av = ME.picture ? h("img", { class: "ava", src: ME.picture, alt: "", referrerpolicy: "no-referrer", width: 32, height: 32 })
                          : h("span", { class: "ava ph" }, (ME.name || ME.email)[0].toUpperCase());
    const menu = h("div", { class: "menu umenu hidden" },
      h("div", { class: "uinfo" }, h("b", { text: ME.name || ME.email }), h("small", { text: ME.email }), h("small", { class: "rolechip", text: L("r_" + ME.role) }),
        proLine()),
      QUOTA && QUOTA.paywall && !ME.pro ? h("button", { type: "button", onclick: () => { menu.classList.add("hidden"); showPro("pro_sub"); } }, L("pro_get")) : null,
      isAdmin() ? h("button", { type: "button", onclick: () => { menu.classList.add("hidden"); location.hash = ME.role === "super" ? "#super" : "#admin"; } }, L(ME.role === "super" ? "a_super" : "a_admin")) : null,
      h("button", { type: "button", onclick: logout }, L("a_logout")));
    const btn = h("button", { class: "icon-btn ubtn", type: "button", "aria-label": ME.email, onclick: e => { e.stopPropagation(); menu.classList.toggle("hidden"); } }, av);
    slot.append(btn, menu);
  });
}
function fmtTs(ts) { const d = new Date(ts * 1000), z = n => String(n).padStart(2, "0"); return z(d.getDate()) + "." + z(d.getMonth() + 1) + "." + d.getFullYear(); }
function money(n) { return Number(n || 0).toLocaleString("ru-RU").replace(/\u00a0/g, " "); }
function proLine() {
  if (!ME) return null;
  if (ME.role !== "user") return h("small", { class: "rolechip pro", text: L("pro_forever") });
  if (ME.pro) return h("small", { class: "rolechip pro", text: L("pro_until", { d: fmtTs(ME.pro_until) }) });
  if (QUOTA && QUOTA.paywall) return h("small", { class: "ubtn-pro", text: L("pro_used", { u: QUOTA.used, l: QUOTA.free_daily }) });
  return null;
}

/* ---------- Pro oynasi ---------- */
let proPick = false, proPoll = null;
function showPro(whyKey) {
  const q = QUOTA || {}, pend = q.pending && !proPick;
  const why = whyKey === "pro_limit" ? L("pro_limit", { n: q.free_daily || 0 }) : whyKey === "pro_zip" ? L("pro_zip") : "";
  if (whyKey !== "") $("#pro-why").dataset.k = whyKey;
  const w = whyKey === "" && $("#pro-why").dataset.k ? (($("#pro-why").dataset.k === "pro_limit") ? L("pro_limit", { n: q.free_daily || 0 }) : L("pro_zip")) : why;
  $("#pro-why").textContent = w; $("#pro-why").classList.toggle("hidden", !w);
  const box = $("#pro-prices");
  if (pend) {
    box.replaceChildren(h("div", { class: "pp wide" }, h("span", { text: L("pr_amount") }), h("b", { text: money(q.pending.amount) + " " + L("pro_sum") }),
      h("span", { text: L(q.pending.plan === "year" ? "pro_year" : "pro_month") })));
    $("#pro-note").textContent = q.pay_note || (q.pay_card ? "" : L("pro_none"));
    $("#pro-wait").textContent = L("pr_exact") + "\n" + L("pr_wait");
    const card = $("#pro-card"), apps = $("#pro-apps");
    card.classList.toggle("hidden", !q.pay_card); apps.classList.toggle("hidden", !q.pay_card);
    if (q.pay_card) {
      card.replaceChildren(h("div", {}, h("small", { text: L("pr_card") }), h("b", { text: q.pay_card })),
        h("button", { class: "btn small", type: "button", onclick: () => copyText(q.pay_card) }, L("pr_copy")));
      const APPS = [["Click", "https://click.uz/"], ["Payme", "https://payme.uz/"], ["Uzum", "https://uzumbank.uz/"]];
      apps.replaceChildren(h("p", { text: L("pr_apps") }), ...APPS.map(([n, u]) =>
        h("a", { class: "appb", href: u, target: "_blank", rel: "noopener", onclick: () => { copyText(q.pay_card, true); toast(L("pr_app_toast", { a: money(q.pending.amount) })); } }, n)));
    }
    $("#pro-other").classList.remove("hidden");
    clearInterval(proPoll);
    proPoll = setInterval(async () => { await loadMe(); if (ME && ME.pro) { closePro(); toast(L("pr_done")); } }, 15000);
  } else {
    const prices = [];
    const mk = (plan, key, price) => h("button", { class: "pp", type: "button", onclick: () => pickPlan(plan) },
      h("span", { text: L(key) }), h("b", { text: money(price) }), h("span", { text: L("pro_sum") }));
    if (q.price_month) prices.push(mk("month", "pro_month", q.price_month));
    if (q.price_year) prices.push(mk("year", "pro_year", q.price_year));
    box.replaceChildren(...prices);
    $("#pro-note").textContent = prices.length ? "" : L("pro_none");
    $("#pro-card").classList.add("hidden"); $("#pro-apps").classList.add("hidden");
    $("#pro-wait").textContent = prices.length ? L("pr_choose") : "";
    $("#pro-other").classList.add("hidden");
    clearInterval(proPoll);
  }
  const a = $("#pro-contact"), ok = pend && /^https:\/\/t\.me\//.test(q.pay_contact || "");
  a.classList.toggle("hidden", !ok);
  if (ok) { a.href = q.pay_contact; a.textContent = L("pro_contact"); }
  $("#pro").classList.remove("hidden");
}
async function copyText(t, quiet) {
  try { await navigator.clipboard.writeText(t); }
  catch (e) { const i = h("input", { value: t }); document.body.append(i); i.select(); try { document.execCommand("copy"); } catch (e2) {} i.remove(); }
  if (!quiet) toast(L("pr_copied"));
}
async function pickPlan(plan) {
  try { const j = await postJSON("/api/pay/request", { plan }); QUOTA = Object.assign({}, QUOTA, { pending: j.request }); proPick = false; showPro(""); }
  catch (e) { toast(e.message); }
}
function closePro() { $("#pro").classList.add("hidden"); clearInterval(proPoll); proPick = false; }
document.addEventListener("click", () => $$(".umenu").forEach(m => m.classList.add("hidden")));

async function loadMe() {
  try { const j = await getJSON("/api/me"); ME = j.user; QUOTA = j.quota || null; } catch (e) { ME = null; }
  renderUser();
}
async function logout() {
  try { await postJSON("/api/auth/logout"); } catch (e) {}
  ME = null; renderUser();
  if (location.hash === "#admin") location.hash = "#app";
  toast(L("a_bye"));
}

/* ---------- kirish oynasi ---------- */
function loadGsi() {
  if (gsiLoaded) return Promise.resolve();
  return new Promise((res, rej) => {
    const s = document.createElement("script");
    s.src = "https://accounts.google.com/gsi/client"; s.async = true;
    s.onload = () => { gsiLoaded = true; res(); }; s.onerror = () => rej(new Error("gsi"));
    document.head.append(s);
  });
}
function guestOK() { try { return sessionStorage.getItem("guest") === "1"; } catch (e) { return false; } }
/* Yuklashdan oldin: majburiy bo'lmasa — kirish yoki "mehmon" tanlovi (bir marta so'raladi) */
async function preAuth() {
  if (ME || CFG.require_login || guestOK()) return;
  try { await askLogin(null, true); } catch (e) { throw e; }
}
function closeLogin(ok, err) {
  $("#login").classList.add("hidden");
  const w = loginWait; loginWait = null;
  if (w) (ok ? w.res() : w.rej(err || new Error(L("a_cancel"))));
}
let tokenClient = null;
async function onGoogleToken(resp) {
  if (resp.error || !resp.access_token) { $("#login-msg").textContent = L("a_cancel"); return; }
  $("#g-btn").disabled = true;
  try {
    ME = (await postJSON("/api/auth/google_token", { access_token: resp.access_token })).user;
    renderUser(); closeLogin(true);
  } catch (e) { $("#login-msg").textContent = e.message; }
  $("#g-btn").disabled = false;
}
function initGoogle() {
  if (tokenClient || !CFG.google_client_id || !gsiLoaded) return;
  tokenClient = google.accounts.oauth2.initTokenClient({ client_id: CFG.google_client_id, scope: "openid email profile", callback: onGoogleToken,
    error_callback: () => { $("#login-msg").textContent = L("a_cancel"); } });
}
function googleClick() {
  $("#login-msg").textContent = "";
  if (!CFG.google_client_id) { $("#login-msg").textContent = L("a_nocfg"); return; }
  if (!tokenClient) { loadGsi().then(() => { initGoogle(); tokenClient.requestAccessToken({ prompt: "select_account" }); }).catch(() => { $("#login-msg").textContent = L("e_net"); }); return; }
  tokenClient.requestAccessToken({ prompt: "select_account" });
}
function askLogin(msgKey, optional) {
  if (ME) return Promise.resolve();
  if (loginWait) return loginWait.p;
  $("#login").classList.remove("hidden");
  $("#login-msg").textContent = msgKey ? L(msgKey) : "";
  $("#login-skip").classList.toggle("hidden", !optional);
  $("#login-note").textContent = optional ? L("a_opt") : "";
  $("#login-dev").classList.toggle("hidden", !CFG.dev);
  $("#g-btn").classList.toggle("hidden", !CFG.google_client_id);
  if (CFG.google_client_id) loadGsi().then(initGoogle).catch(() => {});
  else if (!CFG.dev) $("#login-msg").textContent = L("a_nocfg");
  let res, rej; const p = new Promise((a, b) => { res = a; rej = b; });
  loginWait = { p, res, rej };
  return p;
}
async function devLogin() {
  const email = $("#dev-email").value.trim();
  try { ME = (await postJSON("/api/auth/dev", { email })).user; renderUser(); closeLogin(true); }
  catch (e) { $("#login-msg").textContent = e.message; }
}

/* api() dagi 401/403 javoblarini boshqaradi; true qaytsa so'rovni qayta yuborish kerak */
async function handleAuthFail(r) {
  let j = {}; try { j = await r.clone().json(); } catch (e) {}
  if (j.auth === "login") { ME = null; renderUser(); await askLogin("a_need"); return true; }
  if (j.auth === "limit" || j.auth === "pro") { await loadMe(); showPro(j.auth === "limit" ? "pro_limit" : "pro_zip"); throw new Error(L(j.auth === "limit" ? "pro_limit" : "pro_zip", { n: (QUOTA && QUOTA.free_daily) || 0 })); }
  if (j.auth === "blocked") throw new Error(L("a_blocked"));
  if (j.auth === "pending") throw new Error(L("a_pending"));
  return false;
}

/* ---------- ping (faollik) ---------- */
function startPing() {
  setInterval(() => { if (ME && !document.hidden) fetch("/api/ping", { method: "POST", headers: { "Content-Type": "application/json" }, body: "{}" }).catch(() => {}); }, 60000);
}

/* ---------- admin panel ---------- */
function ago(ts) {
  if (!ts) return "—";
  const s = Math.floor(Date.now() / 1000) - ts;
  if (s < 120) return L("ad_now");
  if (s < 3600) return L("ad_ago_m", { n: Math.floor(s / 60) });
  if (s < 86400) return L("ad_ago_h", { n: Math.floor(s / 3600) });
  return L("ad_ago_d", { n: Math.floor(s / 86400) });
}
async function adminAct(email, action) {
  if (action === "delete" && !confirm(L("ad_confirm_del", { e: email }))) return;
  try { adminData = await postJSON("/api/admin/set", { email, action }); drawAdmin(); } catch (e) { toast(e.message); }
}
function drawAdmin() {
  const d = adminData; if (!d) return;
  const S = d.stats, me = ME ? ME.email : "", sup = d.viewer === "super" && location.hash === "#super";
  $(".ad-h").textContent = L(sup ? "a_super" : "a_admin");
  $("#ad-tools").classList.toggle("hidden", !sup);
  const stat = (k, v, cls) => h("div", { class: "ad-stat " + (cls || "") }, h("b", { text: String(v) }), h("span", { text: L(k) }));
  $("#ad-stats").replaceChildren(stat("ad_total", S.total), stat("ad_active", S.active, "live"), stat("ad_today", S.today),
    stat("ad_dl", S.downloads), stat("ad_guests", S.guests), stat("ad_pending", S.pending, S.pending ? "warnc" : ""), stat("ad_blocked", S.blocked),
    ...(sup && (d.requests || []).length ? [stat("ad_preq", d.requests.length, "warnc")] : []),
    ...(sup ? [stat("ad_pro_now", d.revenue.pro_now, "live"), stat("ad_rev30", money(d.revenue.paid_30d)), stat("ad_revtot", money(d.revenue.paid_total))] : []));
  drawBilling(d, sup); drawRequests(d, sup); drawSms(d, sup);
  $("#ad-appr").checked = d.settings.require_approval;
  $("#ad-req").checked = d.settings.require_login;
  $("#ad-addbox").classList.toggle("hidden", !sup);
  const rows = d.users.map(u => {
    const btns = [];
    const isSuper = u.role === "super";
    if (!isSuper && !(u.role === "admin" && ME.role !== "super")) {
      if (!u.approved) btns.push(h("button", { class: "btn small", onclick: () => adminAct(u.email, "approve") }, L("ad_approve")));
      btns.push(h("button", { class: "btn small" + (u.blocked ? "" : " dangerous"), onclick: () => adminAct(u.email, u.blocked ? "unblock" : "block") }, L(u.blocked ? "ad_unblock" : "ad_block")));
      if (sup && u.role === "user") btns.push(h("button", { class: "btn small", onclick: () => grantPro(u.email) }, L("ad_grant")));
      if (sup) btns.push(h("button", { class: "btn small", onclick: () => adminAct(u.email, u.role === "admin" ? "remove_admin" : "make_admin") }, L(u.role === "admin" ? "ad_rmadm" : "ad_mkadm")));
      if (sup) btns.push(h("button", { class: "btn small dangerous", onclick: () => adminAct(u.email, "delete") }, L("ad_del")));
    }
    const av = u.picture ? h("img", { class: "ava", src: u.picture, alt: "", referrerpolicy: "no-referrer", width: 32, height: 32 }) : h("span", { class: "ava ph" }, (u.name || u.email)[0].toUpperCase());
    return h("div", { class: "urow" + (u.blocked ? " blk" : "") },
      h("div", { class: "who" }, av, h("div", {}, h("b", { text: u.name || u.email }), h("small", { text: u.email + (u.email === me ? " ·" : "") }))),
      h("div", { class: "meta" },
        h("span", { class: "dot2" + (u.active ? " on" : "") }), h("span", { text: ago(u.last_seen) }),
        h("span", { class: "rolechip", text: L("r_" + u.role) }),
        u.role === "user" && u.pro ? h("span", { class: "rolechip pro", title: fmtTs(u.pro_until), text: "Pro · " + fmtTs(u.pro_until) }) : null,
        !u.approved ? h("span", { class: "rolechip warn", text: L("ad_pending") }) : null,
        u.blocked ? h("span", { class: "rolechip bad", text: L("ad_blocked") }) : null,
        h("span", { class: "num", title: L("ad_logins"), text: "⇥ " + u.logins }), h("span", { class: "num", title: L("ad_dl"), text: "⬇ " + u.downloads })),
      h("div", { class: "acts" }, btns));
  });
  $("#ad-list").replaceChildren(...(rows.length ? rows : [h("p", { class: "hint", text: L("ad_empty") })]));
}
function drawSms(d, sup) {
  const box = $("#ad-sms"); box.classList.toggle("hidden", !sup || !d.sms);
  if (!sup || !d.sms) return;
  if (box.contains(document.activeElement) && document.activeElement.tagName === "INPUT") return;   // nusxalash paytida qayta chizmaslik
  const url = location.origin + "/api/pay/sms?key=" + d.sms.key;
  const inp = h("input", { type: "text", readonly: "", value: url, "aria-label": L("sms_url") });
  inp.addEventListener("focus", () => inp.select());
  const rows = (d.sms.log || []).map(x => h("div", { class: "srow" },
    h("span", { text: ago(x.created) }), h("span", { class: "st " + x.status, text: L("sms_" + x.status) + (x.email ? " · " + x.email : "") }),
    h("span", { text: x.sender || "" }), h("span", { class: "tx", text: x.text })));
  box.replaceChildren(h("h3", { text: L("sms_title") }), h("p", { class: "hint", text: L("sms_hint") }),
    h("div", { class: "smsurl" }, inp,
      h("button", { class: "btn small", type: "button", onclick: async () => { try { await navigator.clipboard.writeText(url); } catch (e) { inp.select(); document.execCommand("copy"); } toast(L("sms_copied")); } }, L("sms_copy")),
      h("button", { class: "btn small dangerous", type: "button", onclick: async () => { if (!confirm(L("sms_reset_q"))) return; try { adminData = await postJSON("/api/admin/settings", { sms_reset: true }); drawAdmin(); } catch (e) { toast(e.message); } } }, L("sms_reset"))),
    h("h3", { text: L("sms_log") }), ...(rows.length ? rows : [h("p", { class: "hint", text: L("sms_none") })]));
}
function drawRequests(d, sup) {
  const box = $("#ad-rq"), list = sup ? (d.requests || []) : [];
  box.classList.toggle("hidden", !list.length);
  if (!list.length) return;
  box.replaceChildren(h("h3", { text: L("rq_title") + " · " + list.length }), ...list.map(r => h("div", { class: "rrow" },
    h("span", { class: "amt", text: money(r.amount) }),
    h("div", { class: "who2" }, h("b", { text: r.name || r.email }), h("small", { text: r.email + " · " + L(r.plan === "year" ? "pro_year" : "pro_month") + " · " + ago(r.created) })),
    h("div", { class: "acts" },
      h("button", { class: "btn small", type: "button", onclick: () => reqAct(r, "approve") }, L("rq_ok")),
      h("button", { class: "btn small dangerous", type: "button", onclick: () => reqAct(r, "reject") }, L("rq_no"))))));
}
async function reqAct(r, action) {
  if (action === "approve" && !confirm(L("rq_confirm", { a: money(r.amount), e: r.email }))) return;
  try { adminData = await postJSON("/api/admin/req", { id: r.id, action }); drawAdmin(); } catch (e) { toast(e.message); }
}
async function grantPro(email) {
  const dd = prompt(L("ad_grant_days"), "30"); if (dd === null) return;
  const days = parseInt(dd, 10); if (isNaN(days) || days < 0) return;
  let amount = 0;
  if (days > 0) { const a = prompt(L("ad_grant_sum"), String(days >= 300 ? ((adminData.billing || {}).price_year || 0) : ((adminData.billing || {}).price_month || 0))); if (a === null) return; amount = parseInt(a.replace(/\D/g, ""), 10) || 0; }
  try { adminData = await postJSON("/api/admin/grant", { email, days, amount }); drawAdmin(); } catch (e) { toast(e.message); }
}
function drawBilling(d, sup) {
  $("#ad-bill").classList.toggle("hidden", !sup);
  $("#ad-pay").classList.toggle("hidden", !sup);
  if (!sup) return;
  const b = d.billing, act = document.activeElement, editing = $("#ad-bill").contains(act);
  if (!editing) {
    $("#bl-paywall").checked = b.paywall; $("#bl-zip").checked = b.zip_pro; $("#bl-free").value = b.free_daily;
    $("#bl-card").value = b.pay_card || ""; $("#bl-pm").value = b.price_month; $("#bl-py").value = b.price_year; $("#bl-contact").value = b.pay_contact; $("#bl-note").value = b.pay_note;
  }
  const rows = (d.payments || []).map(p => h("div", { class: "prow" },
    h("b", { text: fmtTs(p.created) }), h("span", { text: p.email }),
    h("span", { text: p.status === "paid" ? "+" + p.days + " · " + money(p.amount) + " " + L("pro_sum") : L("pay_revoked") }),
    h("small", { text: p.note || "" })));
  $("#ad-pay").replaceChildren(h("h3", { text: L("pay_hist") }), ...(rows.length ? rows : [h("p", { class: "hint", text: L("pay_none") })]));
}
async function saveBilling() {
  const n = id => parseInt($(id).value, 10) || 0;
  try {
    adminData = await postJSON("/api/admin/settings", { paywall: $("#bl-paywall").checked, zip_pro: $("#bl-zip").checked, free_daily: n("#bl-free"),
      price_month: n("#bl-pm"), price_year: n("#bl-py"), pay_card: $("#bl-card").value, pay_contact: $("#bl-contact").value.trim(), pay_note: $("#bl-note").value });
    $("#bl-note").blur(); drawAdmin(); toast(L("bill_saved"));
  } catch (e) { toast(e.message); }
}
async function refreshAdmin() {
  try { adminData = await getJSON("/api/admin/users"); if (adminData.error) throw new Error(adminData.error); drawAdmin(); }
  catch (e) { toast(L("ad_forbidden")); location.hash = "#app"; }
}
let authReady = false;
async function showAdmin(on) {
  clearInterval(adminTimer);
  if (!on || !authReady) return;
  if (ME && !(location.hash === "#super" ? ME.role === "super" : isAdmin())) await loadMe();   // rol o'zgargan bo'lishi mumkin
  const need = location.hash === "#super" ? "super" : "admin";
  const allowed = () => ME && (need === "super" ? ME.role === "super" : isAdmin());
  if (!allowed()) {
    if (ME) { toast(L("ad_forbidden")); location.hash = "#app"; return; }
    askLogin("a_need").then(() => { if (allowed()) showAdmin(true); else { toast(L("ad_forbidden")); location.hash = "#app"; } })
      .catch(() => { location.hash = "#app"; });
    return;
  }
  refreshAdmin(); adminTimer = setInterval(refreshAdmin, 15000);
}

function authLang() { renderUser(); if (!$('#pro').classList.contains('hidden')) showPro(''); if (adminData) drawAdmin(); }
async function authInit() {
  try { CFG = await getJSON("/api/config"); } catch (e) {}
  $("#login-close").addEventListener("click", () => closeLogin(false));
  $("#login").addEventListener("click", e => { if (e.target.id === "login") closeLogin(false); });
  $("#dev-go").addEventListener("click", devLogin);
  $("#login-skip").addEventListener("click", () => { try { sessionStorage.setItem("guest", "1"); } catch (e) {} closeLogin(true); });
  $("#g-btn").addEventListener("click", googleClick);
  if (CFG.google_client_id) loadGsi().then(initGoogle).catch(() => {});
  $("#pro-close").addEventListener("click", closePro);
  $("#pro-other").addEventListener("click", () => { proPick = true; showPro(""); });
  $("#pro").addEventListener("click", e => { if (e.target.id === "pro") closePro(); });
  $("#bl-save").addEventListener("click", saveBilling);
  $("#ad-back").addEventListener("click", () => { location.hash = "#app"; });
  $("#ad-appr").addEventListener("change", async e => {
    try { adminData = await postJSON("/api/admin/settings", { require_approval: e.target.checked }); drawAdmin(); } catch (er) { toast(er.message); }
  });
  $("#ad-req").addEventListener("change", async e => {
    try { adminData = await postJSON("/api/admin/settings", { require_login: e.target.checked }); CFG.require_login = e.target.checked; drawAdmin(); } catch (er) { toast(er.message); }
  });
  $("#ad-add").addEventListener("click", async () => {
    const v = $("#ad-email").value.trim(); if (!v) return;
    try { adminData = await postJSON("/api/admin/add_admin", { email: v }); $("#ad-email").value = ""; drawAdmin(); } catch (er) { toast(er.message); }
  });
  await loadMe(); authReady = true; startPing(); route();
}
