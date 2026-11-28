"""Builds the final 9:16 ad: every scene clip + its voice + on-screen text, then music."""
from pathlib import Path

import arabic_reshaper
from bidi.algorithm import get_display
from PIL import Image, ImageDraw, ImageFilter
from PIL import features

from ..infrastructure import config
from . import media, projects

HAS_RAQM = features.check("raqm")  # proper Arabic shaping built into Pillow


def _shape(text: str) -> str:
    if HAS_RAQM or not any("؀" <= ch <= "ۿ" for ch in text):
        return text
    return get_display(arabic_reshaper.reshape(text))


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
    secs = (line["duration"] + 0.15) if audio else float(scene.get("duration") or 3)
    ov = overlay_png(scene.get("overlay", ""), d / "tmp" / f"ov{j}.png")
    out = d / "tmp" / f"seg{j}.mp4"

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
    fc = (f"[0:v]scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},fps={F},setsar=1,format=yuv420p[v0];"
          f"[v0][2:v]overlay=0:0:format=auto,format=yuv420p[v];"
          f"[1:a]aresample=44100,aformat=channel_layouts=stereo,apad[a]")
    cmd += ["-filter_complex", fc, "-map", "[v]", "-map", "[a]", "-t", f"{secs:.3f}",
            "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-r", str(F),
            "-c:a", "aac", "-b:a", "160k", "-ar", "44100", "-ac", "2", str(out)]
    media.run(cmd)
    return out


def build(pid: str) -> str:
    if not media.check_ffmpeg():
        raise RuntimeError("FFmpeg is not installed. See README.")
    p = projects.load(pid)
    d = projects.pdir(pid)
    sc = p["script"]
    missing = [str(j + 1) for j, s in enumerate(sc["scenes"]) if not s.get("clip")]
    if missing:
        raise RuntimeError("Scenes without a clip: " + ", ".join(missing))
    for s in sc["scenes"]:
        if s["line"] is not None and not sc["lines"][s["line"]].get("converted"):
            raise RuntimeError(f"Line {s['line'] + 1} has no converted voice yet.")

    segs = [_segment(d, j, s, sc["lines"][s["line"]] if s["line"] is not None else None)
            for j, s in enumerate(sc["scenes"])]
    lst = d / "tmp" / "concat.txt"
    lst.write_text("".join(f"file '{s.as_posix()}'\n" for s in segs), encoding="utf-8")
    joined = d / "tmp" / "joined.mp4"
    media.run(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(lst), "-c", "copy", str(joined)])

    n = len(list((d / "out").glob("ad_*.mp4")))
    final = d / "out" / f"ad_{n + 1}.mp4"
    if p.get("music"):
        media.run(["ffmpeg", "-y", "-i", str(joined), "-stream_loop", "-1", "-i", str(d / p["music"]),
                   "-filter_complex",
                   f"[1:a]volume={config.MUSIC_VOLUME},aresample=44100[m];"
                   f"[0:a][m]amix=inputs=2:duration=first:dropout_transition=0:normalize=0[a]",
                   "-map", "0:v", "-map", "[a]", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k",
                   "-movflags", "+faststart", str(final)])
    else:
        media.run(["ffmpeg", "-y", "-i", str(joined), "-c", "copy", "-movflags", "+faststart", str(final)])
    return str(final.relative_to(d))
