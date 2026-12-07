// The time to cancel (Settings: "Time to cancel"). A paid step waits a few seconds before it starts:
// meanwhile its button reads "✕ Cancel", and a click on it drops the step, so nothing is sent and nothing is
// charged. Same behaviour as grace() in web/js/app.js; a button is known by a key (its id in the old app).
import type { ButtonHTMLAttributes, ReactNode } from "react";
import { create } from "zustand";
import { t } from "../../lib/i18n";
import { toast } from "../../lib/toast";

export function undoSecs(): number {
  try { const v = localStorage.getItem("undo_secs"); return v === null ? 5 : Math.max(0, +v || 0); } catch (_) { return 5; }
}

const timers = new Map<string, ReturnType<typeof setTimeout>>();
const usePending = create<{ keys: string[] }>(() => ({ keys: [] }));
const setPending = (key: string, on: boolean) =>
  usePending.setState((s) => ({ keys: on ? [...s.keys, key] : s.keys.filter((k) => k !== key) }));

/** Is this button waiting (showing Cancel)? Redraws when it changes. */
export const useGracePending = (key: string) => usePending((s) => s.keys.includes(key));

/** grace(key, go): wait, then go(); a second call with the same key meanwhile cancels. Resolves false when cancelled. */
export function grace<T>(key: string | null, go: () => Promise<T>): Promise<T | false> {
  const secs = undoSecs();
  if (!key || !secs) return go();
  if (timers.has(key)) {
    clearTimeout(timers.get(key)); timers.delete(key); setPending(key, false);
    toast(t("undo_done"));
    return Promise.resolve(false);
  }
  return new Promise((resolve) => {
    timers.set(key, setTimeout(async () => { timers.delete(key); setPending(key, false); resolve(await go()); }, secs * 1000));
    setPending(key, true);
  });
}

/** What a waiting button shows instead of its label. */
export function GraceLabel({ graceKey, children }: { graceKey: string; children: ReactNode }) {
  const pending = useGracePending(graceKey);
  return pending ? <><span className="grace-x" aria-hidden="true">✕</span>{t("undo_cancel")}</> : <>{children}</>;
}

/** A button with a time to cancel: while it waits it reads "✕ Cancel" and gets the .grace look (graceLook in app.js). */
export function GraceButton({ graceKey, className, children, ...rest }: ButtonHTMLAttributes<HTMLButtonElement> & { graceKey: string }) {
  const pending = useGracePending(graceKey);
  return <button className={(className || "") + (pending ? " grace" : "")} {...rest}><GraceLabel graceKey={graceKey}>{children}</GraceLabel></button>;
}
