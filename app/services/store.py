"""Projects are saved as folders: projects/<id>/project.json plus media files."""
import json
import shutil
import threading
import time
import uuid
from contextlib import contextmanager
from pathlib import Path

from ..config import PROJECTS_DIR

_locks: dict[str, threading.RLock] = {}
_locks_guard = threading.Lock()


def _lock(pid: str) -> threading.RLock:
    with _locks_guard:
        return _locks.setdefault(pid, threading.RLock())


def pdir(pid: str) -> Path:
    p = (PROJECTS_DIR / pid).resolve()
    if PROJECTS_DIR.resolve() not in p.parents:
        raise ValueError("bad project id")
    return p


def new_project(name: str, brand: str, info: str, owner_id: int) -> dict:
    pid = time.strftime("%Y%m%d-%H%M%S-") + uuid.uuid4().hex[:4]
    d = pdir(pid)
    for sub in ("uploads", "audio", "images", "clips", "out", "tmp"):
        (d / sub).mkdir(parents=True, exist_ok=True)
    project = {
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
    save(project)
    return project


def load(pid: str) -> dict:
    with _lock(pid):
        return json.loads((pdir(pid) / "project.json").read_text(encoding="utf-8"))


def save(project: dict) -> None:
    pid = project["id"]
    with _lock(pid):
        f = pdir(pid) / "project.json"
        tmp = f.with_suffix(".tmp")
        tmp.write_text(json.dumps(project, ensure_ascii=False, indent=2), encoding="utf-8")
        tmp.replace(f)


@contextmanager
def edit(pid: str):
    """with edit(pid) as p: p["x"] = 1   -> loads, lets you change, saves."""
    with _lock(pid):
        p = load(pid)
        yield p
        save(p)


def all_project_ids() -> list[str]:
    return [f.parent.name for f in PROJECTS_DIR.glob("*/project.json")]


def delete_project(pid: str) -> None:
    shutil.rmtree(pdir(pid))


def summaries(ids: list[str]) -> list[dict]:
    """Short info for the home page cards (newest first)."""
    out = []
    for f in sorted((PROJECTS_DIR / i / "project.json" for i in ids), reverse=True):
        if not f.is_file():
            continue
        try:
            p = json.loads(f.read_text(encoding="utf-8"))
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
            out.append({"id": p["id"], "name": p["name"], "brand": p.get("brand", ""), "created": p["created"],
                        "done": done, "thumb": thumb, "video": p.get("final", {}).get("video", ""),
                        "cost_usd": round(sum(c["usd"] for c in p.get("costs", [])), 3)})
        except Exception:
            continue
    return out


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
