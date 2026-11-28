"""Calls to the paid AI services (or local fakes in MOCK_MODE)."""
import shutil
import time
from pathlib import Path

import requests

from ..infrastructure import config
from . import costs, credits, media, projects, prompts
from .errors import AppError, provider_error

TIMEOUT = 600


# ---------------------------------------------------------------- helpers
def _download(url: str, dst: Path) -> Path:
    """Fetches a result file from fal.ai's storage."""
    try:
        with requests.get(url, stream=True, timeout=TIMEOUT) as r:
            if r.status_code != 200:
                raise provider_error("fal", status=r.status_code, text=f"download {r.status_code}: {r.text[:300]}")
            with open(dst, "wb") as f:
                for chunk in r.iter_content(1 << 16):
                    f.write(chunk)
    except requests.RequestException as e:
        raise provider_error("fal", exc=e) from e
    return dst


def _fal_url(pid: str, rel: str) -> str:
    """Upload a project file to fal.ai storage once and reuse the URL."""
    p = projects.load(pid)
    if rel in p["fal_urls"]:
        return p["fal_urls"][rel]
    import fal_client

    try:
        url = fal_client.upload_file(projects.pdir(pid) / rel)
    except Exception as e:  # noqa: BLE001  (any client failure: network, auth, balance)
        raise provider_error("fal", exc=e) from e
    with projects.edit(pid) as p:
        p["fal_urls"][rel] = url
    return url


def _fal(model: str, args: dict) -> tuple[dict, str]:
    """Runs a fal model. Returns (result, fal's request id); the id links our cost line to fal's bill."""
    if not config.FAL_KEY:
        raise AppError("missing_key", service="fal.ai", key="FAL_KEY")
    import fal_client

    try:
        handle = fal_client.submit(model, arguments=args)
        deadline = time.monotonic() + TIMEOUT
        while not isinstance(handle.status(), fal_client.Completed):
            if time.monotonic() > deadline:
                handle.cancel()
                raise provider_error("fal", text=f"timeout after {TIMEOUT}s request={handle.request_id}")
            time.sleep(2)
        return handle.get(), handle.request_id
    except AppError:
        raise
    except Exception as e:  # noqa: BLE001
        raise provider_error("fal", exc=e) from e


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
        return [{"voice_id": "mock", "name": "Mock voice (your own recording)"}]
    try:
        r = requests.get("https://api.elevenlabs.io/v1/voices",
                         headers={"xi-api-key": config.ELEVENLABS_API_KEY}, timeout=60)
    except requests.RequestException as e:
        raise provider_error("elevenlabs", exc=e) from e
    if r.status_code != 200:
        raise provider_error("elevenlabs", status=r.status_code, text=r.text[:300])
    return [{"voice_id": v["voice_id"], "name": v["name"]} for v in r.json().get("voices", [])]


def _elevenlabs_sts(wav: Path, voice_id: str) -> requests.Response:
    with open(wav, "rb") as f:
        return requests.post(
            f"https://api.elevenlabs.io/v1/speech-to-speech/{voice_id}",
            params={"output_format": "mp3_44100_128"},
            headers={"xi-api-key": config.ELEVENLABS_API_KEY},
            files={"audio": ("line.wav", f, "audio/wav")},
            data={"model_id": config.ELEVENLABS_STS_MODEL, "remove_background_noise": "true"},
            timeout=TIMEOUT,
        )


def convert_voice(pid: str, i: int, voice_id: str) -> tuple[str, float]:
    """Your recording -> pro AI voice that keeps your Tunisian accent (speech-to-speech)."""
    d = projects.pdir(pid)
    line = projects.load(pid)["script"]["lines"][i]
    if not line["recording"]:
        raise AppError("record_first", n=i + 1)
    wav = media.to_wav(d / line["recording"], d / "tmp" / f"line{i}.wav")
    # no dead air: the silence before the first word and after the last one makes the ad drag
    # (and every second of it is paid again in the talking clip)
    media.trim_silence(wav, wav)
    out = d / "audio" / f"line{i}_voice.mp3"

    if config.MOCK_MODE:
        media.to_mp3(wav, out)
    else:
        if not config.ELEVENLABS_API_KEY:
            raise AppError("missing_key", service="ElevenLabs", key="ELEVENLABS_API_KEY")
        if voice_id == "mock":  # left over from test mode
            voice_id = ""
        voice_id = voice_id or config.ELEVENLABS_VOICE_ID
        if not voice_id:
            raise AppError("pick_voice")
        try:
            r = _elevenlabs_sts(wav, voice_id)
        except requests.RequestException as e:
            raise provider_error("elevenlabs", exc=e) from e
        if r.status_code != 200:
            raise provider_error("elevenlabs", status=r.status_code, text=r.text[:300])
        out.write_bytes(r.content)
        credits = r.headers.get("character-cost") or r.headers.get("x-character-count")
        sent = media.duration(wav)
        costs.elevenlabs_call(pid, f"voice line {i + 1}", sent, float(credits) if credits else None,
                              r.headers.get("request-id"))
    media.trim_silence(out, out)          # the converted voice can come back with a little silence too
    secs = media.duration(out)
    if config.MOCK_MODE:
        costs.elevenlabs_call(pid, f"voice line {i + 1}", media.duration(wav))
    return str(out.relative_to(d)), secs


