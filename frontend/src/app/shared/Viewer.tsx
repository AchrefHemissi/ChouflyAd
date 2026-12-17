// A picture (or a finished video) full screen at its own quality, its details and actions on the left,
// ← → (or the arrow keys) between items. Same as openViewer() in web/js/app.js.
import { useEffect, useRef, useState, type ReactNode } from "react";
import { create } from "zustand";
import { t } from "../../lib/i18n";
import { toast } from "../../lib/toast";
import { useLang } from "../../lib/useLang";

export type ViewerItem = {
  src?: string;
  video?: string;
  /** something else to show big, e.g. an ad's live preview */
  node?: ReactNode;
  title?: string;
  lines?: (string | null | undefined)[];
  /** a name the person may change, with what saves it */
  edit?: { name?: string; save: (name: string) => Promise<void> } | null;
  /** run() returning true keeps the viewer open */
  actions?: { label: string; dark?: boolean; run: () => unknown }[];
};

const useViewer = create<{ items: ViewerItem[]; at: number; open: boolean }>(() => ({ items: [], at: 0, open: false }));

export function openViewer(items: ViewerItem[], at = 0) {
  useViewer.setState({ items, at, open: true });
}
export const closeViewer = () => useViewer.setState({ open: false });

export function Viewer() {
  useLang();
  const { items, at, open } = useViewer();
  const ref = useRef<HTMLDialogElement>(null);
  const vid = useRef<HTMLVideoElement>(null);
  const [busy, setBusy] = useState<number | null>(null);
  const [name, setName] = useState("");
  const it = items[at];
  const many = items.length > 1;
  const step = (k: number) => useViewer.setState((s) => ({ at: (s.at + k + s.items.length) % s.items.length }));

  useEffect(() => {
    const d = ref.current!;
    if (open && !d.open) d.showModal();
    if (!open && d.open) d.close();
  }, [open]);

  useEffect(() => { setName(it?.edit?.name || ""); }, [it]);

  // a video plays big, with its sound; leaving stops it
  useEffect(() => {
    const v = vid.current;
    if (!v) return;
    if (open && it?.video) { v.muted = false; v.play().catch(() => {}); } else { v.pause(); }
  }, [open, it]);

  const onClose = () => {
    const v = vid.current;
    if (v) { v.pause(); v.removeAttribute("src"); v.load(); }
    useViewer.setState({ open: false, items: [] });
  };

  const lines = (it?.lines || []).filter(Boolean) as string[];
  return (
    <dialog ref={ref} id="viewer" className="viewer" aria-labelledby="vwTitle" onClose={onClose}
      onKeyDown={(e) => { if (e.key === "ArrowLeft") step(-1); if (e.key === "ArrowRight") step(1); }}
      onClick={(e) => { if (e.target === ref.current) closeViewer(); }}>
      <div className="vw-side">
        <button className="icon-btn vw-close" id="vwClose" type="button" aria-label={t("close")} onClick={closeViewer}>✕</button>
        <div className="vw-info" id="vwInfo">
          {it?.edit ? <>
            <h2 id="vwTitle" className="sr-only">{it.title || ""}</h2>
            <label className="vw-field">{t("cast_name")}<input id="vwName" maxLength={80} value={name} placeholder={it.title || ""}
              onChange={(e) => setName(e.target.value)} /></label>
            {lines.map((l, i) => <p key={i}>{l}</p>)}
            <button className="pill dark sm" id="vwSave" onClick={() => {
              it.edit!.save(name.trim()).then(() => { toast(t("saved")); closeViewer(); }, () => {});
            }}>{t("libp_save")}</button>
          </> : <>
            <h2 id="vwTitle">{it?.title || ""}</h2>{lines.map((l, i) => <p key={i}>{l}</p>)}
          </>}
        </div>
        <div className="vw-actions" id="vwActions">
          {(it?.actions || []).map((a, k) => (
            <button key={k} className={"pill " + (a.dark ? "dark" : "ghost")} data-vw={k} disabled={busy === k} onClick={async () => {
              setBusy(k);
              try { const keep = await a.run(); if (keep !== true) closeViewer(); } catch (_) { /* shown as a toast */ } finally { setBusy(null); }
            }}>{a.label}</button>
          ))}
        </div>
        <div className="vw-nav"><button className="pill ghost sm" id="vwPrev" type="button" hidden={!many} onClick={() => step(-1)}>←</button><span id="vwCount" className="muted">{many ? `${at + 1} / ${items.length}` : ""}</span>
          <button className="pill ghost sm" id="vwNext" type="button" hidden={!many} onClick={() => step(1)}>→</button></div>
      </div>
      <div className="vw-stage">
        {it?.node ? <div className="vw-node">{it.node}</div> : null}
        <img id="vwImg" alt={it && !it.video ? it.title || "" : ""} src={it && !it.video && !it.node ? it.src : undefined} hidden={!!it?.video || !!it?.node} />
        <video ref={vid} id="vwVid" controls playsInline hidden={!it?.video} src={it?.video || undefined} />
      </div>
    </dialog>
  );
}
