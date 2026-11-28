"""Logging for the whole app: one format, a request id on every line, console + rotating file.

    2026-11-28 15:02:11 WARNING choufly.jobs [req=- user=-] job failed job=actor ad=… code=provider_quota ref=3f9a1c2e

LOG_FORMAT=json writes one JSON object per line instead (for Loki, Datadog, CloudWatch…).
Logs never contain passwords, API keys, cookies or request bodies: only ids, codes and timings.
"""
import contextvars
import json
import logging
import logging.handlers
import sys
import time
from pathlib import Path

from . import config

# Set for the length of one HTTP request (see the middleware in main.py).
request_id: contextvars.ContextVar[str] = contextvars.ContextVar("request_id", default="-")
user_id: contextvars.ContextVar[str] = contextvars.ContextVar("user_id", default="-")

_configured = False


class _Context(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:
        record.request_id = request_id.get()
        record.user_id = user_id.get()
        return True


class _Json(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        out = {
            "ts": time.strftime("%Y-%m-%dT%H:%M:%S", time.gmtime(record.created)) + f".{int(record.msecs):03d}Z",
            "level": record.levelname,
            "logger": record.name,
            "msg": record.getMessage(),
            "request_id": getattr(record, "request_id", "-"),
            "user_id": getattr(record, "user_id", "-"),
        }
        if record.exc_info:
            out["exc"] = self.formatException(record.exc_info)
        return json.dumps(out, ensure_ascii=False)


def setup() -> None:
    """Configures the root logger once. Safe to call more than once."""
    global _configured
    if _configured:
        return
    _configured = True

    if config.LOG_FORMAT == "json":
        fmt: logging.Formatter = _Json()
    else:
        fmt = logging.Formatter("%(asctime)s %(levelname)-7s %(name)s [req=%(request_id)s user=%(user_id)s] %(message)s",
                                "%Y-%m-%d %H:%M:%S")
    handlers: list[logging.Handler] = [logging.StreamHandler(sys.stdout)]
    if config.LOG_FILE:
        path = Path(config.LOG_FILE)
        path.parent.mkdir(parents=True, exist_ok=True)
        handlers.append(logging.handlers.RotatingFileHandler(path, maxBytes=5 * 1024 * 1024, backupCount=5, encoding="utf-8"))

    root = logging.getLogger()
    root.handlers.clear()
    root.setLevel(getattr(logging, config.LOG_LEVEL, logging.INFO))
    for h in handlers:
        h.setFormatter(fmt)
        h.addFilter(_Context())
        root.addHandler(h)

    # Our request middleware writes the access log (with user and timing); uvicorn's would duplicate it.
    logging.getLogger("uvicorn.access").disabled = True
    for name in ("uvicorn", "uvicorn.error"):
        logging.getLogger(name).handlers.clear()
        logging.getLogger(name).propagate = True
    for name in ("httpx", "httpcore", "urllib3", "PIL", "multipart"):
        logging.getLogger(name).setLevel(logging.WARNING)
