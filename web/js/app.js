// chouflyAd – UI (plain JavaScript, no build step). Texts live in i18n.js.
const $ = (s, el = document) => el.querySelector(s);
const $$ = (s, el = document) => [...el.querySelectorAll(s)];
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));

let CFG = {}, ME = null, P = null, draft = null, dirty = false, timer = null, step = 0;
let recorder = null, recLine = null, recStart = 0, recTick = null;

const STEP_KEYS = ["product", "script", "voice", "actor", "place", "scenes", "video"];
const STEP_TINT = ["sand", "lavender", "peach", "mint", "sky", "lavender", "rose"];
const LAST_STEP = STEP_KEYS.length - 1;
// ------------------------------------------------------------------ helpers
function toast(msg, bad = false) {
  const el = document.createElement("div");
  el.className = "toast" + (bad ? " bad" : "");
  el.textContent = msg;
  $("#toasts").append(el);
  setTimeout(() => el.remove(), bad ? 6500 : 2800);
}
// Calls the API. On failure: shows the server's error as a clear sentence and throws it (err.code).
async function api(path, opts = {}) {
  let r;
  try { r = await fetch(path, opts); } catch (_) {   // offline, server stopped…
    toast(t("err_offline"), true);
    throw Object.assign(new Error("offline"), { code: "offline" });
  }
  if (r.status === 401) { location.href = "/login"; throw Object.assign(new Error("not_logged_in"), { code: "not_logged_in" }); }
  if (!r.ok) {
    let e = { code: r.status >= 500 ? "unexpected" : "request_failed" };
    try { const b = await r.json(); if (b.detail) e = { code: b.detail, params: b.params, ref: b.ref }; } catch (_) {}
    toast(errText(e), true);
    throw Object.assign(new Error(e.code), e);
  }
  return r.json();
}
const post = (path) => api(path, { method: "POST" });
const del = (path) => api(path, { method: "DELETE" });
const putJSON = (path, body) => api(path, { method: "PUT", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
const fileOf = (pid, rel) => (rel ? `/files/${pid}/${rel}` : "");
const file = (rel) => fileOf(P.id, rel);
const quiet = (fn) => (...a) => fn(...a).catch(() => {});
const tnd = (usd) => (usd * (CFG.usd_to_tnd || 3)).toFixed(2);
// --- credits: what the person spends (our provider cost stays on the admin page)
const cr = (n) => t(n === 1 ? "credit_one" : "credits_n", { n });
const PRICE = () => (CFG.credits && CFG.credits.price) || {};
// same rule as the server: per started 10 seconds of recording, at least the price of one
const voicePrice = (secs) => Math.max(PRICE().voice_line || 1, Math.ceil((secs || 0) / 10) * (PRICE().voice_line || 1));
// The same rule as the server (services/credits.py): talking clips by the second, product shots 5 or 10 s.
const quality = () => (P && (P.quality === "standard" || P.quality === "hd") ? P.quality : CFG.quality || "hd");
function clipPrice(j) {
  const s = P.script.scenes[j], line = s.line !== null ? P.script.lines[s.line] : null;
  const q = quality(), c = CFG.credits || {}, p = (c.clip && c.clip[q]) || PRICE();
  if (s.type === "talking") {   // same rule as the server: a short line is billed as the model's minimum
    const secs = Math.max((line && line.duration) || 3, (c.talking_min && c.talking_min[q]) || c.talking_min_secs || 0);
    return Math.max(p.talking_per_sec, Math.ceil(secs * p.talking_per_sec));
  }
  const need = line && line.converted ? line.duration : s.duration;
  return need > 7.0 ? p.broll_10 : p.broll_5;
}
// Settings › Usage: loaded when the page opens, and again when a step finishes while it is open.
let USAGE = null;
async function loadUsage() {
  try { USAGE = await api("/api/account/usage"); } catch (_) { return; }
  if ($("#main").className === "settings") renderSettings();
}
// Only what needs attention gets a label: working, or failed. Something done shows itself (the picture, the
// clip, the player), so it carries no "Ready" label.
const badge = (s) => s === "running" ? `<span class="badge running">${t("working")}</span>` :
  s === "error" ? `<span class="badge error">${t("failed")}</span>` : "";
const ICO = (d) => `<svg viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${d}</svg>`;
const ICON_MIC = ICO('<rect x="9" y="3" width="6" height="11" rx="3"/><path d="M5.5 11a6.5 6.5 0 0 0 13 0M12 17.5V21"/>');
const ICON_TAG = ICO('<path d="M3.5 12.2V4.5a1 1 0 0 1 1-1h7.7l8.3 8.3a1.5 1.5 0 0 1 0 2.1l-6.2 6.2a1.5 1.5 0 0 1-2.1 0z"/><circle cx="8" cy="8" r="1.4"/>');
const ICON_TEXT = ICO('<path d="M5 6V4.5h14V6M12 4.5v15M9 19.5h6"/>');
const ICON_FILM = ICO('<rect x="3.5" y="5" width="17" height="14" rx="2"/><path d="M8 5v14M16 5v14M3.5 9.5H8M3.5 14.5H8M16 9.5h4.5M16 14.5h4.5"/>');
const ICON_USER = ICO('<circle cx="12" cy="8.5" r="3.5"/><path d="M5 20c1-3.6 3.8-5.5 7-5.5s6 1.9 7 5.5"/>');
const ICON_PIN = ICO('<path d="M12 21s-6.5-6-6.5-11a6.5 6.5 0 0 1 13 0c0 5-6.5 11-6.5 11z"/><circle cx="12" cy="10" r="2.3"/>');
const ICON_NOTE = ICO('<path d="M9 18V5.5l10-2V16"/><circle cx="6.5" cy="18" r="2.5"/><circle cx="16.5" cy="16" r="2.5"/>');
const ICON_UPLOAD = ICO('<path d="M12 15V4M7.5 8.5L12 4l4.5 4.5"/><path d="M4.5 15v3.5a1.5 1.5 0 0 0 1.5 1.5h12a1.5 1.5 0 0 0 1.5-1.5V15"/>');
const ICON_REDO = ICO('<path d="M19.5 12a7.5 7.5 0 1 1-2.2-5.3"/><path d="M19.5 4.5v4h-4"/>');
const ICON_PLAY = `<svg viewBox="0 0 24 24" width="12" height="12" aria-hidden="true"><path d="M8 5.5v13l10.5-6.5z" fill="currentColor"/></svg>`;
const CHECK_SM = `<svg viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M5 12.5l4.5 4.5L19 7.5"/></svg>`;

function confirmBox(title, text, okLabel) {
  return new Promise((resolve) => {
    const d = $("#confirmDlg");
    $("#confirmTitle").textContent = title;
    $("#confirmText").textContent = text;
    $("#confirmOk").textContent = okLabel || t("delete");
    $("#confirmCancel").textContent = t("cancel");
    d.returnValue = "";
    d.onclose = () => resolve(d.returnValue === "ok");
    d.showModal();
  });
}

// ------------------------------------------------------------------ language
function onLangChange() {
  if (P) { $("#main").dataset.pid = ""; $("#barMid").innerHTML = ""; $("#barMid").classList.remove("with-ad"); }
  applyLayout(); drawSide(); syncLangPick();
  route(true);
}

// ------------------------------------------------------------------ account menu
async function loadUser() {
  const me = ME = await api("/api/auth/me");
  const label = me.name || me.email.split("@")[0];
  $("#userName").textContent = label;
  $("#avatar").textContent = label.trim()[0]?.toUpperCase() || "?";
  $("#userEmail").textContent = me.email;
  $("#openAdmin").classList.toggle("hidden", !me.is_admin);
  const btn = $("#userBtn"), menu = $("#userMenu");
  const close = () => { menu.classList.add("hidden"); btn.setAttribute("aria-expanded", "false"); };
  btn.onclick = (e) => { e.stopPropagation(); const open = !menu.classList.toggle("hidden"); btn.setAttribute("aria-expanded", String(open)); };
  document.addEventListener("click", (e) => { if (!e.target.closest("#user")) close(); });
  document.addEventListener("keydown", (e) => { if (e.key === "Escape") close(); });
  $("#logout").onclick = logout;
  $("#openSettings").onclick = () => close();
  $("#openHelp").onclick = () => { close(); closeSide(); $("#helpDlg").showModal(); };
  $$("[data-pick-lang]", menu).forEach((b) => (b.onclick = (e) => { e.stopPropagation(); changeLang(b.dataset.pickLang); }));
  syncLangPick();
}

async function logout() { await fetch("/api/auth/logout", { method: "POST" }); location.href = "/"; }

// ------------------------------------------------------------------ layout: Cool (top bar) or Pro (left sidebar)
// The choice is kept in this browser. The language and account buttons move between
// the top bar (Cool) and the bottom of the sidebar (Pro).
const store = { get: (k) => { try { return localStorage.getItem(k); } catch (_) { return null; } },
                set: (k, v) => { try { localStorage.setItem(k, v); } catch (_) {} } };
const LAYOUT = "pro";                     // one layout: the menu on the left
let SIDE_LIST = [];
const NARROW = matchMedia("(max-width: 900px)");

function applyLayout() {
  const pro = LAYOUT === "pro";
  document.body.classList.toggle("pro", pro);
  document.body.classList.toggle("cool", !pro);
  // folding is for wide screens; on a phone the sidebar is a drawer
  document.body.classList.toggle("folded", pro && store.get("side_folded") === "1" && !NARROW.matches);
  (pro ? $("#sideSlot") : $(".bar-end")).append($("#user"));
  $$("[data-layout]").forEach((b) => b.setAttribute("aria-checked", String(b.dataset.layout === LAYOUT)));
  const folded = document.body.classList.contains("folded");
  $("#sideFold").setAttribute("aria-label", t(folded ? "unfold_menu" : "fold_menu"));
  closeSide();
}

function setupLayout() {
  $("#sideFold").onclick = () => {
    store.set("side_folded", document.body.classList.contains("folded") ? "0" : "1"); applyLayout();
  };
  $("#sideLogo").onclick = (e) => { e.preventDefault(); goHome(); };
  $("#navAds").onclick = (e) => { e.preventDefault(); goHome(); };
  $("#sideNew").onclick = quiet(newAd);
  // phones: the sidebar slides in over the page
  $("#menuBtn").onclick = () => document.body.classList.add("side-open");
  $("#sideScrim").onclick = closeSide;
  $("#side").addEventListener("click", (e) => { if (e.target.closest("a[href^='#']")) closeSide(); });
  document.addEventListener("keydown", (e) => { if (e.key === "Escape") closeSide(); });
  NARROW.addEventListener("change", applyLayout);
  applyLayout();
}
// Marks the current language in every FR / EN / ع picker (account menu, settings page).
function syncLangPick() { $$("[data-pick-lang]").forEach((b) => b.setAttribute("aria-checked", String(b.dataset.pickLang === LANG))); }
function closeSide() { document.body.classList.remove("side-open"); }

// The sidebar's list of ads: a count, and the five most recent with a status dot.
async function refreshSide(list) {
  if (!list) { try { list = await api("/api/projects"); } catch (_) { return; } }
  SIDE_LIST = list; drawSide();
}
function drawSide() {
  const cur = P ? P.id : null;
  $("#adCount").textContent = SIDE_LIST.length || "";
  const where = location.hash.slice(1);
  $("#navAds").classList.toggle("on", !where);
  [["actors", "#navActors"], ["places", "#navPlaces"], ["brands", "#navBrands"]].forEach(([k, el]) => $(el) && $(el).classList.toggle("on", where.split("/")[0] === k));
  const recent = [...SIDE_LIST].sort((a, b) => b.created - a.created).slice(0, 5);
  $("#recent").innerHTML = recent.map((a) => {
    const on = a.id === cur;
    const pic = a.photo ? `<img src="${fileOf(a.id, a.photo)}" alt="" loading="lazy">` : `<span>${esc((a.name.trim()[0] || "?").toUpperCase())}</span>`;
    return `<a href="#${a.id}" class="side-ad${on ? " on" : ""}"${on ? ' aria-current="page"' : ""} title="${esc(a.name)} · ${t("st_" + a.status)}">
      <span class="side-pic">${pic}<i class="sdot s-${a.status}" aria-hidden="true"></i></span>
      <span class="lbl">${esc(a.name)}</span><span class="sr">${t("st_" + a.status)}</span></a>`;
  }).join("");
  $(".side-sec").classList.toggle("hidden", !recent.length);
}

// ------------------------------------------------------------------ consent and account
// Accounts created before the terms existed (or by an admin) accept them once here.
function askTerms() {
  if (ME.terms_accepted) return Promise.resolve();
  return new Promise((resolve) => {
    const d = $("#termsDlg");
    $("#termsLogout").onclick = logout;
    d.oncancel = (e) => e.preventDefault();           // Escape doesn't skip it
    d.onclose = async () => {
      if (d.returnValue !== "ok") { d.showModal(); return; }
      ME = await api("/api/account/consent", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ kind: "terms" }) });
      resolve();
    };
    d.returnValue = ""; d.showModal();
  });
}

// Asked once, before the first recording or audio upload.
function ensureVoiceConsent() {
  if (ME.voice_consent) return Promise.resolve(true);
  return new Promise((resolve) => {
    const d = $("#voiceDlg"), box = $("#voiceCheck");
    box.checked = false; $("#voiceOk").disabled = true;
    box.onchange = () => { $("#voiceOk").disabled = !box.checked; };
    d.onclose = async () => {
      if (d.returnValue !== "ok" || !box.checked) return resolve(false);
      try {
        ME = await api("/api/account/consent", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ kind: "voice" }) });
        resolve(true);
      } catch (_) { resolve(false); }
    };
    d.returnValue = ""; d.showModal();
  });
}

// ------------------------------------------------------------------ settings: appearance and account
const LOCALE = () => ({ ar: "ar-TN", en: "en-GB", fr: "fr-FR" })[LANG];

function renderSettings() {
  $("#barMid").innerHTML = ""; $("#barMid").classList.remove("with-ad");
  const m = $("#main");
  m.className = "settings"; m.dataset.pid = "";
  const row = (title, sub, right) => `<div class="set-row"><div class="set-label"><h3>${title}</h3>${sub ? `<p>${sub}</p>` : ""}</div><div class="set-ctl">${right}</div></div>`;
  const C = USAGE || { balance: 0, held: 0, ads_left: 0, grants: [], used_month: 0, used_total: 0, per_ad: [] };
  const until = (ts) => new Date(ts * 1000).toLocaleDateString(LOCALE());
  const live = C.grants.filter((g) => !g.expired && g.left > 0);
  const expiry = live.length ? Math.min(...live.map((g) => g.expires_at)) : 0;   // the first credits to expire
  const trialLeft = live.some((g) => g.pack === "essai");
  // the plan shown: the latest pack bought or given, else the trial
  const plan = live.filter((g) => g.pack !== "essai").sort((a, b) => b.created_at - a.created_at)[0] || live[0];
  const D = window.DISPLAY ? DISPLAY.get() : { theme: "light", size: "m", motion: "on" };
  m.innerHTML = `
    <h1 class="set-title">${t("settings")}</h1>
    <section class="set-sec" id="credBox" aria-labelledby="secUse">
      <h2 id="secUse">${t("usage_title")}</h2>
      ${row(t("credits_balance"), trialLeft ? t("trial_mark") : "",
        `<div class="cred-wrap"><span class="cred-big">${cr(C.balance)}</span><span class="set-val">${t("ads_left", { n: C.ads_left })}</span></div>`)}
      ${row(t("your_plan"), expiry ? t("valid_until", { d: until(expiry) }) : "",
        `<div class="cred-wrap"><span class="plan-name">${plan ? t("pack_" + plan.pack) : "—"}</span><a class="link" href="/#pricing">${t("see_plans")}</a></div>`)}
      ${row(t("used_month"), C.held ? t("credits_held", { n: C.held }) : "", `<span class="set-val">${cr(C.used_month)}</span>`)}
      ${row(t("used_per_ad"), t("credits_refund_note"), C.per_ad.length ? `<table class="price-list">${C.per_ad.map((a) => `<tr>
          <td>${a.deleted ? `<span class="muted">${t("deleted_ad")}</span>` : `<a href="#${a.ad_id}" class="ad-link">${esc(a.name)}</a>`}</td><td>${cr(a.credits)}</td></tr>`).join("")}</table>`
        : `<span class="set-val">${t("no_usage")}</span>`)}
    </section>
    <section class="set-sec" aria-labelledby="secLook">
      <h2 id="secLook">${t("appearance")}</h2>
      ${row(t("language"), t("language_sub"), `<div class="seg big" role="radiogroup" aria-label="${t("language")}">${LANGS.map((l) =>
        `<button type="button" role="radio" data-pick-lang="${l.code}" lang="${l.code}" aria-checked="${LANG === l.code}">${l.name}</button>`).join("")}</div>`)}
      ${row(t("disp_size"), t("disp_size_sub"), `<div class="seg big" role="radiogroup" aria-label="${t("disp_size")}">${["m", "l", "xl"].map((v) => `<button type="button" role="radio" data-disp="size" data-v="${v}" aria-checked="${D.size === v}">${t("disp_size_" + v)}</button>`).join("")}</div>`)}
      ${row(t("undo_title"), t("undo_sub"), `<div class="seg big" role="radiogroup" aria-label="${t("undo_title")}">${[0, 3, 5, 10].map((v) => `<button type="button" role="radio" data-undo="${v}" aria-checked="${undoSecs() === v}">${v ? t("undo_secs", { n: v }) : t("undo_off")}</button>`).join("")}</div>`)}
      ${row(t("disp_motion"), t("disp_motion_sub"), `<input type="checkbox" class="sw" role="switch" id="dispMotion" ${D.motion === "off" ? "checked" : ""} aria-label="${t("disp_motion")}">`)}
    </section>
    <section class="set-sec" aria-labelledby="secAcc">
      <h2 id="secAcc">${t("account")}</h2>
      ${ME.name ? row(t("f_name"), "", `<span class="set-val">${esc(ME.name)}</span>`) : ""}
      ${row(t("f_email"), "", `<span class="set-val" dir="ltr">${esc(ME.email)}</span>`)}
      ${row(t("member_since"), "", `<span class="set-val">${new Date(ME.created_at * 1000).toLocaleDateString(LOCALE())}</span>`)}
      ${row(t("export_title"), t("export_sub"), `<a class="pill ghost sm" href="/api/account/export" download>${t("export_btn")}</a>`)}
      ${row(t("documents"), "", `<span class="set-val"><a href="/privacy" target="_blank">${t("privacy_link")}</a><br><a href="/terms" target="_blank">${t("terms_link")}</a></span>`)}
    </section>
    <section class="set-sec danger-sec" aria-labelledby="secDel">
      <h2 id="secDel">${t("delete_title")}</h2>
      <p class="set-note">${t("delete_sub")}</p>
      <div class="del-form">
        <label><span>${t("delete_pw")}</span><input type="password" id="delPw" autocomplete="current-password" dir="ltr"></label>
        <button type="button" class="pill danger" id="delAccount">${t("delete_btn")}</button>
      </div>
      <p class="form-err hidden" id="delErr" role="alert"></p>
    </section>`;

  $$("[data-pick-lang]", m).forEach((b) => (b.onclick = () => changeLang(b.dataset.pickLang)));
  $$("[data-undo]", m).forEach((b) => (b.onclick = () => {
    try { localStorage.setItem("undo_secs", b.dataset.undo); } catch (_) {}
    $$("[data-undo]", m).forEach((x) => x.setAttribute("aria-checked", String(x === b))); toast(t("saved"));
  }));
  $$("[data-disp]", m).forEach((b) => (b.onclick = () => {
    if (!window.DISPLAY) return;
    DISPLAY.set(b.dataset.disp, b.dataset.v);
    $$(`[data-disp="${b.dataset.disp}"]`, m).forEach((x) => x.setAttribute("aria-checked", String(x === b)));
  }));
  $("#dispMotion").onchange = (e) => window.DISPLAY && DISPLAY.set("motion", e.target.checked ? "off" : "on");
  $("#delAccount").onclick = async () => {
    const err = (code, extra = {}) => { $("#delErr").textContent = errText({ code, ...extra }); $("#delErr").classList.remove("hidden"); };
    if (!$("#delPw").value) return err("bad_password");
    $("#delAccount").disabled = true;
    try {
      const r = await fetch("/api/account", { method: "DELETE", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ password: $("#delPw").value }) });
      if (r.ok) { location.href = "/"; return; }
      let b = {}; try { b = await r.json(); } catch (_) {}
      err(b.detail || "generic", { params: b.params, ref: b.ref });
    } finally { $("#delAccount").disabled = false; }
  };
}

