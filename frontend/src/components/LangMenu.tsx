// The language menu of the public pages: a globe button that opens the list of languages.
// Same markup and behaviour as the menu web/js/i18n.js built into <div class="lang">.
import { useEffect, useRef, useState } from "react";
import { LANGS, setLang } from "../lib/i18n";
import { useLang } from "../lib/useLang";

export function LangMenu() {
  const lang = useLang((s) => s.lang);
  const [open, setOpen] = useState(false);
  const btn = useRef<HTMLButtonElement>(null);
  const list = useRef<HTMLDivElement>(null);
  const name = LANGS.find((l) => l.code === lang)!.name;

  useEffect(() => {
    const close = () => setOpen(false);
    const onKey = (e: KeyboardEvent) => { if (e.key === "Escape") close(); };
    document.addEventListener("click", close);
    document.addEventListener("keydown", onKey);
    return () => { document.removeEventListener("click", close); document.removeEventListener("keydown", onKey); };
  }, []);

  useEffect(() => {
    if (open) list.current?.querySelector<HTMLElement>(`[data-set-lang="${lang}"]`)?.focus();
  }, [open]);   // eslint-disable-line react-hooks/exhaustive-deps

  return (
    <div className={"lang" + (open ? " open" : "")}>
      <button ref={btn} type="button" className="lang-btn" aria-haspopup="true" aria-expanded={open}
        aria-label={`Langue / Language / اللغة : ${name}`}
        onClick={(e) => { e.stopPropagation(); setOpen(!open); }}>
        <svg viewBox="0 0 24 24" width="16" height="16" aria-hidden="true" fill="none" stroke="currentColor" strokeWidth="1.6"><circle cx="12" cy="12" r="9" /><path d="M3 12h18M12 3c2.5 2.7 3.8 5.7 3.8 9s-1.3 6.3-3.8 9c-2.5-2.7-3.8-5.7-3.8-9S9.5 5.7 12 3z" /></svg>
        <span className="lang-cur">{name}</span>
      </button>
      <div ref={list} className="lang-list" role="menu">
        {LANGS.map((l) => (
          <button key={l.code} type="button" role="menuitemradio" data-set-lang={l.code} lang={l.code}
            dir={l.code === "ar" ? "rtl" : undefined} aria-checked={l.code === lang}
            onClick={() => { setOpen(false); setLang(l.code); btn.current?.focus(); }}>{l.name}</button>
        ))}
      </div>
    </div>
  );
}
