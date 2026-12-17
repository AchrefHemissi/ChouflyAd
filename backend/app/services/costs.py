"""What each AI call cost us, written the moment the call finishes, for the user it was made for.

    cost = units the provider billed × the provider's price per unit

- fal.ai     units: images returned, or seconds of video returned (measured from the file).
             price: fal's own pricing API (cached a few hours), so a price change is picked up by itself.
             Later confirmed against fal's billing record for the same request id (see confirm_fal).
- ElevenLabs units: the credits ElevenLabs reports in its answer (header "character-cost"), else the
             seconds of audio sent. price: its published Voice Changer rate (config).
- Claude     units: the tokens Claude reports in its answer. price: Anthropic's published rate (config).

In test mode nothing is charged: rows are kept with status "test" and the cost the call would have had.
"""
import logging
import threading
import time
from datetime import datetime, timedelta, timezone

import requests

from ..infrastructure import config
from ..repositories import projects as ads
from ..repositories import usage as repo

log = logging.getLogger("choufly.costs")

FAL_API = "https://api.fal.ai/v1"
_prices: dict[str, tuple[float, str, float]] = {}   # endpoint -> (unit price, unit, fetched at)
_lock = threading.Lock()


# ---------------------------------------------------------------- prices
def _unit(name: str) -> str:
    n = (name or "").lower().strip()
    if n.startswith(("image", "megapixel")):
        return "image" if n.startswith("image") else "megapixel"
    if n.startswith(("second", "sec")):
        return "second"
    return n or "request"


def fal_price(endpoint: str) -> tuple[float, str, str]:
    """(price per unit in USD, unit, where the price came from) for a fal model."""
    with _lock:
        hit = _prices.get(endpoint)
        if hit and time.time() - hit[2] < config.FAL_PRICE_TTL:
            return hit[0], hit[1], "fal-api"
    if config.FAL_KEY and not config.MOCK_MODE:
        try:
            r = requests.get(f"{FAL_API}/models/pricing", params={"endpoint_id": endpoint},
                             headers={"Authorization": f"Key {config.FAL_KEY}"}, timeout=10)
            r.raise_for_status()
            row = next(p for p in r.json().get("prices", []) if p.get("endpoint_id") == endpoint)
            price, unit = float(row["unit_price"]), _unit(row.get("unit", ""))
            if unit.startswith("minute"):            # sold by the minute (Sync 3): counted like the other videos
                price, unit = price / 60, "second"
            ours = config.FAL_FALLBACK_PRICES.get(endpoint)
            if unit == "units" and ours:             # fal's own units (HeyGen: 2 a second at 1080p): only the model's
                price, unit = ours                   # page says what a second costs, so our set price is used (#78)
            with _lock:
                old = _prices.get(endpoint)
                _prices[endpoint] = (price, unit, time.time())
            if old and (old[0], old[1]) != (price, unit):
                log.warning("fal price changed endpoint=%s from=%s/%s to=%s/%s", endpoint, old[0], old[1], price, unit)
            return price, unit, "fal-api"
        except Exception as e:  # noqa: BLE001  (fall back to the configured price, and say so in the row)
            log.warning("fal price lookup failed endpoint=%s error=%s", endpoint, e)
    price, unit = config.FAL_FALLBACK_PRICES.get(endpoint, (0.0, "request"))
    return price, unit, "config"


# ---------------------------------------------------------------- recording
def _record(pid: str, step: str, provider: str, model: str, quantity: float, unit: str, unit_price: float,
            request_id: str | None, detail: dict, cost: float | None = None) -> dict:
    p = ads.get(pid)
    cost = round(quantity * unit_price if cost is None else cost, 6)
    test = config.MOCK_MODE
    row = repo.insert(user_id=p["owner_id"], ad_id=pid, ad_name=(p.get("name") or "")[:120], step=step[:60],
                      provider=provider, model=(model or "")[:120], request_id=request_id, quantity=round(quantity, 4),
                      unit=unit, unit_price_usd=unit_price, cost_usd=cost, status="test" if test else "measured",
                      detail=detail)
    log.info("usage recorded ad=%s step=%r provider=%s quantity=%s %s cost_usd=%.4f status=%s request=%s",
             pid, step, provider, row["quantity"], unit, cost, row["status"], request_id)
    return row