// ------------------------------------------------------------------ routing
// #            -> home (list of ads)
// #settings    -> settings (appearance and account)
// #<id>/<n>    -> ad <id>, step n (1-6)
function route(keep = false) {
  if (!ME || !CFG.credits) return;        // still starting: boot() calls route() once the user is loaded
  const [id, n] = location.hash.slice(1).split("/");
  if (!id) { P = null; clearTimeout(timer); drawSide(); renderHome(); return; }
  if (id === "settings") { if (recorder) recorder.stop(); P = null; clearTimeout(timer); drawSide(); renderSettings(); loadUsage(); return; }
  if (LIBS.includes(id)) { if (recorder) recorder.stop(); P = null; clearTimeout(timer); drawSide(); renderLibrary(id, n); return; }
  if (P && P.id === id) {
    if (keep) { renderAd(); return; }
    const want = n ? +n - 1 : step;
    if (want !== step && reachable(want)) { step = want; renderAd(); return; }
    if (want === step) { renderAd(); return; }
  }
  quiet(openAd)(id, n ? +n - 1 : null);
}
window.addEventListener("hashchange", () => route());
$("#logo").onclick = (e) => { e.preventDefault(); goHome(); };
function goHome() { stopPlay(); if (recorder) recorder.stop(); location.hash = ""; }
function goStep(i) { stopPlay(); location.hash = `${P.id}/${i + 1}`; }

async function boot() {
  initLang(onLangChange);
  setupLayout();
  await loadUser();
  await askTerms();
  CFG = await api("/api/config");
  route();
}

// ------------------------------------------------------------------ the picture viewer
// A picture full screen at its own quality (never cropped), its details and actions on the left,
// ← → (or the arrow keys) between pictures. items: [{src, title, lines: [..], actions: [{label, dark, run}]}]
let VW = { items: [], at: 0 };
function openViewer(items, at = 0) {
  VW = { items, at };
  const d = $("#viewer");
  const draw = () => {
    const it = VW.items[VW.at];
    // a video plays big, with its sound; a picture shows as it is
    const vid = $("#vwVid"), img = $("#vwImg");
    vid.hidden = !it.video; img.hidden = !!it.video;
    if (it.video) { if (vid.getAttribute("src") !== it.video) vid.src = it.video; vid.muted = false; vid.play().catch(() => {}); }
    else { vid.pause(); vid.removeAttribute("src"); img.src = it.src; img.alt = it.title || ""; }
    $("#vwInfo").innerHTML = it.edit ? `<h2 id="vwTitle" class="sr-only">${esc(it.title || "")}</h2>
        <label class="vw-field">${t("cast_name")}<input id="vwName" maxlength="80" value="${esc(it.edit.name || "")}" placeholder="${esc(it.title || "")}"></label>
        ${(it.lines || []).filter(Boolean).map((l) => `<p>${esc(l)}</p>`).join("")}
        <button class="pill dark sm" id="vwSave">${t("libp_save")}</button>`
      : `<h2 id="vwTitle">${esc(it.title || "")}</h2>${(it.lines || []).filter(Boolean).map((l) => `<p>${esc(l)}</p>`).join("")}`;
    if (it.edit) $("#vwSave").onclick = quiet(async () => {
      await it.edit.save($("#vwName").value.trim());
      toast(t("saved")); d.close();
    });
    $("#vwActions").innerHTML = (it.actions || []).map((a, k) => `<button class="pill ${a.dark ? "dark" : "ghost"}" data-vw="${k}">${a.label}</button>`).join("");
    $$("[data-vw]").forEach((b) => (b.onclick = quiet(async () => {
      const a = it.actions[+b.dataset.vw];
      b.disabled = true;
      try { const keep = await a.run(); if (keep !== true) d.close(); } finally { b.disabled = false; }
    })));
    const many = VW.items.length > 1;
    $("#vwPrev").hidden = $("#vwNext").hidden = !many;
    $("#vwCount").textContent = many ? `${VW.at + 1} / ${VW.items.length}` : "";
  };
  const step = (k) => { VW.at = (VW.at + k + VW.items.length) % VW.items.length; draw(); };
  $("#vwPrev").onclick = () => step(-1); $("#vwNext").onclick = () => step(1);
  $("#vwClose").onclick = () => d.close();
  d.onkeydown = (e) => { if (e.key === "ArrowLeft") step(-1); if (e.key === "ArrowRight") step(1); };
  d.onclick = (e) => { if (e.target === d) d.close(); };
  d.onclose = () => { const v = $("#vwVid"); v.pause(); v.removeAttribute("src"); v.load(); };
  draw(); d.showModal();
}

// ------------------------------------------------------------------ casting: actors and places with a meaning
// Each actor and place shows its name and a few tags ("Amine · man · about 30"), can be filtered, and opens
// full size. The same pieces build the Actors and Places steps and the My actors / My places pages.
const castDate = (x) => x.created ? new Date(x.created * 1000).toLocaleDateString(LOCALE(), { day: "numeric", month: "short", year: "numeric" }) : "";
const castName = (x, kind) => x.name || t(kind === "places" ? "cast_place_default" : "cast_actor_default", { d: castDate(x) }).trim();
const castTags = (x, kind) => (kind === "actors" && x.gender ? [t("cast_" + x.gender)] : []);
const castImg = (x, kind) => `/api/${kind}/${x.id}/image`;
const CHECK = `<span class="cast-check" aria-hidden="true"><svg viewBox="0 0 24 24" width="15" height="15" fill="none" stroke="currentColor" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round"><path d="M5 12.5l4.5 4.5L19 7.5"/></svg></span>`;
function castCard(x, kind, { sel = false, attrs = "", bare = false } = {}) {
  const tags = castTags(x, kind);
  if (bare) return `<button class="cast bare ${sel ? "sel" : ""}" ${attrs} aria-label="${esc(castName(x, kind))}" aria-pressed="${sel}"><span class="cast-pic"><img src="${x.src || castImg(x, kind)}" alt="" loading="lazy">${sel ? CHECK : ""}</span></button>`;
  return `<button class="cast ${sel ? "sel" : ""}" ${attrs} aria-pressed="${sel}">
    <span class="cast-pic"><img src="${castImg(x, kind)}" alt="" loading="lazy">${sel ? `<span class="cast-check"><i class="ti-check-mark" aria-hidden="true">✓</i></span>` : ""}
      ${kind === "actors" && x.shared ? `<span class="gal-tag">${t("lib_ready")}</span>` : ""}</span>
    <span class="cast-meta"><b>${esc(castName(x, kind))}</b>${tags.length ? `<span>${esc(tags.join(" · "))}</span>` : ""}</span></button>`;
}
const newCard = (label, id) => `<button class="cast new bare" id="${id}"><span class="cast-pic"><span class="plus">+</span><span>${label}</span></span></button>`;
// the filters that have something behind them
function castFilters(kind, list) {
  const f = [["all", () => true]];
  if (kind === "actors") {
    if (list.some((x) => x.mine) && list.some((x) => x.shared)) f.push(["mine", (x) => x.mine], ["ready", (x) => x.shared]);
    if (list.some((x) => x.gender === "man") && list.some((x) => x.gender === "woman")) f.push(["men", (x) => x.gender === "man"], ["women", (x) => x.gender === "woman"]);
  } else {
    const has = (tg) => list.some((x) => (x.tags || []).includes(tg));
    if (has("outdoor") && has("indoor")) f.push(["outdoor", (x) => (x.tags || []).includes("outdoor")], ["indoor", (x) => (x.tags || []).includes("indoor")]);
  }
  return f;
}
let castFilter = { actors: "all", places: "all" };
function chips(kind, list, redraw) {
  const f = castFilters(kind, list);
  if (!f.some(([k]) => k === castFilter[kind])) castFilter[kind] = "all";
  const html = f.length > 1 ? `<div class="chips" role="group" aria-label="${t("cast_filter")}">${f.map(([k]) => `<button class="chip ${castFilter[kind] === k ? "on" : ""}" data-chip="${k}" aria-pressed="${castFilter[kind] === k}">${t("cast_f_" + k)}</button>`).join("")}</div>` : "";
  const keep = (f.find(([k]) => k === castFilter[kind]) || f[0])[1];
  return { html, keep, wire: () => $$("[data-chip]").forEach((b) => (b.onclick = () => { castFilter[kind] = b.dataset.chip; redraw(); })) };
}
// the big card at the top: what this ad uses
function leadCard(img, name, tags, buttons) {
  return `<div class="lead"><button class="lead-pic" data-lead-zoom><img src="${img}" alt=""></button>
    <div class="lead-info"><b>${esc(name)}</b>${tags.length ? `<div class="pills">${tags.map((x) => `<span>${esc(x)}</span>`).join("")}</div>` : ""}
      <div class="row">${buttons}</div></div></div>`;
}

// ------------------------------------------------------------------ shared form pieces
// An empty field the person must fill: say so right under it, never fail in silence.
function needText(el, msg) {
  if (!el) return;
  let tip = el.nextElementSibling && el.nextElementSibling.classList.contains("field-err") ? el.nextElementSibling : null;
  if (!tip) { tip = document.createElement("p"); tip.className = "field-err"; tip.setAttribute("role", "alert"); el.after(tip); }
  tip.textContent = msg;
  el.classList.add("bad"); el.focus();
  el.addEventListener("input", function clear() { el.classList.remove("bad"); tip.remove(); el.removeEventListener("input", clear); });
}
// The same look everywhere (ad steps and library pages): a drop zone with a preview for a picture,
// and a switch row for a confirmation.
const ICON_OK = `<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 3l7 3v5c0 4.5-3 8.2-7 10-4-1.8-7-5.5-7-10V6z"/><path d="M8.5 12l2.5 2.5 4.5-5"/></svg>`;
function dropBox(id, label, accept = "image/png,image/jpeg,image/webp") {
  return `<label class="drop" id="${id}Box"><input type="file" id="${id}" accept="${accept}">
    <span class="drop-prev" id="${id}Prev" aria-hidden="true"></span>
    <span class="drop-txt"><span class="plus">+</span><span id="${id}Name">${esc(label)}</span></span></label>`;
}
function wireDrop(id) {
  const inp = $("#" + id), box = $("#" + id + "Box"); if (!inp) return;
  const label = $("#" + id + "Name").textContent;
  ["dragenter", "dragover"].forEach((e) => box.addEventListener(e, () => box.classList.add("over")));
  ["dragleave", "drop"].forEach((e) => box.addEventListener(e, () => box.classList.remove("over")));
  inp.onchange = () => {
    const f = inp.files[0];
    $("#" + id + "Prev").innerHTML = f ? `<img src="${URL.createObjectURL(f)}" alt="">` : "";
    $("#" + id + "Name").textContent = f ? f.name : label;
    box.classList.toggle("has", !!f);
  };
}
function consentRow(id, title, text) {
  return `<div class="opt-list"><label class="opt-row">
    <span class="opt-ic">${ICON_OK}</span>
    <span class="opt-txt"><b>${title}</b><small>${text}</small></span>
    <input type="checkbox" class="sw" role="switch" id="${id}"></label></div>`;
}
// The real person's photo: same block on the Actor step and on My actors.
function realPersonBlock(running) {
  return `<p class="muted small">${t("rp_tips")}</p>
    ${dropBox("rpPhoto", t("rp_drop"))}
    ${consentRow("rpConsent", t("rp_consent_title"), t("rp_consent"))}
    <div class="row"><button class="pill dark sm" id="rpImprove" ${running ? "disabled" : ""}>${t("rp_improve", { n: cr((CFG.credits && CFG.credits.scene_image) || PRICE().image) })}</button>
      <button class="pill ghost sm" id="rpAsIs" ${running ? "disabled" : ""}>${t("rp_as_is")}</button></div>`;
}

// ------------------------------------------------------------------ my actors, my places, my brands
// Made once, reused in every ad. Actors and places are made in the account's hidden workspace.
const LIBS = ["actors", "places", "brands"];
// The three libraries work like My ads: a page with every item as a card and a "New…" button that
// opens a creation page (the same card as an ad step). Inside an ad they are only picked.
// Coming from an ad ("Create a new actor"), the new item goes straight into that ad and we go back to it.
const LIB_ONE = { actors: "actor", places: "place", brands: "brand" };
const LIB_TINT = { actors: "mint", places: "sky", brands: "sand" };
const libBack = () => { try { return JSON.parse(sessionStorage.getItem("libReturn") || "null"); } catch (_) { return null; } };
function libCreateFromAd(kind) {
  try { sessionStorage.setItem("libReturn", JSON.stringify({ kind, pid: P.id, step: step + 1 })); } catch (_) {}
  location.hash = `${kind}/new`;
}
// The new item is done: into the ad it was made for (if any), then back there; else back to the list.
async function libFinish(kind, id) {
  try { sessionStorage.removeItem("libNew_" + kind); } catch (_) {}
  const back = libBack();
  if (back && back.kind === kind) {
    try { sessionStorage.removeItem("libReturn"); } catch (_) {}
    if (id) {
      if (kind === "actors") await api(`/api/projects/${back.pid}/actor/use`, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ actor_id: id }) });
      if (kind === "places") await api(`/api/projects/${back.pid}/place/use`, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ place_id: id }) });
      if (kind === "brands") await putJSON(`/api/projects/${back.pid}`, { brand_id: id });
      toast(t("libp_used_in_ad"));
    }
    location.hash = `${back.pid}/${back.step}`;
    return;
  }
  location.hash = kind;
}
let libTimer = null, libMode = "describe";
function renderLibrary(kind, sub) {
  clearTimeout(libTimer);
  $("#barMid").innerHTML = ""; $("#barMid").classList.remove("with-ad");
  const m = $("#main"); m.dataset.pid = ""; m.dataset.step = "";
  if (!sub) return libList(kind);
  m.className = "ad lib-page";
  const editing = kind === "brands" && sub !== "new";
  m.innerHTML = `<section class="card tint-${LIB_TINT[kind]}">
      <div class="card-head">
        <h1>${t(editing ? "libp_edit_brand" : "libp_new_" + LIB_ONE[kind])}</h1><p>${t("libp_new_" + LIB_ONE[kind] + "_sub")}</p></div>
      <div class="card-body" id="libBody"><span class="muted">${t("loading")}</span></div>
      <div class="card-foot" id="libFoot"></div></section>`;
  const back = libBack();
  $("#libFoot").innerHTML = `<button class="pill ghost" id="libCancel">${t(back && back.kind === kind ? "libp_back_ad" : "back")}</button><span></span>`;
  $("#libCancel").onclick = () => {
    try { sessionStorage.removeItem("libNew_" + kind); if (back && back.kind === kind) sessionStorage.removeItem("libReturn"); } catch (_) {}
    location.hash = back && back.kind === kind ? `${back.pid}/${back.step}` : kind;
  };
  if (kind === "brands") return brandForm(editing ? +sub : null);
  return libMake(kind);
}

// ---- the list: like the ads' home page
async function libList(kind) {
  const m = $("#main");
  m.className = "home";
  m.innerHTML = `<section class="hero">
      <h1>${t("my_" + kind)}</h1><p>${t("libp_" + kind + "_sub")}</p>
      <div class="hero-actions"><button class="pill dark" id="libNew">${t("libp_new_" + LIB_ONE[kind])}</button></div>
    </section>
    <section class="ads"><h2>${t("libp_yours_" + kind)}</h2><div class="ad-grid" id="libGrid"></div></section>`;
  $("#libNew").onclick = () => { try { sessionStorage.removeItem("libReturn"); } catch (_) {} location.hash = `${kind}/new`; };
  const list = kind === "actors" ? await loadActors(true) : await api(`/api/${kind}`);
  if (location.hash.slice(1) !== kind || !$("#libGrid")) return;
  if (kind !== "brands") {          // actors and places: named cards with filters; click one to open it
    const drawGallery = () => {
      const ch = chips(kind, list, drawGallery);
      const shown = list.filter(ch.keep);
      const sec = $("#libGrid").parentElement;
      sec.querySelector(".chips") && sec.querySelector(".chips").remove();
      if (ch.html) $("#libGrid").insertAdjacentHTML("beforebegin", ch.html);
      const grid = $("#libGrid"); grid.className = "cast-grid";
      grid.className = "cast-grid big";
      grid.innerHTML = shown.length ? shown.map((x, k) => castCard(x, kind, { bare: true, attrs: `data-view="${k}"` })).join("")
        : `<div class="empty">${t("libp_none_" + kind)}</div>`;
      ch.wire();
      const items = shown.map((x) => {
        const mine = kind !== "actors" || x.mine;
        return {
          src: castImg(x, kind), title: castName(x, kind),
          lines: [kind === "actors" ? x.prompt : x.description, castDate(x)],
          edit: mine ? { name: x.name, save: async (name) => {
            const out = await api(`/api/${kind}/${x.id}`, { method: "PATCH", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ name }) });
            if (kind === "actors") ACTORS = out;
            libList(kind);
          } } : null,
          actions: [
            ...(kind === "actors" && x.mine && ME && ME.is_admin ? [{ label: t(x.shared ? "lib_unshare" : "lib_share"), run: async () => {
              ACTORS = await api(`/api/actors/${x.id}/share`, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ shared: !x.shared }) });
              libList(kind);
            } }] : []),
            ...(mine ? [{ label: t("delete"), run: async () => {
              const q = kind === "actors" ? ["lib_delete_q", "lib_delete_text"] : ["libp_del_place_q", "libp_del_text"];
              $("#viewer").close();
              if (!(await confirmBox(t(q[0]), t(q[1]), t("delete")))) return;
              await del(`/api/${kind}/${x.id}`); ACTORS = null; libList(kind);
            } }] : []),
          ],
        };
      });
      $$("[data-view]").forEach((b) => (b.onclick = () => openViewer(items, +b.dataset.view)));
    };
    drawGallery();
    return;
  }
  const pic = (x) => kind === "brands" ? (x.has_logo ? `<img class="contain" src="/api/brands/${x.id}/logo?v=${Math.round(x.created)}" alt="">` : `<span>${esc((x.name[0] || "?").toUpperCase())}</span>`)
    : `<img src="/api/${kind}/${x.id}/image" alt="" loading="lazy">`;
  const title = (x) => kind === "brands" ? x.name : kind === "places" ? x.description : (x.shared ? t("lib_ready") : t("lib_mine"));
  const line = (x) => kind === "brands" ? x.description : kind === "actors" ? x.prompt : "";
  $("#libGrid").innerHTML = list.length ? list.map((x, k) => {
    const mine = kind !== "actors" || x.mine;
    return `<article class="ad-card tint-${STEP_TINT[k % 6]} lib-card-row" ${kind === "brands" ? `data-open-brand="${x.id}" tabindex="0"` : ""}>
      <div class="ad-thumb">${pic(x)}</div>
      <div class="ad-info"><h3>${esc(title(x))}</h3>
        ${line(x) ? `<p class="muted clamp2">${esc(line(x))}</p>` : ""}
        <p class="muted">${x.created ? new Date(x.created * 1000).toLocaleDateString(LOCALE()) : ""}</p>
        ${kind === "actors" && x.mine && ME && ME.is_admin ? `<button class="link" data-share="${x.id}" data-on="${x.shared ? 0 : 1}">${t(x.shared ? "lib_unshare" : "lib_share")}</button>` : ""}</div>
      ${mine ? `<button class="icon-btn del" data-del-item="${x.id}" title="${t("delete")}" aria-label="${t("delete")}">✕</button>` : ""}
    </article>`;
  }).join("") : `<div class="empty">${t("libp_none_" + kind)}</div>`;
  $$("[data-open-brand]").forEach((c) => {
    c.onclick = (e) => { if (!e.target.closest("[data-del-item]")) location.hash = `brands/${c.dataset.openBrand}`; };
    c.onkeydown = (e) => { if (e.key === "Enter" && e.target === c) location.hash = `brands/${c.dataset.openBrand}`; };
  });
  $$("[data-share]").forEach((b) => (b.onclick = quiet(async (e) => {
    e.stopPropagation();
    ACTORS = await api(`/api/actors/${b.dataset.share}/share`, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ shared: b.dataset.on === "1" }) });
    libList(kind);
  })));
  $$("[data-del-item]").forEach((b) => (b.onclick = quiet(async (e) => {
    e.stopPropagation();
    const q = { actors: ["lib_delete_q", "lib_delete_text"], places: ["libp_del_place_q", "libp_del_text"], brands: ["br_delete_q", "br_delete_text"] }[kind];
    if (!(await confirmBox(t(q[0]), t(q[1]), t("delete")))) return;
    await del(`/api/${kind}/${b.dataset.delItem}`); ACTORS = null; libList(kind);
  })));
}

