"""Ads: their life cycle and progress rules (business logic only; storage is in repositories/)."""
import re
import time
import uuid
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator

from ..infrastructure import config
from ..repositories import media_files
from ..repositories import projects as repo
from ..repositories.projects import NotFound  # noqa: F401  (re-exported for callers)
from . import costs, credits, errors, media, timeline
from .errors import status as notice

# --- storage ------------------------------------------------------------------------------------
# An ad is stored as a timeline (decision 009, services/timeline.py); an older ad is upgraded when it is read
# and saved in the new shape at its next change. The code here and the screens still read and change the
# classic view built from it (`script.lines` / `script.scenes`, each scene with its `id`) until the editor
# replaces them.


def load(pid: str) -> dict:
    """The ad (classic view, with `_version`)."""
    return timeline.classic(timeline.upgrade(repo.get(pid)))


def load_timeline(pid: str) -> dict:
    """The ad as stored: the timeline."""
    return timeline.upgrade(repo.get(pid))


@contextmanager
def edit(pid: str) -> Iterator[dict]:
    """with edit(pid) as p: p["x"] = 1  -> load, change, save, in one locked transaction (classic view)."""
    with repo.edit(pid) as st:
        t = timeline.upgrade(st)
        c = timeline.classic(t)
        yield c
        _store(st, timeline.from_classic(t, c))


@contextmanager
def edit_timeline(pid: str) -> Iterator[dict]:
    """with edit_timeline(pid) as t: ...  -> the same, on the timeline itself."""
    with repo.edit(pid) as st:
        t = timeline.upgrade(st)
        yield t
        _store(st, t)


def _store(st: dict, t: dict) -> None:
    st.clear()
    st.update(t)


def save(state: dict) -> None:
    """Saves a whole ad given as a classic view (or a timeline)."""
    repo.save(state if state.get("shape") == timeline.SHAPE else timeline.upgrade(state))


def _update_all(change) -> int:
    """change(classic view) -> True to save it, on every ad."""
    def one(st: dict) -> bool:
        t = timeline.upgrade(st)
        c = timeline.classic(t)
        if not change(c):
            return False
        _store(st, timeline.from_classic(t, c))
        return True
    return repo.update_all(one)


def _states_for(owner_id: int) -> list[dict]:
    return [timeline.classic(timeline.upgrade(st)) for st in repo.states_for_owner(owner_id)]


exists = repo.exists
owner_of = repo.owner_of
ids_for = repo.ids_for_owner
pdir = media_files.path  # the ad's media folder
ensure_media_dirs = media_files.ensure_dirs

# The placeholder names the app gives a new ad, in each interface language.
DEFAULT_NAMES = {"", "Untitled ad", "Nouvelle pub", "New ad", "إعلان جديد"}

# Internal working data that is not the user's content (never exported or shown).
PRIVATE_KEYS = {"fal_urls", "_version", "pending"}


def empty_state(pid: str, owner_id: int, name: str, brand: str, info: str) -> dict:
    return {
        "id": pid,
        "owner_id": owner_id,
        "name": name or "Untitled ad",
        "name_auto": (name or "").strip() in DEFAULT_NAMES,   # True until the person picks a name
        "brand": brand,
        "info": info,
        "created": time.time(),
        "photos": [],
        "voice_id": config.ELEVENLABS_VOICE_ID,
        "script": None,          # {"actor_prompt", "lines": [...], "scenes": [...]}
        "script_st": "idle",
        "script_err": "",
        "actor": {"image": "", "st": "idle", "err": ""},
        "place": {"image": "", "options": [], "st": "idle", "err": "", "description": ""},   # where it's filmed
        "music": "",
        "format": "auto",        # the kind of ad the scenario follows (scenario.FORMATS)
        "quality": config.QUALITY,   # "hd" (1080p clips) or "standard" (720p, cheaper)
        "final": {"video": "", "st": "idle", "err": ""},
        "fal_urls": {},          # local file -> uploaded fal URL (cache)
    }


