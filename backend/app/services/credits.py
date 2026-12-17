"""Credits: what users buy and spend. One credit is worth about $0.02 of what the providers charge us.

Each paid step sets its credits aside before it starts (hold), keeps them if it succeeds (capture)
and gives them back if it fails (release), so a failure never costs the user anything. A redo the
user asks for is a new step and costs credits again. Packs last 12 months; the ones that expire
first are spent first. Ads made with trial credits get a chouflyAd watermark.
"""
import logging
import math
import time

from ..infrastructure import config
from ..repositories import credits as repo
from ..repositories import projects as ads
from .errors import AppError

log = logging.getLogger("choufly.credits")

DAY = 86400
VALID_DAYS = 365

# Prepaid packs (price in TND, VAT included). The trial is given once, at sign-up.
PACKS = {
    "essai": {"credits": 160, "price_tnd": 0},        # 1 short ad (15 s)
    "starter": {"credits": 480, "price_tnd": 59},     # 2 ads
    "pro": {"credits": 1280, "price_tnd": 129},       # 5 ads
    "agence": {"credits": 3200, "price_tnd": 299},    # 13 ads
}

# The clips by quality: HD (OmniHuman 1.5 $0.16/s) and Standard, 720p (OmniHuman v2 $0.105/s). Product shots are Kling
# Turbo Pro in both, $0.35 per 5 s: only it films from one image to another (#100). A talking clip's lips are then redone by Sync 3, $0.133/s (#95).
# The rule: our provider cost / $0.02, rounded up.
_LIPS = bool(config.FAL_LIPS_MODEL)
CLIP_PRICE = {
    "hd": {"talking_per_sec": 15 if _LIPS else 8, "broll_5": 18, "broll_10": 35},
    "standard": {"talking_per_sec": 12 if _LIPS else 6, "broll_5": 18, "broll_10": 35},
}
# Credits per action, by the same rule. Putting the video together is free.
PRICE = {
    "script": 2,             # Claude writes the script
    "voice_line": 1,         # voice conversion, per started 10 seconds of recording (at least 1)
    "image": config.CREDITS_PER_ACTOR_IMAGE,    # a new actor's face (scene pictures: config.CREDITS_PER_SCENE_IMAGE)
    **CLIP_PRICE["hd"],      # talking clip per second of voice, 5 and 10-second product shots (HD; Standard above)
}
# What an ad uses on the first try, shown as "≈ 2 ads": 25 seconds in Standard (5 lines of 5 s: 3 talking scenes, 2
# product shots) is 233 credits, 278 in HD. A short one of 15 seconds (2 talking scenes, 1 product shot) is 149: what
# the free trial is for.
CREDITS_PER_AD = 235
CREDITS_PER_SHORT_AD = 150


# ---------------------------------------------------------------- prices
def broll_seconds(scene: dict, line: dict | None) -> int:
    """A product shot is made 5 or 10 seconds long, enough to cover its line at normal speed (it is never
    slowed down: that stutters). Up to 5.2 s of voice still fits 5 s: the last frame is held a moment."""
    need = line["duration"] if line and line.get("converted") else scene.get("duration", 3)
    return 10 if need > 5.2 else 5


# The longest recordings we convert: a talking clip takes at most 30 s of voice, and a whole ad in one take
# stays under 2 minutes. Longer files (an uploaded song, a whole podcast) are refused before anything is paid.
MAX_LINE_SECS, MAX_TAKE_SECS = 30, 120


def voice_price(secs: float) -> int:
    """ElevenLabs bills by the minute, so a long recording costs more than a short one."""
    return max(PRICE["voice_line"], math.ceil(max(secs, 0) / 10) * PRICE["voice_line"])


def anchor(scenes: list[dict]) -> int:
    """The scene that sets the place, the light and the clothes for the whole ad: the first talking scene."""
    return next((k for k, s in enumerate(scenes) if s.get("type") == "talking"), 0)


def place_of(scene: dict) -> int:
    """Which of the ad's places a scene happens in (an index; the first one by default)."""
    k = scene.get("place")
    return k if isinstance(k, int) and k >= 0 else 0


def actor_of(scene: dict) -> int | None:
    """Who plays a scene: a library actor picked for this scene only, or None for the ad's actor."""
    return (scene.get("cast") or {}).get("from_actor")


def shares_anchor(scenes: list[dict], j: int) -> bool:
    """A talking scene with no picture of its own, in the same place as the anchor scene, shows the actor
    exactly as there: same pose, place and clothes, so the cuts between talking scenes feel like one take."""
    s = scenes[j]
    a = anchor(scenes)
    return (s.get("type") == "talking" and j != a and not (s.get("image_prompt") or "").strip()
            and place_of(s) == place_of(scenes[a]) and actor_of(s) == actor_of(scenes[a]))


