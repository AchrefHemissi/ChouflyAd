"""Builds the final 9:16 ad: every scene clip + its voice + on-screen text, then music."""
import contextvars
import math
import re
from pathlib import Path

import arabic_reshaper
from bidi.algorithm import get_display
from PIL import Image, ImageDraw, ImageFilter
from PIL import features

from ..infrastructure import config
from . import brands, credits, media, projects
from .errors import AppError

HAS_RAQM = features.check("raqm")  # proper Arabic shaping built into Pillow
# Labels, subtitles, the end card and the mark are designed on a 1080 x 1920 canvas, then scaled to the
# video's size (720 x 1280 by default), so they keep the same look whatever the size.
BASE_W, BASE_H = 1080, 1920


# The size of the ad being built (HD 1080 x 1920, Standard 720 x 1280: config.video_size), set by build().
_size: contextvars.ContextVar[tuple[int, int] | None] = contextvars.ContextVar("video_size", default=None)


def _wh() -> tuple[int, int]:
    return _size.get() or (config.WIDTH, config.HEIGHT)


def _save(img: Image.Image, dst: Path, rgb: bool = False) -> Path:
    if img.size != _wh():
        img = img.resize(_wh(), Image.LANCZOS)
    (img.convert("RGB") if rgb else img).save(dst)
    return dst


def _shape(text: str) -> str:
    if HAS_RAQM or not any("؀" <= ch <= "ۿ" for ch in text):
        return text
    return get_display(arabic_reshaper.reshape(text))


