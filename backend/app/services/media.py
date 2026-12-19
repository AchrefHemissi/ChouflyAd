"""Small FFmpeg helpers and the placeholder media used in MOCK_MODE.

These are plain (blocking) functions: the jobs call them on helper threads (services/background.py). ffmpeg uses
the processor, not the network, so waiting for it with an event loop would not make it faster; what matters is
how many run at once (`_sub`).
"""
import logging
import shutil
import subprocess
import threading
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from ..infrastructure import config
from .errors import AppError, new_ref

log = logging.getLogger("choufly.media")


# At most config.LIMITS["ffmpeg"] ffmpeg at once (one per processor core by default): more would only make each
# one slower. ffprobe only reads a file's header: it never waits.
_ffmpeg_slots = threading.BoundedSemaphore(config.LIMITS["ffmpeg"])


# No ffmpeg/ffprobe may run forever (a crafted upload, a stuck read): past this it is stopped and the step fails.
TIMEOUT = {"ffmpeg": 900, "ffprobe": 60}


def _sub(cmd: list[str], **kwargs) -> subprocess.CompletedProcess:
    kwargs.setdefault("timeout", TIMEOUT.get(cmd[0], 900))
    try:
        if cmd[0] != "ffmpeg":
            return subprocess.run(cmd, **kwargs)
        with _ffmpeg_slots:
            return subprocess.run(cmd, **kwargs)
    except subprocess.TimeoutExpired:
        ref = new_ref()
        log.error("%s timed out ref=%s after=%ss cmd=%s", cmd[0], ref, kwargs["timeout"], " ".join(cmd[:3]) + " …")
        raise AppError("ffmpeg_failed", ref=ref)


def run(cmd: list[str]) -> None:
    r = _sub(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        ref = new_ref()
        log.error("ffmpeg failed ref=%s code=%s cmd=%s stderr=%r", ref, r.returncode, " ".join(cmd[:3]) + " …", r.stderr[-1500:])
        raise AppError("ffmpeg_failed", ref=ref)


def check_ffmpeg() -> bool:
    return bool(shutil.which("ffmpeg") and shutil.which("ffprobe"))


def duration(path: Path) -> float:
    r = _sub(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                        "-of", "default=nw=1:nk=1", str(path)], capture_output=True, text=True)
    try:
        return float(r.stdout.strip())
    except ValueError:
        return 0.0


MAX_WAV_SECS = 600   # far longer than any line or take; a file that claims hours is cut here


def to_wav(src: Path, dst: Path) -> Path:
    """Browser recordings are webm/ogg; convert to clean 44.1 kHz mono WAV."""
    run(["ffmpeg", "-y", "-i", str(src), "-t", str(MAX_WAV_SECS), "-ac", "1", "-ar", "44100", str(dst)])
    return dst


def trim_silence(src: Path, dst: Path, keep: float = 0.12, threshold: str = "-40dB") -> Path:
    """Cuts the silence before the first word and after the last one, keeping `keep` seconds of air.
    Silence inside the line is left alone. If almost nothing would be left, keeps the original."""
    trim = f"silenceremove=start_periods=1:start_threshold={threshold}:start_silence={keep}"
    tmp = dst.with_name(dst.stem + "_trim" + dst.suffix)
    run(["ffmpeg", "-y", "-i", str(src), "-af", f"{trim},areverse,{trim},areverse", str(tmp)])
    if duration(tmp) < 0.4:              # a quiet recording: trimming would eat the words
        tmp.unlink(missing_ok=True)
        if src != dst:
            run(["ffmpeg", "-y", "-i", str(src), str(dst)])
        return dst
    tmp.replace(dst)
    return dst


def loudness(path: Path) -> float | None:
    """Integrated loudness in LUFS (how loud it sounds, not its peaks), or None for silence."""
    import re as _re
    r = _sub(["ffmpeg", "-hide_banner", "-nostats", "-i", str(path), "-af", "ebur128", "-f", "null", "-"],
                       capture_output=True, text=True)
    m = _re.findall(r"I:\s+(-?[\d.]+|-inf)\s+LUFS", r.stderr)
    if not m or m[-1] == "-inf":
        return None
    v = float(m[-1])
    return v if v > -60 else None


