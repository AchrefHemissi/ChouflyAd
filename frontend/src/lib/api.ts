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