def new_project(name: str, brand: str, info: str, owner_id: int) -> dict:
    pid = time.strftime("%Y%m%d-%H%M%S-") + uuid.uuid4().hex[:6]
    media_files.ensure_dirs(pid)
    state = empty_state(pid, owner_id, name, brand, info)
    repo.insert(timeline.upgrade(state))
    return state


def import_state(state: dict, owner_id: int) -> None:
    """Adds an ad that came from an older version, under owner_id."""
    state["owner_id"] = owner_id
    repo.insert(timeline.upgrade(state))
    media_files.ensure_dirs(state["id"])


def view(pid: str) -> dict:
    """The ad as the app shows it: its progress, whether something is generating, and its total cost."""
    t = load_timeline(pid)
    p = timeline.classic(t)
    out = public_state(p)
    from . import credits                          # here, not at the top: credits reads the ads too
    out["quality"] = credits.quality_of(p)         # what the clips are made in (Standard on the free trial)
    out.pop("checks", None)
    for j, s in enumerate((out.get("script") or {}).get("scenes", [])):
        wrong = wrong_picture(p, s)
        s["check"] = {k: wrong.get(k, "") for k in ("fr", "en", "ar")} if wrong else None
        s["outdated"] = outdated(t, p, j, out["quality"])    # p and the quality worked out once, not per scene
    out["busy"] = is_busy(p)
    out["hd_ok"] = credits.hd_allowed(p["owner_id"])
    # what this ad cost us, from the usage ledger (older ads also keep their earlier estimates)
    out["costs"] = [{"step": c["step"], "usd": c["usd"], "status": "estimate", "at": c["at"]} for c in p.get("costs", [])] \
        + costs.for_ad(pid)
    out["total_usd"] = round(sum(c["usd"] for c in out["costs"]), 4)
    out["total_tnd"] = costs.to_tnd(out["total_usd"])
    out["credits"] = credits.for_ad(pid)           # what the person sees: credits, not our cost
    fin = out["final"] = dict(out.get("final") or {})
    # the built MP4 still matches the ad (nothing changed since): Download gives it without building again
    of = fin.pop("of", None)                       # the fingerprint stays on the server, video or not
    fin["fresh"] = bool(fin.get("video")) and of == final_inputs(p)
    from . import preview                          # here: preview reads the ads too
    out["preview"] = preview.info(p)               # what the live preview plays besides the ad (decision 010)
    return _for_viewer(out)


def wrong_picture(p: dict, scene: dict) -> dict | None:
    """What the inspector found wrong in this scene's picture (crew.inspect), unless the seller chose to keep it. Kept
    by picture file: the scenes that share a picture share its verdict, and another picture has its own."""
    found = (p.get("checks") or {}).get(scene.get("image") or "")
    return found if found and not found.get("kept") else None


def keep_picture(pid: str, j: int) -> None:
    """The seller has seen the warning and wants this picture as it is."""
    with edit(pid) as p:
        if found := wrong_picture(p, p["script"]["scenes"][j]):
            found["kept"] = True


def outdated(t: dict, p: dict, j: int, quality: str = "") -> dict | None:
    """Whether scene j's picture or video no longer matches its layers (#49), with the credits to make it again.
    Only parts made with a fingerprint can be out of date (older ones count as up to date). Nothing is remade by
    itself: the person sees it and decides."""
    from . import prompts
    s = p["script"]["scenes"][j]
    q = quality or credits.quality_of(p)
    pic = bool(s.get("image") and s.get("picture_hash")
               and s["picture_hash"] != prompts.fingerprint(t, s["id"], "picture", classic=p))
    vid = bool(s.get("clip") and s.get("video_hash")
               and s["video_hash"] != prompts.fingerprint(t, s["id"], "video", q))
    if not (pic or vid):
        return None
    price = (credits.image_price(p["script"], j) if pic else 0) + credits.clip_price(p["script"], j, q)
    return {"picture": pic, "video": vid or pic, "credits": price}


