// The app's frame, ported from web/app.html: the left sidebar (menu, ads, account), the top bar,
// <main> where each screen draws, the dialogs and the toasts.
import { useEffect, useState, useSyncExternalStore } from "react";
import { Link, Outlet, useLocation } from "react-router";
import { Dialog } from "../components/Dialog";
import { Glow } from "../components/Glow";
import { Toasts } from "../components/Toasts";
import { fileOf, quiet, store } from "../lib/api";
import { setLang, t } from "../lib/i18n";
import { useLang } from "../lib/useLang";
import { SheetDialog, VoiceDialog } from "./ad/dialogs";
import { ConfirmDialog } from "./confirm";
import { newAd as makeAd } from "./shared/ads";
import { Viewer } from "./shared/Viewer";
import { adPath, go, href, to } from "./nav";
import { giveConsent, logout, useSession } from "./session";
import { useMain } from "./slots";

const NARROW = matchMedia("(max-width: 900px)");
const useNarrow = () => useSyncExternalStore(
  (cb) => { NARROW.addEventListener("change", cb); return () => NARROW.removeEventListener("change", cb); },
  () => NARROW.matches,
);

/** Closes the phone drawer (the sidebar sliding over the page). */
export const closeSide = () => document.body.classList.remove("side-open");

export function Layout() {
  useLang();
  const narrow = useNarrow();
  const [folded, setFolded] = useState(() => store.get("side_folded") === "1");
  const [help, setHelp] = useState(false);
  const { cls, withAd, tight } = useMain();
  const termsOk = useSession((s) => !!s.me?.terms_accepted);   // screens wait for the terms answer

  // One layout: the menu on the left ("pro"). Folding is for wide screens; on a phone the sidebar is a drawer.
  useEffect(() => {
    document.body.classList.add("pro");
    document.body.classList.toggle("folded", folded && !narrow);
    closeSide();
  }, [folded, narrow]);

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => { if (e.key === "Escape") closeSide(); };
    document.addEventListener("keydown", onKey);
    return () => document.removeEventListener("keydown", onKey);
  }, []);

  const goHome = () => go("");
  const newAd = quiet(makeAd);
  const toggleFold = () => { store.set("side_folded", folded ? "0" : "1"); setFolded(!folded); };

  return (
    <>
      <Glow />
      <aside className="side" id="side" aria-label={t("my_ads")}
        onClick={(e) => { if ((e.target as HTMLElement).closest("a[href^='/app']")) closeSide(); }}>
        <div className="side-top">
          <a href={href("")} className="logo" id="sideLogo" aria-label="chouflyAd" onClick={(e) => { e.preventDefault(); goHome(); }}>
            <img className="logo-l" src="/img/logo.svg" width="47" height="26" alt="" /><img className="logo-d" src="/img/logo-dark.svg" width="47" height="26" alt="" />
            <span className="wordmark lbl">choufly<b>Ad</b></span>
          </a>
          <button type="button" className="icon-btn side-fold" id="sideFold" aria-label={t(folded && !narrow ? "unfold_menu" : "fold_menu")} onClick={toggleFold}>
            <svg viewBox="0 0 24 24" width="18" height="18" aria-hidden="true" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round"><rect x="3.5" y="4.5" width="17" height="15" rx="3" /><path d="M9.5 4.5v15" /></svg>
          </button>
        </div>
        <button type="button" className="pill dark side-new" id="sideNew" onClick={newAd}>
          <svg viewBox="0 0 24 24" width="16" height="16" aria-hidden="true" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round"><path d="M12 5v14M5 12h14" /></svg>
          <span className="lbl">{t("new_ad")}</span>
        </button>
        <SideNav onHome={goHome} />
        <SideRecent />
        <div className="side-bottom">
          <div className="side-slot" id="sideSlot"><UserMenu onHelp={() => { closeSide(); setHelp(true); }} /></div>
        </div>
      </aside>
      <div className="side-scrim" id="sideScrim" onClick={closeSide} />
      <header className="bar">
        <button type="button" className="icon-btn menu-btn" id="menuBtn" aria-label={t("open_menu")} onClick={() => document.body.classList.add("side-open")}>
          <svg viewBox="0 0 24 24" width="20" height="20" aria-hidden="true" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round"><path d="M4 7h16M4 12h16M4 17h16" /></svg>
        </button>
        <a href={href("")} className="logo" id="logo" aria-label="chouflyAd" onClick={(e) => { e.preventDefault(); goHome(); }}>
          <img className="logo-l" src="/img/logo.svg" width="47" height="26" alt="" /><img className="logo-d" src="/img/logo-dark.svg" width="47" height="26" alt="" />
          <span className="wordmark">choufly<b>Ad</b></span>
        </a>
        <div className={"bar-mid" + (withAd ? " with-ad" : "") + (tight ? " tight" : "")} id="barMid" />
        <div className="bar-end" />
      </header>

      <main id="main" className={cls || undefined}>{termsOk && <Outlet />}</main>

      <Viewer />
      <SheetDialog />
      <HelpDialog open={help} onClose={() => setHelp(false)} />
      <TermsDialog />
      <ConfirmDialog />
      <VoiceDialog />
      <Toasts />
    </>
  );
}

