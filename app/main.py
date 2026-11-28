"""Web server. Run:  python run.py   then open http://127.0.0.1:8000"""
import re
import shutil
import uuid
from pathlib import Path

from fastapi import Body, FastAPI, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from . import config, generators, jobs, media, script_writer, store

app = FastAPI(title="chouflyAd")
STATIC = Path(__file__).parent / "static"
ALLOWED_IMG = {".jpg", ".jpeg", ".png", ".webp"}
ALLOWED_AUDIO = {".webm", ".ogg", ".wav", ".mp3", ".m4a", ".mp4", ".aac"}


def _safe_name(name: str) -> str:
    return re.sub(r"[^A-Za-z0-9._-]", "_", name or "file")[-80:]


def _get(pid):
    try:
        return store.load(pid)
    except (FileNotFoundError, ValueError):
        raise HTTPException(404, "Project not found")


def _busy(p) -> bool:
    if p["script_st"] == "running" or p["actor"]["st"] == "running" or p["final"]["st"] == "running":
        return True
    sc = p.get("script") or {}
    return any(l["st"] == "running" for l in sc.get("lines", [])) or \
        any("running" in (s["st_image"], s["st_clip"]) for s in sc.get("scenes", []))


# ---------------------------------------------------------------- info
@app.get("/api/config")
def get_config():
    return {"mock": config.MOCK_MODE, "ffmpeg": media.check_ffmpeg(),
            "keys": {"anthropic": bool(config.ANTHROPIC_API_KEY), "elevenlabs": bool(config.ELEVENLABS_API_KEY),
                     "fal": bool(config.FAL_KEY)},
            "default_voice": config.ELEVENLABS_VOICE_ID, "usd_to_tnd": config.USD_TO_TND,
            "cost_image": config.COST["image"]}


@app.get("/api/voices")
def voices():
    try:
        return generators.list_voices()
    except Exception as e:  # noqa: BLE001
        raise HTTPException(502, f"Could not load voices: {e}")


# ---------------------------------------------------------------- projects
@app.get("/api/projects")
def projects():
    return store.list_projects()


@app.post("/api/projects")
async def create(name: str = Form(""), brand: str = Form(""), info: str = Form(""),
                 photos: list[UploadFile] = File(default=[])):
    p = store.new_project(name, brand, info)
    d = store.pdir(p["id"])
    saved = []
    for k, up in enumerate(photos):
        ext = Path(up.filename or "").suffix.lower()
        if ext not in ALLOWED_IMG:
            continue
        dst = d / "uploads" / f"product_{uuid.uuid4().hex[:8]}{ext}"
        dst.write_bytes(await up.read())
        saved.append(str(dst.relative_to(d)))
    with store.edit(p["id"]) as pp:
        pp["photos"] = saved
        pp["voice_id"] = config.ELEVENLABS_VOICE_ID
    return store.load(p["id"])


@app.get("/api/projects/{pid}")
def get_project(pid: str):
    p = _get(pid)
    p["busy"] = _busy(p)
    p["total_usd"] = round(sum(c["usd"] for c in p["costs"]), 3)
    p["total_tnd"] = round(p["total_usd"] * config.USD_TO_TND, 2)
    p.pop("fal_urls", None)
    return p


@app.put("/api/projects/{pid}")
def update_project(pid: str, data: dict = Body(...)):
    _get(pid)
    with store.edit(pid) as p:
        for k in ("name", "brand", "info", "voice_id"):
            if k in data:
                p[k] = str(data[k])
    return get_project(pid)


@app.post("/api/projects/{pid}/photos")
async def add_photos(pid: str, photos: list[UploadFile] = File(...)):
    p = _get(pid)
    d = store.pdir(pid)
    start = len(p["photos"])
    new = []
    for k, up in enumerate(photos):
        ext = Path(up.filename or "").suffix.lower()
        if ext in ALLOWED_IMG:
            dst = d / "uploads" / f"product_{uuid.uuid4().hex[:8]}{ext}"
            dst.write_bytes(await up.read())
            new.append(str(dst.relative_to(d)))
    with store.edit(pid) as pp:
        pp["photos"] += new
    return get_project(pid)


@app.delete("/api/projects/{pid}/photos/{k}")
def delete_photo(pid: str, k: int):
    p = _get(pid)
    if not 0 <= k < len(p["photos"]):
        raise HTTPException(404, "Photo not found")
    with store.edit(pid) as pp:
        rel = pp["photos"].pop(k)
        pp["fal_urls"].pop(rel, None)
    f = store.pdir(pid) / rel
    if f.is_file():
        f.unlink()
    return get_project(pid)