def ai_call(pid: str, step: str, model: str, request_id: str | None, *, pmodel: str | None = None,
            images: int = 0, seconds: float = 0.0, billed: float | None = None, detail: dict | None = None) -> dict:
    """A finished model request, billed by the provider that ran it (its name is in the task id).
    `billed`: the cost the provider reported in its answer, when it gives one (fal does for models billed by
    tokens, such as Nano Banana 3): it is recorded as is."""
    from . import providers
    name, task = providers.split_task(request_id)
    if name == "fal":
        return fal_call(pid, step, pmodel or model, request_id, images=images, seconds=seconds, billed=billed,
                        detail=detail)
    prov = providers.get(name)
    price, unit = (prov.price(pmodel or model) if prov else None) or (0.0, "second")
    qty = (images or 1) if unit == "image" else seconds if unit == "second" else 1
    return _record(pid, step, name, pmodel or model, qty, unit, price, task,
                   {"price_source": "config", "images": images, "seconds": round(seconds, 3), **(detail or {})})


def fal_call(pid: str, step: str, endpoint: str, request_id: str | None, *, images: int = 0, seconds: float = 0.0,
             billed: float | None = None, detail: dict | None = None) -> dict:
    """A finished fal request: `images` returned, or `seconds` of video returned. With `billed` (the cost fal put in
    its answer), that cost is recorded: a price "per token" read from fal's price list can't be multiplied by images."""
    if billed is not None and billed >= 0 and not config.MOCK_MODE:
        qty = images or 1
        return _record(pid, step, "fal", endpoint, qty, "image" if images else "request", billed / qty, request_id,
                       {"price_source": "fal-answer", "images": images, "seconds": round(seconds, 3), **(detail or {})},
                       cost=billed)
    price, unit, source = fal_price(endpoint)
    if unit == "image":
        qty = images or 1
    elif unit == "second":
        qty = seconds
    else:                      # billed per request/video: one per call
        qty = 1
    return _record(pid, step, "fal", endpoint, qty, unit, price, request_id,
                   {"price_source": source, "images": images, "seconds": round(seconds, 3), **(detail or {})})


def elevenlabs_call(pid: str, step: str, audio_seconds: float, credits: float | None = None,
                    request_id: str | None = None) -> dict:
    """A finished voice conversion: the credits ElevenLabs reported, else the length of the audio sent."""
    per_min = config.ELEVENLABS_USD_PER_MIN
    detail = {"audio_seconds": round(audio_seconds, 3), "credits": credits}
    if credits:
        unit_price = per_min / config.ELEVENLABS_CREDITS_PER_MIN
        return _record(pid, step, "elevenlabs", config.ELEVENLABS_STS_MODEL, credits, "credit", unit_price,
                       request_id, {**detail, "price_source": "elevenlabs-credits"})
    return _record(pid, step, "elevenlabs", config.ELEVENLABS_STS_MODEL, audio_seconds, "second", per_min / 60,
                   request_id, {**detail, "price_source": "audio-length"})


def llm_call(pid: str, step: str, usage: dict, request_id: str | None = None, model: str | None = None) -> dict:
    """A finished text-AI call (OpenRouter): the cost OpenRouter reports, else the tokens at our set price."""
    tin = usage.get("prompt_tokens", usage.get("input_tokens", 0)) or 0
    tout = usage.get("completion_tokens", usage.get("output_tokens", 0)) or 0
    qty = tin + tout
    cost = usage.get("cost")
    source = "openrouter"
    if not isinstance(cost, (int, float)):
        cost = tin * config.LLM_USD_PER_MTOK_IN / 1e6 + tout * config.LLM_USD_PER_MTOK_OUT / 1e6
        source = "tokens"
    return _record(pid, step, "openrouter", model or config.LLM_MODEL, qty, "token", cost / qty if qty else 0.0,
                   request_id, {"input_tokens": tin, "output_tokens": tout, "price_source": source}, cost=cost)