// ---- making an actor or a place (in the account's workspace)
async function libMake(kind) {
  const ws = await api("/api/library");
  if (location.hash.slice(1) !== `${kind}/new`) return;
  const actorsPage = kind === "actors";
  const item = (actorsPage ? ws.actor : ws.place) || {};
  let started = false;
  try { started = sessionStorage.getItem("libNew_" + kind) === "1"; } catch (_) {}
  const running = item.st === "running";
  const mine = started || running;               // what the workspace holds belongs to this creation
  const n = (CFG.credits && CFG.credits[actorsPage ? "actor_options" : "place_options"]) || 1;
  const done = mine && !running && item.image && item.st === "done";
  const body = $("#libBody");
  const ways = actorsPage ? `<div class="choices">
      <button class="choice ${libMode === "describe" ? "on" : ""}" data-mode="describe" ${running ? "disabled" : ""}><b>${t("libp_way_describe")}</b><span>${t("libp_way_describe_sub", { k: n })}</span></button>
      <button class="choice ${libMode === "photo" ? "on" : ""}" data-mode="photo" ${running ? "disabled" : ""}><b>${t("rp_title")}</b><span>${t("rp_tips")}</span></button></div>` : "";
  const form = !actorsPage || libMode === "describe" ? `<div class="lib-form">
      <label class="field-label" for="libDesc">${t(actorsPage ? "libp_describe_actor" : "libp_describe_place")}</label>
      <textarea id="libDesc" rows="3" dir="auto" placeholder="${esc(t(actorsPage ? "new_actor_ph" : "pl_ph"))}"></textarea>
      <div class="row"><button class="pill dark" id="libMakeBtn" ${running ? "disabled" : ""}>${t(done ? (actorsPage ? "libp_again_faces" : "pl_again") : (actorsPage ? "new_actor_go_n" : "pl_go"), { k: n, n: cr(PRICE().image * n) })}</button>${mine && item.st !== "done" ? badge(item.st) : ""}</div></div>`
    : `<div class="lib-form">${realPersonBlock(running)}${mine && item.st !== "done" ? badge(item.st) : ""}</div>`;
  const opts = done ? ((item.options || []).length ? item.options : [item.image]) : [];
  const choices = opts.length ? `<h3 class="choose-title">${t(opts.length > 1 ? "libp_choose_one" : "libp_result")}</h3>
    <div class="choose-grid">${opts.map((o, k) => {
      const kept = o === item.image;
      return `<figure class="choose ${kept ? "kept" : ""}">
        <button class="choose-pic" data-zoom="${k}" aria-label="${t("libp_open")} ${k + 1}"><img src="${fileOf(ws.pid, o)}" alt=""></button>
        <figcaption><span>${opts.length > 1 ? t("option_n", { n: k + 1 }) : ""}</span>
          ${opts.length > 1 ? (kept ? `<span class="kept-tag">✓ ${t("libp_kept_tag")}</span>`
            : `<button class="pill ghost sm" data-keep="${k}">${t("libp_keep_this")}</button>`) : ""}</figcaption></figure>`;
    }).join("")}</div>` : "";
  body.innerHTML = `${ways}${form}
    ${running ? `<p class="muted">${t("working")}… ${t(actorsPage ? "libp_making_faces" : "libp_making_places")}</p>` : ""}
    ${mine && item.err ? `<div class="err" role="alert">${esc(errText(item.err))}</div>` : ""}
    ${choices}`;
  $("#libFoot").insertAdjacentHTML("beforeend", done ? `<button class="pill dark" id="libDone">${t("libp_done")}</button>` : "");
  $$("[data-mode]").forEach((b) => (b.onclick = () => { libMode = b.dataset.mode; libMake(kind); }));
  const start = (fn) => quiet(async (e) => {
    const btn = e.currentTarget; if (btn.disabled && !btn.classList.contains("grace")) return;
    const ready = await fn(true);                 // checks only: nothing is sent yet
    if (ready === false) return;
    const ok = (await grace(btn, async () => { btn.disabled = true; try { return (await fn(false)) !== false; } catch (err) { btn.disabled = false; throw err; } })) === true;
    if (ok) { try { sessionStorage.setItem("libNew_" + kind, "1"); } catch (_) {} renderLibrary(kind, "new"); }
  });
  if ($("#libMakeBtn")) $("#libMakeBtn").onclick = start(async (check) => {
    const description = $("#libDesc").value.trim();
    if (!description) { needText($("#libDesc"), t(kind === "actors" ? "need_actor_text" : "need_place_text")); return false; }
    if (check) return true;
    await api(`/api/library/${LIB_ONE[kind]}`, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ description }) });
  });
  if ($("#rpPhoto")) {
    wireDrop("rpPhoto");
    const send = (improve) => start(async (check) => {
      const f = $("#rpPhoto").files[0];
      if (!f) { needText($("#rpPhotoBox"), t("rp_pick")); return false; }
      if (!$("#rpConsent").checked) { toast(t("err_person_consent_required"), true); $("#rpConsent").focus(); return false; }
      if (check) return true;
      const fd = new FormData(); fd.append("photo", f); fd.append("consent", "true"); fd.append("improve", improve ? "true" : "false");
      await api("/api/library/actor/photo", { method: "POST", body: fd }); ACTORS = null;
    });
    $("#rpImprove").onclick = send(true); $("#rpAsIs").onclick = send(false);
  }
  const keep = async (k) => { await post(`/api/library/${LIB_ONE[kind]}/pick/${k}`); ACTORS = null; renderLibrary(kind, "new"); };
  $$("[data-keep]").forEach((b) => (b.onclick = quiet(() => keep(+b.dataset.keep))));
  $$("[data-zoom]").forEach((b) => (b.onclick = () => openViewer(opts.map((o, k) => ({
    src: fileOf(ws.pid, o), title: opts.length > 1 ? t("option_n", { n: k + 1 }) : t("libp_result"),
    lines: [o === item.image && opts.length > 1 ? "✓ " + t("libp_kept_tag") : ""],
    actions: opts.length > 1 && o !== item.image ? [{ label: t("libp_keep_this"), dark: true, run: () => keep(k) }] : [],
  })), +b.dataset.zoom)));
  if ($("#libDone")) $("#libDone").onclick = quiet(async () => {
    const st = (await api("/api/library"))[LIB_ONE[kind]];
    ACTORS = null; await libFinish(kind, st.made || st.from_actor || st.from_place);
  });
  if (running) libTimer = setTimeout(() => { if (location.hash.slice(1) === `${kind}/new`) renderLibrary(kind, "new"); }, 2500);
}

// ---- a brand: new, or editing one
async function brandForm(id) {
  const b = id ? (await api("/api/brands")).find((x) => x.id === id) : null;
  if (id && !b) { location.hash = "brands"; return; }
  $("#libBody").innerHTML = `<div class="fields brand-new">
      <label>${t("br_name")}<input id="nbName" maxlength="120" placeholder="Hares" value="${esc(b ? b.name : "")}"></label>
      <label>${t("br_desc")}<textarea id="nbDesc" rows="3" dir="auto" maxlength="1000" placeholder="${esc(t("br_desc_ph"))}">${esc(b ? b.description : "")}</textarea></label>
    </div>
    <label class="field-label">${t("br_logo")}</label>${dropBox("nbLogo", t(b && b.has_logo ? "libp_new_logo" : "br_logo_drop"))}
    <small class="muted">${t("br_logo_tip")}</small>`;
  wireDrop("nbLogo");
  if (b && b.has_logo) { $("#nbLogoPrev").innerHTML = `<img class="contain" src="/api/brands/${b.id}/logo?v=${Date.now() % 1e6}" alt="">`; }
  $("#libFoot").insertAdjacentHTML("beforeend", `<span class="row">${b ? `<button class="link" id="brDel">${t("br_delete")}</button>` : ""}
    <button class="pill dark" id="nbSave">${t(b ? "libp_save" : "br_save")}</button></span>`);
  $("#nbSave").onclick = quiet(async (e) => {
    const btn = e.currentTarget; if (btn.disabled) return;
    const name = $("#nbName").value.trim();
    if (!name) { needText($("#nbName"), t("err_brand_name_needed")); return; }
    btn.disabled = true;
    try {
      const fd = new FormData(); fd.append("name", name); fd.append("description", $("#nbDesc").value.trim());
      if ($("#nbLogo").files[0]) fd.append("logo", $("#nbLogo").files[0]);
      const saved = await api(b ? `/api/brands/${b.id}` : "/api/brands", { method: b ? "PUT" : "POST", body: fd });
      toast(t(b ? "saved" : "br_saved"));
      await libFinish("brands", b ? null : saved.id);
    } finally { btn.disabled = false; }
  });
  if ($("#brDel")) $("#brDel").onclick = quiet(async () => {
    if (!(await confirmBox(t("br_delete_q"), t("br_delete_text"), t("br_delete")))) return;
    await del(`/api/brands/${b.id}`); location.hash = "brands";
  });
}

// ------------------------------------------------------------------ home
async function renderHome() {
  $("#barMid").innerHTML = ""; $("#barMid").classList.remove("with-ad");
  const m = $("#main");
  m.className = "home"; m.dataset.pid = "";
  m.innerHTML = `<section class="hero">
      <h1>${t("home_title")}</h1>
      <p>${t("home_sub")}</p>
      <div class="hero-actions"><button class="pill dark" id="newAd">+ ${t("new_ad")}</button></div>
    </section>
    <section class="ads"><h2>${t("your_ads")}</h2><div class="ad-grid" id="adGrid"></div></section>`;
  $("#newAd").onclick = quiet(newAd);
  const list = await api("/api/projects");
  refreshSide(list);
  if (P || !$("#adGrid")) return; // the person opened an ad meanwhile
  // Reels: each ad as a vertical tile, its name over the picture. A finished ad plays by itself with the sound
  // off (the speaker button turns it on), and a click opens it big with its sound and the player's controls;
  // an unfinished one opens its next step.
  const SPK = (on) => `<svg viewBox="0 0 24 24" width="17" height="17" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M4 9.5h3.5L12 5.5v13l-4.5-4H4z"/>${on ? '<path d="M15.5 9a4 4 0 0 1 0 6M18 6.5a7.5 7.5 0 0 1 0 11"/>' : '<path d="M16 9.5l5 5M21 9.5l-5 5"/>'}</svg>`;
  const PLAY = `<svg viewBox="0 0 24 24" width="22" height="22" aria-hidden="true"><path d="M8 5.5v13l10.5-6.5z" fill="currentColor"/></svg>`;
  $("#adGrid").className = "reel-grid";
  $("#adGrid").innerHTML = list.length ? list.map((a) => {
    const n = a.done.filter(Boolean).length;
    const next = a.done.findIndex((d) => !d);
    const ready = !!a.video;                      // a finished video plays, even if a step was reopened since
    return `<article class="reel ${ready ? "ready" : ""}" data-open="${a.id}" tabindex="0" aria-label="${esc(a.name)}">
      <div class="reel-media">${a.video ? `<video src="${fileOf(a.id, a.video)}#t=0.1" muted loop playsinline preload="metadata"></video>`
        : a.thumb ? `<img src="${fileOf(a.id, a.thumb)}" alt="" loading="lazy">` : `<span class="reel-none">${t("no_preview")}</span>`}</div>
      ${ready ? `<span class="reel-chip reel-time" hidden></span>` : `<span class="reel-chip">${t("step_of", { n: next + 1 })}</span>`}
      ${ready ? `<span class="reel-play" aria-hidden="true">${PLAY}</span><button class="reel-btn reel-snd" data-snd aria-label="${t("sound_on")}">${SPK(false)}</button>` : ""}
      <button class="reel-btn reel-del" data-del="${a.id}" data-name="${esc(a.name)}" title="${t("delete_ad")}" aria-label="${t("delete_ad")}">✕</button>
      <div class="reel-foot"><h3>${esc(a.name)}</h3>
        ${a.brand ? `<p>${esc(a.brand)}</p>` : ""}<p class="reel-date">${new Date(a.created * 1000).toLocaleDateString(LOCALE())}</p>
        ${ready ? "" : `<div class="reel-steps" title="${n}/${a.done.length}">${a.done.map((d) => `<i class="${d ? "on" : ""}"></i>`).join("")}</div>`}</div>
    </article>`;
  }).join("") : `<div class="empty">${t("no_ads")}</div>`;
  const calm = () => document.documentElement.dataset.motion === "off";
  $$(".reel").forEach((c) => {
    const v = c.querySelector("video");
    if (v) {
      v.onloadedmetadata = () => { const s = Math.round(v.duration || 0); const tm = c.querySelector(".reel-time"); if (tm && s) { tm.textContent = `${Math.floor(s / 60)}:${String(s % 60).padStart(2, "0")}`; tm.hidden = false; } };
      v.onplaying = () => c.classList.add("playing"); v.onpause = () => c.classList.remove("playing");
    }
    const snd = c.querySelector("[data-snd]");
    if (snd) snd.onclick = (e) => { e.stopPropagation(); v.muted = !v.muted; if (!v.muted) v.play().catch(() => {}); snd.innerHTML = SPK(!v.muted); snd.setAttribute("aria-label", t(v.muted ? "sound_on" : "sound_off")); };
    const open = () => {
      const a = list.find((x) => x.id === c.dataset.open);
      if (!c.classList.contains("ready")) { location.hash = a.id; return; }
      v && v.pause();
      openViewer([{ video: fileOf(a.id, a.video), title: a.name, lines: [a.brand, new Date(a.created * 1000).toLocaleDateString(LOCALE())],
        actions: [{ label: t("open_ad"), dark: true, run: () => { location.hash = `${a.id}/${a.done.length}`; } },
                  { label: t("download"), run: () => { const l = document.createElement("a"); l.href = fileOf(a.id, a.video); l.download = `${a.name}.mp4`; l.click(); return true; } }] }]);
    };
    c.onclick = (e) => { if (!e.target.closest("[data-del],[data-snd]")) open(); };
    c.onkeydown = (e) => { if (e.key === "Enter" && e.target === c) open(); };
  });
  // the tiles on screen play (sound off); the others wait, so a long list stays light. Calm screen: none play.
  if ("IntersectionObserver" in window) {
    const io = new IntersectionObserver((es) => es.forEach((e) => { const v = e.target; if (e.isIntersecting && !calm()) v.play().catch(() => {}); else v.pause(); }), { threshold: 0.6 });
    $$("#adGrid video").forEach((v) => io.observe(v));
  }
  $$("[data-del]").forEach((b) => (b.onclick = () => deleteAd(b.dataset.del, b.dataset.name)));
}

async function newAd() {
  const fd = new FormData(); fd.append("name", t("new_ad_name"));
  const p = await api("/api/projects", { method: "POST", body: fd });
  location.hash = `${p.id}/1`;
}

async function deleteAd(id, name) {
  if (!(await confirmBox(t("delete_ad_q", { name }), t("delete_ad_text")))) return;
  try {
    await del(`/api/projects/${id}`);
    toast(t("ad_deleted"));
    if (P && P.id === id) goHome(); else if (P) refreshSide(); else renderHome();
  } catch (_) {}
}

// ------------------------------------------------------------------ ad
function progress() {
  const sc = P.script;
  const done = [
    P.photos.length > 0,
    !!sc,
    !!sc && sc.lines.length > 0 && sc.lines.every((l) => l.converted),
    !!P.actor.image,
    adPlaces().length > 0 || ((P.script && P.script.scenes) || []).some((s) => s.image),   // required (older ads made without one stay open)
    !!sc && sc.scenes.length > 0 && sc.scenes.every((s) => s.clip),
    !!P.final.video,
  ];
  const busy = [false, P.script_st === "running", !!sc && sc.lines.some((l) => l.st === "running"), P.actor.st === "running", false,
    !!sc && sc.scenes.some((s) => s.st_image === "running" || s.st_clip === "running"), P.final.st === "running"];
  return { done, busy, first: done.findIndex((d) => !d) };
}
// a step opens once the steps before it are done; Places is optional, so it never locks the steps after it
const reachable = (i) => progress().done.slice(0, i).every(Boolean);

async function openAd(id, n) {
  if (recorder) recorder.stop();
  P = await api(`/api/projects/${id}`);
  draft = P.script ? JSON.parse(JSON.stringify(P.script)) : null;
  dirty = false;
  const { first } = progress();
  const last = first === -1 ? LAST_STEP : first;
  step = n ?? last;
  if (step < 0 || step > LAST_STEP || !reachable(step)) step = last;
  if (location.hash !== `#${P.id}/${step + 1}`) history.replaceState(null, "", `#${P.id}/${step + 1}`);
  $("#main").dataset.pid = ""; $("#barMid").innerHTML = ""; $("#barMid").classList.remove("with-ad");
  renderAd(); poll(); refreshSide();
}

async function refresh() {
  if (!P) return;
  const pid = P.id, wasScript = P.script_st === "running";
  const fresh = await api(`/api/projects/${pid}`);
  if (!P || P.id !== pid) return;
  P = fresh;
  if ((wasScript && P.script_st !== "running") || !dirty) draft = P.script ? JSON.parse(JSON.stringify(P.script)) : null;
  renderAd(true); poll(); refreshSide();
}
function poll() { clearTimeout(timer); if (P && P.busy) timer = setTimeout(quiet(refresh), 2500); }
// An action button: greyed out from the click until the server answers; the next render keeps it greyed
// while the job runs. A second click meanwhile does nothing.
// A paid step waits a few seconds before it starts (Settings: "Time to cancel"): meanwhile its button
// reads Cancel, and a click on it drops the step, so nothing is sent and nothing is charged.
const GRACE = new Map();                       // a pending step's button key -> its timer
function undoSecs() { try { const v = localStorage.getItem("undo_secs"); return v === null ? 5 : Math.max(0, +v || 0); } catch (_) { return 5; } }
const btnKey = (b) => b.id ? "#" + b.id : [...b.attributes].filter((a) => a.name.startsWith("data-") && !["data-grace-html", "data-wait"].includes(a.name)).map((a) => `[${a.name}="${a.value}"]`).join("");
function graceLook(b, on) {
  if (on) { if (!b.dataset.graceHtml) b.dataset.graceHtml = b.innerHTML; b.innerHTML = `<span class="grace-x" aria-hidden="true">✕</span>${t("undo_cancel")}`; b.classList.add("grace"); }
  else if (b.dataset.graceHtml) { b.innerHTML = b.dataset.graceHtml; delete b.dataset.graceHtml; b.classList.remove("grace"); }
}
// grace(b, go): wait, then go(); a click on the same button meanwhile cancels. Returns false when cancelled.
function grace(b, go) {
  const secs = undoSecs(), key = b && btnKey(b);
  if (!b || !secs || !key) return go();
  if (GRACE.has(key)) {
    clearTimeout(GRACE.get(key).timer); GRACE.delete(key);
    $$(key).forEach((x) => graceLook(x, false)); toast(t("undo_done"));
    return Promise.resolve(false);
  }
  return new Promise((resolve) => {
    const timer = setTimeout(async () => { GRACE.delete(key); $$(key).forEach((x) => graceLook(x, false)); resolve(await go()); }, secs * 1000);
    GRACE.set(key, { timer });
    $$(key).forEach((x) => graceLook(x, true));
  });
}
// a screen drawn again while a step waits keeps showing Cancel on its button
new MutationObserver(() => { if (GRACE.size) for (const k of GRACE.keys()) $$(k).forEach((x) => { if (!x.classList.contains("grace")) graceLook(x, true); }); })
  .observe(document.documentElement, { childList: true, subtree: true });
