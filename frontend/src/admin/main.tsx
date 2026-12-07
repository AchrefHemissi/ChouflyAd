// /admin: what each user's AI calls cost us, refreshed every few seconds. Ported from web/admin.html +
// web/js/admin.js (English only, like before). Not logged in -> /login; not an admin -> /app.
import { StrictMode, useCallback, useEffect, useState } from "react";
import { createRoot } from "react-dom/client";
import { Toasts } from "../components/Toasts";
import { toast } from "../lib/toast";

type Call = {
  created_at: number; user_id: number | null; ad_name?: string; ad_id: string; step: string; provider: string; model: string;
  request_id?: string; quantity: number; unit: string; unit_price_usd: number; cost_usd: number; confirmed_cost_usd?: number | null; status: string;
};
type Costs = {
  usd_to_tnd: number; bank_fee_pct: number; total_usd: number; test_usd: number;
  alerts?: { service?: string; key?: string; code: string; count: number; at: number; ref?: string }[];
  providers: { provider: string; calls: number; confirmed: number; cost_usd: number; test_usd: number }[];
  users: { user_id: number | null; name?: string; email?: string; ads: number; calls: number; cost_usd: number; test_usd: number; credits_spent?: number; credits_left?: number }[];
  ads: { ad_id: string; ad_name?: string; user_id: number | null; calls: number; cost_usd: number; test_usd: number }[];
  recent: Call[];
};

// A paid step whose result could not be saved: given back automatically, or waiting for an admin.
type Hold = { id: number; user_id: number; email: string; ad_id: string; step: string; credits: number; created_at: number; settled_at?: number | null };
type Refunds = { waiting: Hold[]; refunded: Hold[] };

class Stop extends Error {}

async function get<T = any>(path: string, opts?: RequestInit): Promise<T> {
  const r = await fetch(path, opts);
  if (r.status === 401) { location.href = "/login"; throw new Stop("login"); }
  if (r.status === 403) { location.href = "/app"; throw new Stop("forbidden"); }
  if (!r.ok) {
    let ref = ""; try { ref = (await r.json()).ref || ""; } catch (_) { /* not JSON */ }
    throw new Error(`The server answered ${r.status}${ref ? ` (ref. ${ref})` : ""}.`);
  }
  return r.json();
}

const usd = (v: number) => `$${(v || 0).toFixed(v >= 10 ? 2 : 4)}`;
const when = (ts: number) => new Date(ts * 1000).toLocaleString("fr-FR", { day: "2-digit", month: "2-digit", hour: "2-digit", minute: "2-digit", second: "2-digit" });
const UNIT = (q: number, u: string) => u === "second" ? `${q} s` : u === "image" ? `${q} ${q > 1 ? "images" : "image"}` : `${q} ${u}`;
const STATUS: Record<string, string> = { measured: "measured", confirmed: "confirmed", test: "test" };
// The packs an admin can give: the paid ones, with their real size (from the server, so the labels can't
// drift from what is given; the free trial is only given at sign-up).
type Pack = { id: string; credits: number };
const packName = (id: string) => id.charAt(0).toUpperCase() + id.slice(1);
const packLabel = (p: Pack) => `${packName(p.id)} · ${p.credits.toLocaleString("en")}`;

const WHAT: Record<string, string> = {
  provider_quota: "has no credit left: top it up", provider_auth: "refused our key: check it in .env",
  missing_key: "is not set up: its key is missing in .env", ffmpeg_missing: "is not installed on the server",
  paid_not_saved: "failed after a provider was paid: see “Paid steps not saved” below",
};

function TestNote({ v }: { v: number }) {
  return v > 0 ? <><br /><small className="muted">test: {usd(v)}</small></> : null;
}

