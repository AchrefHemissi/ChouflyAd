"""Calls to the paid AI services (or local fakes in MOCK_MODE).

A fal result we are billed for is never thrown away: each request's id is saved in the ad as soon as
it is sent, so if we stop waiting (too slow), the download fails or the server restarts, the next
click on the same thing fetches that result instead of paying for a new one.

The fal.ai steps (pictures, clips) are async: they run on the job loop and wait for the providers with `await`
(services/background.py). Reading and saving the ad, and other blocking work, goes to a helper thread
(`await _t(...)`). Never call a provider inside `with projects.edit(...)`: that would hold the ad's lock while
waiting.
"""
import asyncio
import hashlib
import json
import re
import shutil
import time
from pathlib import Path
from urllib.parse import quote

import httpx
import requests

from ..infrastructure import config
from . import background, costs, credits, crew, media, projects, prompts
import logging

from .errors import AppError, new_ref, provider_error

log = logging.getLogger("choufly.generators")

TIMEOUT = 600
KEEP_PENDING = 20 * 3600       # fal keeps results for a day; older ids are not worth asking about
POLL = 2                       # seconds between two "is it done?" questions to a provider

_t = background.to_thread      # blocking work (the ad's state, files, ffmpeg) on a helper thread


# ---------------------------------------------------------------- helpers
async def _download(url: str, dst: Path, tries: int = 3) -> Path:
    """Fetches a result file from fal.ai's storage, trying again on a network hiccup:
    the result is already paid for, so it is worth a few seconds."""
    tmp = dst.with_name(dst.name + ".part")
    for n in range(1, tries + 1):
        try:
            async with background.http().stream("GET", url, timeout=TIMEOUT) as r:
                if r.status_code != 200:
                    await r.aread()
                    if r.status_code < 500 or n == tries:
                        raise provider_error("fal", status=r.status_code, text=f"download {r.status_code}: {r.text[:300]}")
                    raise httpx.HTTPError(f"download {r.status_code}")
                with open(tmp, "wb") as f:              # local disk: each 64 KB write takes microseconds
                    async for chunk in r.aiter_bytes(1 << 16):
                        f.write(chunk)
            tmp.replace(dst)              # never a half-written file under the real name
            return dst
        except httpx.HTTPError as e:
            if n == tries:
                raise provider_error("fal", exc=e) from e
            await asyncio.sleep(2 * n)
    return dst


async def _fal_url(pid: str, rel: str) -> str:
    """Upload a project file to fal.ai storage once and reuse the URL."""
    p = await _t(projects.load, pid)
    if rel in p["fal_urls"]:
        return p["fal_urls"][rel]
    import fal_client

    try:
        url = await fal_client.upload_file_async(projects.pdir(pid) / rel)
    except Exception as e:  # noqa: BLE001  (any client failure: network, auth, balance)
        raise provider_error("fal", exc=e) from e
    await _t(_save_fal_url, pid, rel, url)
    return url


def _save_fal_url(pid: str, rel: str, url: str) -> None:
    with projects.edit(pid) as p:
        p["fal_urls"][rel] = url


def _fingerprint(model: str, args: dict) -> str:
    return hashlib.sha1(json.dumps([model, args], sort_keys=True, default=str).encode()).hexdigest()[:16]


def _pending(pid: str, slot: str) -> dict | None:
    return (projects.load(pid).get("pending") or {}).get(slot)


def _set_pending(pid: str, slot: str, value: dict | None) -> None:
    with projects.edit(pid) as p:
        pend = p.setdefault("pending", {})
        if value is None:
            pend.pop(slot, None)
        else:
            pend[slot] = value


async def _fal(model: str, args: dict, pid: str = "", slot: str = "") -> tuple[dict, str]:
    """Runs a model on the first provider that can (providers/ROUTES: fal unless a route says otherwise).
    Returns (fal-shaped result, task id); the id names its provider and links our cost line to its bill.

    With a slot ("actor", "scene3_clip"…), the task id is saved before waiting. If the same request
    (same model, same inputs) was already sent and not collected, we collect it instead. A provider that
    refuses or fails the task hands it to the next one; one that is only slow keeps it (it is still
    working and will bill us: the next click collects it).

    Each task holds one of its provider's places (`background.limit`) from sending it to collecting it."""
    from . import providers
    fp = _fingerprint(model, args)
    old = await _t(_pending, pid, slot) if slot else None
    if old and old.get("fp") == fp and time.time() - old.get("t", 0) < KEEP_PENDING:
        name, task = providers.split_task(old["rid"])
        prov = providers.get(name)
        pmodel = old.get("pmodel") or model
        try:
            if prov:
                async with background.limit(prov.name):
                    if await prov.status(pmodel, task) != "failed":   # still known there: wait for it / collect it
                        log.info("request resumed provider=%s model=%s request=%s ad=%s slot=%s", name, pmodel, task, pid, slot)
                        return await _wait(prov, pmodel, task), old["rid"]
        except AppError as e:
            if e.code == "provider_slow":
                raise
        except Exception:  # noqa: BLE001  (expired or unknown: send a new one)
            pass
    routes = providers.routes(model)
    if not routes:
        raise AppError("missing_key", service="fal.ai", key="FAL_KEY")
    last = None
    for k, rt in enumerate(routes):
        async with background.limit(rt.provider.name):
            try:
                task = await rt.provider.submit(rt.model, args)
            except AppError as e:
                last = e
                log.warning("provider refused the task provider=%s model=%s code=%s, trying the next one",
                            rt.provider.name, rt.model, e.code)
                continue
            except Exception as e:  # noqa: BLE001
                last = provider_error(rt.provider.name, exc=e)
                continue
            rid = providers.task_id(rt.provider.name, task)
            if slot:
                await _t(_set_pending, pid, slot, {"fp": fp, "rid": rid, "model": model, "pmodel": rt.model,
                                                   "t": time.time(), "costed": False})
            try:
                return await _wait(rt.provider, rt.model, task), rid
            except AppError as e:
                if e.code == "provider_slow" or k == len(routes) - 1:
                    raise
                last = e
                log.warning("provider failed the task provider=%s model=%s code=%s, trying the next one",
                            rt.provider.name, rt.model, e.code)
    raise last