def follows_talking(scenes: list[dict], j: int) -> bool:
    """A product shot right after a talking scene: its picture continues from that scene's last frame."""
    return (config.CHAIN_PRODUCT_SHOTS and 0 < j < len(scenes) and scenes[j].get("type") == "broll"
            and scenes[j - 1].get("type") == "talking" and place_of(scenes[j]) == place_of(scenes[j - 1])
            and actor_of(scenes[j]) == actor_of(scenes[j - 1]))


def waits_for_clip(scenes: list[dict], j: int) -> bool:
    """Its picture is made once the talking clip before it is ready (it starts by itself then)."""
    return follows_talking(scenes, j) and not scenes[j].get("image") and not scenes[j - 1].get("clip")


def image_price(script: dict, j: int) -> int:
    """A scene's starting pictures: one image price each (config.SCENE_IMAGE_OPTIONS of them)."""
    return 0 if shares_anchor(script["scenes"], j) else config.CREDITS_PER_SCENE_IMAGE * config.SCENE_IMAGE_OPTIONS


def clip_price(script: dict, j: int, quality: str | None = None) -> int:
    scene = script["scenes"][j]
    line = script["lines"][scene["line"]] if scene.get("line") is not None else None
    q = quality if quality in CLIP_PRICE else config.QUALITY
    price = CLIP_PRICE[q]
    if scene["type"] == "talking":
        # a line shorter than the model's minimum is billed as the minimum
        secs = max((line or {}).get("duration") or 3, config.tier(q)["lipsync_min"])
        return max(price["talking_per_sec"], math.ceil(secs * price["talking_per_sec"]))
    return price["broll_10"] if broll_seconds(scene, line) == 10 else price["broll_5"]


# ---------------------------------------------------------------- quality allowed
def hd_allowed(user_id: int) -> bool:
    """HD clips need a pack beyond the free trial (bought or given), still valid. Admins always may."""
    from . import accounts
    u = accounts.get(user_id) or {}
    if (u.get("email") or "").lower() in config.ADMIN_EMAILS:
        return True
    now = time.time()
    return any(g["pack"] != "essai" and g["expires_at"] > now for g in repo.grants(user_id))


def quality_of(p: dict) -> str:
    """The quality an ad's clips are really made in: what it asks for, but Standard on the free trial."""
    q = p.get("quality") if p.get("quality") in CLIP_PRICE else config.QUALITY
    return "standard" if q == "hd" and not hd_allowed(p["owner_id"]) else q


# ---------------------------------------------------------------- holding and settling
def hold(pid: str, step: str, n: int) -> dict:
    """Sets n credits aside for one step of an ad. Raises not_enough_credits if the balance is too low."""
    p = ads.get(pid)
    h, have = repo.take(p["owner_id"], pid, step, n, time.time())
    if h is None:
        log.info("not enough credits user=%s ad=%s step=%r need=%d have=%d", p["owner_id"], pid, step, n, have)
        raise AppError("not_enough_credits", need=n, have=have)
    if h["trial"] and not p.get("watermark"):
        with ads.edit(pid) as st:
            st["watermark"] = True        # made with trial credits: the final video gets the chouflyAd mark
    log.info("credits held user=%s ad=%s step=%r credits=%d hold=%s", p["owner_id"], pid, step, n, h["id"])
    return h


def ensure(pid: str, n: int) -> None:
    """Checks the balance before starting several steps at once (all images, all clips)."""
    p = ads.get(pid)
    have = repo.balance(p["owner_id"], time.time())
    if have < n:
        raise AppError("not_enough_credits", need=n, have=have)


def capture(h: dict | None) -> None:
    if h and repo.settle(h["id"], "captured"):
        log.info("credits spent user=%s ad=%s step=%r credits=%d", h["user_id"], h["ad_id"], h["step"], h["credits"])


def release(h: dict | None) -> None:
    if h and repo.settle(h["id"], "released"):
        log.info("credits given back user=%s ad=%s step=%r credits=%d", h["user_id"], h["ad_id"], h["step"], h["credits"])