def gain_to(lufs: float | None, target: float = -16.0, most: float = 20.0) -> float:
    """dB to add so a recording sounds as loud as the target (at most ±`most`; none for silence)."""
    if lufs is None:
        return 0.0
    return round(max(-most, min(most, target - lufs)), 2)


def silences(path: Path, threshold: str = "-35dB", min_len: float = 0.18) -> list[tuple[float, float]]:
    """The pauses in a recording, as (start, end) in seconds."""
    r = _sub(["ffmpeg", "-hide_banner", "-nostats", "-i", str(path), "-af",
                        f"silencedetect=noise={threshold}:d={min_len}", "-f", "null", "-"],
                       capture_output=True, text=True)
    out, start = [], None
    for ln in r.stderr.splitlines():
        if "silence_start:" in ln:
            start = float(ln.split("silence_start:")[1].split()[0])
        elif "silence_end:" in ln and start is not None:
            out.append((max(0.0, start), float(ln.split("silence_end:")[1].split()[0])))
            start = None
    return out


def make_loop(src: Path, dst: Path, fade: float = 2.0, fmt: str = "mp3") -> Path:
    """A sound that loops without a seam: its last `fade` seconds fade out while its first ones fade in, after its
    middle. The result is `fade` seconds shorter and ends exactly where it starts, so it can be played again and
    again. (Built from atrim, afade, amix and concat: acrossfade gives nothing when both inputs come from one sound.)"""
    total = duration(src)
    fade = min(fade, total / 3)
    end_mid = total - fade
    tmp = dst.with_name(dst.stem + "_loop" + dst.suffix)
    run(["ffmpeg", "-y", "-i", str(src), "-filter_complex",
         f"[0:a]asplit=3[a][b][c];"
         f"[a]atrim=start={fade:.3f}:end={end_mid:.3f},asetpts=PTS-STARTPTS[mid];"
         f"[b]atrim=start={end_mid:.3f},asetpts=PTS-STARTPTS,afade=t=out:d={fade:.3f}[tail];"
         f"[c]atrim=end={fade:.3f},asetpts=PTS-STARTPTS,afade=t=in:d={fade:.3f}[head];"
         f"[tail][head]amix=inputs=2:normalize=0:duration=longest[xf];"
         f"[mid][xf]concat=n=2:v=0:a=1[out]", "-map", "[out]", "-f", fmt, str(tmp)])
    tmp.replace(dst)
    return dst


def pause_cuts(pauses: list[tuple[float, float]], longer_than: float, keep: float) -> list[tuple[float, float]]:
    """The parts to remove from a recording so no pause lasts more than `keep` seconds: the middle of every pause
    longer than `longer_than`, leaving keep/2 of it on each side (a short, natural breath)."""
    if longer_than <= 0:
        return []
    keep = max(0.0, min(keep, longer_than))
    return [(round(a + keep / 2, 3), round(b - keep / 2, 3)) for a, b in pauses if b - a > longer_than]


def shorten_pauses(src: Path, dst: Path, longer_than: float, keep: float, threshold: str = "-35dB") -> Path:
    """The same recording with its long pauses (hesitations, breaths) shortened to `keep` seconds. The words are
    untouched. Pauses are found like the cuts of a one-take recording (silencedetect), and the pieces between them
    are joined again (atrim + concat): aselect left the length unchanged in ffmpeg 8, this works in every version."""
    cuts = pause_cuts(silences(src, threshold, min_len=max(0.18, longer_than)), longer_than, keep)
    if not cuts:
        if src != dst:
            run(["ffmpeg", "-y", "-i", str(src), str(dst)])
        return dst
    ends = [a for a, _ in cuts] + [None]                # each piece runs from the end of one cut to the start of the next
    starts = [0.0] + [b for _, b in cuts]
    pieces = [(s, e) for s, e in zip(starts, ends) if e is None or e - s > 0.001]
    parts = [f"[0:a]atrim=start={s:.3f}" + (f":end={e:.3f}" if e is not None else "") + f",asetpts=PTS-STARTPTS[p{k}]"
             for k, (s, e) in enumerate(pieces)]
    graph = ";".join(parts) + ";" + "".join(f"[p{k}]" for k in range(len(pieces))) + f"concat=n={len(pieces)}:v=0:a=1[out]"
    tmp = dst.with_name(dst.stem + "_tight" + dst.suffix)
    run(["ffmpeg", "-y", "-i", str(src), "-filter_complex", graph, "-map", "[out]", str(tmp)])
    tmp.replace(dst)
    return dst