// paid(fn): act(fn) after the time to cancel
const paid = (fn) => (e) => { const b = e && e.currentTarget;
  if (b && (b.disabled || b.dataset.wait)) return;
  grace(b, () => act(fn)({ currentTarget: b && b.isConnected ? b : null })); };
const act = (fn) => quiet(async (e) => {
  const b = e && e.currentTarget;
  if (b) { if (b.disabled || b.dataset.wait) return; b.disabled = true; b.dataset.wait = "1"; b.setAttribute("aria-busy", "true"); }
  try { await fn(); } finally {
    if (b) { b.disabled = false; delete b.dataset.wait; b.removeAttribute("aria-busy"); }
    await refresh();
  }
});

function renderAd(fromPoll = false) {
  const m = $("#main");
  m.className = "ad";
  const { done, busy } = progress();
  if (!$("#adName")) {
    $("#barMid").innerHTML = `<div class="ad-title"><button class="pill ghost sm" id="backHome">${t("my_ads")}</button>
      <input id="adName" class="ad-name" aria-label="${t("ad_name")}"></div>
      <nav class="steps" id="steps" aria-label="${t("steps")}"></nav>
      <div class="bar-right"><div class="adbar" id="adbar" role="toolbar" aria-label="${t("whole_ad")}"></div><div id="finalCta"></div>
        <div class="lay" id="lay" role="group" aria-label="${t("lay_title")}"></div></div>`;
    $("#barMid").classList.add("with-ad");
    $("#backHome").onclick = goHome;
    $("#adName").onchange = quiet(async (e) => { P = await putJSON(`/api/projects/${P.id}`, { name: e.target.value }); toast(t("name_saved")); });
  }
  if (document.activeElement !== $("#adName")) $("#adName").value = P.name;

  const studio = inStudio();
  m.classList.toggle("studio-on", studio);
  if (!studio && $("#adbar")) $("#adbar").innerHTML = "";     // the ad's actions are for the studio tools
  if (m.dataset.pid !== P.id || m.dataset.step !== String(step) || m.dataset.studio !== String(studio)) {
    if (recorder) recorder.stop();
    m.dataset.pid = P.id; m.dataset.step = String(step); m.dataset.studio = String(studio);
    if (studio) {
      m.innerHTML = `<div class="studio">
        <section class="stage" id="stage" aria-live="polite"></section>
        <aside class="insp" id="card"><div class="insp-head"><h1>${t("title_" + STEP_KEYS[step])}</h1><p>${t("intro_" + STEP_KEYS[step])}</p></div>
          <div class="insp-body" id="body"></div><div class="insp-foot card-foot" id="foot"></div></aside>
        <div class="tlbar" id="tlbar"><div id="tlwrap"></div></div>
      </div>`;
    } else m.innerHTML = `
      <section class="card tint-${STEP_TINT[step]}" id="card">
        <div class="card-head">
          <h1>${t("title_" + STEP_KEYS[step])}</h1><p>${t("intro_" + STEP_KEYS[step])}</p></div>
        <div class="card-body" id="body"></div>
        <div class="card-foot" id="foot"></div>
      </section>`;
    fromPoll = false;
    window.scrollTo({ top: 0 });
  }
  drawLayout(studio);
  $("#steps").innerHTML = STEP_KEYS.map((k, i) =>
    `<button class="st ${done[i] ? "done" : ""} ${i === step ? "now" : ""} ${busy[i] ? "busy" : ""} ${k === "video" && !done[i] && i !== step && reachable(i) ? "ready" : ""}" data-go="${i}" ${reachable(i) ? "" : "disabled"}>
      <span class="n">${done[i] ? "✓" : i + 1}</span><span class="l">${t("step_" + k)}</span></button>`).join("");
  $$("[data-go]").forEach((b) => (b.onclick = () => leaveTo(+b.dataset.go)));
  requestAnimationFrame(fitTopLine);

  const renderers = [renderProduct, renderScript, renderVoice, renderActor, renderPlace, renderScenes, renderVideo];
  const skip = (step === 0 && fromPoll) || (step === 1 && fromPoll && dirty) || (step === 2 && recorder);
  if (!skip) renderers[step]();
  renderFoot();
  if (studio) drawStudio();
  if (SHEET && $("#sheet").open && !recorder) SHEET.draw($("#sheetBody"));
}

// ------------------------------------------------------------------ the whole-ad bar and its window
// In the studio the right panel only shows the chosen scene. What concerns the whole ad (a new script, the
// voice, recording in one take, the actor, the places, "create all") sits in a bar above the timeline;
// the bigger choices open in a window from there.
const adbar = (html) => { const b = $("#adbar"); if (b) b.innerHTML = html; requestAnimationFrame(fitTopLine); return !!b; };
// The studio's panels: the right panel and the timeline can be closed to give the preview the room
// (remembered in this browser), like an editor's layout buttons.
const LAY_ICONS = {
  insp: ICO('<rect x="3.5" y="4.5" width="17" height="15" rx="2"/><path d="M14.5 4.5v15"/>'),
  tl: ICO('<rect x="3.5" y="4.5" width="17" height="15" rx="2"/><path d="M3.5 14.5h17"/>'),
};
function layHidden() { try { return JSON.parse(localStorage.getItem("studio_hide") || "{}"); } catch (_) { return {}; } }
function drawLayout(studio) {
  const box = $("#lay"); if (!box) return;
  if (!studio) { box.innerHTML = ""; return; }
  const h = layHidden();
  const st = $(".studio");
  if (st) { st.classList.toggle("no-insp", !!h.insp); st.classList.toggle("no-tl", !!h.tl); }
  box.innerHTML = ["insp", "tl"].map((k) => `<button class="lay-btn ${h[k] ? "" : "on"}" data-lay="${k}" aria-pressed="${!h[k]}" title="${t(h[k] ? "lay_show_" + k : "lay_hide_" + k)}" aria-label="${t(h[k] ? "lay_show_" + k : "lay_hide_" + k)}">${LAY_ICONS[k]}</button>`).join("");
  $$("[data-lay]", box).forEach((b) => (b.onclick = () => {
    const now = layHidden(); now[b.dataset.lay] = !now[b.dataset.lay];
    try { localStorage.setItem("studio_hide", JSON.stringify(now)); } catch (_) {}
    drawLayout(true); requestAnimationFrame(fitTopLine);
  }));
}
// The ad's top line (name, steps, actions): when it does not fit, the other steps show their number only
// (their name on hover), the current one keeps its name.
function fitTopLine() {
  const bar = $("#barMid"), st = $("#steps");
  if (!bar || !st) return;
  $$(".st", st).forEach((b) => { b.title = b.querySelector(".l") ? b.querySelector(".l").textContent : ""; });
  bar.classList.remove("tight");
  const over = () => bar.scrollWidth > bar.clientWidth + 1 || [...bar.children].some((c) => c.scrollWidth > c.clientWidth + 1);
  if (over()) bar.classList.add("tight");
}
addEventListener("resize", () => requestAnimationFrame(fitTopLine));
let SHEET = null;
function openSheet(title, draw, wide = true) {
  const d = $("#sheet");
  $("#sheetTitle").textContent = title;
  d.classList.toggle("wide", wide);
  SHEET = { draw };
  draw($("#sheetBody"));
  if (!d.open) d.showModal();
}
function closeSheet() { const d = $("#sheet"); if (d.open) d.close(); }
document.addEventListener("DOMContentLoaded", () => {
  const d = $("#sheet"); if (!d) return;
  $("#sheetClose").onclick = closeSheet;
  d.addEventListener("close", () => { SHEET = null; if (recorder) recorder.stop(); $("#sheetBody").innerHTML = ""; if (P) renderAd(); });
  d.addEventListener("click", (e) => { if (e.target === d) closeSheet(); });     // a click outside closes it
});

