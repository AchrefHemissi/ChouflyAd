// /login, /signup, /forgot-password and /reset-password: one page, the mode picked by the URL. Ported from
// web/auth.html + web/js/auth.js. Someone already logged in goes straight to /app (the backend used to redirect
// them), except on /reset-password: a link from an email works whoever is logged in on this browser.
import { StrictMode, useEffect, useRef, useState, type FormEvent } from "react";
import { createRoot } from "react-dom/client";
import { Glow } from "../components/Glow";
import { LangMenu } from "../components/LangMenu";
import { PasswordInput } from "../components/PasswordInput";
import { currentLang, errText, t } from "../lib/i18n";
import { useLang } from "../lib/useLang";

type Mode = "login" | "signup" | "forgot" | "reset";
const mode: Mode = location.pathname.startsWith("/signup") ? "signup"
  : location.pathname.startsWith("/forgot-password") ? "forgot"
  : location.pathname.startsWith("/reset-password") ? "reset" : "login";

// The reset link carries its token after "#": browsers never send that part to the server (so it never lands in its
// logs). Read it once, then take it out of the address bar and the history.
const resetToken = mode === "reset" ? decodeURIComponent(location.hash.slice(1)) : "";
if (mode === "reset" && location.hash) history.replaceState(null, "", location.pathname);

async function post(path: string, body: unknown): Promise<string | null> {
  // null when it worked, else an error code to show
  try {
    const r = await fetch(path, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
    if (r.ok) return null;
    try { return (await r.json()).detail || "generic"; } catch (_) { return "generic"; }
  } catch (_) {
    return "offline";   // the request never reached the server
  }
}

function Header() {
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
    </>
  );
}

function Foot() {
  return <p className="legal-foot"><a href="/privacy">{t("privacy_link")}</a> · <a href="/terms">{t("terms_link")}</a></p>;
}

// /forgot-password: the same answer whatever the email (an email goes out only if it has an account).
function ForgotPage() {
  useLang();
  const [err, setErr] = useState<string | null>(null);
  const [sent, setSent] = useState(false);
  const [busy, setBusy] = useState(false);
  const first = useRef<HTMLInputElement>(null);
  useEffect(() => { first.current?.focus(); }, []);

  async function submit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    setErr(null);
    const email = (e.currentTarget.elements.namedItem("email") as HTMLInputElement).value.trim();
    if (!/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(email)) return setErr("bad_email");
    setBusy(true);
    const code = await post("/api/auth/forgot-password", { email, lang: currentLang() });
    setBusy(false);
    if (code) setErr(code); else setSent(true);
  }

  return (
    <>
      <Header />
      <main className="auth" data-mode="forgot">
        <form className="auth-card tint-lavender" noValidate onSubmit={submit}>
          <h1>{t("forgot_title")}</h1>
          <p className="sub">{t("forgot_sub")}</p>
          {sent ? <p className="form-ok" role="status">{t("forgot_sent")}</p> : <>
            <label><span>{t("f_email")}</span><input name="email" type="email" autoComplete="email" required dir="ltr" ref={first} /></label>
            <p className="form-err" role="alert" hidden={!err}>{err ? errText(err) : ""}</p>
            <button className="pill dark wide" type="submit" disabled={busy}>{t("forgot_send")}</button>
          </>}
          <p className="switch"><a href="/login">{t("back_to_login")}</a></p>
        </form>
        <Foot />
      </main>
    </>
  );
}

// /reset-password#<token>: the new password, twice. Then logged in, and every other device logged out.
function ResetPage() {
  useLang();
  const [err, setErr] = useState<string | null>(resetToken ? null : "reset_link_invalid");
  const [busy, setBusy] = useState(false);
  const first = useRef<HTMLInputElement>(null);
  useEffect(() => { first.current?.focus(); }, []);

  async function submit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    setErr(null);
    const f = e.currentTarget.elements as unknown as Record<string, HTMLInputElement>;
    if (f.password.value.length < 8) return setErr("weak_password");
    if (f.password.value !== f.password2.value) return setErr("passwords_differ");
    setBusy(true);
    const code = await post("/api/auth/reset-password", { token: resetToken, password: f.password.value });
    setBusy(false);
    if (code) setErr(code); else location.href = "/app";
  }

  const dead = err === "reset_link_invalid";
  return (
    <>
      <Header />
      <main className="auth" data-mode="reset">
        <form className="auth-card tint-lavender" noValidate onSubmit={submit}>
          <h1>{t("reset_title")}</h1>
          <p className="sub">{t("reset_sub")}</p>
          {!dead && <>
            <label><span>{t("f_new_password")}</span><PasswordInput name="password" aria-label={t("f_new_password")} autoComplete="new-password" required minLength={8} ref={first} /></label>
            <label><span>{t("f_new_password2")}</span><PasswordInput name="password2" aria-label={t("f_new_password2")} autoComplete="new-password" required minLength={8} /></label>
          </>}
          <p className="form-err" role="alert" hidden={!err}>{err ? errText(err) : ""}</p>
          {dead
            ? <a className="pill dark wide" href="/forgot-password" style={{ textAlign: "center", textDecoration: "none" }}>{t("forgot_again")}</a>
            : <button className="pill dark wide" type="submit" disabled={busy}>{t("reset_save")}</button>}
          <p className="switch"><a href="/login">{t("back_to_login")}</a></p>
        </form>
        <Foot />
      </main>
    </>
  );
}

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
      <Header />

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
          <label><span>{t("f_password")}</span><PasswordInput name="password" aria-label={t("f_password")} required minLength={8}
            autoComplete={login ? "current-password" : "new-password"} />
            <small className="hint signup-only">{t("f_password_hint")}</small></label>
          {login && <a className="forgot" href="/forgot-password">{t("forgot_link")}</a>}

          <label className="check signup-only"><input type="checkbox" name="accept_terms" />
            <span><span>{t("accept_a")}</span> <a href="/terms" target="_blank">{t("terms_link")}</a>
              {" "}<span>{t("accept_and")}</span> <a href="/privacy" target="_blank">{t("privacy_link")}</a></span></label>
          <p className="form-err" id="err" role="alert" hidden={!err}>{err ? errText(err) : ""}</p>
          <button className="pill dark wide" id="submit" type="submit" disabled={busy}>{t(login ? "login" : "signup")}</button>
          <p className="switch"><span id="switchText">{t(login ? "no_account" : "have_account")}</span>
            {" "}<a id="switchLink" href={login ? "/signup" : "/login"}>{t(login ? "signup" : "login")}</a></p>
        </form>
        <Foot />
      </main>
    </>
  );
}

function App() {
  const [checked, setChecked] = useState(false);
  useEffect(() => {
    if (mode === "reset") { setChecked(true); return; }      // a link from an email works whoever is logged in
    fetch("/api/auth/me")
      .then((r) => { if (r.ok) location.replace("/app"); else setChecked(true); })
      .catch(() => setChecked(true));
  }, []);
  if (!checked) return null;
  return mode === "forgot" ? <ForgotPage /> : mode === "reset" ? <ResetPage /> : <AuthPage />;
}

createRoot(document.getElementById("root")!).render(<StrictMode><App /></StrictMode>);