def watermark_png(dst: Path) -> Path:
    """The chouflyAd mark for ads made with trial credits: two eyes and the name, top left, semi-transparent."""
    W, H = BASE_W, BASE_H
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    f = media.font(46)
    x, y, r = 56, 120, 22
    box = d.textbbox((0, 0), "chouflyAd", font=f)
    tw, th = box[2] - box[0], box[3] - box[1]
    d.rounded_rectangle((x - 22, y - 20, x + 4 * r + 20 + tw + 26, y + 2 * r + 20), 40, fill=(20, 18, 16, 120))
    for cx, fill in ((x + r, (255, 255, 255, 220)), (x + 3 * r + 6, (249, 205, 168, 220))):
        d.ellipse((cx - r, y, cx + r, y + 2 * r), fill=fill)
    d.ellipse((x + r - 2, y + r - 10, x + r + 14, y + r + 6), fill=(30, 27, 24, 230))
    px = x + 3 * r + 8
    d.polygon([(px, y + r - 11), (px, y + r + 11), (px + 16, y + r)], fill=(30, 27, 24, 230))
    d.text((x + 4 * r + 26 - box[0], y + r - th // 2 - box[1]), "chouflyAd", font=f, fill=(255, 255, 255, 230))
    return _save(img, dst)


def _is_arabic(t: str) -> bool:
    return any("؀" <= c <= "ۿ" for c in t)


def _fit(d: ImageDraw.ImageDraw, text: str, size: int, max_w: int, min_size: int = 40):
    f = media.font(size)
    kw = {"direction": "rtl"} if HAS_RAQM and _is_arabic(text) else {}
    box = d.textbbox((0, 0), text, font=f, **kw)
    while box[2] - box[0] > max_w and f.size > min_size:
        f = media.font(f.size - 4)
        box = d.textbbox((0, 0), text, font=f, **kw)
    return f, box, kw


def overlay_png(text: str, dst: Path, y_frac: float = 0.10) -> Path:
    """Transparent full-frame PNG with a bold label (a price, "Commandi tawa"); `y_frac` is chosen
    per scene so that it never covers the face (see places())."""
    W, H = BASE_W, BASE_H
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    if text.strip():
        t = _shape(text.strip())
        d = ImageDraw.Draw(img)
        f, box, kw = _fit(d, t, 84, W - 160)
        tw, th = box[2] - box[0], box[3] - box[1]
        x, y = (W - tw) // 2, int(H * y_frac)
        pad = 30
        shadow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        ImageDraw.Draw(shadow).rounded_rectangle(
            (x - pad, y - pad + box[1], x + tw + pad, y + th + pad + box[1]), 26, fill=(0, 0, 0, 165))
        img = Image.alpha_composite(img, shadow.filter(ImageFilter.GaussianBlur(2)))
        d = ImageDraw.Draw(img)
        d.text((x - box[0], y), t, font=f, fill=(255, 255, 255, 255), **kw)
    return _save(img, dst)


# ---------------------------------------------------------------- subtitles
def caption_chunks(text: str, secs: float, max_words: int = 4, max_chars: int = 21) -> list[tuple[str, float, float]]:
    """A line cut into short subtitles, each shown for its share of the line (by its length in letters):
    [(text, start, end), …]. Short pieces read at a glance, as on TikTok and Reels."""
    words = []
    for w in text.split():      # a price stays in one piece: "49 DT", "99 dt"
        if words and re.fullmatch(r"(dt|tnd|dinars?|د\.?ت|دينار)[.,!?]*", w, re.I) and re.fullmatch(r"\d+([.,]\d+)?", words[-1]):
            words[-1] = f"{words[-1]} {w}"
        else:
            words.append(w)
    chunks, cur = [], []
    for w in words:
        ends = w[-1:] in ".!?؟,،:;"
        # a word that ends a phrase may make a subtitle one word longer rather than start a new one
        if cur and (len(cur) >= max_words + (1 if ends else 0) or len(" ".join(cur + [w])) > max_chars + (8 if ends else 0)):
            chunks.append(" ".join(cur))
            cur = []
        cur.append(w)
        if ends and len(cur) >= 2:                      # a pause in the sentence ends a subtitle too
            chunks.append(" ".join(cur))
            cur = []
    if cur:
        chunks.append(" ".join(cur))
    total = sum(len(c) for c in chunks) or 1
    out, t = [], 0.0
    for c in chunks:
        dur = secs * len(c) / total
        out.append((c.strip(" ,،.;:"), round(t, 3), round(t + dur, 3)))   # no trailing comma or full stop
        t += dur
    return [c for c in out if c[0]]


def cue_time(text: str, cue: str, secs: float) -> float:
    """When the word `cue` is said in a line of `secs` seconds (by its place in the letters, like the
    subtitles), so a price label appears on the price. 0 when there is no cue or it isn't in the line."""
    cue = (cue or "").strip().lower()
    at = (text or "").lower().find(cue) if cue else -1
    if at <= 0:
        return 0.0
    return round(min(secs * 0.8, secs * at / max(1, len(text))), 3)


def caption_png(text: str, dst: Path, y_frac: float = 0.70) -> Path:
    """One subtitle: large bold white letters with a dark outline, readable on any picture."""
    W, H = BASE_W, BASE_H
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    t = _shape(text.strip())
    d = ImageDraw.Draw(img)
    f, box, kw = _fit(d, t, 76, W - 120, 64)      # one size for every subtitle; shrinks only if it must
    tw = box[2] - box[0]
    x, y = (W - tw) // 2 - box[0], int(H * y_frac)
    d.text((x, y), t, font=f, fill=(255, 255, 255, 255), stroke_width=max(5, f.size // 11),
           stroke_fill=(15, 13, 12, 235), **kw)
    return _save(img, dst)


# ---------------------------------------------------------------- end card
# how long it lasts: config.END_CARD_SECS


def end_card_png(still: Path, brand: str, cta: str, dst: Path, offer: str = "", logo: Path | None = None) -> Path:
    """The last picture of the ad, blurred and darkened: the brand's logo (else its name), the last offer
    shown (a price) and the call to action."""
    W, H = BASE_W, BASE_H
    base = Image.open(still).convert("RGB").resize((W, H)).filter(ImageFilter.GaussianBlur(28))
    img = Image.alpha_composite(base.convert("RGBA"), Image.new("RGBA", (W, H), (12, 10, 9, 150)))
    d = ImageDraw.Draw(img)
    mark = None
    if logo:
        try:
            mark = Image.open(logo).convert("RGBA")
        except Exception:  # noqa: BLE001  (an unreadable logo: the name is shown instead)
            mark = None
    if mark:
        mark.thumbnail((600, 330), Image.LANCZOS)           # fits above the offer, whatever its shape
        # on a light rounded card, so a dark logo stays readable on the dark picture
        pad = 36
        cw, ch = mark.width + 2 * pad, mark.height + 2 * pad
        cx, cy = (W - cw) // 2, int(H * 0.455) - ch
        d.rounded_rectangle((cx, cy, cx + cw, cy + ch), 34, fill=(255, 255, 255, 235))
        img.alpha_composite(mark, (cx + pad, cy + pad))
        d = ImageDraw.Draw(img)
    elif brand.strip():
        b = _shape(brand.strip())
        f, box, kw = _fit(d, b, 150, W - 160, 70)
        d.text(((W - (box[2] - box[0])) // 2 - box[0], int(H * 0.38)), b, font=f, fill=(255, 255, 255, 255), **kw)
    if offer.strip():
        o = _shape(offer.strip())
        f, box, kw = _fit(d, o, 72, W - 200, 40)
        d.text(((W - (box[2] - box[0])) // 2 - box[0], int(H * 0.48)), o, font=f, fill=(255, 255, 255, 235), **kw)
    if cta.strip():
        c = _shape(cta.strip())
        f, box, kw = _fit(d, c, 64, W - 260, 40)
        tw, th = box[2] - box[0], box[3] - box[1]
        x, y = (W - tw) // 2, int(H * 0.57)
        d.rounded_rectangle((x - 46, y - 30 + box[1], x + tw + 46, y + th + 30 + box[1]), 60, fill=(249, 205, 168, 255))
        d.text((x - box[0], y), c, font=f, fill=(30, 27, 24, 255), **kw)
    return _save(img, dst, rgb=True)


# ---------------------------------------------------------------- one scene
# Every clip is shown as the model made it: no digital zoom or punch-in (that only magnifies a 720p picture
# and blurs it), and no slow-down of product shots (it repeats frames and stutters). A clip a little shorter
# than its line holds its last frame instead.

# Blocks recorded one by one: each is brought to the same loudness, starts and ends with a tiny fade
# (no click) and is followed by a short natural breath, so the joins sound like one recording.
# the breath between two lines: config.VOICE_BLOCK_GAP
VOICE_LUFS = -16.0


# Heights, in fractions of the 9:16 frame. The label (a price) and a subtitle line, and the places they may go.
LABEL_H, CAPTION_H = 0.075, 0.05
CAPTION_Y, CAPTION_LOW = 0.70, 0.78
TOP_SAFE, BOTTOM_SAFE = 0.07, 0.84      # TikTok / Reels draw their own buttons and captions outside this
GAP = 0.015


def framed(band: tuple[float, float] | None, zoom: float | None = None) -> tuple[float, float] | None:
    """The face band as it appears on screen: clips are no longer zoomed, so it is the band itself."""
    return band


def _clear(y: float, h: float, busy: list[tuple[float, float]]) -> bool:
    """True if a band from y to y+h stays inside the safe area and touches none of the busy bands."""
    if y < TOP_SAFE or y + h > BOTTOM_SAFE:
        return False
    return all(y + h + GAP <= a or y >= b + GAP for a, b in busy)


def places(band: tuple[float, float] | None, talking: bool) -> tuple[float, float]:
    """Where the label (a price) and the subtitles go: never on the face, never on each other, never
    under the app's own buttons. Returns (label top, subtitle top), in fractions of the frame height.

    The subtitles keep their line unless the face reaches it. The label then takes the first free
    place among: the top, just under the chin, just above the subtitles."""
    if band is None and talking:
        band = (0.08, 0.32)              # no face found in a talking scene: assume the usual place
    face = [band] if band else []
    caption = next((y for y in (CAPTION_Y, CAPTION_LOW) if _clear(y, CAPTION_H, face)), CAPTION_LOW)
    busy = face + [(caption, caption + CAPTION_H)]
    spots = [0.10]
    if band:
        spots += [band[1] + GAP * 2, band[0] - LABEL_H - GAP * 2]    # under the chin, above the head
    spots += [caption - LABEL_H - GAP * 2]                           # just above the subtitles
    for y in spots:
        if _clear(y, LABEL_H, busy):
            return round(y, 3), caption
    # nowhere free (a face filling the frame): keep it off the subtitles at least, at the top
    return 0.10 if _clear(0.10, LABEL_H, [(caption, caption + CAPTION_H)]) else round(TOP_SAFE, 3), caption


def face_of(d: Path, scene: dict) -> tuple[float, float] | None:
    """Where the face is in the scene's clip: the band saved for the live preview when it is for this clip
    (preview.prepare), so both put the label and the subtitles in the same place; else measured now."""
    saved = scene.get("face") or {}
    if saved.get("of") == scene["clip"]:
        band = saved.get("band")
        return (band[0], band[1]) if band else None
    return media.face_band(d / scene["clip"], d / "tmp")


def _frames(secs: float) -> float:
    """A whole number of frames: picture and voice stay in step through every join."""
    return math.ceil(secs * config.FPS - 1e-6) / config.FPS


def _segment(d: Path, j: int, scene: dict, line: dict | None, framing: float | None = None,
             captions: bool = True) -> Path:
    """One scene: its clip as the model made it, its voice, its price label and its subtitles."""
    clip = d / scene["clip"]
    audio = d / line["converted"] if line and line.get("converted") else None
    if audio:
        # a piece of a one-take recording already holds its share of the pause: no extra air,
        # so the pieces join exactly as they were said
        from_take = "_rec_take" in (line.get("recording") or "")
        secs = line["duration"] + (0.0 if from_take else config.VOICE_BLOCK_GAP)
    else:
        secs = float(scene.get("duration") or 3)
    secs = _frames(secs)
    (W, H), F = _wh(), config.FPS
    out = d / "tmp" / f"seg{j}.mov"     # .mov: holds the uncompressed voice, cut to the sample

    clip_len = media.duration(clip)
    cmd = ["ffmpeg", "-y"]
    cmd += ["-i", str(clip)]
    cmd += ["-i", str(audio)] if audio else ["-f", "lavfi", "-i", "anullsrc=r=44100:cl=stereo"]
    label_y, caption_y = places(framed(face_of(d, scene), framing), scene["type"] == "talking")
    layers = [overlay_png(scene.get("overlay", ""), d / "tmp" / f"ov{j}.png", label_y)]
    timed = [(cue_time(line["text"] if line else "", scene.get("cue", ""), secs), secs)]
    if captions and scene.get("subtitles", True) is not False and line and line.get("text", "").strip():
        for k, (txt, a, b) in enumerate(caption_chunks(line["text"], secs)):
            layers.append(caption_png(txt, d / "tmp" / f"cap{j}_{k}.png", caption_y))
            timed.append((a, b))
    for png in layers:
        cmd += ["-loop", "1", "-i", str(png)]

    fit = f"scale={W}:{H}:force_original_aspect_ratio=increase:flags=lanczos,crop={W}:{H},setsar=1"
    hold = max(0.0, secs - clip_len) if clip_len else 0.0       # shorter than its line: hold the last frame
    chain = f"[0:v]fps={F},{fit}" + (f",tpad=stop_mode=clone:stop_duration={hold + 0.1:.3f}" if hold > 0.01 else "")
    parts = [f"{chain},format=yuv420p[v0]"]
    last = "v0"
    for k, (a, b) in enumerate(timed):
        en = "" if a <= 0 and b >= secs else f":enable='between(t,{a:.3f},{b:.3f})'"
        parts.append(f"[{last}][{k + 2}:v]overlay=0:0:format=auto{en}[o{k}]")
        last = f"o{k}"
    parts.append(f"[{last}]format=yuv420p[v]")
    voice = ""
    if audio and not from_take:          # a block recorded on its own: same loudness as the others, no click
        gain = media.gain_to(media.loudness(audio), VOICE_LUFS)
        said = max(0.05, line["duration"])
        voice = (f"volume={gain}dB,alimiter=limit=0.95:level=false," if gain else "") + \
            f"afade=t=in:d=0.015,afade=t=out:st={max(0.0, said - 0.04):.3f}:d=0.04,"
    parts.append(f"[1:a]{voice}aresample=44100,aformat=channel_layouts=stereo,apad[a]")
    cmd += ["-filter_complex", ";".join(parts), "-map", "[v]", "-map", "[a]", "-t", f"{secs:.3f}",
            *config.X264_WORK, "-r", str(F),
            "-c:a", "pcm_s16le", "-ar", "44100", "-ac", "2", str(out)]
    media.run(cmd)
    return out


def _end_segment(d: Path, last_seg: Path, brand: str, cta: str, offer: str = "", logo: Path | None = None) -> Path:
    still = d / "tmp" / "last_frame.png"
    media.run(["ffmpeg", "-y", "-sseof", "-0.05", "-i", str(last_seg), "-frames:v", "1", str(still)])
    card = end_card_png(still, brand, cta, d / "tmp" / "end_card.png", offer, logo)
    out = d / "tmp" / "seg_end.mov"
    secs = _frames(config.END_CARD_SECS)
    media.run(["ffmpeg", "-y", "-loop", "1", "-i", str(card), "-f", "lavfi", "-i", "anullsrc=r=44100:cl=stereo",
               "-vf", f"fps={config.FPS},format=yuv420p", "-t", f"{secs:.3f}", *config.X264_WORK, "-r", str(config.FPS),
               "-c:a", "pcm_s16le", "-ar", "44100", "-ac", "2", str(out)])
    return out


def framings(scenes: list[dict]) -> list[None]:
    """Kept for the callers: no scene is zoomed any more (see above)."""
    return [None] * len(scenes)


def build(pid: str, ambience: Path | None = None) -> str:
    if not media.check_ffmpeg():
        raise AppError("ffmpeg_missing")
    p = projects.load(pid)
    token = _size.set(config.video_size(credits.quality_of(p)))     # HD 1080p, Standard 720p
    try:
        return _build(pid, p, ambience)
    finally:
        _size.reset(token)


def _build(pid: str, p: dict, ambience: Path | None) -> str:
    d = projects.pdir(pid)
    sc = p["script"]
    missing = [str(j + 1) for j, s in enumerate(sc["scenes"]) if not s.get("clip")]
    if missing:
        raise AppError("clips_missing", scenes=", ".join(missing))
    for s in sc["scenes"]:
        if s["line"] is not None and not sc["lines"][s["line"]].get("converted"):
            raise AppError("voice_first", n=s["line"] + 1)

    caps = config.SUBTITLES and p.get("captions", True)
    segs = [_segment(d, j, s, sc["lines"][s["line"]] if s["line"] is not None else None, fr, caps)
            for j, (s, fr) in enumerate(zip(sc["scenes"], framings(sc["scenes"])))]
    fades = [0.0] * (len(segs) - 1)
    if p.get("end_card", True):
        shown = [s["overlay"].strip() for s in sc["scenes"] if s.get("overlay", "").strip()]
        cta = next((o for o in reversed(shown) if not re.search(r"\d", o)), "") or config.END_CARD_CTA
        offer = next((o for o in reversed(shown) if re.search(r"\d", o)), "")       # the last price shown
        kit = brands.for_ad(p)
        segs.append(_end_segment(d, segs[-1], (kit or {}).get("name") or p.get("brand", ""), cta, offer,
                                 (kit or {}).get("logo_path")))
        fades.append(0.35)                      # the one soft transition: into the end card
    music = None if not config.MUSIC else d / p["music"] if p.get("music") else (config.DEFAULT_MUSIC if config.DEFAULT_MUSIC.is_file() else None)
    mark = watermark_png(d / "tmp" / "watermark.png") if p.get("watermark") else None   # made with trial credits

    n = len(list((d / "out").glob("ad_*.mp4")))
    final = d / "out" / f"ad_{n + 1}.mp4"
    media.run(join_command(segs, [media.duration(s) for s in segs], final, music, mark, fades, ambience))
    return str(final.relative_to(d))


def join_command(segs: list[Path], lens: list[float], out: Path, music: Path | None, mark: Path | None,
                 fades: list[float] | None = None, ambience: Path | None = None) -> list[str]:
    """One FFmpeg pass: clean cuts between scenes (a fade only where `fades` asks for one, e.g. into the
    end card), the voice pieces follow each other with no gap (so a one-take recording plays exactly as
    it was said), music runs under the whole ad."""
    if fades is None:
        fades = [config.SCENE_FADE] * (len(segs) - 1)
    fades = [min(f, lens[i] / 3, lens[i + 1] / 3) if f else 0.0 for i, f in enumerate(fades)]
    cmd = ["ffmpeg", "-y"]
    for s in segs:
        cmd += ["-i", str(s)]
    k = len(segs)
    mi = wi = None
    if music:
        cmd += ["-stream_loop", "-1", "-i", str(music)]
        mi, k = k, k + 1
    ai = None
    if ambience:
        cmd += ["-stream_loop", "-1", "-i", str(ambience)]
        ai, k = k, k + 1
    if mark:
        cmd += ["-i", str(mark)]
        wi = k
    F = config.FPS
    parts = []
    for i in range(len(segs)):
        # a scene followed by a fade holds its last frame for the length of the fade, so the ad keeps its length
        fade = fades[i] if i < len(segs) - 1 else 0.0
        pad = f"tpad=stop_mode=clone:stop_duration={fade:.3f}," if fade else ""
        parts.append(f"[{i}:v]{pad}fps={F},settb=AVTB,setpts=PTS-STARTPTS[v{i}]")
    last = "v0"
    t = 0.0
    for i in range(1, len(segs)):
        t += lens[i - 1]
        fade = fades[i - 1]
        if fade:
            parts.append(f"[{last}][v{i}]xfade=transition=fade:duration={fade:.3f}:offset={t:.3f}[x{i}]")
        else:
            parts.append(f"[{last}][v{i}]concat=n=2:v=1:a=0[x{i}]")
        last = f"x{i}"
    if wi is not None:
        parts.append(f"[{last}][{wi}:v]overlay=0:0[vw]")
        last = "vw"
    parts.append("".join(f"[{i}:a]" for i in range(len(segs))) + f"concat=n={len(segs)}:v=0:a=1[voice]")
    alab = "voice"
    total = sum(lens)
    beds = []                  # what plays under the voice: the music, the sound of the place
    if mi is not None:
        parts.append(f"[{mi}:a]volume={config.MUSIC_VOLUME},aresample=44100,aformat=channel_layouts=stereo,"
                     f"atrim=duration={total:.3f}[m]")
        beds.append("[m]")
    if ai is not None:
        parts.append(f"[{ai}:a]volume={config.AMBIENCE_VOLUME},aresample=44100,aformat=channel_layouts=stereo,"
                     f"atrim=duration={total:.3f},afade=t=in:d=0.4[amb]")
        beds.append("[amb]")
    if beds:
        # they end with a 1-second fade instead of stopping dead
        parts.append(f"[voice]{''.join(beds)}amix=inputs={1 + len(beds)}:duration=first:dropout_transition=0:normalize=0,"
                     f"afade=t=out:st={max(0.0, total - 1):.3f}:d=1,apad,atrim=duration={total:.3f}[a]")   # exactly the ad's length
        alab = "a"
    cmd += ["-filter_complex", ";".join(parts), "-map", f"[{last}]", "-map", f"[{alab}]",
            *config.X264, "-r", str(F), "-c:a", "aac", "-b:a", "192k", "-ar", "44100",
            "-movflags", "+faststart", str(out)]
    return cmd
