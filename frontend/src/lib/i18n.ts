// Interface language: the same rules as web/js/i18n.js (saved choice, else the browser, else French;
// "_zero" / "_one" plural keys; "{name}" placeholders; French as the fallback).
import { createStore } from "zustand/vanilla";
import { I18N } from "./texts";

export const LANGS = [
  { code: "fr", name: "Français" },
  { code: "en", name: "English" },
  { code: "ar", name: "العربية" },
] as const;
export type Lang = (typeof LANGS)[number]["code"];
const LANG_CODES: string[] = LANGS.map((l) => l.code);

function detectLang(): Lang {
  try {
    const saved = localStorage.getItem("lang");
    if (saved && LANG_CODES.includes(saved)) return saved as Lang;
  } catch (_) { /* storage blocked */ }
  const nav = (navigator.language || "").slice(0, 2).toLowerCase();
  return (LANG_CODES.includes(nav) ? nav : "fr") as Lang;
}

// The current language. No React here, so the plain HTML pages don't load it: React components read it
// with useLang() (lib/useLang.ts), so they draw again when it changes.
export const langStore = createStore<{ lang: Lang }>(() => ({ lang: detectLang() }));

/** The current language, outside React. */
export const currentLang = (): Lang => langStore.getState().lang;

function applyToDocument(lang: Lang) {
  document.documentElement.lang = lang;
  document.documentElement.dir = lang === "ar" ? "rtl" : "ltr";
}
applyToDocument(currentLang());

export function setLang(code: string) {
  if (!LANG_CODES.includes(code) || code === currentLang()) return;
  try { localStorage.setItem("lang", code); } catch (_) { /* storage blocked */ }
  applyToDocument(code as Lang);
  langStore.setState({ lang: code as Lang });
}

export type Vars = Record<string, string | number>;

export function t(key: string, vars: Vars = {}): string {
  // plural forms: key_zero / key_one when they exist ("1 scene", never "1 scenes" or "image(s)")
  const lang = currentLang();
  const has = (k: string) => I18N[lang]?.[k] != null || I18N.fr[k] != null;
  if (vars.n === 0 && has(key + "_zero")) key += "_zero";
  else if (vars.n === 1 && has(key + "_one")) key += "_one";
  let s = I18N[lang]?.[key] ?? I18N.fr[key] ?? key;
  for (const [k, v] of Object.entries(vars)) s = s.replaceAll(`{${k}}`, String(v));
  return s;
}

export type ApiError = { code: string; params?: Vars; ref?: string };

// An error from the server -> one clear sentence. The server sends codes, never raw messages:
// {code: "file_too_large", params: {mb: 15}, ref: "3f9a1c2e"}  (ref: the id to look for in the logs).
export function errText(e: ApiError | string | null | undefined): string {
  if (!e) return "";
  if (typeof e === "string") e = /^[a-z][a-z0-9_]+$/.test(e) ? { code: e } : { code: "generic" };  // older saved errors
  const key = "err_" + e.code;
  let s = t(key, e.params || {});
  if (s === key) s = t("err_unexpected");
  return e.ref ? `${s} ${t("err_ref", { ref: e.ref })}` : s;
}
