// Calls the API. On failure: shows the server's error as a clear sentence and throws it (err.code).
// Same behaviour as api() in web/js/app.js.
import { errText, t, type ApiError } from "./i18n";
import { toast } from "./toast";

export class ApiFailure extends Error implements ApiError {
  code: string;
  params?: ApiError["params"];
  ref?: string;
  constructor(e: ApiError) {
    super(e.code);
    this.code = e.code;
    this.params = e.params;
    this.ref = e.ref;
  }
}

/** silent: the caller shows the problem itself, so no toast. */
export async function api<T = any>(path: string, opts: RequestInit = {}, silent = false): Promise<T> {
  let r: Response;
  try { r = await fetch(path, opts); } catch (_) {   // offline, server stopped…
    if (!silent) toast(t("err_offline"), true);
    throw new ApiFailure({ code: "offline" });
  }
  if (r.status === 401) { location.href = "/login"; throw new ApiFailure({ code: "not_logged_in" }); }
  if (!r.ok) {
    let e: ApiError = { code: r.status >= 500 ? "unexpected" : "request_failed" };
    try { const b = await r.json(); if (b.detail) e = { code: b.detail, params: b.params, ref: b.ref }; } catch (_) { /* not JSON */ }
    if (!silent) toast(errText(e), true);
    throw new ApiFailure(e);
  }
  return r.json();
}

export const post = <T = any>(path: string) => api<T>(path, { method: "POST" });
export const del = <T = any>(path: string) => api<T>(path, { method: "DELETE" });
export const putJSON = <T = any>(path: string, body: unknown) =>
  api<T>(path, { method: "PUT", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
export const postJSON = <T = any>(path: string, body: unknown) =>
  api<T>(path, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });

/** A POST whose answer comes in pieces, one JSON line each ({"t": "text"|"done"|"error", ...}): onLine gets each
 *  "text" line as it arrives; the "done" line is returned, an "error" line is thrown (and shown) like api() does. */
export async function postStream<T = any>(path: string, body: unknown, onLine: (line: any) => void): Promise<T> {
  let r: Response;
  try { r = await fetch(path, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) }); }
  catch (_) { toast(t("err_offline"), true); throw new ApiFailure({ code: "offline" }); }
  if (r.status === 401) { location.href = "/login"; throw new ApiFailure({ code: "not_logged_in" }); }
  const fail = (e: ApiError): never => { toast(errText(e), true); throw new ApiFailure(e); };
  if (!r.ok || !r.body) {
    let e: ApiError = { code: r.status >= 500 ? "unexpected" : "request_failed" };
    try { const b = await r.json(); if (b.detail) e = { code: b.detail, params: b.params, ref: b.ref }; } catch (_) { /* not JSON */ }
    return fail(e);
  }
  const reader = r.body.getReader(), dec = new TextDecoder();
  let buf = "";
  for (;;) {
    const { value, done } = await reader.read().catch(() => fail({ code: "offline" }));
    buf += dec.decode(value || new Uint8Array(), { stream: !done });
    let k: number;
    while ((k = buf.indexOf("\n")) >= 0) {
      const raw = buf.slice(0, k).trim();
      buf = buf.slice(k + 1);
      if (!raw) continue;
      const line = JSON.parse(raw);
      if (line.t === "done") return line as T;
      if (line.t === "error") return fail({ code: line.detail, params: line.params });
      onLine(line);
    }
    if (done) return fail({ code: "try_again" });
  }
}

/** A media file of an ad: /files/<ad>/<path>, or "" when there is none. */
export const fileOf = (pid: string, rel?: string | null) => (rel ? `/files/${pid}/${rel}` : "");

/** Runs fn and ignores its error (the error was already shown as a toast). */
export const quiet = <A extends unknown[]>(fn: (...a: A) => Promise<unknown>) =>
  (...a: A) => { fn(...a).catch(() => {}); };

/** Small wrapper around localStorage that never throws (private mode, blocked storage). */
export const store = {
  get: (k: string): string | null => { try { return localStorage.getItem(k); } catch (_) { return null; } },
  set: (k: string, v: string) => { try { localStorage.setItem(k, v); } catch (_) { /* blocked */ } },
};