async def _wait(prov, model: str, task: str) -> dict:
    deadline = time.monotonic() + config.FAL_WAIT
    try:
        while True:
            st = await prov.status(model, task)
            if st == "done":
                return await prov.result(model, task)
            if st == "failed":
                raise provider_error(prov.name, text=f"task {task} failed")
            if time.monotonic() > deadline:
                # we stop waiting, the provider does not stop working: the next click collects the result for free
                raise AppError("provider_slow", ref=new_ref())
            await asyncio.sleep(POLL)      # the loop waits for the other jobs meanwhile
    except AppError:
        raise
    except Exception as e:  # noqa: BLE001
        raise provider_error(prov.name, exc=e) from e


def _cost_once(pid: str, slot: str, step: str, model: str, rid: str | None, detail: dict | None = None, **qty) -> None:
    """Records what fal bills us for this request, once, however many times it is collected.
    Blocking (the database, maybe fal's price API): call it with `await _t(_cost_once, ...)`."""
    pend = _pending(pid, slot)
    if pend and pend.get("rid") == rid and pend.get("costed"):
        return
    costs.ai_call(pid, step, model, rid, pmodel=(pend or {}).get("pmodel"), detail=detail, **qty)
    if pend and pend.get("rid") == rid:
        _set_pending(pid, slot, {**pend, "costed": True})


def _collected(pid: str, slot: str) -> None:
    """The result is safely on our disk: nothing left to collect."""
    _set_pending(pid, slot, None)


def _billed(result: dict) -> float | None:
    """The cost fal put in its answer, if any (models billed by tokens, such as Nano Banana 3: "usage": {"cost"})."""
    cost = (result.get("usage") or {}).get("cost") if isinstance(result, dict) else None
    return float(cost) if isinstance(cost, (int, float)) else None


def _images(result: dict) -> list[dict]:
    imgs = result.get("images") or ([result["image"]] if result.get("image") else [])
    if not imgs:
        raise provider_error("fal", text=f"no image in result: {str(result)[:300]}")
    return imgs


def _video_url(result: dict) -> str:
    v = result.get("video")
    if isinstance(v, dict) and v.get("url"):
        return v["url"]
    if isinstance(v, str):
        return v
    raise provider_error("fal", text=f"no video in result: {str(result)[:300]}")


# ---------------------------------------------------------------- voice
def list_voices() -> list[dict]:
    if config.MOCK_MODE or not config.ELEVENLABS_API_KEY:
        return [{"voice_id": "mock", "name": "Mock voice (your own recording)", "about": "test mode", "preview": ""}]
    try:
        r = requests.get("https://api.elevenlabs.io/v1/voices",
                         headers={"xi-api-key": config.ELEVENLABS_API_KEY}, timeout=60)
    except requests.RequestException as e:
        raise provider_error("elevenlabs", exc=e) from e
    if r.status_code != 200:
        raise provider_error("elevenlabs", status=r.status_code, text=r.text[:300])
    return [_voice(v) for v in r.json().get("voices", [])]


def _voice(v: dict) -> dict:
    """What the voice picker shows: name, a few words about it, and ElevenLabs' free sample
    (a public MP3: listening to it costs nothing)."""
    lab = v.get("labels") or {}
    about = " · ".join(x for x in (lab.get("gender"), lab.get("age"), lab.get("accent"),
                                   lab.get("description") or lab.get("descriptive")) if x)
    name = (v.get("name") or "").split(" - ")[0].strip() or v.get("voice_id", "")
    return {"voice_id": v["voice_id"], "name": name, "about": about, "preview": v.get("preview_url") or "",
            # for the Actor step: actors that fit the voice come first, and a warning when they don't
            "gender": (lab.get("gender") or "").lower(), "age": (lab.get("age") or "").lower()}