function Admin() {
  const [days, setDays] = useState("30");
  const [picked, setPicked] = useState<number | null>(null);
  const [data, setData] = useState<Costs | null>(null);
  const [calls, setCalls] = useState<Call[]>([]);
  const [updated, setUpdated] = useState("Loading…");
  const [err, setErr] = useState("");
  const [confirming, setConfirming] = useState(false);
  const [giving, setGiving] = useState<number | null>(null);
  const [packs, setPacks] = useState<Pack[]>([]);
  const [picks, setPicks] = useState<Record<number, string>>({});   // the pack picked on each user's row
  const [refunds, setRefunds] = useState<Refunds>({ waiting: [], refunded: [] });
  const [refunding, setRefunding] = useState<number | null>(null);

  useEffect(() => {
    get<{ credits?: { packs?: Record<string, { credits: number; price_tnd: number }> } }>("/api/config").then((c) => {
      setPacks(Object.entries(c.credits?.packs || {}).filter(([, p]) => p.price_tnd > 0).map(([id, p]) => ({ id, credits: p.credits })));
    }).catch(() => {});
  }, []);

  const rate = data ? data.usd_to_tnd * (1 + data.bank_fee_pct / 100) : 3.05 * 1.03;
  const tnd = (v: number) => `${((v || 0) * rate).toFixed(3)} TND`;
  const users: Record<number, string> = {};
  data?.users.forEach((u) => { if (u.user_id != null) users[u.user_id] = u.name || u.email || "deleted account"; });

  // `current` says whether the answer is still wanted (the days or the user may have changed meanwhile)
  const load = useCallback(async (current: () => boolean = () => true) => {
    try {
      const [s, r] = await Promise.all([get<Costs>(`/api/admin/costs?days=${days}`), get<Refunds>("/api/admin/refunds")]);
      const list = picked != null ? (await get<Call[]>(`/api/admin/costs/users/${picked}`)).reverse().slice(0, 200) : s.recent;
      if (!current()) return;
      setData(s); setCalls(list); setRefunds(r);
      setUpdated(`Live · updated ${new Date().toLocaleTimeString("fr-FR")}`);
      setErr("");
    } catch (e) {
      if (e instanceof Stop || !current()) return;
      setErr((e as Error).message);
    }
  }, [days, picked]);

  // Load now, then every 5 seconds while the tab is visible, and when the tab comes back.
  // Other days or another user: this loop stops (even mid-request) and a new one starts.
  useEffect(() => {
    let stopped = false;
    const current = () => !stopped;
    load(current);
    let timer = 0;
    const schedule = () => { timer = window.setTimeout(async () => { if (!document.hidden) await load(current); if (!stopped) schedule(); }, 5000); };
    schedule();
    const onVisible = () => { if (!document.hidden) load(current); };
    document.addEventListener("visibilitychange", onVisible);
    return () => { stopped = true; clearTimeout(timer); document.removeEventListener("visibilitychange", onVisible); };
  }, [load]);

  async function checkFal() {
    setConfirming(true);
    try {
      const r = await get<{ checked: number; confirmed: number; differences: unknown[] }>("/api/admin/costs/confirm", { method: "POST" });
      toast(`Checked ${r.checked} fal calls · confirmed ${r.confirmed}${r.differences.length ? ` · ${r.differences.length} differ` : ""}`, false, 5000);
      load();
    } catch (e) { if (!(e instanceof Stop)) toast((e as Error).message, true, 5000); } finally { setConfirming(false); }
  }

  async function give(uid: number) {
    const pack = picks[uid] || packs[0]?.id;
    if (!pack) return;
    setGiving(uid);
    try {
      const r = await get<{ balance: number }>(`/api/admin/users/${uid}/packs`, {
        method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ pack }),
      });
      toast(`Gave ${pack}: balance ${r.balance} credits`, false, 5000); load();
    } catch (e) { if (!(e instanceof Stop)) toast((e as Error).message, true, 5000); } finally { setGiving(null); }
  }

  async function refund(h: Hold) {
    setRefunding(h.id);
    try {
      await get(`/api/admin/refunds/${h.id}`, { method: "POST" });
      toast(`Gave back ${h.credits} credits to ${h.email || "#" + h.user_id}`, false, 5000); load();
    } catch (e) { if (!(e instanceof Stop)) toast((e as Error).message, true, 5000); } finally { setRefunding(null); }
  }

  const pick = (id: number | null) => setPicked(picked === id ? null : id);
  const s = data;
  const nCalls = s ? s.providers.reduce((n, p) => n + p.calls, 0) : 0;
  const nConfirmed = s ? s.providers.reduce((n, p) => n + p.confirmed, 0) : 0;
  const nAds = s ? s.ads.length : 0;

  const callRow = (c: Call, i: number) => {
    const who = (c.user_id != null && users[c.user_id]) || (c.user_id ? `#${c.user_id}` : "deleted account");
    const paid = c.confirmed_cost_usd ?? c.cost_usd;
    const differs = c.confirmed_cost_usd != null && Math.abs(c.confirmed_cost_usd - c.cost_usd) > 0.005;
    return (
      <tr key={i}>
        <td>{when(c.created_at)}</td><td>{who}</td>
        <td>{c.ad_name || c.ad_id} · <span className="muted">{c.step}</span></td>
        <td>{c.provider} <span className="muted">{c.model}</span>{c.request_id ? <><br /><small className="mono" title="Request id at the provider">{c.request_id}</small></> : null}</td>
        <td className="n">{UNIT(+c.quantity.toFixed(3), c.unit)}</td>
        <td className="n">{usd(c.unit_price_usd)}</td>
        <td className="n">{usd(paid)}{differs ? <> <small className="diff" title={`Our measure: ${usd(c.cost_usd)}`}>≠ {usd(c.cost_usd)}</small></> : null}<br /><small>{tnd(paid)}</small></td>
        <td><span className={`st st-${c.status}`}>{STATUS[c.status] || c.status}</span></td>
      </tr>
    );
  };

  return (
    <>
      <header className="bar">
        <a href="/app" className="logo" aria-label="chouflyAd"><img className="logo-l" src="/img/logo.svg" width="47" height="26" alt="" /><img className="logo-d" src="/img/logo-dark.svg" width="47" height="26" alt="" /><span className="wordmark">choufly<b>Ad</b></span></a>
        <span className="adm-tag">Provider costs</span>
        <span className="spacer" />
        <label className="adm-period">Period
          {" "}<select id="days" value={days} onChange={(e) => setDays(e.target.value)}>
            <option value="1">Today</option><option value="7">7 days</option><option value="30">30 days</option><option value="90">90 days</option>
          </select>
        </label>
        <button className="pill ghost sm" id="confirm" type="button" disabled={confirming} onClick={checkFal}>Check against fal</button>
        <a className="pill ghost sm" href="/app">Back to the app</a>
      </header>

      <main className="adm">
        <p className="adm-live"><span className="live-dot" aria-hidden="true" /><span id="updated">{updated}</span></p>
        <p className={"form-err" + (err ? "" : " hidden")} id="err" role="alert">{err}</p>
        <div id="alerts" role="alert">
          {(s?.alerts || []).map((a, i) => (
            <div key={i} className="alert"><b>{a.service || a.key || "FFmpeg"}</b> {WHAT[a.code] || a.code}
              {" "}<small>{a.count}× in the last 24 h · last at {when(a.at)}{a.ref ? ` · ref. ${a.ref}` : ""}. {a.code === "paid_not_saved"
                ? "The logs have the details under the same ref."
                : "Users only saw \"service temporarily unavailable\" and got their credits back."}</small></div>
          ))}
        </div>

        {(refunds.waiting.length > 0 || refunds.refunded.length > 0) && (
          <section className="adm-box" id="refunds">
            <h2>Paid steps not saved</h2>
            <p className="muted">A provider delivered (and we paid it), then saving the result failed on our side. Credits come back
              automatically, up to a few times a day per account; past that the step waits here for you.</p>
            <table><thead><tr><th>When</th><th>User</th><th>Ad · step</th><th className="n">Credits</th><th>Status</th></tr></thead>
              <tbody>
                {[...refunds.waiting, ...refunds.refunded].map((h) => (
                  <tr key={h.id}>
                    <td>{when(h.created_at)}</td><td>{h.email || `#${h.user_id}`}</td>
                    <td>{h.ad_id} · <span className="muted">{h.step}</span></td><td className="n">{h.credits}</td>
                    <td>{refunds.waiting.includes(h)
                      ? <button className="pill ghost sm" type="button" disabled={refunding === h.id} onClick={() => refund(h)}>Give back</button>
                      : <span className="muted">given back{h.settled_at ? ` ${when(h.settled_at)}` : ""}</span>}</td>
                  </tr>
                ))}
              </tbody></table>
          </section>
        )}

        <section className="kpis" aria-label="Totals">
          <div className="kpi"><span>Paid to providers</span><b id="kTnd">{s ? tnd(s.total_usd) : "–"}</b><small id="kUsd">{s ? usd(s.total_usd) : ""}</small></div>
          <div className="kpi"><span>AI calls</span><b id="kCalls">{s ? nCalls : "–"}</b><small id="kConfirmed">{s ? `${nConfirmed} confirmed by the provider` : ""}</small></div>
          <div className="kpi"><span>Ads with costs</span><b id="kAds">{s ? nAds : "–"}</b><small id="kPerAd">{s && nAds ? `≈ ${tnd(s.total_usd / nAds)} per ad` : ""}</small></div>
          <div className="kpi"><span>Test mode (not charged)</span><b id="kTest">{s ? usd(s.test_usd) : "–"}</b><small id="kRate">{s ? `1 $ = ${s.usd_to_tnd} TND + ${s.bank_fee_pct}% bank fee` : ""}</small></div>
        </section>

        <section className="adm-box">
          <h2>By provider</h2>
          <table><thead><tr><th>Provider</th><th className="n">Calls</th><th className="n">Confirmed by provider</th><th className="n">Cost</th></tr></thead>
            <tbody id="providers">
              {s && (s.providers.length ? s.providers.map((p) => (
                <tr key={p.provider}><td>{p.provider}</td><td className="n">{p.calls}</td>
                  <td className="n">{p.confirmed}</td><td className="n">{usd(p.cost_usd)}<br /><small>{tnd(p.cost_usd)}</small><TestNote v={p.test_usd} /></td></tr>
              )) : <tr><td colSpan={4} className="muted">No calls in this period.</td></tr>)}
            </tbody></table>
        </section>

        <section className="adm-box">
          <h2>By user</h2>
          <table><thead><tr><th>User</th><th className="n">Ads</th><th className="n">Calls</th><th className="n">Cost to us</th><th className="n">Credits spent</th><th className="n">Credits left</th><th>Give a pack</th></tr></thead>
            <tbody id="users">
              {s && (s.users.length ? s.users.map((u, i) => (
                <tr key={u.user_id ?? `x${i}`} className={"click" + (picked === u.user_id ? " on" : "")} data-uid={u.user_id ?? ""} tabIndex={0}
                  onClick={() => pick(u.user_id)} onKeyDown={(e) => { if (e.key === "Enter") pick(u.user_id); }}>
                  <td>{u.name || u.email || "deleted account"}<br /><small className="muted">{u.email || ""}</small></td>
                  <td className="n">{u.ads}</td><td className="n">{u.calls}</td><td className="n">{tnd(u.cost_usd)}<br /><small>{usd(u.cost_usd)}</small><TestNote v={u.test_usd} /></td>
                  <td className="n">{u.credits_spent ?? 0}</td><td className="n">{u.credits_left ?? 0}</td>
                  <td>{u.user_id ? (
                    <span className="give">
                      <select data-pack={u.user_id} aria-label="Pack" value={picks[u.user_id] || packs[0]?.id || ""} onClick={(e) => e.stopPropagation()}
                        onChange={(e) => setPicks({ ...picks, [u.user_id!]: e.target.value })}>
                        {packs.map((p) => <option key={p.id} value={p.id}>{packLabel(p)}</option>)}
                      </select>
                      <button className="pill ghost sm" data-give={u.user_id} type="button" disabled={giving === u.user_id}
                        onClick={(e) => { e.stopPropagation(); give(u.user_id!); }}>Give</button>
                    </span>) : null}</td>
                </tr>
              )) : <tr><td colSpan={7} className="muted">No users with costs yet.</td></tr>)}
            </tbody></table>
        </section>
        <section className="adm-box">
          <h2>By ad</h2>
          <table><thead><tr><th>Ad</th><th className="n">Calls</th><th className="n">Cost</th></tr></thead>
            <tbody id="ads">
              {s && (s.ads.length ? s.ads.map((a) => (
                <tr key={a.ad_id}><td>{a.ad_name || a.ad_id}<br /><small className="muted">{(a.user_id != null && users[a.user_id]) || ""}</small></td>
                  <td className="n">{a.calls}</td><td className="n">{tnd(a.cost_usd)}<br /><small>{usd(a.cost_usd)}</small><TestNote v={a.test_usd} /></td></tr>
              )) : <tr><td colSpan={3} className="muted">No ads with costs yet.</td></tr>)}
            </tbody></table>
        </section>

        <section className="adm-box">
          <h2 id="callsTitle">{picked != null ? `Calls for ${users[picked] || "#" + picked}` : "Latest calls"}</h2>
          <p className="muted" id="callsHint">Every call to a paid provider, the moment it finishes. Click a user above to see only theirs.</p>
          <table><thead><tr><th>When</th><th>User</th><th>Ad · step</th><th>Provider · model</th><th className="n">Units</th><th className="n">Price / unit</th><th className="n">Cost</th><th>Status</th></tr></thead>
            <tbody id="calls">
              {s && (calls.length ? calls.map(callRow) : <tr><td colSpan={8} className="muted">No calls yet.</td></tr>)}
            </tbody></table>
        </section>
      </main>
      <Toasts />
    </>
  );
}

// The page only shows to an admin: check first, like the backend's redirect used to.
function App() {
  const [ok, setOk] = useState(false);
  useEffect(() => {
    fetch("/api/auth/me").then(async (r) => {
      if (r.status === 401) { location.replace("/login"); return; }
      const me = r.ok ? await r.json() : null;
      if (!me?.is_admin) { location.replace("/app"); return; }
      setOk(true);
    }).catch(() => setOk(true));   // offline: show the page; its own error line says what failed
  }, []);
  return ok ? <Admin /> : null;
}

createRoot(document.getElementById("root")!).render(<StrictMode><App /></StrictMode>);
