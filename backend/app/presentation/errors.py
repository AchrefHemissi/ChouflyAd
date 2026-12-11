"""How errors leave the server: always the same small JSON, never a traceback or a provider's message.

    {"detail": "file_too_large", "params": {"mb": 15}, "ref": null}

`detail` is a code the UI translates (frontend/src/lib/texts.ts, keys "err_<code>"). `ref` is set when the
failure is worth investigating (server errors, provider failures): the same id is in the log line.
"""
import logging
import re
import time
import uuid

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from ..infrastructure import logs
from ..services import accounts
from ..services.errors import AppError, for_client, viewer_admin

log = logging.getLogger("choufly.http")
_CODE = re.compile(r"^[a-z][a-z0-9_]{1,40}$")
_RID = re.compile(r"^[A-Za-z0-9-]{8,64}$")

# HTTP status for each code. Anything not listed is a 400 (the request can't be done as asked).
STATUS = {
    "not_logged_in": 401, "bad_credentials": 401,
    "bad_password": 403, "voice_consent_required": 403, "person_consent_required": 403, "forbidden": 403,
    "not_found": 404, "method_not_allowed": 405,
    "email_taken": 409, "ads_busy": 409, "ad_busy": 409, "already_running": 409,
    "file_too_large": 413,
    "not_enough_credits": 402,
    "hd_paid_only": 403,
    "too_many_attempts": 429, "rate_limited": 429,
    "unexpected": 500,
    "missing_key": 503, "ffmpeg_missing": 503,
}
_BY_HTTP_STATUS = {401: "not_logged_in", 403: "forbidden", 404: "not_found", 405: "method_not_allowed", 413: "file_too_large"}


def status_for(code: str) -> int:
    if code in STATUS:
        return STATUS[code]
    if code.startswith("provider_") or code == "voice_not_found":
        return 502
    return 400


def retry_after(exc: AppError) -> dict | None:
    """A refusal that says how long to wait (the rate limits: `wait`, in seconds) tells the browser too."""
    wait = exc.params.get("wait")
    return {"Retry-After": str(int(wait))} if isinstance(wait, (int, float)) and wait > 0 else None


def error_response(status: int, code: str, params: dict | None = None, ref: str | None = None, headers=None) -> JSONResponse:
    return JSONResponse({"detail": code, "params": params or {}, "ref": ref}, status_code=status, headers=headers)


def install(app: FastAPI) -> None:
    @app.middleware("http")
    async def request_context(request: Request, call_next):
        """Request id + user on every log line, one access log line per request, and a clean 500 on crashes."""
        rid = request.headers.get("x-request-id", "")
        rid = rid if _RID.match(rid) else uuid.uuid4().hex[:12]
        uid = (request.scope.get("session") or {}).get("uid")
        admin = bool(uid) and bool((accounts.get(uid) or {}).get("is_admin"))
        tokens = (logs.request_id.set(rid), logs.user_id.set(str(uid) if uid else "-"), viewer_admin.set(admin))
        t0 = time.monotonic()
        try:
            try:
                response = await call_next(request)
            except Exception:  # noqa: BLE001  (a bug somewhere below: log it all, show nothing)
                log.exception("unhandled error method=%s path=%s ref=%s", request.method, request.url.path, rid)
                response = error_response(500, "try_again")      # the ref and the trace stay in the logs
            ms = (time.monotonic() - t0) * 1000
            path = request.url.path
            quiet = path.startswith("/files/") or path == "/healthz" or \
                (request.method == "GET" and response.status_code < 400)   # the UI polls; keep INFO readable
            level = logging.WARNING if response.status_code >= 500 else logging.DEBUG if quiet else logging.INFO
            log.log(level, "request method=%s path=%s status=%d ms=%.0f", request.method, path, response.status_code, ms)
            response.headers["X-Request-ID"] = rid
            return response
        finally:
            logs.request_id.reset(tokens[0])
            logs.user_id.reset(tokens[1])
            viewer_admin.reset(tokens[2])

    @app.exception_handler(AppError)
    async def app_error(_: Request, exc: AppError):
        status = status_for(exc.code)
        ref = exc.ref or (logs.request_id.get() if status >= 500 else None)
        log.log(logging.WARNING if status >= 500 else logging.INFO,
                "request refused code=%s status=%d params=%s ref=%s", exc.code, status, exc.params, ref)
        shown = for_client({"code": exc.code, "params": exc.params, "ref": ref})
        return error_response(status, shown["code"], shown.get("params"), shown.get("ref"), headers=retry_after(exc))

    @app.exception_handler(StarletteHTTPException)
    async def http_error(_: Request, exc: StarletteHTTPException):
        detail = exc.detail if isinstance(exc.detail, str) and _CODE.match(exc.detail) else \
            _BY_HTTP_STATUS.get(exc.status_code, "request_failed")
        return error_response(exc.status_code, detail, headers=getattr(exc, "headers", None))

    @app.exception_handler(RequestValidationError)
    async def validation_error(_: Request, exc: RequestValidationError):
        # Our validators raise short codes ("bad_email", "weak_password"); anything else is "invalid_input".
        errors = exc.errors()
        msg = str(errors[0].get("msg", "")).removeprefix("Value error, ") if errors else ""
        code = msg if _CODE.match(msg) else "invalid_input"
        log.info("request invalid code=%s fields=%s", code, [".".join(map(str, e.get("loc", ()))) for e in errors[:5]])
        return error_response(422, code)