async def _elevenlabs_sts(wav: Path, voice_id: str) -> httpx.Response:
    audio = await _t(wav.read_bytes)
    async with background.limit("elevenlabs"):
        return await background.http().post(
            f"https://api.elevenlabs.io/v1/speech-to-speech/{quote(voice_id, safe='')}",
            params={"output_format": "mp3_44100_128"},
            headers={"xi-api-key": config.ELEVENLABS_API_KEY},
            files={"audio": ("line.wav", audio, "audio/wav")},
            data={"model_id": config.ELEVENLABS_STS_MODEL, "remove_background_noise": "true"},
            timeout=TIMEOUT,
        )


async def convert_voice(pid: str, sid: str, voice_id: str) -> tuple[str, float]:
    """Scene `sid`'s recording -> pro AI voice that keeps your Tunisian accent (speech-to-speech)."""
    d = projects.pdir(pid)
    p = await _t(projects.load, pid)
    line, i = projects.line_of(p, sid), projects.scene_of(p, sid)["line"]
    if not line["recording"]:
        raise AppError("record_first", n=i + 1)
    out = d / "audio" / f"{sid}_voice.mp3"           # named by the scene's id: never another scene's file

    def prepare() -> Path:
        wav = media.to_wav(d / line["recording"], d / "tmp" / f"{sid}.wav")
        # no dead air: the silence before the first word and after the last one makes the ad drag
        # (and every second of it is paid again in the talking clip), and so do long pauses between words
        media.trim_silence(wav, wav, keep=config.VOICE_EDGE_AIR)
        media.shorten_pauses(wav, wav, config.VOICE_MAX_PAUSE, config.VOICE_PAUSE_KEEP)
        return wav
    wav = await _t(prepare)

    if config.MOCK_MODE:
        await _t(media.to_mp3, wav, out)
    else:
        voice_id = _voice_id(voice_id)
        try:
            r = await _elevenlabs_sts(wav, voice_id)
        except httpx.HTTPError as e:
            raise provider_error("elevenlabs", exc=e) from e
        if r.status_code != 200:
            raise provider_error("elevenlabs", status=r.status_code, text=r.text[:300])

        def keep() -> None:
            out.write_bytes(r.content)
            credits = r.headers.get("character-cost") or r.headers.get("x-character-count")
            sent = media.duration(wav)
            costs.elevenlabs_call(pid, f"voice line {i + 1}", sent, float(credits) if credits else None,
                                  r.headers.get("request-id"))
        await _t(keep)

    def finish() -> float:
        media.trim_silence(out, out, keep=config.VOICE_EDGE_AIR)   # the converted voice can come back with a little silence too
        secs = media.duration(out)
        if config.MOCK_MODE:
            costs.elevenlabs_call(pid, f"voice line {i + 1}", media.duration(wav))
        return secs
    secs = await _t(finish)
    return str(out.relative_to(d)), secs


# ---------------------------------------------------------------- one take for the whole script
def split_points(total: float, pauses: list[tuple[float, float]], texts: list[str]) -> list[float]:
    """Where to cut one recording of the whole script into its lines.

    Each line's share of the recording is guessed from its length in letters; each cut then moves
    to the middle of the nearest pause, so no word is cut and each piece keeps half of the breath
    on each side. Played back to back, the pieces are the original take again."""
    n = len(texts)
    if n <= 1:
        return []
    weights = [max(1, len("".join(t.split()))) for t in texts]
    cuts, used, done = [], set(), 0.0
    for k in range(1, n):
        target = total * sum(weights[:k]) / sum(weights)
        lo = cuts[-1] + 0.4 if cuts else 0.4                     # every piece at least 0.4 s
        hi = total - 0.4 * (n - k)
        best = None
        for idx, (a, b) in enumerate(pauses):
            mid = (a + b) / 2
            if idx in used or not lo <= mid <= hi:
                continue
            # a long pause is a better place to cut than a short one at the same distance
            score = abs(mid - target) - min(b - a, 1.0) * 0.5
            if best is None or score < best[0]:
                best = (score, idx, mid)
        if best and abs(best[2] - target) < max(2.5, total * 0.15):
            used.add(best[1])
            done = best[2]
        else:
            done = min(max(target, lo), hi)                       # no pause near: cut at the estimate
        cuts.append(round(done, 3))
    return cuts


