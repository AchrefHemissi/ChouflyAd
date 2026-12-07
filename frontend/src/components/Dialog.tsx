// A native <dialog> opened as a modal while `open` is true, like showModal() in the old pages.
// onClose gets the dialog's returnValue ("ok", "cancel", or "" when closed with Escape).
import { useEffect, useRef, type ReactNode } from "react";

type Props = {
  open: boolean;
  onClose: (returnValue: string) => void;
  className?: string;
  id?: string;
  labelledBy?: string;
  /** false: Escape does not close it (the terms question). */
  escapable?: boolean;
  children: ReactNode;
};

export function Dialog({ open, onClose, className = "dlg", id, labelledBy, escapable = true, children }: Props) {
  const ref = useRef<HTMLDialogElement>(null);
  const closeRef = useRef(onClose);
  closeRef.current = onClose;

  useEffect(() => {
    const d = ref.current;
    if (!d) return;
    if (open && !d.open) { d.returnValue = ""; d.showModal(); }
    if (!open && d.open) d.close();
  }, [open]);

  useEffect(() => {
    const d = ref.current;
    if (!d) return;
    const onDialogClose = () => closeRef.current(d.returnValue);
    const onCancel = (e: Event) => { if (!escapable) e.preventDefault(); };
    d.addEventListener("close", onDialogClose);
    d.addEventListener("cancel", onCancel);
    return () => { d.removeEventListener("close", onDialogClose); d.removeEventListener("cancel", onCancel); };
  }, [escapable]);

  return <dialog ref={ref} id={id} className={className} aria-labelledby={labelledBy}>{children}</dialog>;
}