@app.delete("/api/projects/{pid}")
def delete_project(pid: str):
    p = _get(pid)
    if _busy(p):
        raise HTTPException(409, "This ad is still generating. Wait for it to finish, then delete it.")
    shutil.rmtree(store.pdir(pid))
    return {"ok": True}


# ---------------------------------------------------------------- script
@app.post("/api/projects/{pid}/script/generate")
def gen_script(pid: str):
    _get(pid)
    jobs.script(pid)
    return {"ok": True}


@app.put("/api/projects/{pid}/script")
def save_script(pid: str, script: dict = Body(...)):
    _get(pid)
    try:
        script_writer.validate(script)
    except ValueError as e:
        raise HTTPException(400, str(e))
    store.set_script(pid, script)
    return get_project(pid)


# ---------------------------------------------------------------- voice
@app.post("/api/projects/{pid}/lines/{i}/recording")
async def upload_recording(pid: str, i: int, audio: UploadFile = File(...)):
    p = _get(pid)
    if not p["script"] or i >= len(p["script"]["lines"]):
        raise HTTPException(404, "Line not found")
    ext = Path(audio.filename or "").suffix.lower() or ".webm"
    if ext not in ALLOWED_AUDIO:
        raise HTTPException(400, "Unsupported audio type")
    d = store.pdir(pid)
    dst = d / "audio" / f"line{i}_rec{ext}"
    dst.write_bytes(await audio.read())
    with store.edit(pid) as pp:
        pp["script"]["lines"][i].update(recording=str(dst.relative_to(d)), converted="", duration=0.0,
                                        st="idle", err="")
    jobs.voice(pid, i)  # convert straight away
    return {"ok": True}


@app.post("/api/projects/{pid}/lines/{i}/convert")
def convert(pid: str, i: int):
    _get(pid)
    jobs.voice(pid, i)
    return {"ok": True}


# ---------------------------------------------------------------- images & clips
@app.post("/api/projects/{pid}/actor")
def actor(pid: str):
    p = _get(pid)
    if not p["script"]:
        raise HTTPException(400, "Write the script first")
    jobs.actor(pid)
    return {"ok": True}


@app.post("/api/projects/{pid}/scenes/{j}/image")
def scene_image(pid: str, j: int):
    _get(pid)
    jobs.scene_image(pid, j)
    return {"ok": True}


@app.post("/api/projects/{pid}/scenes/{j}/clip")
def scene_clip(pid: str, j: int):
    _get(pid)
    jobs.scene_clip(pid, j)
    return {"ok": True}


@app.post("/api/projects/{pid}/images/all")
def all_images(pid: str):
    p = _get(pid)
    for j, s in enumerate(p["script"]["scenes"]):
        if not s["image"] and s["st_image"] != "running":
            jobs.scene_image(pid, j)
    return {"ok": True}


@app.post("/api/projects/{pid}/clips/all")
def all_clips(pid: str):
    p = _get(pid)
    for j, s in enumerate(p["script"]["scenes"]):
        if s["image"] and not s["clip"] and s["st_clip"] != "running":
            jobs.scene_clip(pid, j)
    return {"ok": True}


# ---------------------------------------------------------------- music & final
@app.post("/api/projects/{pid}/music")
async def music(pid: str, audio: UploadFile = File(...)):
    _get(pid)
    ext = Path(audio.filename or "").suffix.lower()
    if ext not in ALLOWED_AUDIO:
        raise HTTPException(400, "Unsupported audio type")
    d = store.pdir(pid)
    dst = d / "uploads" / f"music{ext}"
    dst.write_bytes(await audio.read())
    with store.edit(pid) as p:
        p["music"] = str(dst.relative_to(d))
    return get_project(pid)


@app.delete("/api/projects/{pid}/music")
def no_music(pid: str):
    with store.edit(pid) as p:
        p["music"] = ""
    return get_project(pid)


@app.post("/api/projects/{pid}/final")
def final(pid: str):
    _get(pid)
    jobs.final(pid)
    return {"ok": True}


# ---------------------------------------------------------------- files & UI
@app.get("/files/{pid}/{rel:path}")
def files(pid: str, rel: str):
    d = store.pdir(pid)
    f = (d / rel).resolve()
    if d not in f.parents or not f.is_file():
        raise HTTPException(404)
    return FileResponse(f)


app.mount("/", StaticFiles(directory=STATIC, html=True), name="ui")
