// Small pieces the editor's cards share: icons, the status badge, action buttons, the cards' tool bar.
import { createContext, useContext, useSyncExternalStore, type ButtonHTMLAttributes, type ReactNode } from "react";
import { createPortal } from "react-dom";
import { fileOf } from "../../lib/api";
import { t } from "../../lib/i18n";
import { useSession } from "../session";
import { GraceButton } from "../shared/grace";
import { useAd } from "./store";

// ---- icons (the same markup as the old ICON_* strings)
const ico = (d: string, size = 14) => (
  <svg viewBox="0 0 24 24" width={size} height={size} fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" dangerouslySetInnerHTML={{ __html: d }} />
);
export const ICON_MIC = ico('<rect x="9" y="3" width="6" height="11" rx="3"/><path d="M5.5 11a6.5 6.5 0 0 0 13 0M12 17.5V21"/>');
export const ICON_TAG = ico('<path d="M3.5 12.2V4.5a1 1 0 0 1 1-1h7.7l8.3 8.3a1.5 1.5 0 0 1 0 2.1l-6.2 6.2a1.5 1.5 0 0 1-2.1 0z"/><circle cx="8" cy="8" r="1.4"/>');
export const ICON_GEAR = ico('<path d="M12.22 2h-.44a2 2 0 0 0-2 2v.18a2 2 0 0 1-1 1.73l-.43.25a2 2 0 0 1-2 0l-.15-.08a2 2 0 0 0-2.73.73l-.22.38a2 2 0 0 0 .73 2.73l.15.1a2 2 0 0 1 1 1.72v.51a2 2 0 0 1-1 1.74l-.15.09a2 2 0 0 0-.73 2.73l.22.38a2 2 0 0 0 2.73.73l.15-.08a2 2 0 0 1 2 0l.43.25a2 2 0 0 1 1 1.73V20a2 2 0 0 0 2 2h.44a2 2 0 0 0 2-2v-.18a2 2 0 0 1 1-1.73l.43-.25a2 2 0 0 1 2 0l.15.08a2 2 0 0 0 2.73-.73l.22-.39a2 2 0 0 0-.73-2.73l-.15-.08a2 2 0 0 1-1-1.74v-.5a2 2 0 0 1 1-1.74l.15-.09a2 2 0 0 0 .73-2.73l-.22-.38a2 2 0 0 0-2.73-.73l-.15.08a2 2 0 0 1-2 0l-.43-.25a2 2 0 0 1-1-1.73V4a2 2 0 0 0-2-2z"/><circle cx="12" cy="12" r="3"/>');   // a gear (Lucide "settings", ISC)
export const ICON_TEXT = ico('<path d="M5 6V4.5h14V6M12 4.5v15M9 19.5h6"/>');
export const ICON_FILM = ico('<rect x="3.5" y="5" width="17" height="14" rx="2"/><path d="M8 5v14M16 5v14M3.5 9.5H8M3.5 14.5H8M16 9.5h4.5M16 14.5h4.5"/>');
export const ICON_USER = ico('<circle cx="12" cy="8.5" r="3.5"/><path d="M5 20c1-3.6 3.8-5.5 7-5.5s6 1.9 7 5.5"/>');
export const ICON_PIN = ico('<path d="M12 21s-6.5-6-6.5-11a6.5 6.5 0 0 1 13 0c0 5-6.5 11-6.5 11z"/><circle cx="12" cy="10" r="2.3"/>');
export const ICON_NOTE = ico('<path d="M9 18V5.5l10-2V16"/><circle cx="6.5" cy="18" r="2.5"/><circle cx="16.5" cy="16" r="2.5"/>');
export const ICON_UPLOAD = ico('<path d="M12 15V4M7.5 8.5L12 4l4.5 4.5"/><path d="M4.5 15v3.5a1.5 1.5 0 0 0 1.5 1.5h12a1.5 1.5 0 0 0 1.5-1.5V15"/>');
export const ICON_REDO = ico('<path d="M19.5 12a7.5 7.5 0 1 1-2.2-5.3"/><path d="M19.5 4.5v4h-4"/>');
export const ICON_ACTION = ico('<circle cx="13" cy="4.5" r="1.8"/><path d="M9 21l2.5-6 3 2.5V21M7 11.5l3-3.5 4 1.5 2.5 3M11.5 15l1-6"/>');
/** Copilot's mark: the "looking" eye of the chouflyAd logo, in Zellige green, with a spark for the AI. While it
 * thinks, the pupil looks around and the spark twinkles. */
export function CopilotMark({ size = 18, thinking = false }: { size?: number; thinking?: boolean }) {
  return (
    <svg className={`copilot-mark ${thinking ? "thinking" : ""}`} viewBox="0 0 24 24" width={size} height={size} aria-hidden="true">
      <circle cx="11" cy="13" r="9.5" fill="var(--acc)" />
      <circle className="copilot-pupil" cx="13.8" cy="10.8" r="3.8" fill="var(--on-acc)" />
      <path className="copilot-spark" d="M20 .8l1.15 2.85L24 4.8l-2.85 1.15L20 8.8l-1.15-2.85L16 4.8l2.85-1.15z" fill="var(--acc)" />
    </svg>
  );
}
export const ICON_COPILOT = <CopilotMark size={16} />;
export const ICON_DOWNLOAD = ico('<path d="M12 4v11M7.5 10.5L12 15l4.5-4.5"/><path d="M4.5 15v3.5a1.5 1.5 0 0 0 1.5 1.5h12a1.5 1.5 0 0 0 1.5-1.5V15"/>', 16);
export const ICON_PLUS = ico('<path d="M12 5v14M5 12h14"/>', 18);
export const ICON_PLAY = <svg viewBox="0 0 24 24" width="12" height="12" aria-hidden="true"><path d="M8 5.5v13l10.5-6.5z" fill="currentColor" /></svg>;
export const ICON_PLAY_L = <svg viewBox="0 0 24 24" width="14" height="14" aria-hidden="true"><path d="M8 5.5v13l10.5-6.5z" fill="currentColor" /></svg>;
export const ICON_PAUSE = <svg viewBox="0 0 24 24" width="14" height="14" aria-hidden="true"><rect x="6.5" y="5" width="4" height="14" rx="1" fill="currentColor" /><rect x="13.5" y="5" width="4" height="14" rx="1" fill="currentColor" /></svg>;
export const CHECK_SM = <svg viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" strokeWidth="2.6" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true"><path d="M5 12.5l4.5 4.5L19 7.5" /></svg>;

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
/** Under 760 px wide the editor is the phone layout: the card slides up over it. */
export const useNarrow = () => useSyncExternalStore(onResize, NARROW);

/** What every card reads: the ad, the open card, the settings, the person. `studio`: the card is about one
 *  scene (the chosen one), as it is whenever the ad has scenes. */
export function useView() {
  const P = useAd((s) => s.P)!;
  const card = useAd((s) => s.card);
  const draft = useAd((s) => s.draft);
  const narrow = useNarrow();
  const cfg = useSession((s) => s.cfg) || {};
  const me = useSession((s) => s.me)!;
  const studio = ((card === "text" && draft ? draft : P.script) || { scenes: [] }).scenes.length > 0;
  return { P, card, draft, studio, narrow, cfg, me, file: (rel?: string | null) => fileOf(P.id, rel) };
}

// ---- the card's tool bar (the whole ad's actions for this layer: "Every scene", "Make 4 clips"…)
export const AdBarSlot = createContext<HTMLElement | null>(null);
export function AdBar({ children }: { children: ReactNode }) {
  const el = useContext(AdBarSlot);
  return el ? createPortal(children, el) : null;
}