async def convert_take(pid: str, voice_id: str) -> list[tuple[str, str, str, float]]:
    """The whole script recorded in one go -> one AI voice -> one piece per line: (scene id, recording, voice, secs).

    Recording in one take keeps the rhythm and the energy of a real person talking, and the pieces
    join without a gap, so the ad sounds like one continuous video."""
    p = await _t(projects.load, pid)
    d = projects.pdir(pid)
    lines = p["script"]["lines"]
    sids = [projects.sid_of_line(p, i) for i in range(len(lines))]     # each line's scene: where its piece goes
    if not p.get("take"):
        raise AppError("record_first", n=1)

    def prepare() -> Path:
        wav = media.to_wav(d / p["take"], d / "tmp" / "take.wav")
        media.trim_silence(wav, wav, keep=config.VOICE_EDGE_AIR)
        # long pauses shortened too; the cuts between lines still find them (silences() sees pauses from 0.18 s)
        media.shorten_pauses(wav, wav, config.VOICE_MAX_PAUSE, config.VOICE_PAUSE_KEEP)
        return wav
    wav = await _t(prepare)
    voice = d / "audio" / "take_voice.mp3"
    if config.MOCK_MODE:
        def mock():
            media.to_mp3(wav, voice)
            costs.elevenlabs_call(pid, "voice (one take)", media.duration(wav))
        await _t(mock)
    else:
        voice_id = _voice_id(voice_id)
        try:
            r = await _elevenlabs_sts(wav, voice_id)
        except httpx.HTTPError as e:
            raise provider_error("elevenlabs", exc=e) from e
        if r.status_code != 200:
            raise provider_error("elevenlabs", status=r.status_code, text=r.text[:300])

        def keep() -> None:
            voice.write_bytes(r.content)
            used = r.headers.get("character-cost") or r.headers.get("x-character-count")
            costs.elevenlabs_call(pid, "voice (one take)", media.duration(wav), float(used) if used else None,
                                  r.headers.get("request-id"))
        await _t(keep)

    def cut() -> list[tuple[str, str, str, float]]:
        media.trim_silence(voice, voice, keep=config.VOICE_EDGE_AIR)
        texts = [l["text"] for l in lines]
        voice_parts = _split(voice, texts, d / "audio", [f"{sid}_voice.mp3" for sid in sids])
        # your own recording is cut the same way, so any single line can later be re-recorded or reconverted alone
        rec_parts = _split(wav, texts, d / "audio", [f"{sid}_rec_take.wav" for sid in sids])
        return [(sid, rec, v, secs) for sid, (rec, _), (v, secs) in zip(sids, rec_parts, voice_parts)]
    return await _t(cut)


def _split(src: Path, texts: list[str], folder: Path, names: list[str]) -> list[tuple[str, float]]:
    total = media.duration(src)
    edges = [0.0, *split_points(total, media.silences(src), texts), total]
    out = []
    for i in range(len(texts)):
        piece = media.cut(src, folder / names[i], edges[i], edges[i + 1])
        out.append((f"{folder.name}/{piece.name}", media.duration(piece)))
    return out


def _voice_id(voice_id: str) -> str:
    if not config.ELEVENLABS_API_KEY:
        raise AppError("missing_key", service="ElevenLabs", key="ELEVENLABS_API_KEY")
    if voice_id == "mock":  # left over from test mode
        voice_id = ""
    voice_id = voice_id or config.ELEVENLABS_VOICE_ID
    if not voice_id or not re.fullmatch(r"[A-Za-z0-9_-]{1,64}", voice_id):   # it goes into the URL path, with our key
        raise AppError("pick_voice")
    return voice_id


# ---------------------------------------------------------------- the sound of the place
AMBIENCE_SECS = 22


async def ambience(pid: str, kind: str) -> Path | None:
    """The loop of background sound for a kind of place, made once and kept for every ad.
    None when there is no sound to add (kind "none") or it could not be made: the video is made without it."""
    kind = kind or "street"
    if kind == "none" or kind not in prompts.AMBIENCE:
        return None
    folder = config.MEDIA_DIR / "ambience"
    out = folder / f"{kind}.mp3"

    def made() -> bool:
        folder.mkdir(parents=True, exist_ok=True)
        return out.is_file() and out.stat().st_size > 1000
    if await _t(made):
        return out
    tmp = out.with_suffix(".part")
    try:
        if config.MOCK_MODE:     # soft noise stands in for the real sound
            await _t(media.run, ["ffmpeg", "-y", "-f", "lavfi", "-i", f"anoisesrc=color=brown:amplitude=0.05:d={AMBIENCE_SECS}",
                                 "-ac", "2", "-f", "mp3", str(tmp)])
        else:
            if not config.ELEVENLABS_API_KEY:
                return None
            loops = config.AMBIENCE_MODEL.endswith("_v2")     # only v2 makes a seamless loop by itself
            async with background.limit("elevenlabs"):
                r = await background.http().post(
                    "https://api.elevenlabs.io/v1/sound-generation",
                    headers={"xi-api-key": config.ELEVENLABS_API_KEY},
                    json={"text": prompts.AMBIENCE[kind], "duration_seconds": AMBIENCE_SECS, "prompt_influence": 0.5,
                          "model_id": config.AMBIENCE_MODEL, **({"loop": True} if loops else {})}, timeout=120)
            if r.status_code >= 400:
                raise provider_error("elevenlabs", status=r.status_code, text=r.text[:500])

            def keep() -> None:
                tmp.write_bytes(r.content)
                if not loops:                                  # v3: the app makes the loop seamless
                    media.make_loop(tmp, tmp)
                used = r.headers.get("character-cost")
                costs.elevenlabs_call(pid, f"ambience {kind}", AMBIENCE_SECS,
                                      credits=float(used) if used and used.replace(".", "").isdigit() else None)
            await _t(keep)
        tmp.replace(out)
        return out
    except Exception:  # noqa: BLE001  (a nice extra: the ad is made without it)
        log.warning("ambience not made kind=%s ad=%s", kind, pid, exc_info=True)
        tmp.unlink(missing_ok=True)
        return None