def refund_unsaved(h: dict | None) -> bool:
    """A step we were paid for but could not save (our side: a bug, the disk, the database): give it back at
    once, up to config.AUTO_REFUNDS_PER_DAY times a day per account. Past that it waits for an admin
    (status unsaved), so a new way to make saving fail can never become free AI work. True if given back."""
    if not h:
        return False
    recent = repo.refunds_since(h["user_id"], time.time() - DAY)
    if recent >= config.AUTO_REFUNDS_PER_DAY:
        repo.mark_unsaved(h["id"])
        log.warning("paid step not saved, refund waits for an admin user=%s ad=%s step=%r credits=%d hold=%s "
                    "(refunds in 24 h: %d)", h["user_id"], h["ad_id"], h["step"], h["credits"], h["id"], recent)
        return False
    if repo.refund(h["id"], time.time() + VALID_DAYS * DAY):
        log.warning("paid step not saved, credits given back user=%s ad=%s step=%r credits=%d hold=%s",
                    h["user_id"], h["ad_id"], h["step"], h["credits"], h["id"])
        return True
    return False


def refund_by_admin(hold_id: int) -> dict:
    """An admin gives back a step that waits for review."""
    rows = [h for h in repo.with_status("unsaved") if h["id"] == hold_id]
    if not rows:
        raise AppError("not_found")
    h = repo.refund(hold_id, time.time() + VALID_DAYS * DAY)
    if not h:
        raise AppError("not_found")
    log.info("credits given back by an admin user=%s ad=%s step=%r credits=%d hold=%s",
             h["user_id"], h["ad_id"], h["step"], h["credits"], h["id"])
    return h


def unsaved_steps(days: int = 30) -> dict:
    """For /admin: paid steps that could not be saved, waiting for review or already given back."""
    since = time.time() - days * DAY
    return {"waiting": repo.with_status("unsaved"), "refunded": repo.with_status("refunded", since)}


def release_open() -> int:
    """At startup: steps that were running when the server stopped never finished, so give their credits back."""
    n = 0
    for h in repo.open_holds():
        if repo.settle(h["id"], "released"):
            n += 1
    return n


# ---------------------------------------------------------------- packs
def give_pack(user_id: int, pack: str, source: str = "admin", note: str = "") -> dict:
    if pack not in PACKS:
        raise AppError("unknown_pack")
    spec = PACKS[pack]
    g = repo.add_grant(user_id, pack, source, spec["credits"], time.time() + VALID_DAYS * DAY,
                       price_tnd=spec["price_tnd"] if source == "purchase" else 0.0, note=note)
    log.info("pack given user=%s pack=%s credits=%d source=%s", user_id, pack, spec["credits"], source)
    return g


def give_trial(user_id: int) -> dict | None:
    if config.TRIAL_CREDITS <= 0:
        return None
    g = repo.add_grant(user_id, "essai", "signup", config.TRIAL_CREDITS, time.time() + VALID_DAYS * DAY)
    log.info("trial given user=%s credits=%d", user_id, config.TRIAL_CREDITS)
    return g


# ---------------------------------------------------------------- reading
def status(user_id: int) -> dict:
    now = time.time()
    bal = repo.balance(user_id, now)
    grants = [{**g, "expired": g["expires_at"] <= now} for g in repo.grants(user_id)]
    return {"balance": bal, "held": repo.held(user_id), "ads_left": bal // CREDITS_PER_AD,
            "short_ad": bal >= CREDITS_PER_SHORT_AD,
            "per_ad": CREDITS_PER_AD, "grants": grants}


def for_ad(pid: str) -> dict:
    """Credits this ad has used, step by step (spent and currently set aside)."""
    rows = [h for h in repo.holds_for_ad(pid) if h["status"] in (*repo.SPENT, "held")]
    return {"spent": sum(h["credits"] for h in rows if h["status"] in repo.SPENT),
            "held": sum(h["credits"] for h in rows if h["status"] == "held"),
            "steps": [{"step": h["step"], "credits": h["credits"], "status": h["status"], "at": h["created_at"]} for h in rows]}


def history(user_id: int) -> list[dict]:
    return repo.holds_for_user(user_id)


def spent_by_user(since: float) -> dict[int, int]:
    return repo.spent_by_user(since)


def usage(user_id: int) -> dict:
    """For Settings › Usage: balance, plan, credits used this month, and per ad."""
    lt = time.localtime()
    month_start = time.mktime((lt.tm_year, lt.tm_mon, 1, 0, 0, 0, 0, 0, -1))
    per_ad = []
    for row in repo.used_by_ad(user_id):
        ad = ads.get(row["ad_id"]) if ads.exists(row["ad_id"]) else None
        per_ad.append({**row, "name": (ad or {}).get("name", ""), "deleted": ad is None})
    return {**status(user_id), "used_month": repo.used_since(user_id, month_start),
            "used_total": sum(r["credits"] for r in per_ad), "per_ad": per_ad}
