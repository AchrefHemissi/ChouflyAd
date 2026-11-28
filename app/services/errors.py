"""Errors the person can understand and act on.

Every failure the app reports is an AppError: a short code (the UI translates it) and a few
params ({"n": 2}). The technical detail (a provider's response, a traceback) goes to the logs,
never to the person. When a failure needs investigating, it carries a `ref`: the same short id
is shown in the UI and written in the log line, so "Réf. 3f9a1c2e" finds the exact traceback.
"""
import logging
import uuid

log = logging.getLogger("choufly.errors")

# How the services are named in messages shown to the person.
SERVICES = {"fal": "fal.ai", "elevenlabs": "ElevenLabs", "anthropic": "Claude", "ffmpeg": "FFmpeg"}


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


def provider_error(service: str, *, status: int | None = None, text: str = "",
                   exc: BaseException | None = None) -> AppError:
    """Turns a failed call to fal.ai / ElevenLabs / Claude into a clean AppError, and logs the raw detail."""
    status = status or _http_status(exc)
    raw = (text or (f"{type(exc).__name__}: {exc}" if exc else ""))[:800]
    low = raw.lower()
    network = exc is not None and type(exc).__name__ in {
        "ConnectionError", "Timeout", "ReadTimeout", "ConnectTimeout", "APIConnectionError",
        "APITimeoutError", "TimeoutError", "ConnectError", "ReadError", "RemoteProtocolError"}

    if status == 402 or any(w in low for w in ("exhausted balance", "insufficient", "quota", "credit", "balance", "user is locked")):
        code = "provider_quota"
    elif status in (401, 403) or "unauthorized" in low or "invalid api key" in low or "authentication" in low:
        code = "provider_auth"
    elif status == 429 or "rate limit" in low or "too many requests" in low:
        code = "provider_busy"
    elif status == 404 and "voice" in low:
        code = "voice_not_found"
    elif status in (400, 422) or "content policy" in low or "nsfw" in low or "safety" in low:
        code = "provider_rejected"
    elif network or (status is not None and status >= 500) or "overloaded" in low:
        code = "provider_unavailable"
    else:
        code = "provider_error"

    ref = new_ref()
    log.warning("provider call failed service=%s status=%s code=%s ref=%s detail=%r",
                service, status, code, ref, raw)
    return AppError(code, ref=ref, service=SERVICES.get(service, service))
