// /login and /signup: one page, two modes picked by the URL. Ported from web/auth.html + web/js/auth.js.
// Someone already logged in goes straight to /app (the backend used to redirect them).
import "../styles/base.css";
import "../styles/root.css";
import "../styles/auth.css";
import { StrictMode, useEffect, useRef, useState, type FormEvent } from "react";
import { createRoot } from "react-dom/client";
import { Glow } from "../components/Glow";
import { LangMenu } from "../components/LangMenu";
import { errText, t } from "../lib/i18n";
import { useLang } from "../lib/useLang";

const mode: "login" | "signup" = location.pathname.startsWith("/signup") ? "signup" : "login";

function AuthPage() {
  useLang();
  const login = mode === "login";
  const [err, setErr] = useState<string | null>(null);   // an error code, shown in the current language
  const [busy, setBusy] = useState(false);
  const first = useRef<HTMLInputElement>(null);

  useEffect(() => { first.current?.focus(); }, []);

  async function submit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    setErr(null);
    const f = e.currentTarget.elements as unknown as Record<string, HTMLInputElement>;
    const body: Record<string, unknown> = { email: f.email.value, password: f.password.value };
    if (!login) { body.name = f.name.value; body.accept_terms = f.accept_terms.checked; }
    if (!/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(String(body.email).trim())) return setErr("bad_email");
    if (!login && String(body.password).length < 8) return setErr("weak_password");
    if (!login && !body.accept_terms) return setErr("terms_required");
    setBusy(true);
    try {
      const r = await fetch(`/api/auth/${mode}`, {
        method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body),
      });
      if (r.ok) { location.href = "/app"; return; }
      let code = "generic";
      try { code = (await r.json()).detail || code; } catch (_) { /* not JSON */ }
      setErr(code);
    } catch (_) {
      setErr("offline");   // the request never reached the server
    } finally {
      setBusy(false);
    }
  }

  return (
    <>
      <Glow follow />
      <header className="bar">
        <a href="/" className="logo" aria-label="chouflyAd">
          <img className="logo-l" src="/img/logo.svg" width="47" height="26" alt="" /><img className="logo-d" src="/img/logo-dark.svg" width="47" height="26" alt="" /><span className="wordmark">choufly<b>Ad</b></span>
        </a>
        <span className="spacer" />
        <LangMenu />
      </header>

      <main className="auth" data-mode={mode}>
        <form className="auth-card tint-lavender" id="authForm" noValidate onSubmit={submit}>
          <div className="tabs" role="tablist">
            <a href="/login" role="tab" id="tabLogin" className={login ? "on" : undefined} aria-selected={login}>{t("login")}</a>
            <a href="/signup" role="tab" id="tabSignup" className={login ? undefined : "on"} aria-selected={!login}>{t("signup")}</a>
          </div>
          <h1 id="title">{t(login ? "auth_login_title" : "auth_signup_title")}</h1>
          <p className="sub" id="sub">{t(login ? "auth_login_sub" : "auth_signup_sub")}</p>

          <label className="signup-only"><span>{t("f_name")}</span><input name="name" autoComplete="name" maxLength={80} ref={login ? undefined : first} /></label>
          <label><span>{t("f_email")}</span><input name="email" type="email" autoComplete="email" required dir="ltr" ref={login ? first : undefined} /></label>
          <label><span>{t("f_password")}</span><input name="password" type="password" required minLength={8} dir="ltr"
            autoComplete={login ? "current-password" : "new-password"} />
            <small className="hint signup-only">{t("f_password_hint")}</small></label>

          <label className="check signup-only"><input type="checkbox" name="accept_terms" />
            <span><span>{t("accept_a")}</span> <a href="/terms" target="_blank">{t("terms_link")}</a>
              {" "}<span>{t("accept_and")}</span> <a href="/privacy" target="_blank">{t("privacy_link")}</a></span></label>
          <p className="form-err" id="err" role="alert" hidden={!err}>{err ? errText(err) : ""}</p>
          <button className="pill dark wide" id="submit" type="submit" disabled={busy}>{t(login ? "login" : "signup")}</button>
          <p className="switch"><span id="switchText">{t(login ? "no_account" : "have_account")}</span>
            {" "}<a id="switchLink" href={login ? "/signup" : "/login"}>{t(login ? "signup" : "login")}</a></p>
        </form>
        <p className="legal-foot"><a href="/privacy">{t("privacy_link")}</a> · <a href="/terms">{t("terms_link")}</a></p>
      </main>
    </>
  );
}

function App() {
  const [checked, setChecked] = useState(false);
  useEffect(() => {
    fetch("/api/auth/me")
      .then((r) => { if (r.ok) location.replace("/app"); else setChecked(true); })
      .catch(() => setChecked(true));
  }, []);
  return checked ? <AuthPage /> : null;
}

createRoot(document.getElementById("root")!).render(<StrictMode><App /></StrictMode>);
