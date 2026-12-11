"""Rate limits: protect the server from floods, password guessing and heavy work sent too often.

Every rule of the backend is in the RULES table below, with its number, and every number can be changed in .env.
They are checked in one place, presentation/ratelimits.py (a middleware that runs before every request), except
the wrong passwords: only the code that checks a password knows it was wrong (services/accounts.py).

Two more layers sit in front of these, with coarser limits that stop a flood before it reaches Python:
    nginx    deploy/nginx/nginx.conf: requests and open connections per address, body size, slow clients
    uvicorn  backend/Dockerfile: at most --limit-concurrency requests at once, beyond that "busy" (503)

"Address" is always the address of the connection the request came in on, never one a visitor wrote in a header:
nginx takes it from the connection (or from Caddy, the only server it trusts) and passes only that on.

A refusal is HTTP 429 with Retry-After, and a message saying how many minutes to wait.
The counts are kept in memory (infrastructure/ratelimit.py): enough for one server and one process.
"""
import logging
import math
import os
import re
from dataclasses import dataclass

from ..infrastructure.ratelimit import counter
from .errors import AppError

log = logging.getLogger("choufly.limits")

MINUTE, HOUR = 60, 3600


@dataclass(frozen=True)
class Rule:
    limit: int          # at most this many in the window (0: the rule is off)
    window: int         # seconds
    per: str            # who is counted
    counts: str         # what is counted


def _n(env: str, default: int) -> int:
    return int(os.getenv(env, str(default)))


# ─────────────────────────────────────────────────────────────────────────────────────────────────────────────────
#  ALL THE RATE LIMITS OF THE BACKEND.   .env name in quotes, default after it.
# ─────────────────────────────────────────────────────────────────────────────────────────────────────────────────
RULES = {
    "requests": Rule(_n("RATE_REQUESTS_PER_MIN", 120), MINUTE, "address",
                     "every request, except the media files (/files/) and /healthz"),
    "auth":     Rule(_n("RATE_AUTH_PER_MIN", 5), MINUTE, "address",
                     "POST /api/auth/login and POST /api/auth/signup"),
    "password": Rule(_n("RATE_WRONG_PASSWORDS", 5), 15 * MINUTE, "address + email on log-in; account on deletion",
                     "wrong passwords"),
    "heavy":    Rule(_n("RATE_HEAVY_PER_HOUR", 20), HOUR, "account",
                     "uploads, putting the video together, the data export: HEAVY_ROUTES below"),
}

# Photos in one upload request (each one is at most 15 MB).
MAX_PHOTOS_PER_UPLOAD = _n("MAX_PHOTOS_PER_UPLOAD", 10)

AUTH_ROUTES = ["POST /api/auth/login", "POST /api/auth/signup"]

# Requests that cost the server a lot: a file is saved, checked and often converted (ffmpeg, Pillow), a video is
# put together, or every file of the account is zipped. {x} is any one part of the path.
# tests/test_limits.py fails if a route that takes a file upload is missing here.
HEAVY_ROUTES = [
    "POST /api/projects",                                   # a new ad, with its photos
    "POST /api/projects/{pid}/photos",
    "POST /api/projects/{pid}/lines/{i}/recording",
    "POST /api/projects/{pid}/take",
    "POST /api/projects/{pid}/actor/photo",
    "POST /api/projects/{pid}/music",
    "POST /api/projects/{pid}/final",                       # putting the video together (ffmpeg)
    "POST /api/brands",                                     # with its logo
    "PUT /api/brands/{brand_id}",
    "POST /api/library/actor/photo",
    "GET /api/account/export",                              # a zip of every file of the account
]
# ─────────────────────────────────────────────────────────────────────────────────────────────────────────────────


def _pattern(routes: list[str]) -> list[tuple[str, re.Pattern]]:
    out = []
    for r in routes:
        method, path = r.split()
        out.append((method, re.compile("^" + re.sub(r"\\\{[^}]+\\\}", "[^/]+", re.escape(path)) + "$")))
    return out


_AUTH = _pattern(AUTH_ROUTES)
_HEAVY = _pattern(HEAVY_ROUTES)


def _matches(routes: list[tuple[str, re.Pattern]], method: str, path: str) -> bool:
    return any(m == method and p.match(path) for m, p in routes)


def is_heavy(method: str, path: str) -> bool:
    return _matches(_HEAVY, method, path)


def _wait_params(wait: int) -> dict:
    return {"wait": wait, "minutes": max(1, math.ceil(wait / 60))}


# ---------------------------------------------------------------- before every request
def request(ip: str, user_id: int | None, method: str, path: str) -> None:
    """Raises AppError("rate_limited") if this request goes over a rule. Counted only if it goes over none of them,
    so a refused request never uses up a place."""
    if path.startswith("/files/") or path == "/healthz":
        return
    checks = [("requests", f"ip:{ip}")]
    if _matches(_AUTH, method, path):
        checks.append(("auth", f"auth:{ip}"))
    if user_id and is_heavy(method, path):
        checks.append(("heavy", f"heavy:{user_id}"))
    checks = [(RULES[name], key) for name, key in checks if RULES[name].limit > 0]
    wait = max((counter.wait(key, rule.limit, rule.window) for rule, key in checks), default=0)
    if wait:
        log.info("rate limited ip=%s user=%s method=%s path=%s wait=%ds", ip, user_id or "-", method, path, wait)
        raise AppError("rate_limited", **_wait_params(wait))
    for rule, key in checks:
        counter.add(key, rule.window)


# ---------------------------------------------------------------- wrong passwords
class PasswordTries:
    """Wrong passwords for one key: `blocked()` before checking the password, then `wrong()` or `right()`."""

    def __init__(self, what: str, key: str):
        self.what, self.key, self.rule = what, key, RULES["password"]

    def blocked(self) -> dict | None:
        """None if a try is allowed now, else the params of the refusal ({"wait", "minutes"})."""
        if self.rule.limit <= 0:
            return None
        wait = counter.wait(self.key, self.rule.limit, self.rule.window)
        if not wait:
            return None
        log.warning("password tries blocked what=%s wait=%ds", self.what, wait)      # no email in the logs
        return _wait_params(wait)

    def wrong(self) -> None:
        counter.add(self.key, self.rule.window)

    def right(self) -> None:
        counter.forget(self.key)


def login_tries(email: str, ip: str) -> PasswordTries:
    """Per address + email: someone guessing from their own address can't lock the owner out from another one."""
    return PasswordTries("login", f"pw:{ip}|{email}")


def delete_account_tries(user_id: int) -> PasswordTries:
    """Deleting the account asks for the password: someone holding a stolen login cookie must not be able to guess it."""
    return PasswordTries("delete account", f"pw-delete:{user_id}")