def final_inputs(p: dict) -> str:
    """A short fingerprint of everything the final video is put together from (assemble.build): each scene's
    clip, voice and on-screen text, and the ad's options. The built MP4 is up to date while it matches, so
    Download gives the same file without building it again."""
    import hashlib
    import json
    sc = p.get("script") or {}
    lines = sc.get("lines", [])
    scenes = []
    for s in sc.get("scenes", []):
        line = lines[s["line"]] if s.get("line") is not None and s["line"] < len(lines) else {}
        scenes.append([s.get("clip"), s.get("overlay"), s.get("cue"), s.get("subtitles"), s.get("duration"),
                       line.get("text"), line.get("converted"), line.get("duration"), line.get("recording")])
    sheet = sc.get("sheet") or {}
    what = [scenes, p.get("captions", True), p.get("end_card", True), p.get("ambience", True), sheet.get("ambience"),
            p.get("music"), p.get("brand"), p.get("brand_id"), p.get("watermark"), credits.quality_of(p),
            config.SUBTITLES, config.MUSIC, config.END_CARD_SECS, config.END_CARD_CTA]
    return hashlib.sha1(json.dumps(what, sort_keys=True, default=str).encode()).hexdigest()[:16]


def _for_viewer(out: dict) -> dict:
    """Non-admins never see our provider costs; nobody sees errors about our setup or suppliers."""
    if not errors.viewer_admin.get():
        for k in ("costs", "total_usd", "total_tnd"):
            out.pop(k, None)
    out["script_err"] = errors.for_client(out.get("script_err"), saved=True)
    for part in ("actor", "place", "final"):
        if isinstance(out.get(part), dict):
            out[part]["err"] = errors.for_client(out[part].get("err"), saved=True)
    sc = out.get("script") or {}
    for item in sc.get("lines", []) + sc.get("scenes", []):
        item["err"] = errors.for_client(item.get("err"), saved=True)
    for s in sc.get("scenes", []):                 # fingerprints stay on the server (decision 009)
        s.pop("picture_hash", None)
        s.pop("video_hash", None)
    return out


def new_media_file(pid: str, folder: str, ext: str, stem: str | None = None) -> tuple[Path, str]:
    """A place to save an uploaded file: (absolute path, relative path to store in the ad)."""
    return media_files.new_file(pid, folder, f"{stem or uuid.uuid4().hex[:8]}{ext}")


def update_details(pid: str, fields: dict) -> None:
    allowed = {"name", "brand", "info", "voice_id", "captions", "end_card", "format", "ambience", "brand_id", "place_skip", "quality", "length",
               "story", "speech_lang"}
    with edit(pid) as p:
        for k, v in fields.items():
            if k in allowed and v is not None:
                p[k] = v
            elif k == "length" and v is None:      # the assistant's Undo: no length chosen again
                p.pop("length", None)
        if "name" in fields:
            p["name_auto"] = fields["name"].strip() in DEFAULT_NAMES
        _auto_rename(p)


# --- automatic names --------------------------------------------------------------------------
# An ad keeps its placeholder name ("Nouvelle pub") until the person types one. Meanwhile it is
# named from what they wrote on the product step: "Hares · Baggy wa7dou".
_CURRENCY = {"dt", "dt.", "tnd", "d", "dinar", "dinars", "millimes", "دينار", "دنانير", "د.ت", "دت"}
_PRICE = re.compile(r"^\d+([.,]\d+)?(dt|tnd|d|dinars?|د\.?ت)\.?$", re.I)
_FILLER = {"b", "bi", "à", "a", "de", "du", "la", "le", "les", "w", "et", "and", "with", "avec", "pour", "for", "at", "ب", "و", "بـ", "ب"}


def _is_price(words: list[str], i: int) -> bool:
    w = words[i].lower()
    nxt = words[i + 1].lower() if i + 1 < len(words) else ""
    return bool(_PRICE.match(w)) or w in _CURRENCY or (w.replace(",", ".").replace(".", "", 1).isdigit() and nxt in _CURRENCY)


