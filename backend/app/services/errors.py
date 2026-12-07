"""Errors the person can understand and act on.

Every failure the app reports is an AppError: a short code (the UI translates it) and a few
params ({"n": 2}). The technical detail (a provider's response, a traceback) goes to the logs,
never to the person. When a failure needs investigating, it carries a `ref`: the same short id
is shown in the UI and written in the log line, so "Réf. 3f9a1c2e" finds the exact traceback.
"""
import contextvars
import logging
import threading
import time
import uuid
from collections import deque

log = logging.getLogger("choufly.errors")

# Problems with OUR setup or OUR suppliers: the person can do nothing about them, and must not see
# them (nor which suppliers we use). They see one calm message; admins and the logs see the real code.
INTERNAL = {"provider_quota", "provider_auth", "missing_key", "provider_error", "provider_unavailable",
            "provider_busy", "ffmpeg_missing", "unexpected"}
FOR_CLIENT = {**{c: "service_busy" for c in INTERNAL - {"unexpected"}}, "provider_rejected": "request_refused"}
# The ones that need someone to act now (top up, fix a key or a setting): shown in red on /admin.
ALERTS = {"provider_quota", "provider_auth", "missing_key", "ffmpeg_missing"}

# True while answering a request from an admin (set by presentation/errors.py).
viewer_admin: contextvars.ContextVar[bool] = contextvars.ContextVar("viewer_admin", default=False)

# How the services are named in messages shown to the person.
SERVICES = {"fal": "fal.ai", "byteplus": "BytePlus", "elevenlabs": "ElevenLabs", "openrouter": "OpenRouter", "anthropic": "Claude", "ffmpeg": "FFmpeg"}


class AppError(Exception):
    """An expected failure, with a code the UI knows how to explain."""

    def __init__(self, code: str, ref: str | None = None, **params):
        super().__init__(code)
        self.code = code
        self.params = params
        self.ref = ref

    def as_status(self) -> dict:
        """The form stored in an ad's state (the `err` fields) and sent to the UI."""
        out = {"code": self.code, "params": self.params}
        if self.ref:
            out["ref"] = self.ref
        return out


def new_ref() -> str:
    return uuid.uuid4().hex[:8]


def status(code: str, **params) -> dict:
    """An `err` value for an ad's state, for notices that are not exceptions ("voice changed")."""
    return {"code": code, "params": params}


def _http_status(exc: BaseException | None) -> int | None:
    """The HTTP status hidden in a client library's exception, if any (requests, fal_client, anthropic)."""
    for obj in (exc, getattr(exc, "response", None)):
        code = getattr(obj, "status_code", None) or getattr(obj, "status", None)
        if isinstance(code, int):
            return code
    return None


_QUOTA = ("exhausted balance", "insufficient balance", "insufficient credit", "insufficient funds", "not enough credit",
          "out of credits", "quota exceeded", "exceeded your quota", "quota_exceeded", "user is locked",
          "top up your balance", "payment required")
_AUTH = ("invalid api key", "invalid_api_key", "unauthorized", "authentication failed", "invalid key",
         "missing_permissions", "permission denied")
_REFUSED = ("content policy", "content_policy", "nsfw", "safety filter", "safety system", "flagged", "moderation")


def provider_error(service: str, *, status: int | None = None, text: str = "",
                   exc: BaseException | None = None) -> AppError:
    """Turns a failed call to fal.ai / ElevenLabs / Claude into a clean AppError, and logs the raw detail."""
    status = status or _http_status(exc)
    raw = (text or (f"{type(exc).__name__}: {exc}" if exc else ""))[:800]
    low = raw.lower()
    network = exc is not None and type(exc).__name__ in {
        "ConnectionError", "Timeout", "ReadTimeout", "ConnectTimeout", "APIConnectionError",
        "APITimeoutError", "TimeoutError", "ConnectError", "ReadError", "RemoteProtocolError",
        "WriteError", "WriteTimeout", "PoolTimeout", "NetworkError"}

    # Only clear statements count: a stray word ("credit", "insufficient") in another error must not
    # turn it into "no credit left" (that happened: a false alarm).
    if status == 402 or any(p in low for p in _QUOTA):
        code = "provider_quota"
    elif status in (401, 403) or any(p in low for p in _AUTH):
        code = "provider_auth"
    elif status == 429 or "rate limit" in low or "too many requests" in low:
        code = "provider_busy"
    elif status == 404 and "voice_not_found" in low.replace(" ", "_"):
        code = "voice_not_found"
    elif any(p in low for p in _REFUSED):
        code = "provider_rejected"           # the content itself was refused: the person can change it
    elif network or (status is not None and status >= 500) or "overloaded" in low:
        code = "provider_unavailable"
    else:
        code = "provider_error"              # includes 400/422 caused by our own request: our problem

    ref = new_ref()
    log.log(logging.ERROR if code in ALERTS else logging.WARNING,
            "provider call failed service=%s status=%s code=%s ref=%s detail=%r", service, status, code, ref, raw)
    e = AppError(code, ref=ref, service=SERVICES.get(service, service))
    if code in ALERTS:
        raise_alert(e)
    return e


# ---------------------------------------------------------------- what the person sees
def for_client(err, admin: bool | None = None, saved: bool = False):
    """An error as the person may see it. Admins get the real code. For everyone else, a problem on our
    side (a provider down, a bug) says nothing about it: no service, no ref, no details; those stay in the
    logs. Saved with a job (saved=True) it is not sent at all: the step shows as failed, ready to try again.
    Answering a click, it is a plain "try again"."""
    if admin is None:
        admin = viewer_admin.get()
    if not err or admin:
        return err
    if isinstance(err, str):                  # older saved errors were raw text: never show it
        return None if saved else {"code": "try_again", "params": {}}
    code = err.get("code")
    if code in FOR_CLIENT and FOR_CLIENT[code] == "service_busy" or code in ("unexpected", "generic", "service_busy"):
        return None if saved else {"code": "try_again", "params": {}}
    if code in FOR_CLIENT:
        return {"code": FOR_CLIENT[code], "params": {}}
    if code == "voice_not_found":
        return {"code": code, "params": {}}
    return err


# ---------------------------------------------------------------- alerts for admins
_alerts: deque = deque(maxlen=200)
_alerts_lock = threading.Lock()


def raise_alert(e: AppError) -> None:
    """Something only we can fix (no credit at a provider, a refused key, a missing setting)."""
    with _alerts_lock:
        _alerts.append({"at": time.time(), "code": e.code, "service": e.params.get("service", ""),
                        "key": e.params.get("key", ""), "ref": e.ref})


def recent_alerts(hours: float = 24) -> list[dict]:
    since = time.time() - hours * 3600
    with _alerts_lock:
        rows = [a for a in _alerts if a["at"] >= since]
    grouped: dict[tuple, dict] = {}
    for a in rows:
        k = (a["code"], a["service"])
        g = grouped.setdefault(k, {**a, "count": 0})
        g["count"] += 1
        if a["at"] >= g["at"]:
            g.update(at=a["at"], ref=a["ref"])
    return sorted(grouped.values(), key=lambda a: -a["at"])
