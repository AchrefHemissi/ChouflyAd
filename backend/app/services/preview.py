"""What the live preview needs so it looks and sounds like the final video (decision 010).

The final video is put together by assemble.py; the preview plays the same ad in the browser. A few things the
server measures while building (where the face is, how loud each voice is) are measured once here instead and
saved in the ad, so both use the same numbers. The place's sound is made here too, so the preview can play it.
"""
from pathlib import Path

from ..infrastructure import config
from . import background, brands, generators, media, projects
from .assemble import VOICE_LUFS

STILLS = (".jpg", ".jpeg", ".png", ".webp")


def _band(d: Path, rel: str) -> list[float] | None:
    (d / "tmp").mkdir(parents=True, exist_ok=True)
    band = media.face_band(d / rel, d / "tmp")
    return [round(band[0], 4), round(band[1], 4)] if band else None


def _gain(d: Path, line: dict) -> float:
    """The dB the final video adds to this voice so every line sounds as loud (assemble._segment). A piece of a
    one-take recording is left as it was said."""
    if "_rec_take" in (line.get("recording") or ""):
        return 0.0
    return media.gain_to(media.loudness(d / line["converted"]), VOICE_LUFS)


def ambience_kind(p: dict) -> str | None:
    """The kind of place sound the final video plays under the voice, or None (generators.ambience's rule)."""
    if p.get("ambience", True) is False:
        return None
    from . import prompts
    kind = ((p.get("script") or {}).get("sheet") or {}).get("ambience") or "street"
    return kind if kind != "none" and kind in prompts.AMBIENCE else None


def ambience_file(kind: str) -> Path:
    return config.MEDIA_DIR / "ambience" / f"{kind}.mp3"


def music_file(p: dict) -> tuple[str, Path] | None:
    """The music under the ad, as the final video picks it: the ad's own track, else the default one (only when
    music is on). Returns (url, path)."""
    if not config.MUSIC:
        return None
    if p.get("music"):
        return f"/files/{p['id']}/{p['music']}", projects.pdir(p["id"]) / p["music"]
    if config.DEFAULT_MUSIC.is_file():
        return "/api/preview/music", config.DEFAULT_MUSIC
    return None


def info(p: dict) -> dict:
    """What the preview reads besides the ad itself: the sounds under the voice and their volumes, the brand on
    the end card, the trial watermark."""
    kind = ambience_kind(p)
    music = music_file(p)
    kit = brands.for_ad(p) or {}
    logo = kit.get("logo_path")
    return {
        "ambience": f"/api/preview/ambience/{kind}" if kind and ambience_file(kind).is_file() else "",
        "ambience_volume": config.AMBIENCE_VOLUME,
        "music": music[0] if music else "", "music_volume": config.MUSIC_VOLUME,
        "brand": kit.get("name") or p.get("brand", ""),
        "logo": f"/api/brands/{kit['id']}/logo?v={logo.name}" if logo else "",
        "watermark": bool(p.get("watermark")),
    }


async def prepare(pid: str) -> None:
    """Measures what the preview still lacks: where the face is in each scene's clip (or picture), how loud each
    voice is, and makes the place's sound if it isn't made yet. Free; only what changed is measured again."""
    p = await background.to_thread(projects.load, pid)
    d = projects.pdir(pid)
    sc = p.get("script") or {}
    faces, gains = {}, {}
    for s in sc.get("scenes", []):                 # by scene id: a scene that moves meanwhile keeps its own
        rel = s.get("clip") or s.get("image")
        if rel and (s.get("face") or {}).get("of") != rel and (d / rel).is_file():
            faces[s["id"]] = {"of": rel, "band": await background.to_thread(_band, d, rel)}
        line = sc["lines"][s["line"]] if s.get("line") is not None else {}
        rel = line.get("converted")
        if rel and (line.get("gain") or {}).get("of") != rel and (d / rel).is_file():
            gains[s["id"]] = {"of": rel, "db": await background.to_thread(_gain, d, line)}
    if faces or gains:
        def save():
            with projects.edit(pid) as q:
                for sid, f in faces.items():          # only if it is still there, with the same file
                    s2 = next((x for x in q["script"]["scenes"] if x["id"] == sid), None)
                    if s2 and f["of"] in (s2.get("clip"), s2.get("image")):
                        s2["face"] = f
                for sid, g in gains.items():
                    s2 = next((x for x in q["script"]["scenes"] if x["id"] == sid), None)
                    line = q["script"]["lines"][s2["line"]] if s2 and s2.get("line") is not None else {}
                    if line.get("converted") == g["of"]:
                        line["gain"] = g
        await background.to_thread(save)
    kind = ambience_kind(p)
    if kind:
        await generators.ambience(pid, kind)