def product_name(info: str) -> str:
    """The first product mentioned in the free text, up to its price: 'baggy wa7dou b 49dt, …' -> 'Baggy wa7dou'."""
    first = re.split(r"[,;\n!?:()–|/+]+", (info or "").strip(), maxsplit=1)[0]
    words = first.split()
    cut = next((i for i in range(len(words)) if _is_price(words, i)), len(words))
    words = words[:cut]
    while words and words[-1].lower() in _FILLER:
        words.pop()
    while words and words[0].lower() in _FILLER:
        words.pop(0)
    text = " ".join(words[:3])[:40]
    return text[:1].upper() + text[1:]


def auto_name(brand: str, info: str) -> str:
    return " · ".join(x for x in ((brand or "").strip()[:40], product_name(info)) if x)


def _auto_rename(p: dict) -> bool:
    """Gives a still-unnamed ad a name from its brand and product. Returns True if it changed."""
    if not p.get("name_auto", p.get("name", "").strip() in DEFAULT_NAMES):
        return False
    p["name_auto"] = True
    new = auto_name(p.get("brand", ""), p.get("info", ""))
    if new and new != p["name"]:
        p["name"] = new
        return True
    return False


def name_unnamed_ads() -> int:
    """At startup: ads created before automatic names get one too."""
    return _update_all(_auto_rename)


def add_photos(pid: str, rels: list[str]) -> None:
    with edit(pid) as p:
        p["photos"] += rels


def _secs(pid: str, rel: str) -> float:
    d = pdir(pid)
    try:
        return round(media.duration(media.to_wav(d / rel, d / "tmp" / "measure.wav")), 2)
    except Exception:  # noqa: BLE001  (unreadable file: the conversion step reports it)
        return 0.0


def attach_recording(pid: str, i: int, rel: str) -> None:
    """A new recording for line i: its old AI voice no longer matches."""
    secs = _secs(pid, rel)
    with edit(pid) as p:
        p["script"]["lines"][i]["rec_secs"] = secs
        p["script"]["lines"][i].update(recording=rel, converted="", duration=0.0, st="idle", err="")


def attach_take(pid: str, rel: str) -> None:
    """One recording of the whole script, waiting for the person to listen and confirm it.
    The lines keep their current voice until then: nothing is lost if this take is thrown away."""
    secs = _secs(pid, rel)
    with edit(pid) as p:
        p["take"], p["take_new"], p["take_secs"] = rel, True, secs


def set_music(pid: str, rel: str) -> None:
    with edit(pid) as p:
        p["music"] = rel


def owns(uid: int, pid: str) -> bool:
    return repo.owner_of(pid) == uid


def delete_project(pid: str) -> None:
    repo.delete(pid)
    media_files.delete_dir(pid)


def public_file(pid: str, rel: str) -> Path | None:
    """A media file the owner may download (never project.json, never outside the ad folder)."""
    f = media_files.resolve_file(pid, rel)
    return f if f and f.name != "project.json" else None


def remove_photo(pid: str, k: int) -> None:
    with edit(pid) as p:
        rel = p["photos"].pop(k)
        p["fal_urls"].pop(rel, None)
    media_files.delete_file(pid, rel)


def is_busy(p: dict) -> bool:
    """True while any step of the ad is generating."""
    if "running" in (p["script_st"], p["actor"]["st"], p["final"]["st"], (p.get("place") or {}).get("st")):
        return True
    sc = p.get("script") or {}
    return any(l["st"] == "running" for l in sc.get("lines", [])) or \
        any("running" in (s["st_image"], s["st_clip"]) for s in sc.get("scenes", []))


def has_error(p: dict) -> bool:
    """True when a step's last try failed (and hasn't been redone yet)."""
    if "error" in (p["script_st"], p["actor"]["st"], p["final"]["st"], (p.get("place") or {}).get("st")):
        return True
    sc = p.get("script") or {}
    return any(l["st"] == "error" for l in sc.get("lines", [])) or \
        any("error" in (s["st_image"], s["st_clip"]) for s in sc.get("scenes", []))


