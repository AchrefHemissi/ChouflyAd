// Small pieces the wizard's screens share: icons, the status badge, action buttons, the top bar's slot.
import { createContext, useContext, useEffect, useSyncExternalStore, type ButtonHTMLAttributes, type ReactNode } from "react";
import { createPortal } from "react-dom";
import { fileOf } from "../../lib/api";
import { t } from "../../lib/i18n";
import { useSession } from "../session";
import { GraceButton } from "../shared/grace";
import { STEP_KEYS, STUDIO_KEYS, type Project, type Script } from "./model";
import { useAd } from "./store";

// ---- icons (the same markup as the old ICON_* strings)
const ico = (d: string, size = 14) => (
  <svg viewBox="0 0 24 24" width={size} height={size} fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" dangerouslySetInnerHTML={{ __html: d }} />
);
export const ICON_MIC = ico('<rect x="9" y="3" width="6" height="11" rx="3"/><path d="M5.5 11a6.5 6.5 0 0 0 13 0M12 17.5V21"/>');
export const ICON_TAG = ico('<path d="M3.5 12.2V4.5a1 1 0 0 1 1-1h7.7l8.3 8.3a1.5 1.5 0 0 1 0 2.1l-6.2 6.2a1.5 1.5 0 0 1-2.1 0z"/><circle cx="8" cy="8" r="1.4"/>');
export const ICON_TEXT = ico('<path d="M5 6V4.5h14V6M12 4.5v15M9 19.5h6"/>');
export const ICON_FILM = ico('<rect x="3.5" y="5" width="17" height="14" rx="2"/><path d="M8 5v14M16 5v14M3.5 9.5H8M3.5 14.5H8M16 9.5h4.5M16 14.5h4.5"/>');
export const ICON_USER = ico('<circle cx="12" cy="8.5" r="3.5"/><path d="M5 20c1-3.6 3.8-5.5 7-5.5s6 1.9 7 5.5"/>');
export const ICON_PIN = ico('<path d="M12 21s-6.5-6-6.5-11a6.5 6.5 0 0 1 13 0c0 5-6.5 11-6.5 11z"/><circle cx="12" cy="10" r="2.3"/>');
export const ICON_NOTE = ico('<path d="M9 18V5.5l10-2V16"/><circle cx="6.5" cy="18" r="2.5"/><circle cx="16.5" cy="16" r="2.5"/>');
export const ICON_UPLOAD = ico('<path d="M12 15V4M7.5 8.5L12 4l4.5 4.5"/><path d="M4.5 15v3.5a1.5 1.5 0 0 0 1.5 1.5h12a1.5 1.5 0 0 0 1.5-1.5V15"/>');
export const ICON_REDO = ico('<path d="M19.5 12a7.5 7.5 0 1 1-2.2-5.3"/><path d="M19.5 4.5v4h-4"/>');
export const LAY_ICONS = {
  insp: ico('<rect x="3.5" y="4.5" width="17" height="15" rx="2"/><path d="M14.5 4.5v15"/>'),
  tl: ico('<rect x="3.5" y="4.5" width="17" height="15" rx="2"/><path d="M3.5 14.5h17"/>'),
};
export const ICON_PLAY = <svg viewBox="0 0 24 24" width="12" height="12" aria-hidden="true"><path d="M8 5.5v13l10.5-6.5z" fill="currentColor" /></svg>;
export const ICON_PLAY_L = <svg viewBox="0 0 24 24" width="14" height="14" aria-hidden="true"><path d="M8 5.5v13l10.5-6.5z" fill="currentColor" /></svg>;
export const ICON_PAUSE = <svg viewBox="0 0 24 24" width="14" height="14" aria-hidden="true"><rect x="6.5" y="5" width="4" height="14" rx="1" fill="currentColor" /><rect x="13.5" y="5" width="4" height="14" rx="1" fill="currentColor" /></svg>;
export const CHECK_SM = <svg viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" strokeWidth="2.6" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true"><path d="M5 12.5l4.5 4.5L19 7.5" /></svg>;
const opt = (d: string) => <svg viewBox="0 0 24 24" aria-hidden="true" dangerouslySetInnerHTML={{ __html: d }} />;
export const ICON_CC = opt('<rect x="3" y="5" width="18" height="14" rx="3"/><path d="M7 11.5h4M13 11.5h4M7 15h7"/>');
export const ICON_END = opt('<rect x="5" y="3" width="14" height="18" rx="3"/><path d="M9 10h6M8 14.5h8"/>');
export const ICON_AMB = opt('<path d="M4 14v-4M8 17V7M12 20V4M16 16V8M20 13v-2"/>');

// Only what needs attention gets a label: working, or failed. Something done shows itself.
export const Badge = ({ s }: { s?: string }) =>
  s === "running" ? <span className="badge running">{t("working")}</span> : s === "error" ? <span className="badge error">{t("failed")}</span> : null;
export const hasBadge = (s?: string) => s === "running" || s === "error";

/** A button that calls the server (act/paid): greyed out while it waits, "✕ Cancel" during the time to cancel. */
export function ActBtn({ k, disabled, ...rest }: ButtonHTMLAttributes<HTMLButtonElement> & { k: string } & Record<`data-${string}`, unknown>) {
  const wait = useAd((s) => s.waiting.includes(k));
  return <GraceButton graceKey={k} disabled={disabled || wait} aria-busy={wait || undefined} {...rest} />;
}

// ---- the screen being shown
const NARROW = () => innerWidth < 760;
const onResize = (cb: () => void) => { addEventListener("resize", cb); return () => removeEventListener("resize", cb); };
/** The studio needs room: under 760 px wide the steps show as cards. */
export const useNarrow = () => useSyncExternalStore(onResize, NARROW);

export function isStudio(P: Project | null, step: number, draft: Script | null, narrow: boolean) {
  if (!P || !STUDIO_KEYS.includes(STEP_KEYS[step]) || narrow) return false;
  return ((STEP_KEYS[step] === "script" && draft ? draft : P.script) || { scenes: [] }).scenes.length > 0;
}

/** What every step reads: the ad, the step, whether the studio is on, the settings, the person. */
export function useView() {
  const P = useAd((s) => s.P)!;
  const step = useAd((s) => s.step);
  const draft = useAd((s) => s.draft);
  const narrow = useNarrow();
  const cfg = useSession((s) => s.cfg) || {};
  const me = useSession((s) => s.me)!;
  return { P, step, key: STEP_KEYS[step], draft, studio: isStudio(P, step, draft, narrow), cfg, me, file: (rel?: string | null) => fileOf(P.id, rel) };
}

// ---- the top bar's slot for the whole ad's actions (#adbar), filled by the step in the studio
export const AdBarSlot = createContext<HTMLElement | null>(null);
export const fitTopLineSoon = () => requestAnimationFrame(() => window.dispatchEvent(new Event("fit-top-line")));
export function AdBar({ children }: { children: ReactNode }) {
  const el = useContext(AdBarSlot);
  useEffect(() => { fitTopLineSoon(); });
  return el ? createPortal(children, el) : null;
}
