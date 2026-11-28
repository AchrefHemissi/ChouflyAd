"""Builds the final 9:16 ad: every scene clip + its voice + on-screen text, then music."""
import math
from pathlib import Path

import arabic_reshaper
from bidi.algorithm import get_display
from PIL import Image, ImageDraw, ImageFilter
from PIL import features

from ..infrastructure import config
from . import media, projects
from .errors import AppError

HAS_RAQM = features.check("raqm")  # proper Arabic shaping built into Pillow


def _shape(text: str) -> str:
    if HAS_RAQM or not any("؀" <= ch <= "ۿ" for ch in text):
        return text
    return get_display(arabic_reshaper.reshape(text))


def watermark_png(dst: Path) -> Path:
    """The chouflyAd mark for ads made with trial credits: two eyes and the name, top left, semi-transparent."""
    W, H = config.WIDTH, config.HEIGHT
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
    img.save(dst)
    return dst


def overlay_png(text: str, dst: Path) -> Path:
    """Transparent full-frame PNG with a bold label in the lower third."""
    W, H = config.WIDTH, config.HEIGHT
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    if text.strip():
        f = media.font(92)
        t = _shape(text.strip())
        d = ImageDraw.Draw(img)
        kw = {"direction": "rtl"} if HAS_RAQM and any("؀" <= c <= "ۿ" for c in t) else {}
        box = d.textbbox((0, 0), t, font=f, **kw)
        tw, th = box[2] - box[0], box[3] - box[1]
        while tw > W - 120 and f.size > 40:
            f = media.font(f.size - 6)
            box = d.textbbox((0, 0), t, font=f, **kw)
            tw, th = box[2] - box[0], box[3] - box[1]
        x, y = (W - tw) // 2, int(H * 0.70)
        pad = 34
        shadow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        ImageDraw.Draw(shadow).rounded_rectangle(
            (x - pad, y - pad + box[1], x + tw + pad, y + th + pad + box[1]), 28, fill=(0, 0, 0, 170))
        img = Image.alpha_composite(img, shadow.filter(ImageFilter.GaussianBlur(2)))
        d = ImageDraw.Draw(img)
        d.text((x - box[0], y), t, font=f, fill=(255, 255, 255, 255), **kw)
    img.save(dst)
    return dst


def _segment(d: Path, j: int, scene: dict, line: dict | None) -> Path:
    clip = d / scene["clip"]
    audio = d / line["converted"] if line and line.get("converted") else None
    if audio:
        # a piece of a one-take recording already holds its share of the pause: no extra air,
        # so the pieces join exactly as they were said
        from_take = "_rec_take" in (line.get("recording") or "")
        secs = line["duration"] + (0.0 if from_take else 0.15)
    else:
        secs = float(scene.get("duration") or 3)
    # a whole number of frames: picture and voice stay in step through every join
    secs = math.ceil(secs * config.FPS - 1e-6) / config.FPS
    ov = overlay_png(scene.get("overlay", ""), d / "tmp" / f"ov{j}.png")
    out = d / "tmp" / f"seg{j}.mov"     # .mov: holds the uncompressed voice, cut to the sample

    clip_len = media.duration(clip)
    cmd = ["ffmpeg", "-y"]
    if clip_len and clip_len < secs - 0.05:
        cmd += ["-stream_loop", "-1"]          # b-roll shorter than the voice line -> loop it
    cmd += ["-i", str(clip)]
    if audio:
        cmd += ["-i", str(audio)]
    else:
        cmd += ["-f", "lavfi", "-i", "anullsrc=r=44100:cl=stereo"]
    cmd += ["-loop", "1", "-i", str(ov)]
    W, H, F = config.WIDTH, config.HEIGHT, config.FPS
    fc = (f"[0:v]scale={W}:{H}:force_original_aspect_ratio=increase:flags=lanczos,crop={W}:{H},fps={F},setsar=1,format=yuv420p[v0];"
          f"[v0][2:v]overlay=0:0:format=auto,format=yuv420p[v];"
          f"[1:a]aresample=44100,aformat=channel_layouts=stereo,apad[a]")
    cmd += ["-filter_complex", fc, "-map", "[v]", "-map", "[a]", "-t", f"{secs:.3f}",
            *config.X264_WORK, "-r", str(F),
            "-c:a", "pcm_s16le", "-ar", "44100", "-ac", "2", str(out)]
    media.run(cmd)
    return out


