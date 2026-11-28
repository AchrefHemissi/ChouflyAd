"""An ad's progress, stored in the database (projects.state), plus its media folder on disk.

Every change goes through edit(): load the row, change the dict, save it back with version + 1.
A per-ad lock (and SELECT ... FOR UPDATE on PostgreSQL) keeps parallel background jobs from
overwriting each other's updates.
"""
import copy
import shutil
import threading
import time
import uuid
from contextlib import contextmanager
from pathlib import Path

from sqlalchemy import select

from .. import db
from ..config import MEDIA_DIR
from ..models import Project

MEDIA_SUBDIRS = ("uploads", "audio", "images", "clips", "out", "tmp")

_locks: dict[str, threading.RLock] = {}
_locks_guard = threading.Lock()


class NotFound(Exception):
    pass


def _lock(pid: str) -> threading.RLock:
    with _locks_guard:
        return _locks.setdefault(pid, threading.RLock())


def pdir(pid: str) -> Path:
    """The ad's media folder (photos, recordings, images, clips, videos)."""
    p = (MEDIA_DIR / pid).resolve()
    if MEDIA_DIR.resolve() not in p.parents:
        raise ValueError("bad project id")
    return p


def ensure_media_dirs(pid: str) -> None:
    for sub in MEDIA_SUBDIRS:
        (pdir(pid) / sub).mkdir(parents=True, exist_ok=True)


def empty_state(pid: str, owner_id: int, name: str, brand: str, info: str) -> dict:
    return {
        "id": pid,
        "owner_id": owner_id,
        "name": name or "Untitled ad",
        "brand": brand,
        "info": info,
        "created": time.time(),
        "photos": [],
        "voice_id": "",
        "script": None,          # {"actor_prompt", "lines": [...], "scenes": [...]}
        "script_st": "idle",
        "script_err": "",
        "actor": {"image": "", "st": "idle", "err": ""},
        "music": "",
        "final": {"video": "", "st": "idle", "err": ""},
        "fal_urls": {},          # local file -> uploaded fal URL (cache)
        "costs": [],             # [{"step", "usd", "at"}]
    }


def new_project(name: str, brand: str, info: str, owner_id: int) -> dict:
    pid = time.strftime("%Y%m%d-%H%M%S-") + uuid.uuid4().hex[:6]
    ensure_media_dirs(pid)
    state = empty_state(pid, owner_id, name, brand, info)
    insert(state)
    return state


def insert(state: dict) -> None:
    now = time.time()
    with db.session() as s:
        s.add(Project(id=state["id"], owner_id=state["owner_id"], name=state.get("name", "")[:120],
                      state=state, version=1, created_at=state.get("created", now), updated_at=now))


def exists(pid: str) -> bool:
    with db.session() as s:
        return s.get(Project, pid) is not None


def owner_of(pid: str) -> int | None:
    with db.session() as s:
        return s.scalar(select(Project.owner_id).where(Project.id == pid))


def load(pid: str) -> dict:
    with db.session() as s:
        row = s.get(Project, pid)
        if row is None:
            raise NotFound(pid)
        state = copy.deepcopy(row.state)
    state["_version"] = row.version
    return state


def _write(s, row: Project, state: dict) -> None:
    state = {k: v for k, v in state.items() if k != "_version"}
    row.state = state                      # a new dict, so SQLAlchemy sees the change
    row.name = (state.get("name") or "")[:120]
    row.version += 1
    row.updated_at = time.time()


def save(state: dict) -> None:
    with _lock(state["id"]), db.session() as s:
        row = s.get(Project, state["id"])
        if row is None:
            raise NotFound(state["id"])
        _write(s, row, copy.deepcopy(state))


@contextmanager
def edit(pid: str):
    """with edit(pid) as p: p["x"] = 1   -> loads, lets you change, saves (in one transaction)."""
    with _lock(pid), db.session() as s:
        row = s.execute(select(Project).where(Project.id == pid).with_for_update()).scalar_one_or_none()
        if row is None:
            raise NotFound(pid)
        state = copy.deepcopy(row.state)
        yield state
        _write(s, row, state)


def delete_project(pid: str) -> None:
    with db.session() as s:
        row = s.get(Project, pid)
        if row is not None:
            s.delete(row)
    shutil.rmtree(pdir(pid), ignore_errors=True)


def is_busy(p: dict) -> bool:
    """True while any step of the ad is generating."""
    if "running" in (p["script_st"], p["actor"]["st"], p["final"]["st"]):
        return True
    sc = p.get("script") or {}
    return any(l["st"] == "running" for l in sc.get("lines", [])) or \
        any("running" in (s["st_image"], s["st_clip"]) for s in sc.get("scenes", []))


def ids_for(owner_id: int) -> list[str]:
    with db.session() as s:
        return list(s.scalars(select(Project.id).where(Project.owner_id == owner_id)))


def _summary(p: dict) -> dict:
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
            "done": done, "thumb": thumb, "video": p.get("final", {}).get("video", ""),
            "cost_usd": round(sum(c["usd"] for c in p.get("costs", [])), 3)}


def summaries_for(owner_id: int) -> list[dict]:
    """Short info for the home page cards, newest first."""
    with db.session() as s:
        rows = s.scalars(select(Project).where(Project.owner_id == owner_id).order_by(Project.created_at.desc())).all()
        return [_summary(r.state) for r in rows]


def _interrupt(state: dict) -> bool:
    msg = "Interrupted (the server restarted). Try again."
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
    n = 0
    with db.session() as s:
        for row in s.scalars(select(Project)).all():
            state = copy.deepcopy(row.state)
            if _interrupt(state):
                _write(s, row, state)
                n += 1
    return n


def add_cost(pid: str, step: str, usd: float) -> None:
    with edit(pid) as p:
        p["costs"].append({"step": step, "usd": round(usd, 4), "at": time.time()})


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
                    nl["err"] = "Text changed: record this line again."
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