def is_ready(p: dict) -> bool:
    """Everything the video is made from is made (every voice, every clip): it plays in the live preview and can
    be downloaded. Building the MP4 is only for downloading it (decision 010)."""
    sc = p.get("script") or {}
    lines, scenes = sc.get("lines", []), sc.get("scenes", [])
    return bool(scenes) and all(s.get("clip") for s in scenes) and all(l.get("converted") for l in lines)


def status(p: dict) -> str:
    """One word for the sidebar dot: working, error, ready or draft."""
    if is_busy(p):
        return "working"
    if has_error(p):
        return "error"
    return "ready" if is_ready(p) else "draft"


def public_state(p: dict) -> dict:
    return {k: v for k, v in p.items() if k not in PRIVATE_KEYS}


def summary(p: dict) -> dict:
    """Short info for a home page card."""
    sc = p.get("script") or {}
    lines, scenes = sc.get("lines", []), sc.get("scenes", [])
    done = [
        bool(p.get("photos")),
        bool(sc),
        bool(lines) and all(l.get("converted") for l in lines),
        bool(p.get("actor", {}).get("image")),
        bool(ad_places(p)) or any(s.get("image") for s in scenes),   # required (older ads made without one stay open)
        bool(scenes) and all(s.get("clip") for s in scenes),
        is_ready(p),                                    # the last step: ready to watch and download
    ]
    thumb = p.get("actor", {}).get("image") or next((s["image"] for s in scenes if s.get("image")), "") \
        or (p.get("photos") or [""])[0]
    return {"id": p["id"], "name": p["name"], "brand": p.get("brand", ""), "created": p["created"],
            "done": done, "thumb": thumb, "photo": (p.get("photos") or [""])[0], "video": p.get("final", {}).get("video", ""),
            "status": status(p), "ready": is_ready(p),
            # the last downloaded MP4 is still the ad as it is now (else: changed since)
            "fresh": bool(p.get("final", {}).get("video")) and p["final"].get("of") == final_inputs(p),
            }


def summaries_for(owner_id: int) -> list[dict]:
    return [summary(p) for p in _states_for(owner_id) if not p.get("workspace")]


def ad_places(p: dict) -> list[dict]:
    """The ad's places ({image, description, from_place}), in order; older ads had a single "place"."""
    if p.get("places") is not None:
        return p["places"]
    one = p.get("place") or {}
    return [{"image": one["image"], "description": one.get("description", ""), "from_place": one.get("from_place")}] \
        if one.get("image") else []


def set_places(p: dict, places: list[dict]) -> None:
    """Saves the ad's places; "place" keeps mirroring the first one for older code."""
    p["places"] = places
    first = places[0] if places else {}
    p.setdefault("place", {"image": "", "options": [], "st": "idle", "err": "", "description": ""})
    p["place"].update(image=first.get("image", ""), description=first.get("description", ""),
                      from_place=first.get("from_place"), options=[])


def remove_place(pid: str, k: int) -> None:
    """Takes a place out of the ad: its scenes go to the first place."""
    from .errors import AppError
    with edit(pid) as p:
        pls = list(ad_places(p))
        if not 0 <= k < len(pls):
            raise AppError("not_found")
        pls.pop(k)
        set_places(p, pls)
        for sc in (p.get("script") or {}).get("scenes", []):
            at = sc.get("place")
            if isinstance(at, int):
                at = None if at == k else at - 1 if at > k else at
                sc["place"] = at or None            # the first place is written as None


def scene_place(pid: str, j: int, k: int | None) -> None:
    """Which of the ad's places scene j happens in (None: the first one)."""
    from .errors import AppError
    with edit(pid) as p:
        scenes = (p.get("script") or {}).get("scenes", [])
        if not 0 <= j < len(scenes) or (k is not None and not 0 <= k < len(ad_places(p))):
            raise AppError("not_found")
        scenes[j]["place"] = k or None


