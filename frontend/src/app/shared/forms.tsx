// Form pieces with the same look everywhere (ad steps and library pages): a drop zone with a preview for a
// picture, a switch row for a confirmation, and the message under a field the person must fill
// (web/js/app.js: dropBox, wireDrop, consentRow, needText).
import { useEffect, useState, type ReactNode } from "react";

/** A field that must be filled: shows the message right under it until the person types. */
export function useNeed() {
  const [need, setNeed] = useState<Record<string, string>>({});
  return {
    msg: (field: string) => need[field],
    set: (field: string, msg: string) => {
      setNeed((n) => ({ ...n, [field]: msg }));
      setTimeout(() => (document.getElementById(field) as HTMLElement | null)?.focus());
    },
    clear: (field: string) => setNeed((n) => { if (!(field in n)) return n; const c = { ...n }; delete c[field]; return c; }),
    reset: () => setNeed({}),
  };
}
export const FieldErr = ({ msg }: { msg?: string }) => (msg ? <p className="field-err" role="alert">{msg}</p> : null);

const ICON_OK = <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 3l7 3v5c0 4.5-3 8.2-7 10-4-1.8-7-5.5-7-10V6z" /><path d="M8.5 12l2.5 2.5 4.5-5" /></svg>;

type DropProps = {
  id: string;
  label: string;
  accept?: string;
  file: File | null;
  onFile: (f: File | null) => void;
  /** shown before a file is picked (a brand's current logo) */
  current?: ReactNode;
  bad?: boolean;
};

export function DropBox({ id, label, accept = "image/png,image/jpeg,image/webp", file, onFile, current, bad }: DropProps) {
  const [over, setOver] = useState(false);
  const [url, setUrl] = useState("");
  useEffect(() => {
    if (!file) { setUrl(""); return; }
    const u = URL.createObjectURL(file); setUrl(u);
    return () => URL.revokeObjectURL(u);
  }, [file]);
  return (
    <label className={"drop" + (file ? " has" : "") + (over ? " over" : "") + (bad ? " bad" : "")} id={id + "Box"}
      onDragEnter={() => setOver(true)} onDragOver={() => setOver(true)} onDragLeave={() => setOver(false)} onDrop={() => setOver(false)}>
      <input type="file" id={id} accept={accept} onChange={(e) => onFile(e.target.files?.[0] || null)} />
      <span className="drop-prev" id={id + "Prev"} aria-hidden="true">{file ? <img src={url} alt="" /> : current}</span>
      <span className="drop-txt"><span className="plus">+</span><span id={id + "Name"}>{file ? file.name : label}</span></span>
    </label>
  );
}

export function ConsentRow({ id, title, text, checked, onChange }: { id: string; title: string; text: string; checked: boolean; onChange: (v: boolean) => void }) {
  return (
    <div className="opt-list"><label className="opt-row">
      <span className="opt-ic">{ICON_OK}</span>
      <span className="opt-txt"><b>{title}</b><small>{text}</small></span>
      <input type="checkbox" className="sw" role="switch" id={id} checked={checked} onChange={(e) => onChange(e.target.checked)} /></label></div>
  );
}