# ---------------------------------------------------------------- images
def make_actor(pid: str) -> str:
    p = projects.load(pid)
    d = projects.pdir(pid)
    prompt = prompts.actor_image(p["script"])
    n = len(list((d / "images").glob("actor_*.jpg")))
    out = d / "images" / f"actor_{n}.jpg"
    if config.MOCK_MODE:
        media.placeholder_image(out, "ACTOR (test mode)", (40, 30, 60))
    else:
        res, rid = _fal(config.FAL_IMAGE_MODEL, {"prompt": prompt, **config.FAL_IMAGE_EXTRA})
        imgs = _images(res)
        costs.fal_call(pid, "actor image", config.FAL_IMAGE_MODEL, rid, images=len(imgs))  # charged even if the download fails
        _download(imgs[0]["url"], out)
    if config.MOCK_MODE:
        costs.fal_call(pid, "actor image", config.FAL_IMAGE_MODEL, None, images=1)
    return str(out.relative_to(d))


def make_scene_image(pid: str, j: int) -> str:
    p = projects.load(pid)
    d = projects.pdir(pid)
    scene = p["script"]["scenes"][j]
    n = len(list((d / "images").glob(f"scene{j}_*.jpg")))
    out = d / "images" / f"scene{j}_{n}.jpg"
    if config.MOCK_MODE:
        media.placeholder_image(out, f"SCENE {j + 1} ({scene['type']}, test mode)")
    else:
        refs = []
        if p["actor"]["image"]:
            refs.append(_fal_url(pid, p["actor"]["image"]))
        refs += [_fal_url(pid, ph) for ph in p["photos"][:3]]
        if not refs:
            raise AppError("photos_first")
        place = _place_reference(p, j)       # every scene in the same street as the first one
        if place:
            refs.append(_fal_url(pid, place))
        prompt = prompts.scene_image(scene, has_actor=bool(p["actor"]["image"]), has_place=bool(place))
        res, rid = _fal(config.FAL_EDIT_MODEL, {"prompt": prompt, "image_urls": refs, **config.FAL_EDIT_EXTRA})
        imgs = _images(res)
        costs.fal_call(pid, f"scene {j + 1} image", config.FAL_EDIT_MODEL, rid, images=len(imgs))
        _download(imgs[0]["url"], out)
    if config.MOCK_MODE:
        costs.fal_call(pid, f"scene {j + 1} image", config.FAL_EDIT_MODEL, None, images=1)
    return str(out.relative_to(d))


def _place_reference(p: dict, j: int) -> str:
    """The image that sets the place for scene j: the first talking scene's image (else the first image)
    made before it. Scene 1 itself has none: it sets the place for the others."""
    scenes = p["script"]["scenes"]
    before = [s for s in scenes[:j] if s.get("image")]
    talking = [s for s in before if s["type"] == "talking"]
    pick = (talking or before or [None])[0]
    return pick["image"] if pick else ""


def _position(scenes: list[dict], j: int) -> str:
    talking = [k for k, s in enumerate(scenes) if s["type"] == "talking"]
    if len(talking) > 1 and j == talking[0]:
        return "first"
    if j == talking[-1]:
        return "last"
    return "middle"


# ---------------------------------------------------------------- video clips
def make_scene_clip(pid: str, j: int) -> str:
    p = projects.load(pid)
    d = projects.pdir(pid)
    scene = p["script"]["scenes"][j]
    if not scene["image"]:
        raise AppError("image_first", n=j + 1)
    line = p["script"]["lines"][scene["line"]] if scene["line"] is not None else None
    n = len(list((d / "clips").glob(f"scene{j}_*.mp4")))
    out = d / "clips" / f"scene{j}_{n}.mp4"

    if scene["type"] == "talking":
        if not line or not line["converted"]:
            raise AppError("voice_first", n=(scene["line"] or 0) + 1)
        secs = line["duration"]
        if secs > 29.5:
            raise AppError("line_too_long", n=scene["line"] + 1, max=30)
        rid = None
        if config.MOCK_MODE:
            media.placeholder_clip(d / scene["image"], out, secs, d / line["converted"])
        else:
            res, rid = _fal(config.FAL_LIPSYNC_MODEL, {
                "image_url": _fal_url(pid, scene["image"]),
                "audio_url": _fal_url(pid, line["converted"]),
                "prompt": prompts.acting(scene, _position(p["script"]["scenes"], j)),
                **config.FAL_LIPSYNC_EXTRA,
            })
            try:
                _download(_video_url(res), out)
            except Exception:
                costs.fal_call(pid, f"scene {j + 1} lip sync", config.FAL_LIPSYNC_MODEL, rid, seconds=secs)
                raise
        # fal bills the seconds of video it returned: measure them from the file
        costs.fal_call(pid, f"scene {j + 1} lip sync", config.FAL_LIPSYNC_MODEL, rid, seconds=media.duration(out))
    else:
        gen_secs = credits.broll_seconds(scene, line)   # the same rule sets its price in credits
        rid = None
        if config.MOCK_MODE:
            media.placeholder_clip(d / scene["image"], out, gen_secs)
            costs.fal_call(pid, f"scene {j + 1} b-roll", config.FAL_VIDEO_MODEL, None, seconds=float(gen_secs))
        else:
            prompt = prompts.scene_motion(scene)
            res, rid = _fal(config.FAL_VIDEO_MODEL, {
                "prompt": prompt, "image_url": _fal_url(pid, scene["image"]),
                "duration": str(gen_secs), **config.FAL_VIDEO_EXTRA,
            })
            costs.fal_call(pid, f"scene {j + 1} b-roll", config.FAL_VIDEO_MODEL, rid, seconds=float(gen_secs))
            _download(_video_url(res), out)
    return str(out.relative_to(d))


def copy_into(pid: str, src: Path, sub: str, name: str) -> str:
    d = projects.pdir(pid)
    dst = d / sub / name
    shutil.copyfile(src, dst)
    return str(dst.relative_to(d))
