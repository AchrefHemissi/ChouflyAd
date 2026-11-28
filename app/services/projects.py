"""Ads: their life cycle and progress rules (business logic only; storage is in repositories/)."""
import re
import time
import uuid
from pathlib import Path

from ..infrastructure import config
from ..repositories import media_files
from ..repositories import projects as repo
from ..repositories.projects import NotFound  # noqa: F401  (re-exported for callers)
from . import costs, credits, errors
from .errors import status as notice

# --- storage access, passed through ---------------------------------------------------------
load = repo.get          # load(pid) -> state dict (with "_version")
save = repo.save
edit = repo.edit         # with edit(pid) as state: ...
exists = repo.exists
owner_of = repo.owner_of
ids_for = repo.ids_for_owner
pdir = media_files.path  # the ad's media folder
ensure_media_dirs = media_files.ensure_dirs

# The placeholder names the app gives a new ad, in each interface language.
DEFAULT_NAMES = {"", "Untitled ad", "Nouvelle pub", "New ad", "إعلان جديد"}

# Internal working data that is not the user's content (never exported or shown).
PRIVATE_KEYS = {"fal_urls", "_version"}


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
        "music": "",
        "final": {"video": "", "st": "idle", "err": ""},
        "fal_urls": {},          # local file -> uploaded fal URL (cache)
    }


def new_project(name: str, brand: str, info: str, owner_id: int) -> dict:
    pid = time.strftime("%Y%m%d-%H%M%S-") + uuid.uuid4().hex[:6]
    media_files.ensure_dirs(pid)
    state = empty_state(pid, owner_id, name, brand, info)
    repo.insert(state)
    return state


def import_state(state: dict, owner_id: int) -> None:
    """Adds an ad that came from an older version, under owner_id."""
    state["owner_id"] = owner_id
    repo.insert(state)
    media_files.ensure_dirs(state["id"])


def view(pid: str) -> dict:
    """The ad as the app shows it: its progress, whether something is generating, and its total cost."""
    p = load(pid)
    out = public_state(p)
    out["busy"] = is_busy(p)
    # what this ad cost us, from the usage ledger (older ads also keep their earlier estimates)
    out["costs"] = [{"step": c["step"], "usd": c["usd"], "status": "estimate", "at": c["at"]} for c in p.get("costs", [])] \
        + costs.for_ad(pid)
    out["total_usd"] = round(sum(c["usd"] for c in out["costs"]), 4)
    out["total_tnd"] = costs.to_tnd(out["total_usd"])
    out["credits"] = credits.for_ad(pid)           # what the person sees: credits, not our cost
    return _for_viewer(out)


def _for_viewer(out: dict) -> dict:
    """Non-admins never see our provider costs, nor errors about our setup or suppliers."""
    if errors.viewer_admin.get():
        return out
    for k in ("costs", "total_usd", "total_tnd"):
        out.pop(k, None)
    out["script_err"] = errors.for_client(out.get("script_err"))
    for part in ("actor", "final"):
        if isinstance(out.get(part), dict):
            out[part]["err"] = errors.for_client(out[part].get("err"))
    sc = out.get("script") or {}
    for item in sc.get("lines", []) + sc.get("scenes", []):
        item["err"] = errors.for_client(item.get("err"))
    return out


def new_media_file(pid: str, folder: str, ext: str, stem: str | None = None) -> tuple[Path, str]:
    """A place to save an uploaded file: (absolute path, relative path to store in the ad)."""
    return media_files.new_file(pid, folder, f"{stem or uuid.uuid4().hex[:8]}{ext}")


def update_details(pid: str, fields: dict) -> None:
    allowed = {"name", "brand", "info", "voice_id"}
    with edit(pid) as p:
        for k, v in fields.items():
            if k in allowed:
                p[k] = v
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
    return repo.update_all(_auto_rename)


def add_photos(pid: str, rels: list[str]) -> None:
    with edit(pid) as p:
        p["photos"] += rels


def attach_recording(pid: str, i: int, rel: str) -> None:
    """A new recording for line i: its old AI voice no longer matches."""
    with edit(pid) as p:
        p["script"]["lines"][i].update(recording=rel, converted="", duration=0.0, st="idle", err="")


