// Settings: credits and usage, appearance, account, deleting the account (web/js/app.js: renderSettings).
import { useEffect, useState, type ReactNode } from "react";
import { Link } from "react-router";
import { create } from "zustand";
import { api } from "../../lib/api";
import { LANGS, errText, setLang, t, type ApiError } from "../../lib/i18n";
import { toast } from "../../lib/toast";
import { useLang } from "../../lib/useLang";
import { adPath, to } from "../nav";
import { useSession } from "../session";
import { DISPLAY, LOCALE, cr, day } from "../shared/format";
import { undoSecs } from "../shared/grace";
import { useMainClass } from "../slots";

type Grant = { pack: string; left: number; expired: boolean; expires_at: number; created_at: number };
type Usage = {
  balance: number; held: number; ads_left: number; grants: Grant[]; used_month: number; used_total: number;
  per_ad: { ad_id: string; name: string; credits: number; deleted?: boolean }[];
};

// Loaded when the page opens, and again when a step finishes while it is open.
const useUsage = create<{ usage: Usage | null }>(() => ({ usage: null }));
export async function loadUsage() {
  try { useUsage.setState({ usage: await api<Usage>("/api/account/usage") }); } catch (_) { /* shown as a toast */ }
}

const Row = ({ title, sub, children }: { title: string; sub?: string; children: ReactNode }) => (
  <div className="set-row"><div className="set-label"><h3>{title}</h3>{sub ? <p>{sub}</p> : null}</div><div className="set-ctl">{children}</div></div>
);