def cut(src: Path, dst: Path, start: float, end: float) -> Path:
    """A piece of a recording, re-encoded so it starts exactly at `start`."""
    run(["ffmpeg", "-y", "-i", str(src), "-ss", f"{start:.3f}", "-to", f"{end:.3f}",
         "-ac", "1", "-ar", "44100", "-b:a", "160k", str(dst)])
    return dst


def _face_model():
    """OpenCV's face finder, if installed (opencv-python-headless 4.x); None otherwise."""
    try:
        import cv2
        casc = cv2.CascadeClassifier(cv2.data.haarcascades + "haarcascade_frontalface_default.xml")
        return (cv2, casc) if not casc.empty() else None
    except Exception:  # noqa: BLE001  (not installed, or a build without the model file)
        return None


def face_band(clip: Path, tmp: Path) -> tuple[float, float] | None:
    """Where the face is in a clip, as the top and bottom of its band in fractions of the 9:16 frame
    (0 = top), taken from the start, middle and end of the clip. None: no face found, or no face finder."""
    model = _face_model()
    if not model:
        return None
    cv2, casc = model
    W, H = config.WIDTH // 2, config.HEIGHT // 2
    still = clip.suffix.lower() in (".jpg", ".jpeg", ".png", ".webp")     # a picture: one look is enough
    secs = 0.0 if still else (duration(clip) or 1.0)
    tops, bottoms = [], []
    for k, at in enumerate((0.0,) if still else (0.1, 0.5, 0.9)):
        png = tmp / f"face_{clip.stem}_{k}.png"
        seek = [] if still else ["-ss", f"{secs * at:.2f}"]
        r = _sub(["ffmpeg", "-y", "-loglevel", "error", *seek, "-i", str(clip), "-frames:v", "1",
                            "-vf", f"scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H}", str(png)],
                           capture_output=True)
        if r.returncode or not png.exists():
            continue
        g = cv2.imread(str(png), cv2.IMREAD_GRAYSCALE)
        faces = casc.detectMultiScale(g, scaleFactor=1.1, minNeighbors=6, minSize=(int(H * 0.04), int(H * 0.04)))
        if len(faces):
            x, y, w, h = max(faces, key=lambda f: f[2] * f[3])      # the biggest face: the actor
            tops.append(y / H)
            bottoms.append((y + h) / H)
    if not tops:
        return None
    # the face box stops at the chin: the hair above it counts too
    return max(0.0, min(tops) - 0.04), min(1.0, max(bottoms) + 0.01)


# a talking scene's face, in the picture's width: about 200 px in a 720p video waist up, 140 from the knees up.
# Sitting, the shoes toward the camera: never cropped, the shoes would be cut out.
FACE_WIDTH = {"knees": 0.195, "seated": 0.0}
FACE_WIDTH_USUAL = 0.28


def closer_to_face(picture: Path, min_width: int = 720, framing: str = "") -> bool:
    """Crops a talking scene's picture (same shape, in place) when the face is too small for the lip-sync model: the
    picture model often films from the knees up whatever it is asked (#88). Never under `min_width` pixels wide (the
    video's own size), so it stays sharp. Left as it is when no face is found. True if it was cropped."""
    want = FACE_WIDTH.get(framing, FACE_WIDTH_USUAL)
    model = _face_model() if want else None
    if model is None:
        return False
    cv2, casc = model
    img = cv2.imread(str(picture))
    if img is None:
        return False
    h, w = img.shape[:2]
    small = cv2.resize(cv2.cvtColor(img, cv2.COLOR_BGR2GRAY), (720, round(720 * h / w)))
    found = casc.detectMultiScale(small, 1.08, 8, minSize=(45, 45))
    if not len(found):
        return False
    x, y, fw, fh = (v * w / 720 for v in max(found, key=lambda f: f[2] * f[3]))
    k = max(fw / w / want, min(1.0, min_width / w))           # the part of the picture kept
    if k > 0.92:
        return False                                          # already close enough
    cw, ch = round(w * k), round(h * k)
    left = min(max(0, round(x + fw / 2 - cw / 2)), w - cw)
    top = min(max(0, round(y - 0.14 * ch)), h - ch)           # some air above the head
    tmp = picture.with_name(f"{picture.stem}.crop.jpg")        # whole or not at all: the picture is already paid
    if not cv2.imwrite(str(tmp), img[top:top + ch, left:left + cw], [cv2.IMWRITE_JPEG_QUALITY, 95]):
        return False
    tmp.replace(picture)
    return True


