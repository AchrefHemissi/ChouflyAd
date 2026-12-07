import { errText, type ApiError } from "../lib/i18n";

// Not failures: something changed and the person may want to redo a part. Shown as a note, not in red.
const NOTICES = new Set(["text_changed", "voice_changed", "image_changed"]);

/** An error (or notice) saved on a part of the ad, as one calm line under it. */
export function ErrLine({ err }: { err: unknown }) {
  if (!err) return null;
  const e = err as ApiError | string;
  const notice = NOTICES.has(typeof e === "string" ? e : e.code);
  return <div className={notice ? "err notice" : "err"} role={notice ? "status" : "alert"}>{errText(e)}</div>;
}