export function Settings() {
  const { lang } = useLang();
  useMainClass("settings");
  const me = useSession((s) => s.me)!;
  const usage = useUsage((s) => s.usage);
  const [disp, setDisp] = useState(() => DISPLAY()?.get() || { size: "m", motion: "on" });
  const [undo, setUndo] = useState(undoSecs);
  const [pw, setPw] = useState("");
  const [delErr, setDelErr] = useState<ApiError | null>(null);
  const [deleting, setDeleting] = useState(false);

  useEffect(() => { loadUsage(); }, []);

  const C: Usage = usage || { balance: 0, held: 0, ads_left: 0, grants: [], used_month: 0, used_total: 0, per_ad: [] };
  const live = C.grants.filter((g) => !g.expired && g.left > 0);
  const expiry = live.length ? Math.min(...live.map((g) => g.expires_at)) : 0;   // the first credits to expire
  const trialLeft = live.some((g) => g.pack === "essai");
  // the plan shown: the latest pack bought or given, else the trial
  const plan = live.filter((g) => g.pack !== "essai").sort((a, b) => b.created_at - a.created_at)[0] || live[0];
  const until = (ts: number) => new Date(ts * 1000).toLocaleDateString(LOCALE());

  const setDisplay = (k: "size" | "motion", v: string) => { const d = DISPLAY(); if (!d) return; d.set(k, v); setDisp(d.get()); };

  async function deleteAccount() {
    if (!pw) { setDelErr({ code: "bad_password" }); return; }
    setDeleting(true);
    try {
      const r = await fetch("/api/account", { method: "DELETE", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ password: pw }) });
      if (r.ok) { location.href = "/"; return; }
      let b: { detail?: string; params?: ApiError["params"]; ref?: string } = {};
      try { b = await r.json(); } catch (_) { /* not JSON */ }
      setDelErr({ code: b.detail || "generic", params: b.params, ref: b.ref });
    } finally { setDeleting(false); }
  }

  return (
    <>
      <h1 className="set-title">{t("settings")}</h1>
      <section className="set-sec" id="credBox" aria-labelledby="secUse">
        <h2 id="secUse">{t("usage_title")}</h2>
        <Row title={t("credits_balance")} sub={trialLeft ? t("trial_mark") : ""}>
          <div className="cred-wrap"><span className="cred-big">{cr(C.balance)}</span><span className="set-val">{t("ads_left", { n: C.ads_left })}</span></div>
        </Row>
        <Row title={t("your_plan")} sub={expiry ? t("valid_until", { d: until(expiry) }) : ""}>
          <div className="cred-wrap"><span className="plan-name">{plan ? t("pack_" + plan.pack) : "—"}</span><a className="link" href="/#pricing">{t("see_plans")}</a></div>
        </Row>
        <Row title={t("used_month")} sub={C.held ? t("credits_held", { n: C.held }) : ""}><span className="set-val">{cr(C.used_month)}</span></Row>
        <Row title={t("used_per_ad")} sub={t("credits_refund_note")}>
          {C.per_ad.length ? <table className="price-list"><tbody>{C.per_ad.map((a, i) => (
            <tr key={i}><td>{a.deleted ? <span className="muted">{t("deleted_ad")}</span> : <Link to={to(adPath(a.ad_id))} className="ad-link">{a.name}</Link>}</td><td>{cr(a.credits)}</td></tr>
          ))}</tbody></table> : <span className="set-val">{t("no_usage")}</span>}
        </Row>
      </section>
      <section className="set-sec" aria-labelledby="secLook">
        <h2 id="secLook">{t("appearance")}</h2>
        <Row title={t("language")} sub={t("language_sub")}>
          <div className="seg big" role="radiogroup" aria-label={t("language")}>{LANGS.map((l) => (
            <button key={l.code} type="button" role="radio" data-pick-lang={l.code} lang={l.code} aria-checked={lang === l.code} onClick={() => setLang(l.code)}>{l.name}</button>
          ))}</div>
        </Row>
        <Row title={t("disp_size")} sub={t("disp_size_sub")}>
          <div className="seg big" role="radiogroup" aria-label={t("disp_size")}>{["m", "l", "xl"].map((v) => (
            <button key={v} type="button" role="radio" data-disp="size" data-v={v} aria-checked={disp.size === v} onClick={() => setDisplay("size", v)}>{t("disp_size_" + v)}</button>
          ))}</div>
        </Row>
        <Row title={t("undo_title")} sub={t("undo_sub")}>
          <div className="seg big" role="radiogroup" aria-label={t("undo_title")}>{[0, 3, 5, 10].map((v) => (
            <button key={v} type="button" role="radio" data-undo={v} aria-checked={undo === v} onClick={() => {
              try { localStorage.setItem("undo_secs", String(v)); } catch (_) { /* blocked */ }
              setUndo(v); toast(t("saved"));
            }}>{v ? t("undo_secs", { n: v }) : t("undo_off")}</button>
          ))}</div>
        </Row>
        <Row title={t("disp_motion")} sub={t("disp_motion_sub")}>
          <input type="checkbox" className="sw" role="switch" id="dispMotion" checked={disp.motion === "off"} aria-label={t("disp_motion")}
            onChange={(e) => setDisplay("motion", e.target.checked ? "off" : "on")} />
        </Row>
      </section>
      <section className="set-sec" aria-labelledby="secAcc">
        <h2 id="secAcc">{t("account")}</h2>
        {me.name ? <Row title={t("f_name")}><span className="set-val">{me.name}</span></Row> : null}
        <Row title={t("f_email")}><span className="set-val" dir="ltr">{me.email}</span></Row>
        <Row title={t("member_since")}><span className="set-val">{day(me.created_at)}</span></Row>
        <Row title={t("export_title")} sub={t("export_sub")}><a className="pill ghost sm" href="/api/account/export" download>{t("export_btn")}</a></Row>
        <Row title={t("documents")}><span className="set-val"><a href="/privacy" target="_blank">{t("privacy_link")}</a><br /><a href="/terms" target="_blank">{t("terms_link")}</a></span></Row>
      </section>
      <section className="set-sec danger-sec" aria-labelledby="secDel">
        <h2 id="secDel">{t("delete_title")}</h2>
        <p className="set-note">{t("delete_sub")}</p>
        <div className="del-form">
          <label><span>{t("delete_pw")}</span><input type="password" id="delPw" autoComplete="current-password" dir="ltr" value={pw} onChange={(e) => setPw(e.target.value)} /></label>
          <button type="button" className="pill danger" id="delAccount" disabled={deleting} onClick={deleteAccount}>{t("delete_btn")}</button>
        </div>
        <p className={"form-err" + (delErr ? "" : " hidden")} id="delErr" role="alert">{delErr ? errText(delErr) : ""}</p>
      </section>
    </>
  );
}