function SideNav({ onHome }: { onHome: () => void }) {
  const ads = useSession((s) => s.ads);
  const where = useLocation().pathname.slice(1).split("/")[0];
  const on = (k: string) => "side-link" + (where === k ? " on" : "");
  return (
    <nav className="side-nav">
      <a href={href("")} className={"side-link" + (!where ? " on" : "")} id="navAds" onClick={(e) => { e.preventDefault(); onHome(); }}>
        <svg viewBox="0 0 24 24" width="18" height="18" aria-hidden="true" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinejoin="round"><rect x="4" y="4" width="7" height="7" rx="2" /><rect x="13" y="4" width="7" height="7" rx="2" /><rect x="4" y="13" width="7" height="7" rx="2" /><rect x="13" y="13" width="7" height="7" rx="2" /></svg>
        <span className="lbl">{t("my_ads")}</span><span className="count lbl" id="adCount">{ads.length || ""}</span>
      </a>
      <Link to={to("actors")} className={on("actors")} id="navActors">
        <svg viewBox="0 0 24 24" width="18" height="18" aria-hidden="true" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round"><circle cx="12" cy="8" r="4" /><path d="M4 20c1.5-4 4.5-6 8-6s6.5 2 8 6" /></svg>
        <span className="lbl">{t("my_actors")}</span>
      </Link>
      <Link to={to("places")} className={on("places")} id="navPlaces">
        <svg viewBox="0 0 24 24" width="18" height="18" aria-hidden="true" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinejoin="round"><rect x="3" y="5" width="18" height="14" rx="3" /><path d="M3 16l5-5 4 4 3-3 6 6" /><circle cx="16" cy="9" r="1.6" /></svg>
        <span className="lbl">{t("my_places")}</span>
      </Link>
      <Link to={to("brands")} className={on("brands")} id="navBrands">
        <svg viewBox="0 0 24 24" width="18" height="18" aria-hidden="true" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinejoin="round"><path d="M4 12l8-8h8v8l-8 8z" /><circle cx="15.5" cy="8.5" r="1.5" /></svg>
        <span className="lbl">{t("my_brands")}</span>
      </Link>
    </nav>
  );
}

// The five most recent ads, with a status dot.
function SideRecent() {
  const ads = useSession((s) => s.ads);
  const [where, ad] = useLocation().pathname.slice(1).split("/");
  const cur = where === "ads" ? ad : "";
  const recent = [...ads].sort((a, b) => b.created - a.created).slice(0, 5);
  return (
    <section className={"side-sec" + (recent.length ? "" : " hidden")}>
      <h2 className="side-h">{t("recent")}</h2>
      <div className="side-recent" id="recent">
        {recent.map((a) => {
          const on = a.id === cur;
          return (
            <Link key={a.id} to={to(adPath(a.id))} className={"side-ad" + (on ? " on" : "")} aria-current={on ? "page" : undefined}
              title={`${a.name} · ${t("st_" + a.status)}`}>
              <span className="side-pic">
                {a.photo ? <img src={fileOf(a.id, a.photo)} alt="" loading="lazy" /> : <span>{(a.name.trim()[0] || "?").toUpperCase()}</span>}
                <i className={`sdot s-${a.status}`} aria-hidden="true" />
              </span>
              <span className="lbl">{a.name}</span><span className="sr">{t("st_" + a.status)}</span>
            </Link>
          );
        })}
      </div>
    </section>
  );
}

