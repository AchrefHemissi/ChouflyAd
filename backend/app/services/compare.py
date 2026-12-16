"""Try several lip-sync models on the same scene, to choose one with our own eyes.

Takes the picture and the voice of one talking scene of an ad already made, sends them to each model
at the same time, keeps every clip, and builds one video that shows them side by side with their names
and prices. What fal bills is recorded on the ad like any other step (with fal's request id).
"""
import asyncio
import logging
import math
import shutil
from pathlib import Path

from PIL import Image, ImageDraw

from ..infrastructure import config
from . import background, costs, credits, crew, generators, media, projects, prompts
from .errors import AppError

log = logging.getLogger("choufly.compare")

MIN_SECS, MAX_SECS = 4.0, 8.0      # OmniHuman v2 needs 4 s of audio; 8 s is enough to judge, and cheap


def _omni(scene, acting, resolution=None):
    a = {"prompt": acting}
    if resolution:
        a["resolution"] = resolution
    return a


def infinitalk_frames(secs: float) -> int:
    """InfiniteTalk makes 25 frames a second, in steps of 4 frames (+1), between 41 and 721:
    enough frames to cover the whole voice."""
    k = math.ceil((secs * 25 - 1) / 4)
    return max(41, min(721, 4 * k + 1))


# name shown in the video -> (fal model, extra inputs from (scene, acting direction, seconds of voice),
# price per second used when fal can't tell us). Only models that take OUR picture and OUR voice:
# stock-presenter models can't be used.
MODELS = {
    "OmniHuman v1.5 · 1080p (now)": ("fal-ai/bytedance/omnihuman/v1.5", lambda s, a, t: _omni(s, a, "1080p"), 0.16),
    "OmniHuman v1.5 · 720p": ("fal-ai/bytedance/omnihuman/v1.5", lambda s, a, t: _omni(s, a, "720p"), 0.16),
    "OmniHuman v2": ("bytedance/omnihuman/v2", lambda s, a, t: _omni(s, a), 0.105),
    "HeyGen Avatar 6": ("heygen/avatar-6/image-to-video", lambda s, a, t: {"resolution": "1080p", "motion_prompt": a}, 0.10),
    "Kling Avatar v2 Pro": ("fal-ai/kling-video/ai-avatar/v2/pro", lambda s, a, t: {"prompt": a}, 0.115),
    # films the whole scene from the picture, driven by the voice; whole seconds only. Our direction as it is: its own
    # rewriting of the prompt is off
    "Wan 2.7": ("fal-ai/wan/v2.7/image-to-video", lambda s, a, t: {
        "prompt": a, "resolution": "720p", "duration": max(2, min(15, math.ceil(t))), "enable_prompt_expansion": False}, 0.10),
    # open source (Apache 2.0). On fal it costs more than elsewhere (about $0.03-0.06/s at other hosts):
    # this is only to judge the model; if we keep it, it runs on a cheaper host.
    "InfiniteTalk · 720p (open source)": ("fal-ai/infinitalk", lambda s, a, t: {
        "prompt": a, "resolution": "720p", "num_frames": infinitalk_frames(t), "acceleration": "regular"}, 0.40),
}
# what the same model costs per second at the cheapest host we know of, when it is not fal
ELSEWHERE = {"InfiniteTalk · 720p (open source)": 0.06}


def pick_scene(p: dict, n: int | None) -> int:
    """The talking scene to test: the one asked for (1 = first), else the first talking scene."""
    scenes = p["script"]["scenes"]
    if n is not None:
        j = n - 1
        if not 0 <= j < len(scenes) or scenes[j]["type"] != "talking":
            raise AppError("compare_bad_scene", n=n)
    else:
        j = credits.anchor(scenes)
    if not scenes[j].get("image") or scenes[j].get("line") is None:
        raise AppError("compare_not_ready", n=j + 1)
    if not p["script"]["lines"][scenes[j]["line"]].get("converted"):
        raise AppError("voice_first", n=scenes[j]["line"] + 1)
    return j


