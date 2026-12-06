// For the pages that are plain HTML (landing, terms, privacy): fills the texts marked in the HTML and
// builds the language menu. Same behaviour as initLang() / applyStatic() in web/js/i18n.js.
import { LANGS, currentLang, langStore, setLang, t } from "./i18n";

/** Fills elements marked with data-i18n (text), data-i18n-ph (placeholder) and data-i18n-aria (label). */
export function applyStatic(root: ParentNode = document) {
  root.querySelectorAll<HTMLElement>("[data-i18n]").forEach((el) => (el.textContent = t(el.dataset.i18n!)));
  root.querySelectorAll<HTMLInputElement>("[data-i18n-ph]").forEach((el) => (el.placeholder = t(el.dataset.i18nPh!)));
  root.querySelectorAll<HTMLElement>("[data-i18n-aria]").forEach((el) => el.setAttribute("aria-label", t(el.dataset.i18nAria!)));
}

const GLOBE = '<svg viewBox="0 0 24 24" width="16" height="16" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="1.6"><circle cx="12" cy="12" r="9"/><path d="M3 12h18M12 3c2.5 2.7 3.8 5.7 3.8 9s-1.3 6.3-3.8 9c-2.5-2.7-3.8-5.7-3.8-9S9.5 5.7 12 3z"/></svg>';

/** Language menu: every <div class="lang"></div> becomes a button that opens the list of languages. */
export function initLang(onChange: () => void = () => {}) {
  const menus = [...document.querySelectorAll<HTMLElement>(".lang")];
  const closeAll = () => menus.forEach((m) => { m.classList.remove("open"); m.querySelector(".lang-btn")?.setAttribute("aria-expanded", "false"); });

  menus.forEach((m) => {
    m.innerHTML =
      `<button type="button" class="lang-btn" aria-haspopup="true" aria-expanded="false">${GLOBE}<span class="lang-cur"></span></button>` +
      `<div class="lang-list" role="menu">` +
      LANGS.map((l) => `<button type="button" role="menuitemradio" data-set-lang="${l.code}" lang="${l.code}"${l.code === "ar" ? ' dir="rtl"' : ""}>${l.name}</button>`).join("") +
      `</div>`;
    const btn = m.querySelector<HTMLButtonElement>(".lang-btn")!;
    btn.onclick = (e) => {
      e.stopPropagation();
      const open = !m.classList.contains("open");
      closeAll();
      m.classList.toggle("open", open);
      btn.setAttribute("aria-expanded", String(open));
      if (open) m.querySelector<HTMLElement>(`[data-set-lang="${currentLang()}"]`)?.focus();
    };
    m.querySelectorAll<HTMLButtonElement>("[data-set-lang]").forEach((b) => (b.onclick = () => {
      closeAll();
      if (b.dataset.setLang !== currentLang()) setLang(b.dataset.setLang!);
      btn.focus();
    }));
  });
  document.addEventListener("click", closeAll);
  document.addEventListener("keydown", (e) => { if (e.key === "Escape") closeAll(); });

  function apply() {
    const lang = currentLang();
    const name = LANGS.find((l) => l.code === lang)!.name;
    menus.forEach((m) => {
      m.querySelector(".lang-cur")!.textContent = name;
      m.querySelector(".lang-btn")!.setAttribute("aria-label", `Langue / Language / اللغة : ${name}`);
      m.querySelectorAll<HTMLElement>("[data-set-lang]").forEach((b) => b.setAttribute("aria-checked", String(b.dataset.setLang === lang)));
    });
    applyStatic();
  }
  langStore.subscribe(() => { apply(); onChange(); });
  apply();
}