# ---------------------------------------------------------------- images
def _count(folder: Path, pattern: str) -> int:
    return len(list(folder.glob(pattern)))


async def make_actor(pid: str) -> list[str]:
    """The actor's face: config.ACTOR_IMAGE_OPTIONS faces in one call, the person picks one."""
    p = await _t(projects.load, pid)
    d = projects.pdir(pid)
    prompt = prompts.actor_image(p["script"])
    n = await _t(_count, d / "images", "actor_*.jpg")
    want = config.ACTOR_IMAGE_OPTIONS
    outs = [d / "images" / f"actor_{n + k}.jpg" for k in range(want)]
    if config.MOCK_MODE:
        def mock():
            for k, out in enumerate(outs):
                media.placeholder_image(out, f"ACTOR (test mode) face {k + 1}", (40 + 20 * k, 30, 60))
            costs.fal_call(pid, "actor image", config.FAL_IMAGE_MODEL, None, images=want)
        await _t(mock)
        return [str(o.relative_to(d)) for o in outs]
    res, rid = await _fal(config.FAL_IMAGE_MODEL, {"prompt": prompt, "num_images": want, **config.FAL_IMAGE_EXTRA}, pid, "actor")
    imgs = _images(res)
    await _t(_cost_once, pid, "actor", "actor image", config.FAL_IMAGE_MODEL, rid, images=len(imgs),
             billed=_billed(res))  # billed even if a download fails
    got = []
    for img, out in zip(imgs, outs):
        await _download(img["url"], out)
        got.append(str(out.relative_to(d)))
    await _t(_collected, pid, "actor")
    return got


async def make_place(pid: str) -> list[str]:
    """The place of the ad, empty: config.PLACE_IMAGE_OPTIONS pictures in one call, the person picks one."""
    p = await _t(projects.load, pid)
    d = projects.pdir(pid)
    prompt = prompts.place_image(p.get("script") or {}, (p.get("place") or {}).get("description", ""))
    n = await _t(_count, d / "images", "place_*.jpg")
    want = config.PLACE_IMAGE_OPTIONS
    outs = [d / "images" / f"place_{n + k}.jpg" for k in range(want)]
    if config.MOCK_MODE:
        def mock():
            for k, out in enumerate(outs):
                media.placeholder_image(out, f"PLACE (test mode) option {k + 1}", (30, 50 + 20 * k, 40))
            costs.fal_call(pid, "place image", config.FAL_IMAGE_MODEL, None, images=want)
        await _t(mock)
        return [str(o.relative_to(d)) for o in outs]
    res, rid = await _fal(config.FAL_IMAGE_MODEL, {"prompt": prompt, "num_images": want, **config.FAL_IMAGE_EXTRA}, pid, "place")
    imgs = _images(res)
    await _t(_cost_once, pid, "place", "place image", config.FAL_IMAGE_MODEL, rid, images=len(imgs), billed=_billed(res))
    got = []
    for img, out in zip(imgs, outs):
        await _download(img["url"], out)
        got.append(str(out.relative_to(d)))
    await _t(_collected, pid, "place")
    return got


def actor_photo(pid: str, src: Path) -> str:
    """A person's own photo, made into the ad's picture size (upright, cropped to 9:16, a JPEG)."""
    from PIL import Image, ImageOps
    d = projects.pdir(pid)
    n = _count(d / "images", "actor_*.jpg")
    out = d / "images" / f"actor_{n}.jpg"
    try:
        img = ImageOps.exif_transpose(Image.open(src)).convert("RGB")
    except Exception as e:  # noqa: BLE001
        raise AppError("bad_image") from e
    img = ImageOps.fit(img, (768, 1365), Image.LANCZOS, centering=(0.5, 0.35))   # 9:16, the face kept near the top
    img.save(out, quality=92)
    return str(out.relative_to(d))


async def make_actor_from_photo(pid: str, photo_rel: str) -> str:
    """The same real person, as a clean actor portrait (one picture, paid)."""
    d = projects.pdir(pid)
    n = await _t(_count, d / "images", "actor_*.jpg")
    out = d / "images" / f"actor_{n}.jpg"
    if config.MOCK_MODE:
        def mock():
            shutil.copyfile(d / photo_rel, out)
            costs.fal_call(pid, "actor image", config.FAL_EDIT_MODEL, None, images=1)
        await _t(mock)
        return str(out.relative_to(d))
    res, rid = await _fal(config.FAL_EDIT_MODEL, {"prompt": prompts.actor_from_photo(), "image_urls": [await _fal_url(pid, photo_rel)],
                                            "num_images": 1, **config.FAL_EDIT_EXTRA}, pid, "actor")
    imgs = _images(res)
    await _t(_cost_once, pid, "actor", "actor image", config.FAL_EDIT_MODEL, rid, images=len(imgs), billed=_billed(res))
    await _download(imgs[0]["url"], out)
    await _t(_collected, pid, "actor")
    return str(out.relative_to(d))