def test_audio(p: dict, j: int, out: Path) -> float:
    """The voice to send: the scene's own line, followed by the next lines of the take if it is under
    4 seconds, cut at 8 seconds. Returns its length."""
    d = projects.pdir(p["id"])
    lines = p["script"]["lines"]
    first = p["script"]["scenes"][j]["line"]
    parts, total = [], 0.0
    for line in lines[first:]:
        if not line.get("converted"):
            break
        parts.append(d / line["converted"])
        total += line.get("duration") or media.duration(d / line["converted"])
        if total >= MAX_SECS or (total >= MIN_SECS and len(parts) == 1):
            break
    if total < MIN_SECS:
        raise AppError("compare_too_short", secs=round(total, 1), need=MIN_SECS)
    inputs = sum((["-i", str(x)] for x in parts), [])
    graph = "".join(f"[{k}:a]" for k in range(len(parts))) + f"concat=n={len(parts)}:v=0:a=1[a]"
    media.run(["ffmpeg", "-y", *inputs, "-filter_complex", graph, "-map", "[a]", "-t", f"{MAX_SECS:.2f}",
               "-ac", "1", "-ar", "44100", "-b:a", "192k", str(out)])
    return media.duration(out)


def estimate(secs: float, names: list[str]) -> list[tuple[str, float]]:
    """What each model will cost for `secs` of video, from fal's live prices."""
    out = []
    for name in names:
        model, _, fallback = MODELS[name]
        price, unit, source = costs.fal_price(model)
        if unit != "second" or price <= 0:
            price = fallback
        elif model == "fal-ai/infinitalk" and "720p" in name:
            price *= 2          # fal lists the 480p price; 720p is double
        out.append((name, round(price * secs, 3)))
    return out


async def _direction(pid: str, sid: str) -> str:
    """The very direction the app would send for this scene (the crew's, #90): each model is judged on real work."""
    room = min(config.lipsync_room(m) for m, _, _ in MODELS.values())       # the same words for all
    return prompts.talking_video(await crew.direct(pid, sid, await crew.scenes_of(pid)), room)


def run(pid: str, n: int | None = None, names: list[str] | None = None) -> dict:
    """Runs the comparison. Returns {"folder", "video", "results": [(name, file or None, error or None)]}."""
    if config.MOCK_MODE or not config.FAL_KEY:
        raise AppError("compare_needs_fal")
    names = names or list(MODELS)
    p = projects.load(pid)
    j = pick_scene(p, n)
    d = projects.pdir(pid)
    folder = d / "compare"
    folder.mkdir(exist_ok=True)
    scene = p["script"]["scenes"][j]
    audio_rel = "compare/voice.mp3"
    secs = test_audio(p, j, d / audio_rel)
    acting = background.run(_direction(pid, scene["id"])) if scene.get("id") else prompts.acting(scene, "first")

    async def one(name: str, image_url: str, audio_url: str):
        model, extra, _ = MODELS[name]
        slot = "compare_" + "".join(c for c in name if c.isalnum())[:40]
        try:
            res, rid = await generators._fal(model, {"image_url": image_url, "audio_url": audio_url,
                                                     **extra(scene, acting, secs)}, pid, slot)
            out = folder / f"{slot[8:]}.mp4"
            await generators._download(generators._video_url(res), out)

            def bill():
                costs.fal_call(pid, f"compare {name}", model, rid, seconds=media.duration(out) or secs)
                generators._collected(pid, slot)
            await background.to_thread(bill)
            return name, out, None
        except AppError as e:
            log.warning("compare failed model=%s code=%s params=%s", name, e.code, e.params)
            return name, None, e.code + (f" {e.params}" if e.params else "")
        except Exception as e:  # noqa: BLE001  (one model failing must not stop the others)
            log.exception("compare crashed model=%s", name)
            return name, None, str(e)[:200]

    async def every_model():
        image_url = await generators._fal_url(pid, scene["image"])
        audio_url = await generators._fal_url(pid, audio_rel)
        return list(await asyncio.gather(*(one(name, image_url, audio_url) for name in names)))   # all at once

    results = background.run(every_model())
    prices = dict(estimate(secs, names))
    done = [(name, f) for name, f, _ in results if f]
    video = side_by_side(done, d / audio_rel, folder / "side_by_side.mp4", prices, secs) if done else None
    return {"folder": folder, "video": video, "results": results, "secs": secs}