function UserMenu({ onHelp }: { onHelp: () => void }) {
  const me = useSession((s) => s.me);
  const lang = useLang((s) => s.lang);
  const [open, setOpen] = useState(false);

  useEffect(() => {
    if (!open) return;
    const onClick = (e: MouseEvent) => { if (!(e.target as HTMLElement).closest("#user")) setOpen(false); };
    const onKey = (e: KeyboardEvent) => { if (e.key === "Escape") setOpen(false); };
    document.addEventListener("click", onClick);
    document.addEventListener("keydown", onKey);
    return () => { document.removeEventListener("click", onClick); document.removeEventListener("keydown", onKey); };
  }, [open]);

  if (!me) return null;
  const label = me.name || me.email.split("@")[0];
  const pick = (code: string) => (e: React.MouseEvent) => { e.stopPropagation(); setLang(code); };

  return (
    <div className="user" id="user">
      <button className="pill ghost sm" id="userBtn" aria-haspopup="true" aria-expanded={open}
        onClick={(e) => { e.stopPropagation(); setOpen(!open); }}>
        <span className="avatar" id="avatar">{label.trim()[0]?.toUpperCase() || "?"}</span><span id="userName">{label}</span>
      </button>
      <div className={"user-menu" + (open ? "" : " hidden")} id="userMenu" role="menu">
        <p className="muted" id="userEmail">{me.email}</p>
        <Link to={to("settings")} role="menuitem" id="openSettings" onClick={() => setOpen(false)}>
          <svg viewBox="0 0 24 24" width="17" height="17" aria-hidden="true" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round"><circle cx="12" cy="12" r="3" /><path d="M12 2.8v2.4M12 18.8v2.4M4.2 7.5l2.1 1.2M17.7 15.3l2.1 1.2M4.2 16.5l2.1-1.2M17.7 8.7l2.1-1.2" /><circle cx="12" cy="12" r="6.6" /></svg><span>{t("settings")}</span>
        </Link>
        <a href="/admin" role="menuitem" id="openAdmin" className={me.is_admin ? undefined : "hidden"}>
          <svg viewBox="0 0 24 24" width="17" height="17" aria-hidden="true" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round"><path d="M4 19V5M4 19h16M8 15l3-4 3 2 5-6" /></svg><span>{t("admin_costs")}</span>
        </a>
        <button type="button" role="menuitem" id="openHelp" onClick={() => { setOpen(false); onHelp(); }}>
          <svg viewBox="0 0 24 24" width="17" height="17" aria-hidden="true" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round"><circle cx="12" cy="12" r="8.5" /><path d="M9.6 9.4a2.5 2.5 0 1 1 3.4 2.3c-.6.3-1 .8-1 1.5v.4" /><circle cx="12" cy="16.8" r=".6" fill="currentColor" /></svg><span>{t("help")}</span>
        </button>
        <div className="menu-lang">
          <svg viewBox="0 0 24 24" width="17" height="17" aria-hidden="true" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round"><circle cx="12" cy="12" r="8.5" /><path d="M3.5 12h17M12 3.5c2.3 2.5 3.5 5.3 3.5 8.5s-1.2 6-3.5 8.5c-2.3-2.5-3.5-5.3-3.5-8.5s1.2-6 3.5-8.5z" /></svg><span>{t("language")}</span>
          <div className="seg" role="radiogroup" aria-label={t("language")}>
            <button type="button" role="radio" data-pick-lang="fr" lang="fr" aria-checked={lang === "fr"} onClick={pick("fr")}>FR</button>
            <button type="button" role="radio" data-pick-lang="en" lang="en" aria-checked={lang === "en"} onClick={pick("en")}>EN</button>
            <button type="button" role="radio" data-pick-lang="ar" lang="ar" aria-checked={lang === "ar"} onClick={pick("ar")}>ع</button>
          </div>
        </div>
        <hr />
        <a href="/" role="menuitem">
          <svg viewBox="0 0 24 24" width="17" height="17" aria-hidden="true" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round"><path d="M4 10.5 12 4l8 6.5V20h-5.5v-5.5h-5V20H4z" /></svg><span>{t("back_home")}</span>
        </a>
        <button type="button" role="menuitem" id="logout" onClick={logout}>
          <svg viewBox="0 0 24 24" width="17" height="17" aria-hidden="true" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round"><path d="M14 4h4a2 2 0 0 1 2 2v12a2 2 0 0 1-2 2h-4M10 16l-4-4 4-4M6 12h10" /></svg><span>{t("logout")}</span>
        </button>
      </div>
    </div>
  );
}

function HelpDialog({ open, onClose }: { open: boolean; onClose: () => void }) {
  return (
    <Dialog id="helpDlg" className="dlg wide-dlg" open={open} onClose={onClose}>
      <form method="dialog">
        <h2>{t("help_title")}</h2>
        <ol className="help-list">
          {[1, 2, 3, 4, 5].map((n) => <li key={n}><b>{t(`help_t${n}`)}</b><span>{t(`help_d${n}`)}</span></li>)}
        </ol>
        <div className="dlg-actions"><button className="pill dark" value="ok">{t("close")}</button></div>
      </form>
    </Dialog>
  );
}

// Accounts created before the terms existed (or by an admin) accept them once here. Escape doesn't skip it.
function TermsDialog() {
  const me = useSession((s) => s.me);
  const [forceOpen, setForceOpen] = useState(0);
  const open = !!me && !me.terms_accepted;
  return (
    <Dialog key={forceOpen} id="termsDlg" open={open} escapable={false}
      onClose={(v) => { if (v === "ok") quiet(() => giveConsent("terms"))(); else setForceOpen((n) => n + 1); }}>
      <form method="dialog">
        <h2>{t("terms_q_title")}</h2>
        <p>{t("terms_q_text")}</p>
        <p className="acc-legal"><a href="/terms" target="_blank">{t("terms_link")}</a> · <a href="/privacy" target="_blank">{t("privacy_link")}</a></p>
        <div className="dlg-actions">
          <button className="pill ghost" type="button" id="termsLogout" onClick={logout}>{t("logout")}</button>
          <button className="pill dark" value="ok">{t("accept_continue")}</button>
        </div>
      </form>
    </Dialog>
  );
}