async def make_scene_image(pid: str, sid: str) -> list[str]:
    """Scene `sid`'s starting pictures (config.SCENE_IMAGE_OPTIONS of them, in one call): the person picks one.
    Files and the pending fal request are named by the scene's id, so they follow the scene when it moves."""
    p = await _t(projects.load, pid)
    d = projects.pdir(pid)
    j = projects.at(p, sid)
    scene = p["script"]["scenes"][j]
    scenes = p["script"]["scenes"]
    a = credits.anchor(scenes)
    if j != a and not scenes[a].get("image"):
        raise AppError("anchor_first", n=a + 1)       # every scene copies scene 1's place: it comes first
    if credits.shares_anchor(scenes, j):
        return [scenes[a]["image"]]                    # the same picture: free, and identical by design
    n = await _t(_count, d / "images", f"{sid}_*.jpg")
    want = config.SCENE_IMAGE_OPTIONS
    outs = [d / "images" / f"{sid}_{n + k}.jpg" for k in range(want)]
    follow = await _t(_last_frame_before, pid, p, j)   # a product shot after a talking clip: continue from its end
    pls = projects.ad_places(p)
    here = pls[credits.place_of(scene)] if credits.place_of(scene) < len(pls) else (pls[0] if pls else {})
    chosen_place = "" if follow else (here.get("image") or "")      # the place this scene happens in
    # the references follow the scene's layers: its actor's face, its product photos, its place
    face = (scene.get("cast") or {}).get("image") or p["actor"]["image"]     # this scene's actor, else the ad's
    place = follow or chosen_place or _place_reference(p, j)  # else every scene in the same street as the first one
    scenes_in = await crew.scenes_of(pid)
    inputs = next(x for x in scenes_in if x["id"] == sid)
    files = ([face] if face else []) + _product_photos(p, inputs) + ([place] if place else [])
    if not files:
        raise AppError("photos_first")
    en = await crew.direct(pid, sid, scenes_in)
    if face and len(files) > 1 and not prompts.has_person(en):      # nobody in this shot: no face to copy (#88)
        files, face = files[1:], ""
    if ground := prompts.ground(en, follows=bool(follow)):          # the place in words: no picture of it to copy (#90)
        before = follow or (scenes[a].get("image") if j != a and credits.actor_of(scene) == credits.actor_of(scenes[a]) else "")
        filmed = await _t(_only_person, pid, before) if ground == "near" and face and before else ""
        face = "" if filmed else face                               # the face is out of a close shot: the clothes matter
        files = ([face] if face else []) + _product_photos(p, inputs) + ([filmed] if filmed else [])
        prompt = prompts.picture(en, has_actor=bool(face), ground=ground, as_filmed=bool(filmed))
    else:
        prompt = prompts.picture(en, has_actor=bool(face), has_place=bool(place), follows=bool(follow),
                                 in_place=bool(chosen_place) and not follow)
    if wrong := (p.get("checks") or {}).get(scene.get("image") or ""):      # made again after a warning: say what was wrong
        prompt += f" The last picture of this scene had a mistake. Corrected here: {wrong['fix']}"
    used = {"prompt": prompt, "refs": files}                 # kept in the usage log, never in the ad
    if config.MOCK_MODE:
        def mock():
            for k, out in enumerate(outs):
                media.placeholder_image(out, f"SCENE {j + 1} ({scene['type']}, test mode) option {k + 1}"
                                        + (" from the previous video" if follow else ""),
                                        (30 + 25 * k, 30, 38 + 10 * k))
            costs.fal_call(pid, f"scene {j + 1} image", config.FAL_EDIT_MODEL, None, images=want, detail=used)
        await _t(mock)
        return [str(o.relative_to(d)) for o in outs]
    refs = [await _fal_url(pid, f) for f in files]
    slot = f"{sid}:picture"
    res, rid = await _fal(config.FAL_EDIT_MODEL, {"prompt": prompt, "image_urls": refs, "num_images": want,
                                            **config.FAL_EDIT_EXTRA}, pid, slot)
    imgs = _images(res)
    await _t(_cost_once, pid, slot, f"scene {j + 1} image", config.FAL_EDIT_MODEL, rid, images=len(imgs),
             billed=_billed(res), detail=used)
    got = []
    for img, out in zip(imgs, outs):
        await _download(img["url"], out)
        if scene["type"] == "talking":              # a face big enough for the lips (#88)
            try:
                await _t(media.closer_to_face, out, 1080 if credits.quality_of(p) == "hd" else 720,
                         en.get("framing") or "")
            except Exception:  # noqa: BLE001  (the picture is paid and good: kept as it came)
                log.warning("picture not framed on the face ad=%s scene=%s", pid, sid, exc_info=True)
        got.append(str(out.relative_to(d)))
    await _t(_collected, pid, slot)
    return got