def scene_actor(pid: str, j: int, cast: dict | None) -> None:
    """Who plays scene j: {"image", "from_actor"} for a library actor of its own, None for the ad's actor."""
    from .errors import AppError
    with edit(pid) as p:
        scenes = (p.get("script") or {}).get("scenes", [])
        if not 0 <= j < len(scenes):
            raise AppError("not_found")
        scenes[j]["cast"] = cast


# --- scenes by id (decision 009): a job finds its scene by id, so a scene that moves meanwhile is still the one
def sid_at(p: dict, j: int) -> str:
    """The id of the scene at position j (refused when there is none)."""
    scenes = (p.get("script") or {}).get("scenes", [])
    if not 0 <= j < len(scenes):
        raise errors.AppError("not_found")
    return scenes[j]["id"]


def sid_of_line(p: dict, i: int) -> str:
    """The id of the scene that says line i."""
    for s in (p.get("script") or {}).get("scenes", []):
        if s.get("line") == i:
            return s["id"]
    raise errors.AppError("not_found")


def at(p: dict, sid: str) -> int:
    """Where scene `sid` is now (refused when it was deleted)."""
    for j, s in enumerate((p.get("script") or {}).get("scenes", [])):
        if s["id"] == sid:
            return j
    raise errors.AppError("not_found")


def scene_of(p: dict, sid: str) -> dict:
    return p["script"]["scenes"][at(p, sid)]


def line_of(p: dict, sid: str) -> dict | None:
    """The words scene `sid` says (its line), or None for a scene without words."""
    s = scene_of(p, sid)
    return p["script"]["lines"][s["line"]] if s.get("line") is not None else None


def workspace(owner_id: int) -> str:
    """The account's hidden workspace: where actors and places are made from the library pages, with the same
    steps (credits, costs, resume) as in an ad. Never listed among the ads."""
    for st in _states_for(owner_id):
        if st.get("workspace"):
            return st["id"]
    st = new_project("Library", "", "", owner_id)
    with edit(st["id"]) as p:
        p["workspace"] = True
        p["script"] = {"actor_prompt": "", "sheet": {}, "lines": [], "scenes": []}
    return st["id"]


def _interrupt(state: dict) -> bool:
    msg = notice("interrupted")
    changed = False

    def fix(item: dict, key: str, err_key: str = "err"):
        nonlocal changed
        if item.get(key) == "running":
            item[key], item[err_key], changed = "error", msg, True

    fix(state, "script_st", "script_err")
    fix(state["actor"], "st")
    if state.get("place"):
        fix(state["place"], "st")
    fix(state["final"], "st")
    for l in (state.get("script") or {}).get("lines", []):
        fix(l, "st")
    for sc in (state.get("script") or {}).get("scenes", []):
        fix(sc, "st_image")
        fix(sc, "st_clip")
    return changed


def recover_interrupted() -> int:
    """At startup: a job that was running when the server stopped will never finish. Mark it failed."""
    return _update_all(_interrupt)


def fresh_line(text: str) -> dict:
    return {"text": text, "recording": "", "converted": "", "duration": 0.0, "st": "idle", "err": ""}


def fresh_scene(s: dict) -> dict:
    return {
        "type": s.get("type", "broll"),
        "line": s.get("line"),
        "image_prompt": s.get("image_prompt", ""),
        "motion_prompt": s.get("motion_prompt", ""),
        "overlay": s.get("overlay", ""),
        "duration": float(s.get("duration") or 3),
        "meaning": s.get("meaning", ""), "emotion": s.get("emotion", ""),
        "shot": s.get("shot", ""), "cue": s.get("cue", ""),
        "camera": s.get("camera", ""), "setting": s.get("setting", ""),
        "place": s.get("place") if isinstance(s.get("place"), int) and s.get("place") > 0 else None, "subtitles": s.get("subtitles", True) is not False,
        "note": s.get("note", "") or "",
        "image": "", "clip": "", "options": [],          # options: the starting pictures to choose from
        "st_image": "idle", "st_clip": "idle", "err": "",
    }