// ------------------------------------------------------------------ the studio
// Script, Voice, Actors, Places and Scenes share one screen: the tools on the left, the chosen scene playing
// in the middle, the tool's settings on the right, every scene on a timeline at the bottom. The chosen scene
// is the same for every tool, so "re-record scene 2" then "redo scene 2's picture" is two clicks.
const STUDIO_KEYS = ["script", "voice", "actor", "place", "scenes"];
// the scenes the studio shows: the unsaved draft while on Script, the saved ones elsewhere
const studioScenes = () => (STEP_KEYS[step] === "script" && draft ? draft : P.script) || { lines: [], scenes: [] };
function inStudio() {
  if (!P || !STUDIO_KEYS.includes(STEP_KEYS[step]) || innerWidth < 760) return false;
  return studioScenes().scenes.length > 0;
}
function studioCur(n) {
  const v = +(sessionStorage.getItem("scene_open_" + P.id) || 0) || 0;
  return Math.min(Math.max(0, v), Math.max(0, n - 1));
}
// Script on the timeline: a + between scenes adds one exactly there; dragging a scene moves it.
function scriptInsert(at, type) {
  const cards = cardsOf(draft);
  cards.splice(at, 0, { s: blankScene(type), text: "" });
  draft = fromCards(cards); dirty = true;
  sessionStorage.setItem("scene_open_" + P.id, String(at));
  renderAd();
  const f = $(`[data-say='${at}']`); if (f) f.focus();
}
function scriptMove(from, to) {
  if (from === to) return;
  const cards = cardsOf(draft);
  const [c] = cards.splice(from, 1);
  cards.splice(to, 0, c);
  draft = fromCards(cards); dirty = true;
  sessionStorage.setItem("scene_open_" + P.id, String(to));
  renderAd();
}
function wireTimelineEdit(n) {
  const menu = $("#tlMenu"), bar = $("#tlbar");
  let at = null;
  const close = () => { menu.hidden = true; $$(".tl-ins.open").forEach((x) => x.classList.remove("open")); at = null; };
  $$("[data-ins]").forEach((b) => (b.onclick = (e) => {
    e.stopPropagation();
    if (at === +b.dataset.ins && !menu.hidden) { close(); return; }
    close(); at = +b.dataset.ins; b.classList.add("open");
    const r = b.getBoundingClientRect(), base = bar.getBoundingClientRect();
    menu.hidden = false;
    const left = Math.min(Math.max(8, r.left - base.left + r.width / 2 - menu.offsetWidth / 2), base.width - menu.offsetWidth - 8);
    menu.style.left = left + "px"; menu.style.top = (r.top - base.top - menu.offsetHeight - 8) + "px";
    menu.querySelector("button").focus();
  }));
  $$("[data-new]", menu).forEach((b) => (b.onclick = () => { const k = at; close(); scriptInsert(k, b.dataset.new); }));
  menu.onkeydown = (e) => { if (e.key === "Escape") { close(); } };
  document.addEventListener("click", (e) => { if (!menu.hidden && !menu.contains(e.target)) close(); }, { once: true });
  // drag a scene onto another place on the timeline
  let from = null;
  $$(".tl-seg[draggable]").forEach((seg) => {
    seg.ondragstart = (e) => { from = +seg.dataset.seg; seg.classList.add("dragging"); e.dataTransfer.effectAllowed = "move"; e.dataTransfer.setData("text/plain", String(from)); };
    seg.ondragend = () => { seg.classList.remove("dragging"); $$(".tl-seg.drop-before,.tl-seg.drop-after").forEach((x) => x.classList.remove("drop-before", "drop-after")); };
    seg.ondragover = (e) => {
      if (from === null) return; e.preventDefault();
      const r = seg.getBoundingClientRect(), after = (e.clientX - r.left) > r.width / 2;
      seg.classList.toggle("drop-after", after); seg.classList.toggle("drop-before", !after);
    };
    seg.ondragleave = () => seg.classList.remove("drop-before", "drop-after");
    seg.ondrop = (e) => {
      e.preventDefault();
      const j = +seg.dataset.seg, after = seg.classList.contains("drop-after");
      let to = after ? j + 1 : j;
      if (from < to) to -= 1;
      const f = from; from = null; scriptMove(f, Math.max(0, Math.min(n - 1, to)));
    };
  });
}
// Playing the ad from the timeline: each scene's voice in turn (Voice), each clip in turn (Scenes; a product
// shot plays muted under its voice, a scene with no clip yet shows its picture while its voice plays).
let PLAY = null;
const ICON_PAUSE = `<svg viewBox="0 0 24 24" width="14" height="14" aria-hidden="true"><rect x="6.5" y="5" width="4" height="14" rx="1" fill="currentColor"/><rect x="13.5" y="5" width="4" height="14" rx="1" fill="currentColor"/></svg>`;
const ICON_PLAY_L = `<svg viewBox="0 0 24 24" width="14" height="14" aria-hidden="true"><path d="M8 5.5v13l10.5-6.5z" fill="currentColor"/></svg>`;
function sceneSecs(S, L, j) {
  const x = S[j], l = x.line != null ? L[x.line] : null;
  return Math.max(1, Math.round((l && l.duration) || (l && l.text.trim() ? secsOf(l.text) : 0) || x.duration || 3));
}
function stopPlay() {
  if (!PLAY) return;
  clearTimeout(PLAY.timer);
  if (PLAY.audio) PLAY.audio.pause();
  if (PLAY.video) { PLAY.video.onended = null; PLAY.video.pause(); }
  PLAY = null;
  const b = $("#tlPlay"); if (b) { b.innerHTML = ICON_PLAY_L; b.setAttribute("aria-label", t("play_ad")); b.title = t("play_ad"); b.classList.remove("on"); }
  $$(".tl-seg.playing").forEach((x) => x.classList.remove("playing"));
  $$(".tk-play").forEach((x) => x.remove());
}
function playAt(j) {
  if (!PLAY) return;
  const { scenes: S, lines: L } = studioScenes();
  clearTimeout(PLAY.timer);
  if (PLAY.audio) { PLAY.audio.onended = null; PLAY.audio.pause(); PLAY.audio = null; }
  if (PLAY.video) { PLAY.video.onended = null; PLAY.video = null; }
  if (j >= S.length) { stopPlay(); return; }
  PLAY.j = j;
  if (j === studioCur(S.length)) drawStudio(); else studioGo(j);
  const s = S[j], l = s.line != null ? L[s.line] : null;
  const next = () => { if (PLAY && PLAY.j === j) playAt(j + 1); };
  const fail = () => { if (PLAY && PLAY.j === j) PLAY.timer = setTimeout(next, sceneSecs(S, L, j) * 1000); };
  const v = STEP_KEYS[step] === "scenes" && s.clip ? $("#stage video") : null;
  const voice = l && l.converted ? new Audio(file(l.converted)) : null;
  if (v) {
    PLAY.video = v; v.currentTime = 0;
    if (s.type === "talking" || !voice) { v.muted = false; v.onended = next; v.play().catch(fail); }
    else { v.muted = true; v.play().catch(() => {}); PLAY.audio = voice; voice.onended = next; voice.play().catch(fail); }
  } else if (voice) { PLAY.audio = voice; voice.onended = next; voice.play().catch(fail); }
  else PLAY.timer = setTimeout(next, sceneSecs(S, L, j) * 1000);
}
let STAGE_VIEW = "auto";      // what the preview shows: "auto" (the clip when there is one), "img" or "clip"
function studioGo(j, focus) {
  const S = studioScenes().scenes;
  if (j < 0 || j >= S.length || j === studioCur(S.length)) return;
  STAGE_VIEW = "auto";
  sessionStorage.setItem("scene_open_" + P.id, String(j));
  renderAd();
  const seg = $(`[data-seg="${j}"]`);
  const still = document.documentElement.dataset.motion === "off" || matchMedia("(prefers-reduced-motion: reduce)").matches;
  if (seg) { seg.scrollIntoView({ behavior: still ? "auto" : "smooth", block: "nearest", inline: "nearest" }); if (focus) seg.focus({ preventScroll: true }); }
}
// leaving Script with unsaved changes saves them first, so every tool works on the same scenes
async function leaveTo(i) {
  if (i === step) return;
  if (STEP_KEYS[step] === "script" && dirty && !(await saveScript())) return;
  goStep(i);
}
function drawStudio() {
  const sc = studioScenes(), S = sc.scenes, L = sc.lines;
  const cur = studioCur(S.length), s = S[cur];
  const line = s && s.line != null ? L[s.line] : null;
  const words = line ? line.text : "";
  const secs = (j) => { const x = S[j], l = x.line != null ? L[x.line] : null;
    return Math.max(1, Math.round((l && l.duration) || (l && l.text.trim() ? secsOf(l.text) : 0) || x.duration || 3)); };
  // Each tool shows only what it is about: Script the words, Voice the line to read and its recording,
  // Actors who plays, Places where, Scenes the picture and the clip. The Scenes tool keeps the full view.
  const mode = STEP_KEYS[step];
  const pls = adPlaces();
  const placeOf = (j) => pls.length ? pls[Number.isInteger(S[j].place) && S[j].place < pls.length ? S[j].place : 0] : null;
  const lineOf = (j) => S[j].line != null ? L[S[j].line] : null;
  const actorPic = P.actor && P.actor.image ? file(P.actor.image) : "";
  const faceOf = (j) => S[j].cast && S[j].cast.image ? file(S[j].cast.image) : actorPic;
  // the stage: the clip if there is one, else the picture, else what it will start from
  const view = STAGE_VIEW === "img" && s.image ? "img" : STAGE_VIEW === "clip" && s.clip ? "clip" : s.clip ? "clip" : "img";
  const media = view === "clip" ? { kind: "video", src: file(s.clip) } : s.image ? { kind: "img", src: file(s.image) }
    : s.type === "talking" && P.actor.image ? { kind: "img", src: file(P.actor.image), hint: true }
    : P.photos[0] ? { kind: "img", src: file(P.photos[0]), hint: true } : null;
  const place = placeOf(cur);
  const sig = [P.id, mode, cur, media && media.src, s.overlay, words, S.length, !!s.image, !!s.clip, faceOf(cur),
    place && place.image, line && line.converted, line && line.duration].join("|");
  const boardWords = words.trim() ? `<p class="board-words" dir="auto">${esc(words)}</p>` : `<p class="board-empty">${t(mode === "voice" ? "no_words_scene" : "st_silent")}</p>`;
  const phone = mode === "script" ? `<div class="phone board">${s.overlay ? `<span class="phone-ov">${esc(s.overlay)}</span>` : ""}${boardWords}</div>`
    : mode === "voice" ? `<div class="phone board">${boardWords}</div>`
    : mode === "actor" ? `<div class="phone">${faceOf(cur) ? `<img src="${faceOf(cur)}" alt="">` : `<span class="phone-empty">${t("st_no_actor")}</span>`}</div>`
    : mode === "place" ? `<div class="phone">${place ? `<img src="${file(place.image)}" alt="">` : `<span class="phone-empty">${t("st_no_place")}</span>`}</div>`
    : null;
  const st = $("#stage");
  if (st && st.dataset.sig !== sig) {                      // a refresh while a job runs keeps the clip playing
    st.dataset.sig = sig;
    st.innerHTML = `<div class="stage-head">
<span class="spacer"></span>
        ${mode === "scenes" && s.image ? `<div class="seg" role="radiogroup" aria-label="${t("view_what")}"><button role="radio" aria-checked="${view === "img"}" data-sv="img">${t("pipe_pic")}</button><button role="radio" aria-checked="${view === "clip"}" data-sv="clip" ${s.clip ? "" : "disabled"}>${t("pipe_clip")}</button></div>` : ""}
</div>
      <div class="stage-view"><button class="stage-arrow" data-stage-go="-1" ${cur === 0 ? "disabled" : ""} aria-label="${t("prev_scene")}" title="${t("prev_scene")}">‹</button>
      ${phone || `<div class="phone">
        ${media ? media.kind === "video" ? `<video src="${media.src}" controls playsinline preload="metadata"></video>` : `<img src="${media.src}" alt="" class="${media.hint ? "hint" : ""}">` : `<span class="phone-empty">${t("image")}</span>`}
        ${media && media.hint ? `<span class="phone-note">${t("stage_not_made")}</span>` : ""}
        ${s.overlay ? `<span class="phone-ov">${esc(s.overlay)}</span>` : ""}
        ${CFG.subtitles && words && view !== "clip" ? `<span class="phone-words" dir="auto">${esc(words.length > 90 ? words.slice(0, 90) + "…" : words)}</span>` : ""}
      </div>`}
      <button class="stage-arrow" data-stage-go="1" ${cur === S.length - 1 ? "disabled" : ""} aria-label="${t("next_scene")}" title="${t("next_scene")}">›</button></div>`;
    $$("[data-stage-go]").forEach((b) => (b.onclick = () => { stopPlay(); studioGo(cur + +b.dataset.stageGo); }));
    $$("[data-sv]").forEach((b) => (b.onclick = () => { STAGE_VIEW = b.dataset.sv; renderAd(); }));
  }
  // The timeline as an editor's tracks: one column per scene, as wide as its seconds, and a track per layer
  // (text, video, actor, place, voice, music). The track of the tool in use is bright; a block on another
  // track opens that tool on that scene. The video track is where scenes are added and moved (on Script).
  const starts = S.reduce((a, _, j) => (a.push(j ? a[j - 1] + secs(j - 1) : 0), a), []);
  const total = starts[S.length - 1] + secs(S.length - 1);
  const clock = (n) => `${Math.floor(n / 60)}:${String(n % 60).padStart(2, "0")}`;
  const scroll = $("#tl") ? $("#tl").scrollLeft : 0;
  const edit = mode === "script" && !!$("#stage");
  const canPlay = mode === "voice" || mode === "scenes";
  if (!canPlay && PLAY) stopPlay();
  const col = (j) => edit ? 3 + 2 * j : 2 + j;                       // the grid column of scene j
  const cols = `84px ${S.map((_, j) => `${edit ? "18px " : ""}minmax(72px,${secs(j)}fr)`).join(" ")}${edit ? " 56px" : ""}`;
  const own = { text: "script", voice: "voice", actor: "actor", place: "place", video: "scenes" }[mode === "script" ? "text" : mode === "scenes" ? "video" : mode];
  const TRACKS = [["text", ICON_TEXT, 2], ["video", ICON_FILM, 3], ["actor", ICON_USER, 4], ["place", ICON_PIN, 5], ["voice", ICON_MIC, 6], ...(CFG.music ? [["music", ICON_NOTE, 7]] : [])];
  const STEP_OF = { text: 1, video: 5, actor: 3, place: 4, voice: 2, music: 6 };
  const lit = (k) => (k === "text" && mode === "script") || (k === "video" && (mode === "scenes" || mode === "script")) || k === mode;
  const at = (r, c, span) => `grid-row:${r};grid-column:${c}${span ? ` / span ${span}` : ""}`;
  // runs: neighbouring scenes with the same actor (or place) show as one block
  const runs = (key) => S.reduce((out, _, j) => {
    const k = key(j), last = out[out.length - 1];
    if (last && last.k === k) last.n++; else out.push({ k, j, n: 1 });
    return out;
  }, []);
  const span = (r) => edit ? 2 * r.n - 1 : r.n;
  const actorName = (j) => { const id = (S[j].cast && S[j].cast.from_actor) || P.actor.from_actor; const a = (ACTORS || []).find((x) => x.id === id); return a && a.name ? a.name : ""; };
  if (ACTORS === null && !drawStudio.loading) { drawStudio.loading = true; loadActors().then(() => { if ($("#tlwrap")) drawStudio(); }); }
  const head = TRACKS.map(([k, ico, r]) => `<button class="tk-h ${lit(k) ? "on" : ""}" style="${at(r, 1)}" data-tk="${k}" title="${t("tk_" + k)}">${ico}<span>${t("tk_" + k)}</span></button>`).join("");
  const ruler = S.map((_, j) => `<span class="tk-t" style="${at(1, col(j))}">${clock(starts[j])}${j === S.length - 1 ? `<em>${clock(total)}</em>` : ""}</span>`).join("");
  const sceneDone = (j) => { const x = S[j], l = lineOf(j);
    return !!(x.clip && x.image && !picOutdated(x) && faceOf(j) && placeOf(j) && (!l || l.converted)); };
  const doneCols = S.map((_, j) => sceneDone(j) ? `<div class="tk-done" style="grid-row:2 / -1;grid-column:${col(j)}"></div>` : "").join("");
  const allDone = S.length > 0 && S.every((_, j) => sceneDone(j));
  if ($("#finalCta")) {
    $("#finalCta").innerHTML = allDone && STEP_KEYS[step] !== "video" ? `<button class="pill dark sm final-go" id="finalGo">${t("final_go")}</button>` : "";
    if ($("#finalGo")) $("#finalGo").onclick = () => leaveTo(STEP_KEYS.indexOf("video"));
  }
  const rulerDone = S.map((_, j) => `<span class="tk-t" style="${at(1, col(j))}"><span>${clock(starts[j])}${sceneDone(j) ? `<i class="tk-done-mark" title="${t("scene_all_done")}" aria-label="${t("scene_all_done")}">${CHECK_SM}</i>` : ""}</span>${j === S.length - 1 ? `<em>${clock(total)}</em>` : ""}</span>`).join("");
  const colOn = `<div class="tk-col" style="grid-row:2 / -1;grid-column:${col(cur)}"></div>`;
  const playhead = PLAY && PLAY.j != null && PLAY.j < S.length ? `<div class="tk-play" style="grid-row:1 / -1;grid-column:${col(PLAY.j)};--d:${secs(PLAY.j)}"><i></i></div>` : "";
  const blk = (track, j, cls, style, inner, label) => `<button class="tk-b tk-${track} ${lit(track) ? "on" : ""} ${cls}" style="${style}" data-track="${track}" data-j="${j}" aria-label="${esc(label)}">${inner}</button>`;
  const tk_text = S.map((x, j) => { const l = lineOf(j);
    const w = l ? l.text : "";
    return blk("text", j, w || x.overlay ? "" : "empty", at(2, col(j)), `${x.overlay ? `<b>${esc(x.overlay)}</b>` : ""}<span dir="auto">${esc(w.slice(0, 80))}</span>`, `${t("tk_text")} ${j + 1}`); }).join("");
  const tk_video = S.map((x, j) => {
    const run = x.st_image === "running" || x.st_clip === "running", bad = x.st_image === "error" || x.st_clip === "error" || !!x.err;
    const pic = x.image ? file(x.image) : "", old = picOutdated(x);
    return `<button class="tl-seg tk-b tk-video ${lit("video") ? "lit" : ""} ${j === cur ? "sel" : ""} ${pic ? "has-pic" : "todo"} ${old ? "old" : ""} ${bad ? "error" : ""} ${PLAY && PLAY.j === j ? "playing" : ""}" ${old ? `title="${t("pic_outdated")}"` : ""} style="${at(3, col(j))};--d:${secs(j)};${pic ? `background-image:url('${pic}')` : ""}"
        data-seg="${j}" ${edit ? 'draggable="true"' : ""} role="option" aria-selected="${j === cur}" aria-label="${t("scene")} ${j + 1}, ${x.type === "talking" ? t("talking") : t("broll")}, ${secs(j)} s">
      <span class="tl-n">${j + 1}</span><span class="tk-kind">${x.type === "talking" ? ICON_MIC : ICON_TAG}</span>
      ${run ? `<span class="tl-run" aria-label="${t("working")}"></span>` : old ? `<span class="tk-old" aria-label="${t("pic_outdated")}">!</span>` : x.clip ? `<span class="tk-clip">${ICON_PLAY}</span>` : ""}</button>`;
  }).join("");
  const slots = edit ? [...S.map((_, j) => j), S.length].map((k) => `<button class="tl-ins ${k === S.length ? "end" : ""}" style="grid-row:2 / -1;grid-column:${2 + 2 * k}" data-ins="${k}" aria-label="${t("add_scene_here", { n: k + 1 })}" title="${t("add_scene_here", { n: k + 1 })}"><span>+</span></button>`).join("") : "";
  const tk_actor = runs((j) => faceOf(j) || "none").map((r) => blk("actor", r.j, r.k === "none" ? "empty" : "", at(4, col(r.j), span(r)),
    r.k === "none" ? `<span>${t("st_no_actor")}</span>` : `<img src="${r.k}" alt="">${actorName(r.j) ? `<span>${esc(actorName(r.j))}</span>` : ""}`, `${t("tk_actor")} ${r.j + 1}`)).join("");
  const tk_place = runs((j) => { const p = placeOf(j); return p ? p.image : "none"; }).map((r) => blk("place", r.j, r.k === "none" ? "empty" : "", at(5, col(r.j), span(r)),
    r.k === "none" ? `<span>${t("st_no_place")}</span>` : `<img src="${file(r.k)}" alt="">`, `${t("tk_place")} ${r.j + 1}`)).join("");
  const tk_voice = S.map((x, j) => { const l = lineOf(j);
    if (!l) return blk("voice", j, "silent", at(6, col(j)), `<span>${t("tk_silent")}</span>`, `${t("tk_voice")} ${j + 1}`);
    if (l.st === "running") return blk("voice", j, "", at(6, col(j)), `<span class="tl-run"></span>`, `${t("tk_voice")} ${j + 1}`);
    if (!l.converted) return blk("voice", j, "empty", at(6, col(j)), `<span>${t(l.recording ? "tk_convert" : "tk_record")}</span>`, `${t("tk_voice")} ${j + 1}`);
    return blk("voice", j, "done", at(6, col(j)), wave(file(l.converted)), `${t("tk_voice")} ${j + 1}, ${(l.duration || 0).toFixed(1)} s`);
  }).join("");
  const tk_music = !CFG.music ? "" : blk("music", cur, "", `grid-row:7;grid-column:2 / -1`, `<span>${t("tk_music_bar")}</span>`, t("tk_music"));
  $("#tlwrap").innerHTML = `<div class="tl tk ${edit ? "editing" : ""}" id="tl" role="listbox" aria-label="${t("scenes_timeline")}" tabindex="0">
      <div class="tk-grid" style="grid-template-columns:${cols};grid-template-rows:20px 26px 46px 28px 28px 28px${CFG.music ? " 20px" : ""}">
        ${canPlay ? `<button class="tl-play ${PLAY ? "on" : ""}" id="tlPlay" style="${at(1, 1)}" aria-label="${t(PLAY ? "stop_play" : "play_ad")}" title="${t(PLAY ? "stop_play" : "play_ad")}">${PLAY ? ICON_PAUSE : ICON_PLAY_L}</button>` : ""}
        ${colOn}${doneCols}${rulerDone}${head}${tk_text}${tk_video}${slots}${tk_actor}${tk_place}${tk_voice}${tk_music}${playhead}</div></div>
      <div class="tl-menu" id="tlMenu" role="menu" hidden>
        <button role="menuitem" data-new="talking">${ICON_MIC}<span><b>${t("blk_talking")}</b><small>${t("add_talking_sub")}</small></span></button>
        <button role="menuitem" data-new="broll">${ICON_TAG}<span><b>${t("blk_broll")}</b><small>${t("add_broll_sub")}</small></span></button></div>`;
  $("#tl").scrollLeft = scroll;
  if (edit) wireTimelineEdit(S.length);
  // the scene on the video track: select it (and move it, on Script); a block on another track: that tool, that scene
  const open = (track, j) => {
    stopPlay();
    const i = STEP_OF[track];
    if (i === step || (track === "video" && mode === "script") || !reachable(i)) { studioGo(j); return; }
    sessionStorage.setItem("scene_open_" + P.id, String(j));
    leaveTo(i);
  };
  $$("[data-seg]").forEach((b) => (b.onclick = () => open("video", +b.dataset.seg)));
  $$("[data-track]").forEach((b) => (b.onclick = () => open(b.dataset.track, +b.dataset.j)));
  $$("[data-tk]").forEach((b) => (b.onclick = () => open(b.dataset.tk, cur)));
  if ($("#tlPlay")) $("#tlPlay").onclick = () => {
    if (PLAY) { stopPlay(); return; }
    PLAY = {}; const b = $("#tlPlay");
    b.innerHTML = ICON_PAUSE; b.classList.add("on"); b.setAttribute("aria-label", t("stop_play")); b.title = t("stop_play");
    playAt(cur);
  };
  $("#tl").onkeydown = (e) => {
    const rtl = document.dir === "rtl";
    if (e.key === "ArrowRight") { e.preventDefault(); studioGo(cur + (rtl ? -1 : 1), true); }
    if (e.key === "ArrowLeft") { e.preventDefault(); studioGo(cur + (rtl ? 1 : -1), true); }
  };
}
// A scene's picture made before its actor or place changed (pictures made before this was kept never are).
function picOutdated(sc) {
  const m = sc && sc.image && sc.made_from;
  if (!m) return false;
  const pls = adPlaces(), k = Number.isInteger(sc.place) && sc.place < pls.length ? sc.place : 0, here = pls[k];
  const actor = (sc.cast && sc.cast.from_actor) || (P.actor && P.actor.from_actor) || null;
  const place = here ? here.from_place || here.image || null : null;
  return (m.actor ?? null) !== actor || (m.place ?? null) !== place;
}
// The shape of a voice, drawn from the audio itself (read once per file, then kept).
const WAVES = new Map();
let WAVE_CTX = null;
function wave(url) {
  const peaks = WAVES.get(url);
  if (peaks === undefined) {
    WAVES.set(url, null);
    fetch(url).then((r) => r.arrayBuffer()).then((buf) => {
      WAVE_CTX = WAVE_CTX || new (window.AudioContext || window.webkitAudioContext)();
      return WAVE_CTX.decodeAudioData(buf);
    }).then((audio) => {
      const d = audio.getChannelData(0), n = 60, step = Math.floor(d.length / n) || 1, out = [];
      for (let i = 0; i < n; i++) { let m = 0; for (let k = i * step; k < (i + 1) * step && k < d.length; k += 16) m = Math.max(m, Math.abs(d[k])); out.push(m); }
      const top = Math.max(...out, 0.01);
      WAVES.set(url, out.map((v) => v / top));
      if ($("#tlwrap")) drawStudio();
    }).catch(() => WAVES.set(url, []));
  }
  const p = WAVES.get(url);
  if (!p || !p.length) return `<span class="tk-wave-flat"></span>`;
  return `<svg class="tk-wave" viewBox="0 0 ${p.length * 3} 20" preserveAspectRatio="none" aria-hidden="true">${p.map((v, i) => { const h = Math.max(1.5, v * 18); return `<rect x="${i * 3}" y="${(20 - h) / 2}" width="2" height="${h}" rx="1"/>`; }).join("")}</svg>`;
}
addEventListener("resize", () => { if (P && STUDIO_KEYS.includes(STEP_KEYS[step]) && $("#main").dataset.studio !== String(inStudio())) renderAd(); });

function renderFoot() {
  if (!$("#foot")) return;
  if (inStudio()) { $("#foot").innerHTML = ""; return; }    // the studio moves with its step bar; Script saves when you leave it
  const { done } = progress();
  const isScript = step === 1;
  const canNext = isScript ? !!(draft && draft.scenes.length) : done[step];
  const last = step === LAST_STEP;
  $("#foot").innerHTML = `${step > 0 ? `<button class="pill ghost" id="prev">${t("back")}</button>` : "<span></span>"}
    <span class="foot-hint">${!canNext && !last ? t("hint_" + STEP_KEYS[step]) : ""}</span>
    ${last ? `<button class="pill ghost" id="toHome">${t("my_ads")}</button>`
      : `<button class="pill dark" id="next" ${canNext ? "" : "disabled"}>${isScript && dirty ? t("save_continue") : t("continue")}</button>`}`;
  if ($("#prev")) $("#prev").onclick = () => leaveTo(step - 1);
  if ($("#toHome")) $("#toHome").onclick = goHome;
  if ($("#next")) $("#next").onclick = quiet(async () => {
    if (isScript && dirty && !(await saveScript())) return;
    goStep(step + 1);
  });
}

// ------------------------------------------------------------------ 1 · product
function renderProduct() {
  $("#body").innerHTML = `
    <div class="photos">
      ${P.photos.map((ph, k) => `<figure class="photo"><img src="${file(ph)}" alt="${t("photo")} ${k + 1}">
        <button class="icon-btn x" data-delphoto="${k}" title="${t("remove_photo")}" aria-label="${t("remove_photo")} ${k + 1}">✕</button></figure>`).join("")}
      <label class="add-photo" id="dropZone"><input type="file" id="photoIn" accept="image/*" multiple>
        <span class="plus">+</span><span>${P.photos.length ? t("add_photos") : t("drop_photos")}</span></label>
    </div>
    <div class="fields">
      <div class="brand-box"><span class="field-label">${t("brand")}</span>
        <div class="brand-grid" id="brandGrid"><span class="muted">${t("loading")}</span></div></div>
      <label>${t("info")}<textarea id="info" rows="4" dir="auto" placeholder="${t("info_ph")}">${esc(P.info)}</textarea></label>
      <div class="quality-box"><span class="field-label">${t("q_title")}</span>
        <div class="choices quality" role="radiogroup" aria-label="${t("q_title")}">${["standard", "hd"].map((q) => {
          const locked = q === "hd" && P.hd_ok === false;
          return `<button class="choice ${quality() === q ? "on" : ""} ${locked ? "locked" : ""}" role="radio" aria-checked="${quality() === q}" data-q="${q}" ${locked ? "aria-disabled=\"true\"" : ""}>
          <b>${t("q_" + q)}${locked ? `<span class="q-lock">${t("q_paid")}</span>` : ""}</b><span>${t("q_" + q + "_sub")}</span></button>`; }).join("")}</div>
        <p class="muted small">${P.hd_ok === false ? `${t("q_free_note")} <a class="link" href="/#pricing">${t("see_plans")}</a>` : t("q_note")}</p></div>
    </div>`;
  $$("[data-q]").forEach((b) => (b.onclick = quiet(async () => {
    if (b.getAttribute("aria-checked") === "true" || b.classList.contains("locked")) return;
    P = await putJSON(`/api/projects/${P.id}`, { quality: b.dataset.q }); renderAd(); toast(t("saved"));
  })));
  let saveTimer = null;
  const save = () => { clearTimeout(saveTimer); saveTimer = setTimeout(quiet(async () => {
    if (!$("#info") || $("#info").value === P.info) return;
    P = await putJSON(`/api/projects/${P.id}`, { info: $("#info").value }); toast(t("saved"));
    // an ad without a name of its own is named from these details: show it everywhere
    if ($("#adName") && document.activeElement !== $("#adName")) $("#adName").value = P.name;
    refreshSide();
  }), 400); };
  $("#info").oninput = save;
  drawBrands();
  const dz = $("#dropZone");
  ["dragenter", "dragover"].forEach((e) => dz.addEventListener(e, () => dz.classList.add("over")));
  ["dragleave", "drop"].forEach((e) => dz.addEventListener(e, () => dz.classList.remove("over")));
  $("#photoIn").onchange = quiet(async (e) => {
    if (!e.target.files.length) return;
    const fd = new FormData(); [...e.target.files].forEach((f) => fd.append("photos", f));
    P = await api(`/api/projects/${P.id}/photos`, { method: "POST", body: fd }); renderAd(); toast(t("photos_added"));
  });
  $$("[data-delphoto]").forEach((b) => (b.onclick = quiet(async () => {
    if (!(await confirmBox(t("remove_photo_q"), t("remove_photo_text"), t("remove")))) return;
    P = await del(`/api/projects/${P.id}/photos/${b.dataset.delphoto}`); renderAd(); toast(t("photo_removed"));
  })));
}