def build(pid: str) -> str:
    if not media.check_ffmpeg():
        raise AppError("ffmpeg_missing")
    p = projects.load(pid)
    d = projects.pdir(pid)
    sc = p["script"]
    missing = [str(j + 1) for j, s in enumerate(sc["scenes"]) if not s.get("clip")]
    if missing:
        raise AppError("clips_missing", scenes=", ".join(missing))
    for s in sc["scenes"]:
        if s["line"] is not None and not sc["lines"][s["line"]].get("converted"):
            raise AppError("voice_first", n=s["line"] + 1)

    segs = [_segment(d, j, s, sc["lines"][s["line"]] if s["line"] is not None else None)
            for j, s in enumerate(sc["scenes"])]
    music = d / p["music"] if p.get("music") else (config.DEFAULT_MUSIC if config.DEFAULT_MUSIC.is_file() else None)
    mark = watermark_png(d / "tmp" / "watermark.png") if p.get("watermark") else None   # made with trial credits

    n = len(list((d / "out").glob("ad_*.mp4")))
    final = d / "out" / f"ad_{n + 1}.mp4"
    media.run(join_command(segs, [media.duration(s) for s in segs], final, music, mark))
    return str(final.relative_to(d))


def join_command(segs: list[Path], lens: list[float], out: Path, music: Path | None, mark: Path | None) -> list[str]:
    """One FFmpeg pass: scenes cross-fade into each other, the voice pieces follow each other with no
    gap (so a one-take recording plays exactly as it was said), music runs under the whole ad."""
    fade = config.SCENE_FADE if len(segs) > 1 else 0.0
    fade = min(fade, min(lens) / 3) if fade else 0.0
    cmd = ["ffmpeg", "-y"]
    for s in segs:
        cmd += ["-i", str(s)]
    k = len(segs)
    mi = wi = None
    if music:
        cmd += ["-stream_loop", "-1", "-i", str(music)]
        mi, k = k, k + 1
    if mark:
        cmd += ["-i", str(mark)]
        wi = k
    F = config.FPS
    parts = []
    for i in range(len(segs)):
        # each scene's picture holds its last frame for the length of the fade, so the ad keeps its length
        pad = f"tpad=stop_mode=clone:stop_duration={fade:.3f}," if fade and i < len(segs) - 1 else ""
        parts.append(f"[{i}:v]{pad}fps={F},settb=AVTB,setpts=PTS-STARTPTS[v{i}]")
    last = "v0"
    t = 0.0
    for i in range(1, len(segs)):
        t += lens[i - 1]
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
    if mi is not None:
        total = sum(lens)
        parts.append(f"[{mi}:a]volume={config.MUSIC_VOLUME},aresample=44100,aformat=channel_layouts=stereo,"
                     f"atrim=duration={total:.3f}[m]")
        # the music ends with a 1-second fade instead of stopping dead
        parts.append(f"[voice][m]amix=inputs=2:duration=first:dropout_transition=0:normalize=0,"
                     f"afade=t=out:st={max(0.0, total - 1):.3f}:d=1,apad,atrim=duration={total:.3f}[a]")   # exactly the ad's length
        alab = "a"
    cmd += ["-filter_complex", ";".join(parts), "-map", f"[{last}]", "-map", f"[{alab}]",
            *config.X264, "-r", str(F), "-c:a", "aac", "-b:a", "192k", "-ar", "44100",
            "-movflags", "+faststart", str(out)]
    return cmd
