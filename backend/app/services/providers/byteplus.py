"""BytePlus Vision AI (ByteDance's own platform): OmniHuman, cheaper than through fal.

The API: POST https://cv.byteplusapi.com/?Action=CVSync2AsyncSubmitTask&Version=2024-06-06 with a JSON body
{"req_key": <model>, ...}, then CVSync2AsyncGetResult with {"req_key", "task_id"} until it is done.
Requests are signed with an access key and secret key (HMAC-SHA256, service "cv").
Keys: BYTEPLUS_ACCESS_KEY and BYTEPLUS_SECRET_KEY (Access Key Management in the BytePlus console, with
OmniHuman enabled on the account). Without them this provider is skipped and fal runs the model.
"""
from __future__ import annotations

import datetime as dt
import hashlib
import hmac
import json
import logging
import os
from urllib.parse import quote

import httpx

from .. import background
from ..errors import provider_error
from . import Provider, register

log = logging.getLogger("choufly.providers.byteplus")

HOST = os.getenv("BYTEPLUS_CV_HOST", "cv.byteplusapi.com")
REGION = os.getenv("BYTEPLUS_REGION", "ap-singapore-1")
SERVICE = "cv"
VERSION = "2024-06-06"

# What each model costs at BytePlus (USD), from its price page; .env can correct it: BYTEPLUS_PRICES={"...": 0.12}
# OmniHuman 2.0: $0.07/s reported in December 2026 (fal: $0.105/s); check it on BytePlus's price page.
PRICES = {"realman_avatar_picture_omni15_cv": (0.12, "second"), "realman_avatar_picture_omni20_cv": (0.07, "second")}
try:
    PRICES.update({k: (float(v), "second") for k, v in json.loads(os.getenv("BYTEPLUS_PRICES") or "{}").items()})
except (ValueError, TypeError):
    log.warning("BYTEPLUS_PRICES is not valid JSON, ignoring it")


def _hmac(key: bytes, msg: str) -> bytes:
    return hmac.new(key, msg.encode(), hashlib.sha256).digest()


def sign(method: str, query: dict, body: bytes, ak: str, sk: str, now: dt.datetime | None = None) -> dict:
    """The headers of a signed BytePlus request (their HMAC-SHA256 scheme)."""
    now = now or dt.datetime.now(dt.timezone.utc)
    x_date = now.strftime("%Y%m%dT%H%M%SZ")
    short = x_date[:8]
    payload = hashlib.sha256(body).hexdigest()
    qs = "&".join(f"{quote(k, safe='-_.~')}={quote(str(v), safe='-_.~')}" for k, v in sorted(query.items()))
    headers = {"content-type": "application/json", "host": HOST, "x-content-sha256": payload, "x-date": x_date}
    signed = ";".join(sorted(headers))
    canonical = "\n".join([method, "/", qs, "".join(f"{k}:{headers[k]}\n" for k in sorted(headers)), signed, payload])
    scope = f"{short}/{REGION}/{SERVICE}/request"
    to_sign = "\n".join(["HMAC-SHA256", x_date, scope, hashlib.sha256(canonical.encode()).hexdigest()])
    key = _hmac(_hmac(_hmac(_hmac(sk.encode(), short), REGION), SERVICE), "request")
    sig = hmac.new(key, to_sign.encode(), hashlib.sha256).hexdigest()
    return {"Content-Type": "application/json", "Host": HOST, "X-Content-Sha256": payload, "X-Date": x_date,
            "Authorization": f"HMAC-SHA256 Credential={ak}/{scope}, SignedHeaders={signed}, Signature={sig}"}


def to_body(model: str, args: dict) -> dict:
    """fal-shaped OmniHuman inputs -> BytePlus's request."""
    body = {"req_key": model, "image_url": args["image_url"], "audio_url": args["audio_url"]}
    if args.get("prompt"):
        body["prompt"] = args["prompt"]
    return body


@register
class BytePlus(Provider):
    name = "byteplus"
    label = "BytePlus"

    def _keys(self) -> tuple[str, str]:
        return os.getenv("BYTEPLUS_ACCESS_KEY", ""), os.getenv("BYTEPLUS_SECRET_KEY", "")

    def available(self) -> bool:
        ak, sk = self._keys()
        return bool(ak and sk)

    async def _call(self, action: str, body: dict) -> dict:
        ak, sk = self._keys()
        query = {"Action": action, "Version": VERSION}
        raw = json.dumps(body, separators=(",", ":")).encode()
        try:
            r = await background.http().post(f"https://{HOST}/", params=query, content=raw,
                                             headers=sign("POST", query, raw, ak, sk), timeout=30)
        except httpx.HTTPError as e:
            raise provider_error("byteplus", exc=e) from e
        try:
            out = r.json()
        except ValueError:
            out = {}
        if r.status_code >= 400 or out.get("code") not in (10000, None):
            raise provider_error("byteplus", status=r.status_code, text=r.text[:800])
        return out.get("data") or {}

    async def submit(self, model: str, args: dict) -> str:
        data = await self._call("CVSync2AsyncSubmitTask", to_body(model, args))
        if not data.get("task_id"):
            raise provider_error("byteplus", text=f"no task id: {data}")
        return data["task_id"]

    async def _get(self, model: str, task: str) -> dict:
        return await self._call("CVSync2AsyncGetResult", {"req_key": model, "task_id": task})

    async def status(self, model: str, task: str) -> str:
        st = ((await self._get(model, task)).get("status") or "").lower()
        return "done" if st == "done" else "failed" if st in ("not_found", "expired", "failed") else "running"

    async def result(self, model: str, task: str) -> dict:
        data = await self._get(model, task)
        url = data.get("video_url") or (data.get("resp_data") and json.loads(data["resp_data"]).get("video_url"))
        if not url:
            raise provider_error("byteplus", text=f"done without a video: {str(data)[:300]}")
        return {"video": {"url": url}}            # the fal shape the app reads

    def price(self, model: str):
        return PRICES.get(model)