// The account's brands: name, description, logo. Picked once per ad, like an actor or a place: click a
// brand's card to use it (click it again to use none); a new brand is made in My brands.
async function drawBrands() {
  let list = [];
  try { list = await api("/api/brands"); } catch (_) { return; }
  const grid = $("#brandGrid"); if (!grid) return;
  grid.innerHTML = `<button class="brand-tile new" id="newBrandBtn"><span class="brand-logo"><span class="plus">+</span></span><span>${t("libp_new_brand")}</span></button>`
    + list.map((b) => {
      const sel = b.id === P.brand_id;
      return `<button class="brand-tile ${sel ? "sel" : ""}" data-brand="${b.id}" aria-pressed="${sel}" title="${esc(b.description || b.name)}">
        <span class="brand-logo">${b.has_logo ? `<img src="/api/brands/${b.id}/logo?v=${Math.round(b.created)}" alt="">` : `<b>${esc((b.name[0] || "?").toUpperCase())}</b>`}
          ${sel ? `<span class="cast-check"><i aria-hidden="true">✓</i></span>` : ""}</span>
        <span class="brand-name">${esc(b.name)}</span></button>`;
    }).join("");
  $$("[data-brand]").forEach((b) => (b.onclick = quiet(async () => {
    const id = +b.dataset.brand === P.brand_id ? 0 : +b.dataset.brand;
    P = await putJSON(`/api/projects/${P.id}`, id ? { brand_id: id } : { brand_id: 0, brand: "" });
    toast(t("saved")); drawBrands(); refreshSide();
    if ($("#adName") && document.activeElement !== $("#adName")) $("#adName").value = P.name;
  })));
  $("#newBrandBtn").onclick = () => libCreateFromAd("brands");
}

// ------------------------------------------------------------------ 2 · script = the scenes
// The person pastes their text, the AI plans it into scenes (said to the camera, or a product shot with the
// voice over it) with the words of each. The person then shapes the flow: words, type, order, split, merge,
// add, delete. How each scene is directed (pose, gesture, framing, English meaning) stays hidden from
// customers; admins see it to tune it.
const SCENE_SECS = { talking: 12, broll: 10 };
const secsOf = (txt) => Math.round((txt || "").trim().split(/\s+/).filter(Boolean).length / 2.6);
function cardsOf(d) {
  return (d.scenes || []).map((s) => ({ s: { ...s }, text: s.line != null && d.lines[s.line] ? d.lines[s.line].text : "" }));
}
// cards -> the script the server stores: one line per scene that has words, in the order of the scenes
function fromCards(cards) {
  const lines = [], scenes = [];
  for (const c of cards) {
    const s = { ...c.s };
    if (s.type === "talking" || c.text.trim()) { lines.push({ text: c.text }); s.line = lines.length - 1; }
    else s.line = null;                                   // a silent product shot
    scenes.push(s);
  }
  return { actor_prompt: draft ? draft.actor_prompt || "" : "", sheet: draft ? draft.sheet || {} : {}, lines, scenes };
}
const blankScene = (type) => ({ type, line: null, image_prompt: "", motion_prompt: "", overlay: "", duration: 3, meaning: "", emotion: "", shot: "", cue: "", camera: "", setting: "", subtitles: true });
const CAMERAS = ["", "static", "slow push-in", "slow pull-out", "slow orbit", "slow pan", "handheld", "tracking"];

function renderScript() {
  if (!draft) draft = { actor_prompt: "", lines: [], scenes: [] };
  const cards = cardsOf(draft);
  const cur = studioCur(cards.length);
  const pick = (j) => sessionStorage.setItem("scene_open_" + P.id, String(Math.max(0, j)));
  const has = cards.length > 0;
  const admin = !!(ME && ME.is_admin);
  const fmt = P.format || "auto";
  const planBox = `
      <div class="formats" role="radiogroup" aria-label="${t("fmt_title")}"><span class="muted">${t("fmt_title")}</span>
        ${["auto", "try_on", "review", "unboxing", "offer"].map((f) => `<button role="radio" class="fmt" aria-checked="${f === fmt}" data-fmt="${f}" title="${esc(t("fmt_" + f + "_sub"))}">${t("fmt_" + f)}</button>`).join("")}</div>
      <textarea id="pasteText" rows="8" dir="auto" placeholder="${t("paste_ph")}"></textarea>
      <div class="row"><button class="pill dark" id="planText">${t("plan_ai", { n: cr(PRICE().plan || 2) })}</button></div>`;
  // two to-the-camera scenes in a row that fit in one clip: suggest making them one (one take, smoother)
  const joinable = (j) => j < cards.length - 1 && cards[j].s.type === "talking" && cards[j + 1].s.type === "talking"
    && secsOf(cards[j].text + " " + cards[j + 1].text) <= SCENE_SECS.talking;
  const card = (c, j) => {
    const secs = c.text.trim() ? secsOf(c.text) : 0;
    const long = secs > SCENE_SECS[c.s.type];
    const silent = c.s.type === "broll" && !c.text.trim();
    return `<div class="scene-card ${c.s.type}" data-card="${j}">
      <div class="sc-top"><span class="n">${j + 1}</span>
        <div class="seg" role="radiogroup" aria-label="${t("scene_type")}">
          <button role="radio" aria-checked="${c.s.type === "talking"}" data-type="${j}" data-v="talking">${t("blk_talking")}</button>
          <button role="radio" aria-checked="${c.s.type === "broll"}" data-type="${j}" data-v="broll">${t("blk_broll")}</button></div>
        <span class="spacer"></span>
        <button class="icon-btn" data-mv="${j}" data-d="-1" ${j === 0 ? "disabled" : ""} title="${t("move_up")}" aria-label="${t("move_up")}">↑</button>
        <button class="icon-btn" data-mv="${j}" data-d="1" ${j === cards.length - 1 ? "disabled" : ""} title="${t("move_down")}" aria-label="${t("move_down")}">↓</button>
        <button class="icon-btn" data-del="${j}" title="${t("delete_scene")}" aria-label="${t("delete_scene")} ${j + 1}">✕</button></div>
      <label class="sr-only" for="say${j}">${t("sc_words")}</label>
      <textarea id="say${j}" class="derja" data-say="${j}" rows="2" dir="auto" placeholder="${t(c.s.type === "talking" ? "sc_words_ph" : "sc_voiceover_ph")}">${esc(c.text)}</textarea>
      ${long ? `<p class="warn small">${t("sc_too_long", { n: SCENE_SECS[c.s.type] })}</p>` : ""}
      ${joinable(j) ? `<p class="hint small">${t("sc_join_hint")} <button class="link" data-merge="${j}">${t("sc_merge")}</button></p>` : ""}
      <div class="sc-row">
        <label class="sc-label">${t("on_screen")}<input data-ov="${j}" value="${esc(c.s.overlay)}" placeholder="${t("ov_ph")}" dir="auto"></label>
        ${silent ? `<label class="sc-label">${t("seconds")}<input data-dur="${j}" type="number" step="0.5" min="1" max="10" value="${c.s.duration ?? 3}"></label>` : ""}
        <span class="spacer"></span>
        <button class="link" data-split="${j}" ${c.text.trim().split(/\s+/).length < 4 ? "disabled" : ""}>${t("sc_split")}</button>
        ${j < cards.length - 1 && !joinable(j) ? `<button class="link" data-merge="${j}">${t("sc_merge")}</button>` : ""}</div>
      ${admin ? `<details class="direction"><summary>${t("sc_direction")}</summary>
        <label>${t("blk_meaning")}<textarea data-f="meaning" data-c="${j}" rows="1" dir="ltr">${esc(c.s.meaning || "")}</textarea></label>
        <label>${t(c.s.type === "broll" ? "how_moves" : "how_acts")}<textarea data-f="motion_prompt" data-c="${j}" rows="2" dir="ltr" placeholder="${t("prompt_auto")}">${esc(c.s.motion_prompt)}</textarea></label>
        <label>${t("what_we_see")}<textarea data-f="image_prompt" data-c="${j}" rows="2" dir="ltr" placeholder="${t("prompt_auto")}">${esc(c.s.image_prompt)}</textarea></label>
        <div class="two"><label>${t("blk_emotion")}<input data-f="emotion" data-c="${j}" value="${esc(c.s.emotion || "")}" dir="ltr"></label>
          <label>${t("blk_shot")}<select data-f="shot" data-c="${j}">${["", "medium", "full", "close"].map((v) => `<option value="${v}" ${(c.s.shot || "") === v ? "selected" : ""}>${v ? t("shot_" + v) : t("shot_auto")}</option>`).join("")}</select></label>
          <label>${t("blk_cue")}<input data-f="cue" data-c="${j}" value="${esc(c.s.cue || "")}" dir="auto"></label></div>
        <div class="two"><label>${t("blk_camera")}<select data-f="camera" data-c="${j}">${CAMERAS.map((v) => `<option value="${v}" ${(c.s.camera || "") === v ? "selected" : ""}>${v || t("shot_auto")}</option>`).join("")}</select></label>
          <label>${t("blk_setting")}<input data-f="setting" data-c="${j}" value="${esc(c.s.setting || "")}" dir="ltr"></label></div>
        <label class="sw-row"><span>${t("blk_subtitles")}</span><input type="checkbox" class="sw" role="switch" data-subs="${j}" ${c.s.subtitles !== false ? "checked" : ""}></label></details>` : ""}
    </div>`;
  };
  const studioOn = has && inStudio();
  const newBtn = `<button class="pill ghost sm" id="newScript">${t("new_script")}</button>`;
  const addRow = `<button class="pill ghost sm" data-add="talking">+ ${t("add_talking")}</button>
        <button class="pill ghost sm" data-add="broll">+ ${t("add_broll")}</button>`;
  const sheetFields = `<label>${t("actor_desc")}<textarea data-k="actor_prompt" rows="2" dir="ltr" placeholder="${t("prompt_auto")}">${esc(draft.actor_prompt)}</textarea></label>
        ${["wardrobe", "place", "light"].map((k) => `<label>${t("sheet_" + k)}<textarea data-sheet="${k}" rows="1" dir="ltr" placeholder="${t("prompt_auto")}">${esc((draft.sheet || {})[k] || "")}</textarea></label>`).join("")}
        <label>${t("sheet_ambience")}<select data-sheet="ambience">${["", "street", "market", "shop", "cafe", "gym", "home", "beach", "none"].map((v) => `<option value="${v}" ${((draft.sheet || {}).ambience || "") === v ? "selected" : ""}>${v || t("shot_auto")}</option>`).join("")}</select></label>`;
  if (studioOn) adbar(`${newBtn}${admin ? `<button class="pill ghost sm" id="sheetBtn">${t("sheet_title")}</button>` : ""}`);
  $("#body").innerHTML = studioOn ? `<div class="scene-list">${card(cards[cur], cur)}</div>`
    : has ? `
      <div class="new-script">${newBtn}</div>
      <div class="scene-list">${cards.map(card).join("")}</div>
      <div class="row add-row">${addRow}</div>
      ${admin ? `<details class="direction"><summary>${t("sheet_title")}</summary>${sheetFields}</details>` : ""}`
    : `<div class="paste first">${planBox}</div>`;
  const wireSheet = (root) => {
    $$("[data-k]", root).forEach((x) => (x.oninput = () => { draft.actor_prompt = x.value; dirty = true; renderFoot(); }));
    $$("[data-sheet]", root).forEach((x) => (x.oninput = x.onchange = () => { draft.sheet = { ...(draft.sheet || {}), [x.dataset.sheet]: x.value }; dirty = true; renderFoot(); }));
  };
  if ($("#sheetBtn")) $("#sheetBtn").onclick = () => openSheet(t("sheet_title"), (root) => { root.innerHTML = `<div class="sheet-form">${sheetFields}</div>`; wireSheet(root); }, false);

  // every change goes through the cards, then back into the draft
  const commit = (list, again = true) => {
    draft = fromCards(list); dirty = true;
    if (again) { renderAd(); return; }          // the studio redraws the timeline and the preview too
    renderFoot(); if (inStudio()) drawStudio();
  };
  if ($("#newScript")) $("#newScript").onclick = async () => {
    if (!(await confirmBox(t("new_script_q"), t("new_script_text"), t("new_script_ok")))) return;
    draft = { actor_prompt: draft.actor_prompt || "", lines: [], scenes: [] }; dirty = true;
    renderAd(); const f = $("#pasteText"); if (f) f.focus();
  };
  $$("[data-fmt]").forEach((b) => (b.onclick = quiet(async () => {
    if (b.dataset.fmt === (P.format || "auto")) return;
    const typed = $("#pasteText") ? $("#pasteText").value : "";
    P = await putJSON(`/api/projects/${P.id}`, { format: b.dataset.fmt });
    renderScript(); if ($("#pasteText")) $("#pasteText").value = typed;
  })));
  const paste = $("#pasteText");
  if (paste) {
    $("#planText").onclick = paid(async () => {
      if (!paste.value.trim()) { needText(paste, t("need_script_text")); return; }
      toast(t("plan_wait"));
      const sc = await api(`/api/projects/${P.id}/script/plan`, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ text: paste.value }) });
      draft = { actor_prompt: draft.actor_prompt || "", lines: sc.lines, scenes: sc.scenes };
      dirty = true; pick(0); renderAd();
      toast(t("plan_done", { n: sc.scenes.length, s: Math.round(sc.seconds) }));
    });
  }

  $$("[data-say]").forEach((x) => (x.oninput = () => {
    cards[+x.dataset.say].text = x.value; commit(cards, false);
  }));
  $$("[data-ov]").forEach((x) => (x.oninput = () => { cards[+x.dataset.ov].s.overlay = x.value; commit(cards, false); }));
  $$("[data-dur]").forEach((x) => (x.oninput = () => { cards[+x.dataset.dur].s.duration = +x.value || 3; commit(cards, false); }));
  $$("[data-f]").forEach((x) => (x.oninput = x.onchange = () => { cards[+x.dataset.c].s[x.dataset.f] = x.value; commit(cards, false); }));
  $$("[data-subs]").forEach((x) => (x.onchange = () => { cards[+x.dataset.subs].s.subtitles = x.checked; commit(cards, false); }));
  wireSheet(document);
  $$("[data-type]").forEach((b) => (b.onclick = () => {
    const c = cards[+b.dataset.type]; if (c.s.type === b.dataset.v) return;
    c.s.type = b.dataset.v; c.s.image_prompt = ""; c.s.motion_prompt = ""; c.s.shot = "";   // a new kind of shot: our defaults
    commit(cards);
  }));
  $$("[data-mv]").forEach((b) => (b.onclick = () => {
    const j = +b.dataset.mv, k = j + +b.dataset.d;
    [cards[j], cards[k]] = [cards[k], cards[j]]; pick(k); commit(cards);
  }));
  $$("[data-del]").forEach((b) => (b.onclick = () => { const j = +b.dataset.del; cards.splice(j, 1); pick(Math.min(j, cards.length - 1)); commit(cards); }));
  $$("[data-add]").forEach((b) => (b.onclick = () => {
    cards.push({ s: blankScene(b.dataset.add), text: "" }); pick(cards.length - 1); commit(cards);
    const f = $(`[data-say='${cards.length - 1}']`); if (f) f.focus();
  }));
  // split where the cursor is (or at the sentence nearest the middle), merge with the next scene
  $$("[data-split]").forEach((b) => (b.onclick = () => {
    const j = +b.dataset.split, c = cards[j], ta = $(`[data-say='${j}']`), txt = c.text;
    let at = ta && ta.dataset.cur ? +ta.dataset.cur : -1;
    if (!(at > 0 && at < txt.length)) {
      const marks = [...txt.matchAll(/[.!?؟,،;:]\s/g)].map((m) => m.index + 1);
      const spaces = [...txt.matchAll(/\s/g)].map((m) => m.index);
      const pool = marks.length ? marks : spaces;
      at = pool.reduce((best, k) => (Math.abs(k - txt.length / 2) < Math.abs(best - txt.length / 2) ? k : best), pool[0] || 0);
    }
    const a = txt.slice(0, at).trim().replace(/[\s,،;:]+$/, ""), z = txt.slice(at).trim();
    if (!a || !z) return;
    const second = { ...c.s, image_prompt: "", overlay: "", cue: "" };
    if (c.s.cue && z.toLowerCase().includes(c.s.cue.toLowerCase())) { second.overlay = c.s.overlay; second.cue = c.s.cue; c.s.overlay = ""; c.s.cue = ""; }
    c.text = a; cards.splice(j + 1, 0, { s: second, text: z }); commit(cards);
  }));
  $$("[data-say]").forEach((ta) => { ta.onkeyup = ta.onclick = ta.onselect = () => { ta.dataset.cur = ta.selectionStart; }; });
  $$("[data-merge]").forEach((b) => (b.onclick = () => {
    const j = +b.dataset.merge, c = cards[j], n = cards[j + 1];
    c.text = [c.text.trim(), n.text.trim()].filter(Boolean).join(" ");
    if (!c.s.overlay && n.s.overlay) { c.s.overlay = n.s.overlay; c.s.cue = n.s.cue; }
    cards.splice(j + 1, 1); commit(cards);
  }));
}

async function saveScript() {
  const sh = draft.sheet || {};
  const clean = { actor_prompt: draft.actor_prompt, sheet: { wardrobe: sh.wardrobe || "", place: sh.place || "", light: sh.light || "", ambience: sh.ambience || "" },
    lines: draft.lines.map((l) => ({ text: l.text })),
    scenes: draft.scenes.map((s) => ({ type: s.type, line: s.line, image_prompt: s.image_prompt, motion_prompt: s.motion_prompt, overlay: s.overlay, duration: s.duration,
      meaning: s.meaning || "", emotion: s.emotion || "", shot: s.shot || "", cue: s.cue || "", camera: s.camera || "", setting: s.setting || "", subtitles: s.subtitles !== false,
      place: Number.isInteger(s.place) && s.place > 0 ? s.place : null })) };
  try {
    P = await putJSON(`/api/projects/${P.id}/script`, clean);
    draft = JSON.parse(JSON.stringify(P.script)); dirty = false; toast(t("script_saved")); return true;
  } catch (_) { return false; }
}