async def inspect_pictures(pid: str, sid: str, pictures: list[str]) -> dict[str, dict]:
    """What is wrong in the pictures just made for scene `sid`, next to its product's photos: {picture: verdict}, only
    the wrong ones. A picture shared with the first scene was checked there."""
    p = await _t(projects.load, pid)
    inputs = next(x for x in await crew.scenes_of(pid) if x["id"] == sid)
    new = [x for x in pictures if Path(x).stem.startswith(f"{sid}_")]
    found = await asyncio.gather(*(crew.inspect(pid, _product_photos(p, inputs), x) for x in new))
    return {x: f for x, f in zip(new, found) if f}


def _only_person(pid: str, picture: str) -> str:
    """The person of a picture or a frame, cut out of what is around them: what they wear, without a view to copy. "" if
    no face is found."""
    d = projects.pdir(pid)
    out = d / "images" / f"{Path(picture).stem}_person.jpg"
    try:
        return str(out.relative_to(d)) if out.is_file() or media.person_only(d / picture, out) else ""
    except Exception:  # noqa: BLE001  (the actor's own picture is used instead)
        log.warning("person not cut out ad=%s", pid, exc_info=True)
        return ""


def _last_frame_before(pid: str, p: dict, j: int) -> str:
    """The last frame of the talking clip right before scene j (a product shot), saved as a picture: its
    starting point, so the cut keeps the moment, the light and the pose. "" if there is none."""
    scenes = p["script"]["scenes"]
    if not credits.follows_talking(scenes, j) or not scenes[j - 1].get("clip"):
        return ""
    d = projects.pdir(pid)
    clip = d / scenes[j - 1]["clip"]
    out = d / "images" / f"{scenes[j]['id']}_from_{Path(clip).stem}.jpg"
    if not out.is_file():
        media.run(["ffmpeg", "-y", "-sseof", "-0.12", "-i", str(clip), "-frames:v", "1", "-q:v", "2", str(out)])
    return str(out.relative_to(d))


def _product_photos(p: dict, inputs: dict) -> list[str]:
    """The product photos the scene's Product layer picked, else the first three (older ads pick none)."""
    photos = p.get("photos") or []
    chosen = [photos[i] for i in inputs.get("photos") or [] if isinstance(i, int) and 0 <= i < len(photos)]
    return chosen[:3] or photos[:3]


def _place_reference(p: dict, j: int) -> str:
    """The image that sets the place and the clothes for scene j: the anchor scene's (the first talking
    scene). The anchor itself has none: it sets them for the others."""
    scenes = p["script"]["scenes"]
    a = credits.anchor(scenes)
    return "" if j == a else (scenes[a].get("image") or "")


def _position(scenes: list[dict], j: int) -> str:
    talking = [k for k, s in enumerate(scenes) if s["type"] == "talking"]
    if len(talking) > 1 and j == talking[0]:
        return "first"
    if j == talking[-1]:
        return "last"
    return "middle"


# ---------------------------------------------------------------- video clips
async def _two_ends(pid: str, en: dict, picture: str) -> tuple[str, str] | None:
    """The first and the last image of a product shot that glides (#100): pieces of its own picture, already checked, so
    the camera ends exactly where we want and nothing is invented on the way. None: an ordinary shot."""
    if en.get("move") not in crew.GLIDES or not (spot := await crew.find_detail(pid, picture, en.get("detail") or {})):
        return None
    d, stem = projects.pdir(pid), Path(picture).stem
    (bx, by), (ex, ey) = spot["begin"], spot["end"]

    async def cut(name: str, x: float, y: float) -> str:
        rel = f"images/cut_{stem}_{name}_{round(x * 1000)}_{round(y * 1000)}.jpg"      # the same place, the same file
        if not (d / rel).is_file():
            await _t(media.close_up, d / picture, d / rel, x, y)
        return rel
    if en["move"] == "follow" and abs(bx - ex) + abs(by - ey) > 0.12:                  # shorter: nothing to follow
        return await cut("begin", bx, by), await cut("end", ex, ey)
    close = await cut("middle", (bx + ex) / 2, (by + ey) / 2)
    return (picture, close) if en["move"] == "approach" else (close, picture)


async def _redo_lips(pid: str, sid: str, j: int, filmed: str, clip: Path, voice: str) -> None:
    """The talking clip with its lips redrawn on the seller's voice (#95), in place of the one on disk. `filmed`: its
    address at the provider, the same when it is collected again, so this step isn't paid twice either. The clip is
    already paid and usable: if this fails, it stays as it was filmed."""
    if not config.FAL_LIPS_MODEL:
        return
    slot, new = f"{sid}:lips", clip.with_suffix(".lips")
    try:
        res, rid = await _fal(config.FAL_LIPS_MODEL, {"video_url": filmed, "audio_url": await _fal_url(pid, voice),
                                                      "sync_mode": "cut_off"}, pid, slot)
        await _download(_video_url(res), new)
        secs = await _t(media.duration, new)
        await _t(_cost_once, pid, slot, f"scene {j + 1} lips", config.FAL_LIPS_MODEL, rid, seconds=secs)
        if secs < 0.5:
            raise ValueError("the clip came back empty")
        await _t(new.replace, clip)
        await _t(_collected, pid, slot)
    except AppError as e:
        if e.code == "provider_slow":               # still being made: the next click collects it
            raise
        log.warning("lips not redone, the clip stays as filmed ad=%s scene=%s code=%s", pid, sid, e.code)
    except Exception:  # noqa: BLE001
        log.warning("lips not redone, the clip stays as filmed ad=%s scene=%s", pid, sid, exc_info=True)
    finally:
        new.unlink(missing_ok=True)


