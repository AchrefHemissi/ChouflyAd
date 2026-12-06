// The cost page: what each user's AI calls cost us, refreshed every few seconds.
(function () {
  const $ = (s) => document.querySelector(s);
  const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  const usd = (v) => `$${(v || 0).toFixed(v >= 10 ? 2 : 4)}`;
  let RATE = 3.05 * 1.03, picked = null, timer = null, users = {};
  const tnd = (v) => `${((v || 0) * RATE).toFixed(3)} TND`;
  const when = (ts) => new Date(ts * 1000).toLocaleString("fr-FR", { day: "2-digit", month: "2-digit", hour: "2-digit", minute: "2-digit", second: "2-digit" });
  const UNIT = (q, u) => u === "second" ? `${q} s` : u === "image" ? `${q} ${q > 1 ? "images" : "image"}` : `${q} ${u}`;
  const testNote = (v) => v > 0 ? `<br><small class="muted">test: ${usd(v)}</small>` : "";
  const STATUS = { measured: "measured", confirmed: "confirmed", test: "test" };
  // The packs an admin can give: the paid ones, with their real size from the server (the free trial is only
  // given at sign-up), so the labels can't drift from what is given.
  let PACK_OPTIONS = "";
  const packName = (id) => id.charAt(0).toUpperCase() + id.slice(1);

  async function get(path, opts) {
    const r = await fetch(path, opts);
    if (r.status === 401) { location.href = "/login"; throw new Error("login"); }
    if (r.status === 403) { location.href = "/app"; throw new Error("forbidden"); }
    if (!r.ok) {
      let ref = ""; try { ref = (await r.json()).ref || ""; } catch (_) {}
      throw new Error(`The server answered ${r.status}${ref ? ` (ref. ${ref})` : ""}.`);
    }
    return r.json();
  }

  function callRow(c) {
    const who = users[c.user_id] || (c.user_id ? `#${c.user_id}` : "deleted account");
    const paid = c.confirmed_cost_usd ?? c.cost_usd;
    const diff = c.confirmed_cost_usd != null && Math.abs(c.confirmed_cost_usd - c.cost_usd) > 0.005
      ? ` <small class="diff" title="Our measure: ${usd(c.cost_usd)}">≠ ${usd(c.cost_usd)}</small>` : "";
    return `<tr>
      <td>${when(c.created_at)}</td><td>${esc(who)}</td>
      <td>${esc(c.ad_name || c.ad_id)} · <span class="muted">${esc(c.step)}</span></td>
      <td>${esc(c.provider)} <span class="muted">${esc(c.model)}</span>${c.request_id ? `<br><small class="mono" title="Request id at the provider">${esc(c.request_id)}</small>` : ""}</td>
      <td class="n">${esc(UNIT(+c.quantity.toFixed(3), c.unit))}</td>
      <td class="n">${usd(c.unit_price_usd)}</td>
      <td class="n">${usd(paid)}${diff}<br><small>${tnd(paid)}</small></td>
      <td><span class="st st-${esc(c.status)}">${STATUS[c.status] || esc(c.status)}</span></td></tr>`;
  }

  async function load() {
    const days = $("#days").value;
    try {
      const s = await get(`/api/admin/costs?days=${days}`);
      RATE = s.usd_to_tnd * (1 + s.bank_fee_pct / 100);
      const WHAT = { provider_quota: "has no credit left: top it up", provider_auth: "refused our key: check it in .env",
                     missing_key: "is not set up: its key is missing in .env", ffmpeg_missing: "is not installed on the server" };
      $("#alerts").innerHTML = (s.alerts || []).map((a) => `<div class="alert"><b>${esc(a.service || a.key || "FFmpeg")}</b> ${WHAT[a.code] || esc(a.code)}
        <small>${a.count}× in the last 24 h · last at ${when(a.at)}${a.ref ? ` · ref. ${esc(a.ref)}` : ""}. Users only saw "service temporarily unavailable" and got their credits back.</small></div>`).join("");
      s.users.forEach((u) => { users[u.user_id] = u.name || u.email || "deleted account"; });
      const calls = s.providers.reduce((n, p) => n + p.calls, 0);
      const confirmed = s.providers.reduce((n, p) => n + p.confirmed, 0);
      const ads = s.ads.length;
      $("#kTnd").textContent = tnd(s.total_usd);
      $("#kUsd").textContent = usd(s.total_usd);
      $("#kCalls").textContent = calls;
      $("#kConfirmed").textContent = `${confirmed} confirmed by the provider`;
      $("#kAds").textContent = ads;
      $("#kPerAd").textContent = ads ? `≈ ${tnd(s.total_usd / ads)} per ad` : "";
      $("#kTest").textContent = usd(s.test_usd);
      $("#kRate").textContent = `1 $ = ${s.usd_to_tnd} TND + ${s.bank_fee_pct}% bank fee`;
      $("#providers").innerHTML = s.providers.map((p) => `<tr><td>${esc(p.provider)}</td><td class="n">${p.calls}</td>
        <td class="n">${p.confirmed}</td><td class="n">${usd(p.cost_usd)}<br><small>${tnd(p.cost_usd)}</small>${testNote(p.test_usd)}</td></tr>`).join("")
        || `<tr><td colspan="4" class="muted">No calls in this period.</td></tr>`;
      $("#users").innerHTML = s.users.map((u) => `<tr class="click${picked === u.user_id ? " on" : ""}" data-uid="${u.user_id ?? ""}" tabindex="0">
        <td>${esc(u.name || u.email || "deleted account")}<br><small class="muted">${esc(u.email || "")}</small></td>
        <td class="n">${u.ads}</td><td class="n">${u.calls}</td><td class="n">${tnd(u.cost_usd)}<br><small>${usd(u.cost_usd)}</small>${testNote(u.test_usd)}</td>
        <td class="n">${u.credits_spent ?? 0}</td><td class="n">${u.credits_left ?? 0}</td>
        <td>${u.user_id ? `<span class="give"><select data-pack="${u.user_id}" aria-label="Pack">${PACK_OPTIONS}</select><button class="pill ghost sm" data-give="${u.user_id}" type="button">Give</button></span>` : ""}</td></tr>`).join("")
        || `<tr><td colspan="7" class="muted">No users with costs yet.</td></tr>`;
      $("#ads").innerHTML = s.ads.map((a) => `<tr><td>${esc(a.ad_name || a.ad_id)}<br><small class="muted">${esc(users[a.user_id] || "")}</small></td>
        <td class="n">${a.calls}</td><td class="n">${tnd(a.cost_usd)}<br><small>${usd(a.cost_usd)}</small>${testNote(a.test_usd)}</td></tr>`).join("")
        || `<tr><td colspan="3" class="muted">No ads with costs yet.</td></tr>`;
      document.querySelectorAll("[data-give]").forEach((btn) => {
        btn.onclick = async (e) => {
          e.stopPropagation();
          const uid = btn.dataset.give, pack = document.querySelector(`[data-pack="${uid}"]`).value;
          btn.disabled = true;
          try {
            const r = await get(`/api/admin/users/${uid}/packs`, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ pack }) });
            toast(`Gave ${pack}: balance ${r.balance} credits`); load();
          } catch (err) { toast(err.message, true); } finally { btn.disabled = false; }
        };
      });
      document.querySelectorAll("[data-pack]").forEach((sel) => (sel.onclick = (e) => e.stopPropagation()));
      document.querySelectorAll("[data-uid]").forEach((tr) => {
        const pick = () => { const id = tr.dataset.uid ? +tr.dataset.uid : null; picked = picked === id ? null : id; load(); };
        tr.onclick = pick; tr.onkeydown = (e) => { if (e.key === "Enter") pick(); };
      });
      const list = picked != null ? (await get(`/api/admin/costs/users/${picked}`)).reverse().slice(0, 200) : s.recent;
      $("#callsTitle").textContent = picked != null ? `Calls for ${users[picked] || "#" + picked}` : "Latest calls";
      $("#calls").innerHTML = list.map(callRow).join("") || `<tr><td colspan="8" class="muted">No calls yet.</td></tr>`;
      $("#updated").textContent = `Live · updated ${new Date().toLocaleTimeString("fr-FR")}`;
      $("#err").classList.add("hidden");
    } catch (e) {
      if (e.message === "login" || e.message === "forbidden") return;
      $("#err").textContent = e.message; $("#err").classList.remove("hidden");
    }
  }

  function schedule() { clearTimeout(timer); timer = setTimeout(async () => { if (!document.hidden) await load(); schedule(); }, 5000); }

  async function loadPacks() {
    try {
      const c = await get("/api/config");
      PACK_OPTIONS = Object.entries((c.credits && c.credits.packs) || {}).filter(([, p]) => p.price_tnd > 0)
        .map(([id, p]) => `<option value="${esc(id)}">${esc(packName(id))} · ${p.credits.toLocaleString("en")}</option>`).join("");
    } catch (_) {}
  }

  $("#days").onchange = load;
  $("#confirm").onclick = async () => {
    $("#confirm").disabled = true;
    try {
      const r = await get("/api/admin/costs/confirm", { method: "POST" });
      toast(`Checked ${r.checked} fal calls · confirmed ${r.confirmed}${r.differences.length ? ` · ${r.differences.length} differ` : ""}`);
      load();
    } catch (e) { toast(e.message, true); } finally { $("#confirm").disabled = false; }
  };
  function toast(msg, bad) {
    const el = document.createElement("div"); el.className = "toast" + (bad ? " bad" : ""); el.textContent = msg;
    $("#toasts").append(el); setTimeout(() => el.remove(), 5000);
  }
  document.addEventListener("visibilitychange", () => { if (!document.hidden) load(); });
  loadPacks().then(load); schedule();
})();