// ------------------------------------------------------------------ 3 · voice
async function renderVoice() {
  const L = P.script.lines;
  const studioOn = inStudio();
  const curLine = studioOn ? P.script.scenes[studioCur(P.script.scenes.length)].line : null;
  const chooser = `<section class="voice-choose" aria-labelledby="vcTitle">
      <h3 id="vcTitle">${t("vc_title")}</h3><p class="muted">${t("vc_sub")}</p>
      <div class="voice-grid" id="voiceGrid" role="radiogroup" aria-labelledby="vcTitle"><span class="muted">${t("loading")}</span></div>
    </section>`;
  const tips = `<ul><li>${t("tip_place")}</li><li>${t("tip_tone")}</li><li>${t("tip_hands")}</li></ul>`;
  const prompt = (l, i, lean) => `<div class="prompt ${lean ? "lean" : ""} ${recLine === i ? "is-rec" : ""}" data-prompt="${i}">
      ${lean ? (badge(l.st) ? `<div class="p-top">${badge(l.st)}</div>` : "") : `<div class="p-top"><span class="n">${i + 1}</span>${blockKind(i)}${badge(l.st)}</div>
      <p class="say" dir="auto">${esc(l.text)}</p>`}
      <div class="p-row">
        <button class="rec" data-rec="${i}" aria-label="${t("record")} ${i + 1}"></button>
        <span class="rec-label" data-timer="${i}">${l.recording ? t("record_again") : t("record")}</span>
        ${i > 0 && (L[i - 1].converted || L[i - 1].recording) ? `<button class="link prev-end" data-prev="${i - 1}">▶ ${t("hear_prev")}</button>` : ""}
        <span class="spacer"></span>
        ${l.recording ? `<div class="take"><small>${t("your_rec")}</small><audio controls preload="none" src="${file(l.recording)}"></audio></div>` : ""}
        ${l.converted ? `<div class="take"><small>${t("ai_voice")} <span class="dim">${l.duration.toFixed(1)} s</span></small><audio controls preload="none" src="${file(l.converted)}"></audio></div>` : ""}
      </div>
      <div class="p-links"><label class="icon-btn tool file-link" title="${t("upload_audio_t")}" aria-label="${t("upload_audio_t")}">${ICON_UPLOAD}<input type="file" accept="audio/*" data-up-audio="${i}"></label>
        ${l.recording && l.st !== "running" && l.converted ? `<button class="icon-btn tool" data-conv="${i}" title="${t("convert_again")}" aria-label="${t("convert_again")}">${ICON_REDO}</button>` : ""}</div>
      ${l.recording && !l.converted && l.st !== "running" ? `<div class="confirm-row"><span>${t("listen_first")}</span>
        <button class="pill dark sm" data-conv="${i}">${t("convert_keep", { n: cr(voicePrice(l.rec_secs)) })}</button></div>` : ""}
      ${l.err ? `<div class="err" role="alert">${esc(errText(l.err))}</div>` : ""}</div>`;
  const takeCard = () => `<div class="prompt take-card ${recLine === "take" ? "is-rec" : ""}" data-prompt="take">
      <div class="p-top"><strong>${t("take_title")}</strong>${badge(takeState(L))}</div>
      <p class="muted">${t("take_hint")}</p>
      <ol class="say-all" dir="auto">${L.map((l) => `<li>${esc(l.text)}</li>`).join("")}</ol>
      <div class="p-row">
        <button class="rec" data-rec="take" aria-label="${t("record")}"></button>
        <span class="rec-label" data-timer="take">${P.take ? t("record_again") : t("record")}</span>
        <span class="spacer"></span>
        ${P.take ? `<div class="take"><small>${t("your_rec")}</small><audio controls preload="none" src="${file(P.take)}"></audio></div>` : ""}
      </div>
      ${P.take_new && takeState(L) !== "running" ? `<div class="confirm-row"><span>${t("listen_first")}</span>
        <button class="pill dark sm" id="convTake">${t("convert_keep", { n: cr(voicePrice(P.take_secs)) })}</button></div>` : ""}
      <div class="p-links"><label class="icon-btn tool file-link" title="${t("upload_audio_t")}" aria-label="${t("upload_audio_t")}">${ICON_UPLOAD}<input type="file" accept="audio/*" data-up-audio="take"></label></div>
    </div>`;
  const key = (v) => (v === "take" ? "take" : +v);
  const wire = (root) => {
    $$("[data-prev]", root).forEach((b) => (b.onclick = () => playEnd(+b.dataset.prev, b)));
    $$("[data-rec]", root).forEach((b) => (b.onclick = () => toggleRecord(key(b.dataset.rec))));
    $$("[data-conv]", root).forEach((b) => (b.onclick = paid(() => post(`/api/projects/${P.id}/lines/${b.dataset.conv}/convert`))));
    if ($("#convTake", root)) $("#convTake", root).onclick = paid(() => post(`/api/projects/${P.id}/take/convert`));
    $$("[data-up-audio]", root).forEach((inp) => (inp.onchange = async () => {
      const f = inp.files[0]; inp.value = "";
      if (f && (await ensureVoiceConsent())) sendAudio(key(inp.dataset.upAudio), f, f.name);
    }));
  };
  if (studioOn) {
    // this scene only; the voice, one take and the tips are for the whole ad
    const vname = (window.VOICES || []).find((v) => v.voice_id === P.voice_id);
    adbar(`<button class="pill ghost sm" id="oneTake">${t("or_one_take")}</button>`);
    $("#body").innerHTML = `<button class="voice-row" id="pickVoice"><span class="vr-ico">${ICON_MIC}</span><span class="vr-txt"><small>${t("vc_title_short")}</small><b>${vname ? esc(vname.name) : t("vc_pick")}</b></span><span class="vr-go" aria-hidden="true">›</span></button>
      ${curLine == null ? `<p class="muted">${t("no_words_scene")}</p>` : prompt(L[curLine], curLine, true)}
      <div class="rec-tips tips-pop" id="tipsPop" hidden><b>${t("tips_title")}</b>${tips}</div>`;
    const lbl = $("#body .rec-label");
    if (lbl) lbl.insertAdjacentHTML("afterend", `<button class="info-btn" id="recTips" aria-expanded="false" aria-controls="tipsPop" aria-label="${t("tips_title")}" title="${t("tips_title")}">i</button>`);
    wire($("#body"));
    $("#pickVoice").onclick = () => openSheet(t("vc_title"), (root) => { root.innerHTML = chooser; drawVoices(); });
    $("#oneTake").onclick = () => openSheet(t("take_title"), (root) => { root.innerHTML = takeCard(); wire(root); });
    if ($("#recTips")) $("#recTips").onclick = () => {
      const pop = $("#tipsPop"), open = pop.hidden;
      pop.hidden = !open; $("#recTips").setAttribute("aria-expanded", String(open));
    };
    if (!window.VOICES) api("/api/voices").then((v) => { window.VOICES = v; if (inStudio() && STEP_KEYS[step] === "voice") renderVoice(); }).catch(() => {});
    return;
  }
  $("#body").innerHTML = `${chooser}
    <h3 class="rec-title">${t("rec_title")}</h3>
    <div class="rec-tips"><b>${t("tips_title")}</b>${tips}</div>
    <div class="prompts">${L.map(prompt).join("")}</div>
    <details class="one-take" ${P.take ? "open" : ""}><summary>${t("or_one_take")}</summary>${takeCard()}</details>`;
  wire($("#body"));
  drawVoices();
}

// What a block is (said to the camera, or the voice over a product shot), from the scenario.
function blockKind(i) {
  const s = P.script.scenes.find((x) => x.line === i);
  return s ? `<span class="chip ${s.type}">${t(s.type === "talking" ? "blk_talking" : "blk_broll")}</span>` : "";
}
// The last 2 seconds of the block before, to start the next one in the same tone (as voice actors do).
let prevClip = null;
function playEnd(i, btn) {
  const l = P.script.lines[i];
  const secs = l.converted ? l.duration : l.rec_secs;
  if (prevClip) { prevClip.pause(); prevClip = null; }
  prevClip = new Audio(file(l.converted || l.recording));
  const go = () => { try { prevClip.currentTime = Math.max(0, (secs || prevClip.duration || 0) - 2); } catch (_) {} prevClip.play().catch(() => {}); };
  btn.classList.add("on"); prevClip.onended = prevClip.onerror = () => btn.classList.remove("on");
  if (prevClip.readyState >= 1) go(); else prevClip.onloadedmetadata = go;
}

// The voice picker: every voice with its free sample, the chosen one clearly marked.
let sample = null;
async function drawVoices() {
  let voices;
  try { voices = window.VOICES || (window.VOICES = await api("/api/voices")); } catch (_) { return; }
  const grid = $("#voiceGrid"); if (!grid) return;
  // a saved voice that no longer exists (e.g. the test-mode voice after switching to real mode): take the first
  if (voices[0] && !voices.some((v) => v.voice_id === P.voice_id)) {
    try { P = await putJSON(`/api/projects/${P.id}`, { voice_id: voices[0].voice_id }); } catch (_) {}
  }
  const cur = P.voice_id;
  grid.innerHTML = voices.map((v) => `<div class="vcard ${v.voice_id === cur ? "on" : ""}">
      <button class="vplay" data-play="${esc(v.preview)}" ${v.preview ? "" : "disabled"} aria-label="${t("vc_listen")} ${esc(v.name)}" title="${v.preview ? t("vc_listen") : t("vc_no_sample")}"></button>
      <button class="vpick" role="radio" aria-checked="${v.voice_id === cur}" data-voice="${v.voice_id}">
        <b>${esc(v.name)}</b><small>${esc(v.about || "")}</small>
        <span class="vstate">${v.voice_id === cur ? "✓ " + t("vc_chosen") : t("vc_choose")}</span></button></div>`).join("");
  $$("[data-play]").forEach((b) => (b.onclick = () => {
    const playing = b.classList.contains("on");
    if (sample) { sample.pause(); sample = null; }
    $$(".vplay.on").forEach((x) => x.classList.remove("on"));
    if (playing) return;                       // second press stops it
    sample = new Audio(b.dataset.play); b.classList.add("on");
    sample.onended = sample.onerror = () => b.classList.remove("on");
    sample.play().catch(() => b.classList.remove("on"));
  }));
  $$("[data-voice]").forEach((b) => (b.onclick = quiet(async () => {
    if (b.dataset.voice === P.voice_id) return;
    const done = P.script.lines.some((l) => l.converted);
    if (done && !(await confirmBox(t("vc_change_q"), t("vc_change_text"), t("vc_change")))) return;
    P = await putJSON(`/api/projects/${P.id}`, { voice_id: b.dataset.voice });
    toast(t("voice_changed")); drawVoices();
  })));
}

async function toggleRecord(i) {
  if (recorder) { recorder.stop(); return; }
  if (!ME.voice_consent) {           // first time: ask, then let the person press record when ready
    if (await ensureVoiceConsent()) toast(t("voice_ready"));
    return;
  }
  let stream;
  try { stream = await navigator.mediaDevices.getUserMedia({ audio: { echoCancellation: true, noiseSuppression: true } }); }
  catch (e) { toast(t("no_mic"), true); return; }
  const chunks = [];
  recorder = new MediaRecorder(stream);
  recLine = i; recStart = Date.now();
  recorder.ondataavailable = (e) => chunks.push(e.data);
  recorder.onstop = async () => {
    stream.getTracks().forEach((tr) => tr.stop());
    clearInterval(recTick);
    const type = recorder.mimeType || "audio/webm";
    recorder = null; recLine = null;
    await sendAudio(i, new Blob(chunks, { type }), type.includes("ogg") ? "rec.ogg" : type.includes("mp4") ? "rec.m4a" : "rec.webm");
  };
  recorder.start();
  $$("[data-prompt]").forEach((p) => p.classList.toggle("is-rec", p.dataset.prompt === String(i)));
  $$("[data-rec]").forEach((b) => { const on = b.dataset.rec === String(i); b.classList.toggle("on", on); b.disabled = !on; b.setAttribute("aria-label", on ? t("stop") : t("record")); });
  const lab = $(`[data-timer='${i}']`); lab.classList.add("timer");
  const tick = () => { const s = Math.floor((Date.now() - recStart) / 1000); lab.textContent = `${t("stop")}  ${Math.floor(s / 60)}:${String(s % 60).padStart(2, "0")}`; };
  tick(); recTick = setInterval(tick, 250);
}
// The one-take card's status: what all the lines say together.
function takeState(L) {
  if (L.some((l) => l.st === "running")) return "running";
  if (P.take_new) return "idle";
  if (L.some((l) => l.st === "error")) return "error";
  return P.take && L.every((l) => l.st === "done") ? "done" : "idle";
}
async function sendAudio(i, blob, name) {
  const fd = new FormData(); fd.append("audio", blob, name);
  const take = i === "take";
  const url = take ? `/api/projects/${P.id}/take` : `/api/projects/${P.id}/lines/${i}/recording`;
  try { await api(url, { method: "POST", body: fd }); toast(t("rec_saved")); } catch (_) {}
  quiet(refresh)();
}

// ------------------------------------------------------------------ 4 · actor
// The actor: pick one from the library (free) or describe a new one (paid once, then kept in the library).
let ACTORS = null;
async function loadActors(force) {
  if (!ACTORS || force) { try { ACTORS = await api("/api/actors"); } catch (_) { ACTORS = []; } }
  return ACTORS;
}
// ------------------------------------------------------------------ 4 · actors
async function renderActor(root) {
  const a = P.actor;
  const list = await loadActors();
  const inSheet = !!root;
  if (!inSheet && (STEP_KEYS[step] !== "actor" || !$("#body"))) return;
  const cur = list.find((x) => x.id === a.from_actor);
  if (!inSheet && inStudio()) {
    // the scene: who plays it, picked from the person's actors (free). A scene with no pick of its own
    // has the ad's actor; "every scene" makes one actor play them all.
    const S = P.script.scenes, j = studioCur(S.length), sc = S[j];
    const here = (sc.cast && sc.cast.from_actor) || a.from_actor || null;
    const gone = a.image && !cur && !(sc.cast && sc.cast.from_actor) ? `<button class="place-opt on" role="radio" aria-checked="true" disabled>
        <img src="${file(a.image)}" alt=""></button>` : "";
    adbar(`${here ? `<button class="pill ghost sm" id="allActor">${t("actor_all_scenes")}</button>` : ""}`);
    $("#body").innerHTML = `<section class="cast-sec"><h3>${t("who_plays_scene", { n: j + 1 })}</h3>
      <div class="place-pick" role="radiogroup" aria-label="${t("who_plays_scene", { n: j + 1 })}">${gone}${list.map((x) => `<button class="place-opt ${x.id === here ? "on" : ""}" role="radio" aria-checked="${x.id === here}" data-la="${x.id}" aria-label="${esc(castName(x, "actors"))}" title="${esc(castName(x, "actors"))}">
          <img src="${castImg(x, "actors")}" alt="" loading="lazy"></button>`).join("")}
          <button class="place-opt add-opt" id="newActor" aria-label="${t("libp_new_actor")}" title="${t("libp_new_actor")}"><span>+</span></button></div>
      ${a.err ? `<div class="err" role="alert">${esc(errText(a.err))}</div>` : ""}</section>`;
    const setHere = (id, every) => putJSON(`/api/projects/${P.id}/scenes/${j}/actor-from-library`, { actor_id: id, every: !!every });
    $("#newActor").onclick = () => libCreateFromAd("actors");
    $$("[data-la]").forEach((b) => (b.onclick = quiet(async () => {
      if (b.getAttribute("aria-checked") === "true") return;
      const had = !!sc.image;
      P = await setHere(+b.dataset.la);
      if (had) toast(t("actor_changed_redo"));
      renderAd(); refreshSide();
    })));
    if ($("#allActor")) $("#allActor").onclick = quiet(async () => {
      P = await setHere(here, true); toast(t("actor_all_done")); renderAd(); refreshSide();
    });
    return;
  }
  const body = () => root || $("#body");
  const draw = () => {
    const ch = chips("actors", list, draw);
    // the actor of an ad that is no longer in the library still shows, chosen
    const gone = a.image && !cur ? [{ id: 0, src: file(a.image) }] : [];
    body().innerHTML = `
      ${a.err ? `<div class="err" role="alert">${esc(errText(a.err))}</div>` : ""}
      <section class="cast-sec" id="gallery"><div class="cast-head"><h3>${t("cast_who")}</h3>${ch.html}<button class="pill ghost sm" id="newItem">+ ${t("libp_new_actor")}</button></div>
        <div class="cast-grid">${gone.map((x) => castCard(x, "actors", { bare: true, sel: true, attrs: `data-use="0"` })).join("")}${list.filter(ch.keep).map((x) => castCard(x, "actors", { bare: true, sel: x.id === a.from_actor, attrs: `data-use="${x.id}"` })).join("")}</div>${!list.length && !gone.length ? `<div class="empty">${t("pick_empty_actor")}</div>` : ""}</section>`;
    ch.wire();
    $("#newItem").onclick = () => libCreateFromAd("actors");
    $$("[data-use]").forEach((b) => (b.onclick = act(async () => {
      if (!+b.dataset.use || +b.dataset.use === a.from_actor) return;
      const had = P.script && P.script.scenes.some((sc) => sc.image);
      P = await api(`/api/projects/${P.id}/actor/use`, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ actor_id: +b.dataset.use }) });
      toast(t(had ? "face_changed_redo" : "lib_used"));
      if (inSheet) closeSheet();
    })));
  };
  draw();
}

// ------------------------------------------------------------------ 5 · places (optional)
const adPlaces = () => P.places || (P.place && P.place.image ? [{ image: P.place.image, description: P.place.description || "", from_place: P.place.from_place }] : []);
async function renderPlace(root) {
  let list = [];
  try { list = await api("/api/places"); } catch (_) {}
  const inSheet = !!root;
  if (!inSheet && (STEP_KEYS[step] !== "place" || !$("#body"))) return;
  const pls = adPlaces();
  const meta = (x) => list.find((y) => y.id === x.from_place) || { name: x.name || "", description: x.description, tags: [] };
  const S = (P.script && P.script.scenes) || [];
  const L = (P.script && P.script.lines) || [];
  if (!inSheet && inStudio()) {
    // the scene: exactly one place, picked from the person's places. The ad's places follow by themselves:
    // a place joins the ad when a scene uses it and leaves it when none does.
    const j = studioCur(S.length), sc = S[j];
    const k = Number.isInteger(sc.place) && sc.place < pls.length ? sc.place : 0;
    const here = pls.length ? pls[k].from_place : null;
    adbar(`${pls.map((x) => `<img class="adbar-pic" src="${file(x.image)}" alt="" title="${esc(castName(meta(x), "places"))}">`).join("")}
      ${here ? `<button class="pill ghost sm" id="allHere">${t("place_all_scenes")}</button>` : ""}`);
    $("#body").innerHTML = `<section class="cast-sec"><h3>${t("pl_this_scene", { n: j + 1 })}</h3>
      <div class="place-pick" role="radiogroup" aria-label="${t("pl_this_scene", { n: j + 1 })}">${list.map((x) => `<button class="place-opt ${x.id === here ? "on" : ""}" role="radio" aria-checked="${x.id === here}" data-lp="${x.id}" aria-label="${esc(castName(x, "places"))}" title="${esc(castName(x, "places"))}">
          <img src="${castImg(x, "places")}" alt="" loading="lazy"></button>`).join("")}
          <button class="place-opt add-opt" id="newPlace" aria-label="${t("libp_new_place")}" title="${t("libp_new_place")}"><span>+</span></button></div></section>`;
    const setHere = async (scene, id) => putJSON(`/api/projects/${P.id}/scenes/${scene}/place-from-library`, { place_id: id });
    $("#newPlace").onclick = () => libCreateFromAd("places");
    $$("[data-lp]").forEach((b) => (b.onclick = quiet(async () => {
      if (b.getAttribute("aria-checked") === "true") return;
      const had = !!sc.image;
      P = await setHere(j, +b.dataset.lp);
      if (had) toast(t("place_changed_redo"));
      renderAd(); refreshSide();
    })));
    if ($("#allHere")) $("#allHere").onclick = quiet(async () => {
      for (let x = 0; x < S.length; x++) if (x !== j) P = await setHere(x, here);
      toast(t("place_all_done")); renderAd();
    });
    return;
  }
  const body = () => root || $("#body");
  const draw = () => {
    const inAd = (x) => pls.findIndex((y) => y.from_place === x.id);
    const gone = pls.map((x, k) => [x, k]).filter(([x]) => !list.some((y) => y.id === x.from_place));
    const ch = chips("places", list, draw);
    body().innerHTML = `
      <section class="cast-sec" id="gallery"><div class="cast-head"><h3>${t("pl_choose")}</h3>${ch.html}<button class="pill ghost sm" id="newItem">+ ${t("libp_new_place")}</button></div>
        <div class="cast-grid">${gone.map(([x, k]) => castCard({ id: 0, src: file(x.image) }, "places", { bare: true, sel: true, attrs: `data-rm-place="${k}"` })).join("")}${list.filter(ch.keep).map((x) => {
          const k = inAd(x);
          return castCard(x, "places", { bare: true, sel: k >= 0, attrs: k >= 0 ? `data-rm-place="${k}"` : `data-use-place="${x.id}"` });
        }).join("")}</div>${!list.length && !gone.length ? `<div class="empty">${t("pick_empty_place")}</div>` : ""}</section>
      ${!inSheet && pls.length > 1 && S.length && inStudio() ? (() => { const j = studioCur(S.length), sc = S[j];
        const k = Number.isInteger(sc.place) && sc.place < pls.length ? sc.place : 0;
        return `<section class="cast-sec"><h3>${t("pl_this_scene", { n: j + 1 })}</h3><div class="shot-places" role="radiogroup" aria-label="${t("scene")} ${j + 1}">${pls.map((x, i) =>
          `<button class="sp-pic ${i === k ? "on" : ""}" role="radio" aria-checked="${i === k}" data-sp="${j}" data-k="${i}" aria-label="${esc(castName(meta(x), "places"))}" title="${esc(castName(meta(x), "places"))}"><img src="${file(x.image)}" alt=""></button>`).join("")}</div></section>`; })() : ""}
      ${pls.length && S.length && !inStudio() ? `<section class="cast-sec"><h3>${t("pl_per_scene")}</h3><p class="muted small">${t(pls.length > 1 ? "pl_per_scene_sub" : "pl_per_scene_one")}</p>
        <div class="board-strip">${S.map((sc, j) => {
          const k = Number.isInteger(sc.place) && sc.place < pls.length ? sc.place : 0;
          const words = sc.line != null && L[sc.line] ? L[sc.line].text : "";
          return `<div class="shot"><div class="shot-pic"><img src="${file(pls[k].image)}" alt=""><span class="n">${j + 1}</span></div>
            <span class="chip ${sc.type}">${t(sc.type === "talking" ? "blk_talking" : "blk_broll")}</span>
            <p class="shot-words" dir="auto">${esc(words.length > 60 ? words.slice(0, 60) + "…" : words)}</p>
            ${pls.length > 1 ? `<div class="shot-places" role="radiogroup" aria-label="${t("scene")} ${j + 1}">${pls.map((x, i) => `<button class="sp-pic ${i === k ? "on" : ""}" role="radio" aria-checked="${i === k}" data-sp="${j}" data-k="${i}" aria-label="${esc(castName(meta(x), "places"))}" title="${esc(castName(meta(x), "places"))}"><img src="${file(x.image)}" alt=""></button>`).join("")}</div>` : ""}</div>`;
        }).join("")}</div></section>` : ""}`;
    ch.wire();
    $("#newItem").onclick = () => libCreateFromAd("places");
    $$("[data-rm-place]").forEach((b) => (b.onclick = quiet(async () => { P = await del(`/api/projects/${P.id}/places/${b.dataset.rmPlace}`); renderAd(); })));
    $$("[data-sp]").forEach((b) => (b.onclick = quiet(async () => {
      if (b.getAttribute("aria-checked") === "true") return;
      const j = +b.dataset.sp;
      P = await putJSON(`/api/projects/${P.id}/scenes/${j}/place`, { place: +b.dataset.k || null });
      if (P.script.scenes[j].image) toast(t("place_changed_redo"));
      renderAd();
    })));
    $$("[data-use-place]").forEach((b) => (b.onclick = act(async () => {
      P = await api(`/api/projects/${P.id}/place/use`, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ place_id: +b.dataset.usePlace }) });
      toast(t("pl_added"));
    })));
  };
  draw();
}