# ---------------------------------------------------------------- the side-by-side video
TILE_W, TILE_H, LABEL = 432, 768, 118


def _label(name: str, cost: float, secs: float, dst: Path) -> Path:
    img = Image.new("RGB", (TILE_W, LABEL), (24, 21, 19))
    d = ImageDraw.Draw(img)
    size = 26
    while size > 16 and d.textlength(name, font=media.font(size)) > TILE_W - 32:   # long names shrink to fit
        size -= 2
    d.text((16, 12), name, font=media.font(size), fill=(255, 255, 255))
    per_ad = cost / secs * 18 if secs else 0        # ~18 s of talking in a 30-second ad
    d.text((16, 52), f"${cost:.2f} this test · ~${per_ad:.2f} per 30 s ad", font=media.font(20), fill=(249, 205, 168))
    if name in ELSEWHERE:
        d.text((16, 80), f"elsewhere: ~${ELSEWHERE[name] * 18:.2f} per 30 s ad", font=media.font(20), fill=(170, 220, 170))
    img.save(dst)
    return dst


def side_by_side(done: list[tuple[str, Path]], audio: Path, out: Path, prices: dict, secs: float) -> Path:
    """Every result in a grid (3 a row), each with its name and price under it, with the test voice."""
    cols = min(3, len(done))
    rows = math.ceil(len(done) / cols)
    tmp = out.parent
    cmd = ["ffmpeg", "-y"]
    for _, f in done:
        cmd += ["-i", str(f)]
    labels = [_label(name, prices.get(name, 0), secs, tmp / f"label_{k}.png") for k, (name, _) in enumerate(done)]
    for lab in labels:
        cmd += ["-loop", "1", "-i", str(lab)]
    cmd += ["-i", str(audio)]
    n = len(done)
    parts = []
    for k in range(n):
        parts.append(f"[{k}:v]scale={TILE_W}:{TILE_H}:force_original_aspect_ratio=decrease:flags=lanczos,"
                     f"pad={TILE_W}:{TILE_H}:(ow-iw)/2:(oh-ih)/2:color=0x181513,setsar=1,fps=30,"
                     f"tpad=stop_mode=clone:stop_duration=2[t{k}]")
        parts.append(f"[{n + k}:v]scale={TILE_W}:{LABEL},setsar=1,fps=30[l{k}]")     # every label the same height
        parts.append(f"[t{k}][l{k}]vstack=inputs=2[c{k}]")
    for k in range(n, rows * cols):              # empty places in the last row
        parts.append(f"color=c=0x181513:s={TILE_W}x{TILE_H + LABEL}:r=30[c{k}]")
    for r in range(rows):
        row = "".join(f"[c{r * cols + c}]" for c in range(cols))
        parts.append(f"{row}hstack=inputs={cols}[r{r}]" if cols > 1 else f"{row}null[r{r}]")
    parts.append("".join(f"[r{r}]" for r in range(rows)) + (f"vstack=inputs={rows}[v]" if rows > 1 else "null[v]"))
    cmd += ["-filter_complex", ";".join(parts), "-map", "[v]", "-map", f"{2 * n}:a", "-t", f"{secs + 0.2:.2f}",
            "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-b:a", "160k", "-movflags", "+faststart", str(out)]
    media.run(cmd)
    return out


def copy_out(result: dict, dest: Path) -> Path:
    """Copies the comparison folder somewhere easy to open."""
    dest.mkdir(parents=True, exist_ok=True)
    for f in result["folder"].glob("*.mp4"):
        shutil.copy(f, dest / f.name)
    return dest