def set_script(pid: str, script: dict, refuse_busy: bool = False) -> None:
    """Replace the script. Keeps everything already paid for that still fits.

    Lines are matched by their text, not their place: adding, deleting or moving a line keeps the
    voice of every other line. A line whose words were edited keeps its recording and AI voice
    (the text is only what the person reads), with a notice to record again if the words changed.
    Scenes are matched by what they are (type, prompts and the line they show), so their images
    and clips follow them when lines or scenes move.

    refuse_busy: refused while a step of the ad is generating (a person's edit). A job that finishes
    writes into the lines and scenes by position: they must not move under it."""
    with edit(pid) as p:
        if refuse_busy and is_busy(p):
            raise errors.AppError("ad_busy")
        old = p.get("script") or {"lines": [], "scenes": []}
        new_texts = [l["text"] if isinstance(l, dict) else str(l) for l in script.get("lines", [])]
        moved: dict[int, int] = {}                    # old line index -> new line index
        for i, text in enumerate(new_texts):          # same words: the same line, wherever it is now
            k = next((k for k, ol in enumerate(old["lines"]) if k not in moved and ol["text"] == text), None)
            if k is not None:
                moved[k] = i
        taken = set(moved.values())
        for i in range(min(len(new_texts), len(old["lines"]))):   # edited words, same place: still that line
            if i not in taken and i not in moved:
                moved[i] = i
                taken.add(i)
        back = {v: k for k, v in moved.items()}
        lines = []
        for i, text in enumerate(new_texts):
            prev = old["lines"][back[i]] if i in back else None
            if prev is None:
                lines.append(fresh_line(text))
            elif prev["text"] == text:
                lines.append(prev)
            else:
                kept = {**prev, "text": text}
                if prev.get("recording") or prev.get("converted"):
                    kept["err"] = notice("text_changed", n=i + 1)
                lines.append(kept)
        scenes, used = [], set()
        for s in script.get("scenes", []):
            ns = fresh_scene(s)
            # the same scene: its id when the screen sent it back, else the same words and the same choices
            by_id = [k for k, prev in enumerate(old["scenes"]) if s.get("id") and prev.get("id") == s.get("id")]
            for k in by_id + [k for k in range(len(old["scenes"])) if k not in by_id]:
                prev = old["scenes"][k]
                if k in used:
                    continue
                pl = prev.get("line")
                same_line = (pl is None and ns["line"] is None) or (pl is not None and moved.get(pl) == ns["line"])
                same = all(prev.get(f, "") == ns[f] for f in ("type", "image_prompt", "motion_prompt", "shot"))
                if k in by_id or (same_line and same):
                    ns["id"] = prev["id"]                 # the scene keeps its id (and what only the timeline holds)
                    used.add(k)
                    # what was made still fits, or the scene was changed: it keeps what was made (paid for), and
                    # its fingerprint marks it out of date (view: "outdated") so the person decides to remake it.
                    # Undo then gets it back as it was. Parts made before fingerprints are dropped, as before.
                    if (same_line and same) or (k in by_id and (prev.get("picture_hash") or prev.get("video_hash"))):
                        for f in ("image", "clip", "st_image", "st_clip"):
                            ns[f] = prev[f]
                        for f in ("picture_hash", "video_hash"):
                            if prev.get(f):
                                ns[f] = prev[f]
                        ns["made_from"] = prev.get("made_from")
                        ns["options"] = prev.get("options") or []
                    ns["cast"] = prev.get("cast")
                    if prev.get("face"):
                        ns["face"] = prev["face"]
                    break
            scenes.append(ns)
        p["script"] = {"actor_prompt": script.get("actor_prompt", ""), "sheet": script.get("sheet") or {},
                       "lines": lines, "scenes": scenes}
        if script.get("story") is not None:
            p["story"] = script["story"].strip()
        if old.get("actor_prompt") and old.get("actor_prompt") != script.get("actor_prompt"):
            p["actor"] = {"image": "", "st": "idle", "err": ""}