def attach_take(pid: str, rel: str) -> None:
    """One recording of the whole script: every line's AI voice will be redone from it."""
    with edit(pid) as p:
        p["take"] = rel
        for l in p["script"]["lines"]:
            l.update(recording="", converted="", duration=0.0, st="idle", err="")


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
    with repo.edit(pid) as p:
        rel = p["photos"].pop(k)
        p["fal_urls"].pop(rel, None)
    media_files.delete_file(pid, rel)


def is_busy(p: dict) -> bool:
    """True while any step of the ad is generating."""
    if "running" in (p["script_st"], p["actor"]["st"], p["final"]["st"]):
        return True
    sc = p.get("script") or {}
    return any(l["st"] == "running" for l in sc.get("lines", [])) or \
        any("running" in (s["st_image"], s["st_clip"]) for s in sc.get("scenes", []))


def has_error(p: dict) -> bool:
    """True when a step's last try failed (and hasn't been redone yet)."""
    if "error" in (p["script_st"], p["actor"]["st"], p["final"]["st"]):
        return True
    sc = p.get("script") or {}
    return any(l["st"] == "error" for l in sc.get("lines", [])) or \
        any("error" in (s["st_image"], s["st_clip"]) for s in sc.get("scenes", []))


def status(p: dict) -> str:
    """One word for the sidebar dot: working, error, ready or draft."""
    if is_busy(p):
        return "working"
    if has_error(p):
        return "error"
    return "ready" if p.get("final", {}).get("video") else "draft"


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
        bool(scenes) and all(s.get("clip") for s in scenes),
        bool(p.get("final", {}).get("video")),
    ]
    thumb = p.get("actor", {}).get("image") or next((s["image"] for s in scenes if s.get("image")), "") \
        or (p.get("photos") or [""])[0]
    return {"id": p["id"], "name": p["name"], "brand": p.get("brand", ""), "created": p["created"],
            "done": done, "thumb": thumb, "photo": (p.get("photos") or [""])[0], "video": p.get("final", {}).get("video", ""),
            "status": status(p),
            }


def summaries_for(owner_id: int) -> list[dict]:
    return [summary(p) for p in repo.states_for_owner(owner_id)]


def _interrupt(state: dict) -> bool:
    msg = notice("interrupted")
    changed = False

    def fix(item: dict, key: str, err_key: str = "err"):
        nonlocal changed
        if item.get(key) == "running":
            item[key], item[err_key], changed = "error", msg, True

    fix(state, "script_st", "script_err")
    fix(state["actor"], "st")
    fix(state["final"], "st")
    for l in (state.get("script") or {}).get("lines", []):
        fix(l, "st")
    for sc in (state.get("script") or {}).get("scenes", []):
        fix(sc, "st_image")
        fix(sc, "st_clip")
    return changed


def recover_interrupted() -> int:
    """At startup: a job that was running when the server stopped will never finish. Mark it failed."""
    return repo.update_all(_interrupt)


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
        "image": "", "clip": "",
        "st_image": "idle", "st_clip": "idle", "err": "",
    }


def set_script(pid: str, script: dict) -> None:
    """Replace the script. Keeps already-made media when an item did not change."""
    with edit(pid) as p:
        old = p.get("script") or {"lines": [], "scenes": []}
        lines = []
        for i, l in enumerate(script.get("lines", [])):
            text = l["text"] if isinstance(l, dict) else str(l)
            prev = old["lines"][i] if i < len(old["lines"]) else None
            if prev and prev["text"] == text:
                lines.append(prev)
            else:
                nl = fresh_line(text)
                if prev and prev.get("recording"):
                    nl["err"] = notice("text_changed", n=i + 1)
                lines.append(nl)
        scenes = []
        for j, s in enumerate(script.get("scenes", [])):
            prev = old["scenes"][j] if j < len(old["scenes"]) else None
            ns = fresh_scene(s)
            if prev and all(prev.get(k) == ns[k] for k in ("type", "line", "image_prompt", "motion_prompt")):
                for k in ("image", "clip", "st_image", "st_clip"):
                    ns[k] = prev[k]
            scenes.append(ns)
        p["script"] = {"actor_prompt": script.get("actor_prompt", ""), "lines": lines, "scenes": scenes}
        if old.get("actor_prompt") and old.get("actor_prompt") != script.get("actor_prompt"):
            p["actor"] = {"image": "", "st": "idle", "err": ""}
