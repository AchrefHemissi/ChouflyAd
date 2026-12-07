// The wizard's two dialogs, always in the page like in web/app.html:
// - #sheet: a window over the studio for the bigger choices (the voice, recording in one take, the direction
//   sheet). Its content is live: it follows the ad while open.
// - #voiceDlg: asked once, before the first recording or audio upload (ensureVoiceConsent).
import { useEffect, useRef, useState, type ReactNode } from "react";
import { create } from "zustand";
import { Dialog } from "../../components/Dialog";
import { t } from "../../lib/i18n";
import { useLang } from "../../lib/useLang";
import { giveConsent, useSession } from "../session";
import { render, stopRecorder, useAd } from "./store";

const useSheet = create<{ open: boolean; title: string; wide: boolean; body: ReactNode }>(() => ({ open: false, title: "", wide: true, body: null }));

export function openSheet(title: string, body: ReactNode, wide = true) { useSheet.setState({ open: true, title, wide, body }); }
export function closeSheet() { useSheet.setState({ open: false }); }

export function SheetDialog() {
  useLang();
  const { open, title, wide, body } = useSheet();
  const hasAd = useAd((s) => !!s.P);
  const ref = useRef<HTMLDialogElement>(null);
  const [cls, setCls] = useState("dlg sheet");     // the "wide" look stays as it was set last, as classList.toggle did
  useEffect(() => { if (open) setCls("dlg sheet" + (wide ? " wide" : "")); }, [open, wide]);
  useEffect(() => {
    const d = ref.current; if (!d) return;
    if (open && !d.open) d.showModal();
    if (!open && d.open) d.close();
  }, [open]);
  // the ad was left (Back, a link) while the window was open: its content follows that ad, so it closes too
  useEffect(() => { if (open && !hasAd) closeSheet(); }, [open, hasAd]);
  useEffect(() => {
    const d = ref.current; if (!d) return;
    const onClose = () => {
      useSheet.setState({ open: false, body: null });
      stopRecorder();
      if (useAd.getState().P) render();
      // the old page drew the step again here, so the button that opened the window was gone and the focus
      // went back to the page, not to it
      (document.activeElement as HTMLElement | null)?.blur();
    };
    d.addEventListener("close", onClose);
    return () => d.removeEventListener("close", onClose);
  }, []);
  return (
    <dialog ref={ref} id="sheet" className={cls} aria-labelledby="sheetTitle" onClick={(e) => { if (e.target === ref.current) closeSheet(); }}>
      <div className="sheet-head"><h2 id="sheetTitle">{title}</h2><button type="button" className="icon-btn" id="sheetClose" aria-label={t("close")} onClick={closeSheet}>✕</button></div>
      <div className="sheet-body" id="sheetBody">{open && hasAd ? body : null}</div>
    </dialog>
  );
}

// ---- the voice consent
const useVoiceAsk = create<{ resolve: ((ok: boolean) => void) | null }>(() => ({ resolve: null }));

export function ensureVoiceConsent(): Promise<boolean> {
  if (useSession.getState().me?.voice_consent) return Promise.resolve(true);
  return new Promise((resolve) => useVoiceAsk.setState({ resolve }));
}

export function VoiceDialog() {
  useLang();
  const resolve = useVoiceAsk((s) => s.resolve);
  const [checked, setChecked] = useState(false);
  useEffect(() => { if (resolve) setChecked(false); }, [resolve]);
  const onClose = async (v: string) => {
    useVoiceAsk.setState({ resolve: null });
    if (!resolve) return;
    if (v !== "ok" || !checked) { resolve(false); return; }
    try { await giveConsent("voice"); resolve(true); } catch (_) { resolve(false); }
  };
  return (
    <Dialog id="voiceDlg" open={!!resolve} onClose={onClose}>
      <form method="dialog">
        <h2>{t("voice_q_title")}</h2>
        <p>{t("voice_q_text")}</p>
        <label className="check"><input type="checkbox" id="voiceCheck" checked={checked} onChange={(e) => setChecked(e.target.checked)} /><span>{t("voice_q_check")}</span></label>
        <div className="dlg-actions"><button className="pill ghost" value="cancel">{t("cancel")}</button>
          <button className="pill dark" value="ok" id="voiceOk" disabled={!checked}>{t("confirm")}</button></div>
      </form>
    </Dialog>
  );
}