// ------------------------------------------------------------------ 6 · scenes
function renderScenes() {
  const L = P.script.lines, S = P.script.scenes;
  // same rule as the server (credits.waits_for_clip): a product shot after a talking scene starts from the
  // end of that scene's video, so its picture comes by itself once that video is made
  const chain = CFG.chain_product_shots !== false;
  const waits = (j) => chain && j > 0 && S[j].type === "broll" && S[j - 1].type === "talking" && !S[j].image && !S[j - 1].clip;
  const missingImg = S.filter((s, j) => !s.image && s.st_image !== "running" && !waits(j)).length;
  const missingClip = S.filter((s) => s.image && !s.clip && s.st_clip !== "running").length;
  const phase = S.every((s, j) => s.image || waits(j)) ? 2 : 1;
  // same rules as the server (credits.anchor / shares_anchor)
  const A = Math.max(0, S.findIndex((s) => s.type === "talking"));
  const shares = (j) => S[j].type === "talking" && j !== A && !(S[j].image_prompt || "").trim();
  const nOpt = (CFG.credits && CFG.credits.image_options) || 1;
  const imgPrice = (j) => (shares(j) ? 0 : ((CFG.credits && CFG.credits.scene_image) || PRICE().image) * nOpt);
  const imgCost = S.reduce((n, s, j) => n + (!s.image && s.st_image !== "running" && !waits(j) ? imgPrice(j) : 0), 0);
  const clipCost = S.reduce((n, s, j) => n + (s.image && !s.clip && s.st_clip !== "running" ? clipPrice(j) : waits(j) ? imgPrice(j) + clipPrice(j) : 0), 0);
  // the timeline: each scene as wide as its seconds (with a minimum so short ones stay easy to click), the open
  // scene below. The open scene is remembered per ad while the page refreshes.
  const secs = (j) => { const s = S[j], l = s.line !== null ? L[s.line] : null; return Math.max(1, Math.round(s.duration || (l && l.duration) || 3)); };
  const starts = S.reduce((a, _, j) => (a.push(j ? a[j - 1] + secs(j - 1) : 0), a), []);
  const total = S.length ? starts[S.length - 1] + secs(S.length - 1) : 0;
  const clock = (n) => `${Math.floor(n / 60)}:${String(n % 60).padStart(2, "0")}`;
  const cur = studioCur(S.length);
  const scene = (j) => {
      const s = S[j];
      const line = s.line !== null ? L[s.line] : null;
      const needVoice = s.type === "talking" && !(line && line.converted);
      return `<article class="scene open">
        <div class="sc-top"><b>${t("scene_n_of", { n: j + 1, m: S.length })}</b><span class="kind ${s.type}">${s.type === "talking" ? t("talking") : t("broll")}</span>
          <span class="spacer"></span><button class="icon-btn" data-scene-go="-1" ${j === 0 ? "disabled" : ""} aria-label="${t("prev_scene")}">‹</button><button class="icon-btn" data-scene-go="1" ${j === S.length - 1 ? "disabled" : ""} aria-label="${t("next_scene")}">›</button></div>
        <p class="said" dir="auto">${line ? esc(line.text) : `<span class="muted">${t("no_voice")}, ${s.duration} s</span>`}</p>
        <div class="media">
          <div class="frame">${s.image ? `<img src="${file(s.image)}" alt="${t("scene")} ${j + 1}">` : `<span>${s.st_image === "running" ? t("working") + "…" : waits(j) ? t("waits_clip", { n: j }) : t("image")}</span>`}</div>
          <div class="frame">${s.clip ? `<video src="${file(s.clip)}" controls muted playsinline preload="metadata"></video>` : `<span>${s.st_clip === "running" ? t("working") + "…" : t("clip")}</span>`}</div>
        </div>
        ${(s.options || []).length > 1 ? `<div class="pick-row" role="radiogroup" aria-label="${t("pick_image")}">
          <span class="muted pick-label">${t("pick_image")}</span>
          ${s.options.map((o, k) => `<button role="radio" class="pick-opt" aria-checked="${o === s.image}" data-pick="${j}" data-k="${k}"
            ${s.st_image === "running" || s.st_clip === "running" ? "disabled" : ""} aria-label="${t("option_n", { n: k + 1 })}">
            <img src="${file(o)}" alt=""></button>`).join("")}</div>` : ""}
        <div class="sc-acts">
          <span>${shares(j) && s.image ? `<span class="muted">${t("same_as_anchor", { n: A + 1 })}</span>` :
            `<button class="link" data-img="${j}" ${s.st_image === "running" || (j !== A && !S[A].image) ? "disabled" : ""}
              title="${j !== A && !S[A].image ? esc(t("err_anchor_first", { n: A + 1 })) : ""}">${shares(j) ? t("use_anchor", { n: A + 1 }) : (nOpt > 1 ? t(s.image ? "redo_images_n" : "make_images_n", { n: nOpt }) : (s.image ? t("redo_image") : t("make_image"))) + `<small class="price">${cr(imgPrice(j))}</small>`}</button>`}${badge(s.st_image)}</span>
          <span><button class="link" data-clip="${j}" ${!s.image || s.st_clip === "running" || needVoice ? "disabled" : ""}
            title="${!s.image ? t("need_image") : needVoice ? t("need_voice") : ""}">${s.clip ? t("redo_clip") : t("make_clip")}<small class="price">${cr(clipPrice(j))}</small></button>${badge(s.st_clip)}</span>
        </div>
        ${s.err ? `<div class="err" role="alert">${esc(errText(s.err))}</div>` : ""}</article>`;
  };
  // the studio's panel for one scene: the two steps it goes through, in order. 1, its picture (the first
  // frame: actor, product, place); 2, its clip, made from that picture. Each with what it is, where it is,
  // and one clear button.
  const pipeline = (j) => {
    const s = S[j];
    const line = s.line !== null ? L[s.line] : null;
    const needVoice = s.type === "talking" && !(line && line.converted);
    const imgRun = s.st_image === "running", clipRun = s.st_clip === "running";
    const anchorFirst = j !== A && !S[A].image && !shares(j);
    const imgLabel = shares(j) ? t("use_anchor", { n: A + 1 }) : nOpt > 1 ? t(s.image ? "redo_images_n" : "make_images_n", { n: nOpt }) : t(s.image ? "redo_image" : "make_image");
    const st1 = s.image ? "done" : "now", st2 = s.clip ? "done" : s.image ? "now" : "locked";
    const why2 = !s.image ? t("pipe_needs_pic") : needVoice ? t("need_voice") : "";
    return `<div class="pipe">
      <section class="pipe-step ${st1}">
        <div class="pipe-head">${s.st_image === "error" ? `<span class="pn fail" title="${t("st_error")}" aria-label="${t("st_error")}">✕</span>` : `<span class="pn">${s.image ? CHECK_SM : "1"}</span>`}<b>${t("pipe_pic")}</b>${s.st_image === "error" ? "" : badge(s.st_image)}</div>
        ${picOutdated(s) ? `<p class="pipe-old">${t("pic_outdated")}</p>` : ""}
        <p class="pipe-sub">${t(s.type === "talking" ? "pipe_pic_sub" : "pipe_pic_sub_broll")}</p>
        <button class="pipe-thumb ${STAGE_VIEW === "img" ? "on" : ""}" data-view="img" ${s.image ? "" : "disabled"} aria-label="${t("view_picture")}">
          ${s.image ? `<img src="${file(s.image)}" alt="">` : `<span>${imgRun ? t("working") + "…" : waits(j) ? t("waits_clip", { n: j }) : t("pipe_none")}</span>`}</button>
        ${(s.options || []).length > 1 ? `<div class="pick-row" role="radiogroup" aria-label="${t("pick_image")}"><span class="muted pick-label">${t("pick_image")}</span>
          ${s.options.map((o, k) => `<button role="radio" class="pick-opt" aria-checked="${o === s.image}" data-pick="${j}" data-k="${k}" ${imgRun || clipRun ? "disabled" : ""} aria-label="${t("option_n", { n: k + 1 })}"><img src="${file(o)}" alt=""></button>`).join("")}</div>` : ""}
        ${shares(j) && s.image ? `<p class="muted small">${t("same_as_anchor", { n: A + 1 })}</p>`
          : waits(j) ? "" : `<button class="pill ${s.image ? "ghost" : "dark"} sm pipe-btn" data-img="${j}" ${imgRun || anchorFirst ? "disabled" : ""}>${imgLabel}${imgPrice(j) ? `<span class="btn-price">${cr(imgPrice(j))}</span>` : ""}</button>
          ${anchorFirst ? `<p class="muted small">${esc(t("err_anchor_first", { n: A + 1 }))}</p>` : ""}`}
      </section>
      <div class="pipe-arrow" aria-hidden="true"><svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M12 4v15M6 13l6 6 6-6"/></svg>${t("pipe_then")}</div>
      <section class="pipe-step ${st2}">
        <div class="pipe-head">${s.st_clip === "error" ? `<span class="pn fail" title="${t("st_error")}" aria-label="${t("st_error")}">✕</span>` : `<span class="pn">${s.clip ? CHECK_SM : "2"}</span>`}<b>${t("pipe_clip")}</b>${s.st_clip === "error" ? "" : badge(s.st_clip)}</div>
        <p class="pipe-sub">${t(s.type === "talking" ? "pipe_clip_sub" : "pipe_clip_sub_broll")}</p>
        <button class="pipe-thumb ${STAGE_VIEW === "clip" ? "on" : ""}" data-view="clip" ${s.clip ? "" : "disabled"} aria-label="${t("view_clip")}">
          ${s.clip ? `<video src="${file(s.clip)}" muted playsinline preload="metadata"></video><span class="pipe-play">${ICON_PLAY}</span>` : `<span>${clipRun ? t("working") + "…" : why2 || t("pipe_none")}</span>`}</button>
        <button class="pill ${s.image && !s.clip ? "dark" : "ghost"} sm pipe-btn" data-clip="${j}" ${!s.image || clipRun || needVoice ? "disabled" : ""}>${t(s.clip ? "redo_clip" : "make_clip")}<span class="btn-price">${cr(clipPrice(j))}</span></button>
      </section>
      ${s.err ? `<div class="err" role="alert">${esc(errText(s.err))}</div>` : ""}
    </div>`;
  };
  const phasesHTML = `
    <div class="phases">
      <div class="phase ${phase === 1 ? "now" : "done"}"><span class="pn">${phase === 1 ? "1" : CHECK_SM}</span><span class="pt">${t("phase_images")}</span>
        <button class="pill ${phase === 1 ? "dark" : "ghost"} sm" id="allImg" ${missingImg ? "" : "disabled"}>${missingImg ? `${t("make_n_images", { n: missingImg })}<span class="btn-price">${cr(imgCost)}</span>` : t("all_images_done")}</button></div>
      <div class="phase ${phase === 2 ? "now" : ""}"><span class="pn">2</span><span class="pt">${t("phase_clips")}</span>
        <button class="pill ${phase === 2 ? "dark" : "ghost"} sm" id="allClip" ${missingClip ? "" : "disabled"}>${missingClip ? `${t("make_n_clips", { n: missingClip })}<span class="btn-price">${cr(clipCost)}</span>` : S.every((x) => x.clip) ? t("all_clips_done") : t("make_clips_after")}</button></div>
    </div>
`;
  const studioOn = inStudio();
  if (studioOn) adbar(phasesHTML);
  $("#body").innerHTML = studioOn ? pipeline(cur) : `${phasesHTML}
    <p class="muted">${phase === 1 ? t("check_product") : t("clips_slow")}</p>
    ${inStudio() ? "" : `<div class="tlbar" id="tlbar"><div id="tlwrap"></div></div>`}
    <div class="tl-open">${scene(cur)}</div>`;
  $$("[data-img]").forEach((b) => (b.onclick = paid(() => post(`/api/projects/${P.id}/scenes/${b.dataset.img}/image`))));
  $$("[data-view]").forEach((b) => (b.onclick = () => { STAGE_VIEW = b.dataset.view; renderAd(); }));
  $$("[data-clip]").forEach((b) => (b.onclick = paid(() => post(`/api/projects/${P.id}/scenes/${b.dataset.clip}/clip`))));
  $$("[data-pick]").forEach((b) => (b.onclick = quiet(async () => {
    if (b.getAttribute("aria-checked") === "true") return;
    const s = P.script.scenes[+b.dataset.pick];
    if (s.clip && !(await confirmBox(t("pick_q"), t("pick_text"), t("pick_ok")))) return;
    await post(`/api/projects/${P.id}/scenes/${b.dataset.pick}/pick/${b.dataset.k}`); await refresh();
  })));
  $$("[data-scene-go]").forEach((b) => (b.onclick = () => studioGo(cur + +b.dataset.sceneGo)));
  if (!inStudio()) drawStudio();                  // on a phone: the same timeline, above the open scene
  $("#allImg").onclick = paid(() => post(`/api/projects/${P.id}/images/all`));
  $("#allClip").onclick = paid(() => post(`/api/projects/${P.id}/clips/all`));
}

// ------------------------------------------------------------------ 7 · video
// Video options: a row with an icon, a title, one line about it, and a switch.
const ICON_CC = `<svg viewBox="0 0 24 24" aria-hidden="true"><rect x="3" y="5" width="18" height="14" rx="3"/><path d="M7 11.5h4M13 11.5h4M7 15h7"/></svg>`;
const ICON_END = `<svg viewBox="0 0 24 24" aria-hidden="true"><rect x="5" y="3" width="14" height="18" rx="3"/><path d="M9 10h6M8 14.5h8"/></svg>`;
const ICON_AMB = `<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M4 14v-4M8 17V7M12 20V4M16 16V8M20 13v-2"/></svg>`;
function optRow(key, icon, title, sub) {
  const on = P[key] !== false;
  return `<label class="opt-row">
    <span class="opt-ic">${icon}</span>
    <span class="opt-txt"><b>${title}</b><small>${sub}</small></span>
    <input type="checkbox" class="sw" role="switch" data-opt="${key}" ${on ? "checked" : ""}>
  </label>`;
}

function renderVideo() {
  const f = P.final;
  $("#body").innerHTML = `<div class="final">
    <div class="player">${f.video ? `<video src="${file(f.video)}" controls playsinline preload="metadata"></video>` : `<div class="frame tall"><span>${f.st === "running" ? t("working") + "…" : t("video_here")}</span></div>`}</div>
    <div class="final-side">
      <div class="row">
        <button class="pill dark" id="build" ${f.st === "running" ? "disabled" : ""}>${f.video ? t("build_again") : t("build")}</button>
        ${f.video ? `<a class="pill ghost" href="${file(f.video)}" download="${esc(P.name || "ad")}.mp4">${t("download")}</a>` : ""}
        ${badge(f.st)}</div>
      ${f.err ? `<div class="err" role="alert">${esc(errText(f.err))}</div>` : ""}
      <div class="opt-list" role="group" aria-label="${t("opt_title")}">
        ${CFG.subtitles ? optRow("captions", ICON_CC, t("opt_captions"), t("opt_captions_sub")) : ""}
        ${optRow("end_card", ICON_END, t("opt_end_card"), t("opt_end_card_sub", { brand: esc(P.brand || t("opt_your_brand")) }))}
        ${optRow("ambience", ICON_AMB, t("opt_ambience"), t("opt_ambience_sub"))}
      </div>
      <p class="muted opt-note">${t("opt_rebuild")}</p>
      ${CFG.music ? `<div class="music">${P.music ? `<span>♪ ${esc(P.music.split("/").pop())}</span><button class="link" id="noMusic">${t("remove")}</button>`
        : `<label class="link file-link">+ ${t("add_music")}<input type="file" id="music" accept="audio/*"></label>`}
        <small class="muted">${t("music_rights")}</small></div>` : ""}
      <p class="muted">${t("label_ai")}</p>
    </div></div>`;
  $("#build").onclick = act(() => post(`/api/projects/${P.id}/final`));
  $$("[data-opt]").forEach((x) => (x.onchange = quiet(async () => {
    x.disabled = true;
    try { P = await putJSON(`/api/projects/${P.id}`, { [x.dataset.opt]: x.checked }); toast(t("opt_saved")); }
    catch (_) { x.checked = !x.checked; }        // not saved: show the real state
    finally { x.disabled = false; }
  })));
  if ($("#music")) $("#music").onchange = quiet(async (e) => {
    if (!e.target.files[0]) return;
    const fd = new FormData(); fd.append("audio", e.target.files[0]);
    P = await api(`/api/projects/${P.id}/music`, { method: "POST", body: fd }); renderVideo(); toast(t("music_added"));
  });
  if ($("#noMusic")) $("#noMusic").onclick = quiet(async () => { P = await del(`/api/projects/${P.id}/music`); renderVideo(); toast(t("music_removed")); });
}

boot();