# ---------------------------------------------------------------- reading
def for_ad(pid: str) -> list[dict]:
    """The ad's cost lines for the person: what we paid (0 in test mode), step by step."""
    out = []
    for r in repo.for_ad(pid):
        paid = 0.0 if r["status"] == "test" else (r["confirmed_cost_usd"] if r["confirmed_cost_usd"] is not None else r["cost_usd"])
        out.append({"step": r["step"], "usd": round(paid, 4), "status": r["status"], "at": r["created_at"]})
    return out


def calls_for_user(user_id: int) -> list[dict]:
    return repo.for_user(user_id)


def to_tnd(usd: float) -> float:
    return round(usd * config.USD_TO_TND_PAID, 3)


def summary(days: int = 30) -> dict:
    """Everything the cost page shows, for the last `days` days."""
    since = time.time() - days * 86400
    from . import credits                       # (credits does not import costs: no cycle)
    users = repo.totals_by_user(since)
    spent = credits.spent_by_user(since)
    for u in users:
        u["cost_tnd"] = to_tnd(u["cost_usd"])
        u["credits_spent"] = spent.get(u["user_id"], 0)
        u["credits_left"] = credits.status(u["user_id"])["balance"] if u["user_id"] else 0
    ads = repo.totals_by_ad(since)
    for a in ads:
        a["cost_tnd"] = to_tnd(a["cost_usd"])
    providers = repo.totals_by_provider(since)
    total = sum(p["cost_usd"] for p in providers)
    from .errors import recent_alerts
    return {"alerts": recent_alerts(24), "days": days, "usd_to_tnd": config.USD_TO_TND, "bank_fee_pct": config.BANK_FEE_PCT,
            "total_usd": round(total, 4), "total_tnd": to_tnd(total),
            "test_usd": round(sum(p["test_usd"] for p in providers), 4),
            "providers": providers, "users": users, "ads": ads, "recent": repo.recent(40)}


# ---------------------------------------------------------------- confirming with fal's own records
def confirm_fal(days: int = 2) -> dict:
    """Matches our fal rows with fal's billing records (same request id) and keeps fal's exact amount."""
    pending = repo.to_confirm("fal", time.time() - days * 86400)
    if not pending or not config.FAL_KEY:
        return {"checked": 0, "confirmed": 0, "differences": []}
    start = (datetime.now(timezone.utc) - timedelta(days=days)).strftime("%Y-%m-%dT%H:%M:%SZ")
    ours = {r["request_id"]: r for r in pending}
    confirmed, diffs, cursor = 0, [], None
    while True:
        params = {"start": start, "limit": 1000}
        if cursor:
            params["cursor"] = cursor
        r = requests.get(f"{FAL_API}/models/billing-events", params=params,
                         headers={"Authorization": f"Key {config.FAL_KEY}"}, timeout=30)
        r.raise_for_status()
        body = r.json()
        for ev in body.get("billing_events", []):
            row = ours.get(ev.get("request_id"))
            if not row:
                continue
            theirs = float(ev.get("cost_total", 0))
            confirmed += repo.confirm(row["request_id"], theirs)
            if abs(theirs - row["cost_usd"]) > 0.005:
                diffs.append({"request_id": row["request_id"], "step": row["step"], "ours": row["cost_usd"], "fal": theirs})
                log.warning("fal cost differs request=%s step=%r ours=%.4f fal=%.4f", row["request_id"], row["step"],
                            row["cost_usd"], theirs)
        cursor = body.get("next_cursor")
        if not cursor:
            break
    log.info("fal costs confirmed checked=%d confirmed=%d differences=%d", len(pending), confirmed, len(diffs))
    return {"checked": len(pending), "confirmed": confirmed, "differences": diffs}


def start_confirming(every_seconds: int = 3600) -> None:
    """While the server runs, confirms fal costs once an hour (live mode with a fal key only)."""
    if config.MOCK_MODE or not config.FAL_KEY:
        return

    def loop():
        while True:
            time.sleep(every_seconds)
            try:
                confirm_fal(days=2)
            except Exception:  # noqa: BLE001  (e.g. the key can't read billing): log it and try again later
                log.exception("fal cost confirmation failed")

    threading.Thread(target=loop, name="confirm-fal-costs", daemon=True).start()