async def make_scene_clip(pid: str, sid: str) -> str:
    p = await _t(projects.load, pid)
    d = projects.pdir(pid)
    j = projects.at(p, sid)
    tier = config.tier(credits.quality_of(p))      # HD or Standard (Standard on the free trial): which models make the clip
    lip_min = tier["lipsync_min"]
    scene = p["script"]["scenes"][j]
    if not scene["image"]:
        raise AppError("image_first", n=j + 1)
    line = p["script"]["lines"][scene["line"]] if scene["line"] is not None else None
    n = await _t(_count, d / "clips", f"{sid}_*.mp4")
    out = d / "clips" / f"{sid}_{n}.mp4"

    en = await crew.direct(pid, sid, await crew.scenes_of(pid))
    if scene["type"] == "talking":
        if not line or not line["converted"]:
            raise AppError("voice_first", n=(scene["line"] or 0) + 1)
        secs = line["duration"]
        if secs > 29.5:
            raise AppError("line_too_long", n=scene["line"] + 1, max=30)
        rid = None
        used = {"prompt": prompts.talking_video(en, config.lipsync_room(tier["lipsync"])), "refs": [scene["image"], line["converted"]]}
        if config.MOCK_MODE:
            def mock():
                media.placeholder_clip(d / scene["image"], out, secs, d / line["converted"])
                costs.fal_call(pid, f"scene {j + 1} lip sync", tier["lipsync"], None, seconds=media.duration(out),
                               detail=used)
            await _t(mock)
        else:
            slot = f"{sid}:video"
            voice = line["converted"]
            if secs < lip_min:     # too short for the model: send it with silence after it
                padded = d / "audio" / f"{Path(voice).stem}_min{lip_min:g}.mp3"
                await _t(media.run, ["ffmpeg", "-y", "-i", str(d / voice), "-af",
                                     f"apad=whole_dur={lip_min + 0.05:.2f}", "-ac", "1", "-b:a", "192k", str(padded)])
                voice = str(padded.relative_to(d))
            res, rid = await _fal(tier["lipsync"], {
                "image_url": await _fal_url(pid, scene["image"]),
                "audio_url": await _fal_url(pid, voice),
                config.lipsync_prompt(tier["lipsync"]): used["prompt"],
                **tier["lipsync_extra"],
            }, pid, slot)
            try:
                await _download(_video_url(res), out)
            except Exception:
                await _t(_cost_once, pid, slot, f"scene {j + 1} lip sync", tier["lipsync"], rid, seconds=secs, detail=used)
                raise
            # fal bills the seconds of video it returned: measure them from the file
            got = await _t(media.duration, out)
            await _t(_cost_once, pid, slot, f"scene {j + 1} lip sync", tier["lipsync"], rid, seconds=got, detail=used)
            await _redo_lips(pid, sid, j, _video_url(res), out, line["converted"])
            await _t(_collected, pid, slot)     # only now: stopped before, the clip is fetched again, not paid again
    else:
        gen_secs = credits.broll_seconds(scene, line)   # the same rule sets its price in credits
        rid = None
        prompt = prompts.product_video(en)
        used = {"prompt": prompt, "refs": [scene["image"]]}
        if config.MOCK_MODE:
            def mock():
                media.placeholder_clip(d / scene["image"], out, gen_secs)
                costs.fal_call(pid, f"scene {j + 1} b-roll", tier["video"], None, seconds=float(gen_secs), detail=used)
            await _t(mock)
        else:
            slot = f"{sid}:video"
            first, last = scene["image"], config.last_image(tier["video"])
            ends = None
            if last:
                try:
                    ends = await _two_ends(pid, en, scene["image"])
                except Exception:  # noqa: BLE001  (an ordinary product shot is still a product shot)
                    log.warning("product shot without its glide ad=%s scene=%s", pid, sid, exc_info=True)
            if ends:
                first, prompt = ends[0], prompts.product_glide(en)
                used = {"prompt": prompt, "refs": list(ends)}
            res, rid = await _fal(tier["video"], {
                "prompt": prompt, config.first_image(tier["video"]): await _fal_url(pid, first),
                "duration": str(gen_secs), **config.FAL_VIDEO_EXTRA, **({last: await _fal_url(pid, ends[1])} if ends else {}),
            }, pid, slot)
            await _t(_cost_once, pid, slot, f"scene {j + 1} b-roll", tier["video"], rid, seconds=float(gen_secs),
                     detail=used)
            await _download(_video_url(res), out)
            await _t(_collected, pid, slot)
    return str(out.relative_to(d))


def copy_into(pid: str, src: Path, sub: str, name: str) -> str:
    d = projects.pdir(pid)
    dst = d / sub / name
    shutil.copyfile(src, dst)
    return str(dst.relative_to(d))