def close_up(src: Path, dst: Path, x: float, y: float, part: float = 0.5) -> bool:
    """A piece of a picture, same shape, `part` of its width, centred on (x, y) (fractions) and kept inside it."""
    with Image.open(src) as im:
        w, h = im.size
        cw, ch = round(w * part), round(h * part)
        left, top = (min(max(0, round(v * full - size / 2)), full - size) for v, full, size in ((x, w, cw), (y, h, ch)))
        im.convert("RGB").crop((left, top, left + cw, top + ch)).resize((1080, round(1080 * h / w)), Image.Resampling.LANCZOS) \
            .save(dst, quality=95)
    return dst.is_file()


def person_only(src: Path, dst: Path) -> bool:
    """The column of a picture where the person stands (3.5 faces wide, full height). False if no face is found."""
    model = _face_model()
    img = model[0].imread(str(src)) if model else None
    if img is None:
        return False
    cv2, casc = model
    h, w = img.shape[:2]
    small = cv2.resize(cv2.cvtColor(img, cv2.COLOR_BGR2GRAY), (720, round(720 * h / w)))
    found = casc.detectMultiScale(small, 1.08, 8, minSize=(45, 45))
    if not len(found):
        return False
    x, _, fw, _ = (v * w / 720 for v in max(found, key=lambda f: f[2] * f[3]))
    left, right = max(0, round(x + fw / 2 - 1.75 * fw)), min(w, round(x + fw / 2 + 1.75 * fw))
    return bool(cv2.imwrite(str(dst), img[:, left:right], [cv2.IMWRITE_JPEG_QUALITY, 95]))


def to_mp3(src: Path, dst: Path) -> Path:
    run(["ffmpeg", "-y", "-i", str(src), "-ac", "1", "-ar", "44100", "-b:a", "128k", str(dst)])
    return dst


def font(size: int) -> ImageFont.FreeTypeFont:
    for c in config.FONT_CANDIDATES:
        if c and Path(c).exists():
            return ImageFont.truetype(c, size)
    return ImageFont.load_default(size)


def placeholder_image(dst: Path, label: str, color=(30, 30, 38)) -> Path:
    img = Image.new("RGB", (config.WIDTH, config.HEIGHT), color)
    d = ImageDraw.Draw(img)
    f = font(44)
    words, lines, cur = label.split(), [], ""
    for w in words:
        if len(cur) + len(w) > 34:
            lines.append(cur)
            cur = w
        else:
            cur = (cur + " " + w).strip()
    lines.append(cur)
    y = 760
    d.text((60, 640), "MOCK IMAGE", font=font(64), fill=(255, 200, 60))
    for ln in lines[:12]:
        d.text((60, y), ln, font=f, fill=(235, 235, 235))
        y += 60
    img.save(dst, quality=90)
    return dst


def placeholder_clip(image: Path, dst: Path, seconds: float, audio: Path | None = None) -> Path:
    """A slow zoom on the image, like a cheap b-roll / talking shot."""
    frames = max(1, int(seconds * config.FPS))
    vf = (f"scale={config.WIDTH * 2}:{config.HEIGHT * 2},"
          f"zoompan=z='min(zoom+0.0015,1.15)':d={frames}:s={config.WIDTH}x{config.HEIGHT}:fps={config.FPS}")
    cmd = ["ffmpeg", "-y", "-loop", "1", "-i", str(image)]
    if audio:
        cmd += ["-i", str(audio)]
    cmd += ["-vf", vf, "-t", f"{seconds:.2f}", "-c:v", "libx264", "-preset", "veryfast", "-pix_fmt", "yuv420p"]
    cmd += (["-c:a", "aac", "-shortest"] if audio else ["-an"])
    run(cmd + [str(dst)])
    return dst
