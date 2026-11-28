"""Everything about one user's ads: create, edit, generate, delete."""
import uuid
from pathlib import Path

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile

from .. import config
from ..deps import current_user, owned_project
from ..schemas import ProjectUpdate, ScriptIn
from ..services import jobs, script_writer, store, users

router = APIRouter(prefix="/api/projects", tags=["projects"])

IMAGE_TYPES = {".jpg", ".jpeg", ".png", ".webp"}
AUDIO_TYPES = {".webm", ".ogg", ".wav", ".mp3", ".m4a", ".mp4", ".aac"}
MAX_IMAGE = 15 * 1024 * 1024
MAX_AUDIO = 30 * 1024 * 1024


# ---------------------------------------------------------------- helpers
def is_busy(p: dict) -> bool:
    if "running" in (p["script_st"], p["actor"]["st"], p["final"]["st"]):
        return True
    sc = p.get("script") or {}
    return any(l["st"] == "running" for l in sc.get("lines", [])) or \
        any("running" in (s["st_image"], s["st_clip"]) for s in sc.get("scenes", []))


def present(pid: str) -> dict:
    """The project as the UI sees it (fresh from disk, internals removed)."""
    p = store.load(pid)
    p["busy"] = is_busy(p)
    p["total_usd"] = round(sum(c["usd"] for c in p["costs"]), 3)
    p["total_tnd"] = round(p["total_usd"] * config.USD_TO_TND, 2)
    p.pop("fal_urls", None)
    return p


async def save_upload(up: UploadFile, dst: Path, max_bytes: int) -> None:
    size = 0
    with open(dst, "wb") as f:
        while chunk := await up.read(1 << 20):
            size += len(chunk)
            if size > max_bytes:
                f.close()
                dst.unlink(missing_ok=True)
                raise HTTPException(413, f"File too large (max {max_bytes // (1024 * 1024)} MB)")
            f.write(chunk)


async def save_photos(pid: str, photos: list[UploadFile]) -> list[str]:
    d, saved = store.pdir(pid), []
    for up in photos:
        ext = Path(up.filename or "").suffix.lower()
        if ext not in IMAGE_TYPES:
            continue
        dst = d / "uploads" / f"product_{uuid.uuid4().hex[:8]}{ext}"
        await save_upload(up, dst, MAX_IMAGE)
        saved.append(str(dst.relative_to(d)))
    return saved


def audio_ext(up: UploadFile, default: str = "") -> str:
    ext = Path(up.filename or "").suffix.lower() or default
    if ext not in AUDIO_TYPES:
        raise HTTPException(400, "Unsupported audio type")
    return ext


def need_script(p: dict) -> dict:
    if not p["script"]:
        raise HTTPException(400, "Write the script first")
    return p["script"]


def check_index(items: list, i: int, what: str) -> None:
    if not 0 <= i < len(items):
        raise HTTPException(404, f"{what} not found")


# ---------------------------------------------------------------- list / create / read / update / delete
@router.get("")
def list_projects(user: dict = Depends(current_user)):
    return store.summaries(users.project_ids(user["id"]))


@router.post("", status_code=201)
async def create_project(name: str = Form(""), brand: str = Form(""), info: str = Form(""),
                         photos: list[UploadFile] = File(default=[]), user: dict = Depends(current_user)):
    p = store.new_project(name[:120], brand[:120], info[:5000], owner_id=user["id"])
    users.add_project(p["id"], user["id"])
    saved = await save_photos(p["id"], photos)
    with store.edit(p["id"]) as pp:
        pp["photos"] = saved
        pp["voice_id"] = config.ELEVENLABS_VOICE_ID
    return present(p["id"])


@router.get("/{pid}")
def get_project(p: dict = Depends(owned_project)):
    return present(p["id"])


@router.put("/{pid}")
def update_project(body: ProjectUpdate, p: dict = Depends(owned_project)):
    with store.edit(p["id"]) as pp:
        for k, v in body.model_dump(exclude_none=True).items():
            pp[k] = v
    return present(p["id"])


@router.delete("/{pid}")
def delete_project(p: dict = Depends(owned_project)):
    if is_busy(p):
        raise HTTPException(409, "This ad is still generating. Wait for it to finish, then delete it.")
    store.delete_project(p["id"])
    users.remove_project(p["id"])
    return {"ok": True}


# ---------------------------------------------------------------- photos
@router.post("/{pid}/photos")
async def add_photos(photos: list[UploadFile] = File(...), p: dict = Depends(owned_project)):
    new = await save_photos(p["id"], photos)
    with store.edit(p["id"]) as pp:
        pp["photos"] += new
    return present(p["id"])


@router.delete("/{pid}/photos/{k}")
def delete_photo(k: int, p: dict = Depends(owned_project)):
    check_index(p["photos"], k, "Photo")
    with store.edit(p["id"]) as pp:
        rel = pp["photos"].pop(k)
        pp["fal_urls"].pop(rel, None)
    (store.pdir(p["id"]) / rel).unlink(missing_ok=True)
    return present(p["id"])


# ---------------------------------------------------------------- script
@router.post("/{pid}/script/generate", status_code=202)
def generate_script(p: dict = Depends(owned_project)):
    jobs.script(p["id"])
    return {"ok": True}


@router.put("/{pid}/script")
def save_script(body: ScriptIn, p: dict = Depends(owned_project)):
    script = body.model_dump()
    try:
        script_writer.validate(script)
    except ValueError as e:
        raise HTTPException(400, str(e))
    store.set_script(p["id"], script)
    return present(p["id"])


# ---------------------------------------------------------------- voice
@router.post("/{pid}/lines/{i}/recording", status_code=202)
async def upload_recording(i: int, audio: UploadFile = File(...), p: dict = Depends(owned_project)):
    check_index(need_script(p)["lines"], i, "Line")
    d = store.pdir(p["id"])
    dst = d / "audio" / f"line{i}_rec{audio_ext(audio, '.webm')}"
    await save_upload(audio, dst, MAX_AUDIO)
    with store.edit(p["id"]) as pp:
        pp["script"]["lines"][i].update(recording=str(dst.relative_to(d)), converted="", duration=0.0, st="idle", err="")
    jobs.voice(p["id"], i)  # convert straight away
    return {"ok": True}


@router.post("/{pid}/lines/{i}/convert", status_code=202)
def convert_line(i: int, p: dict = Depends(owned_project)):
    check_index(need_script(p)["lines"], i, "Line")
    jobs.voice(p["id"], i)
    return {"ok": True}


# ---------------------------------------------------------------- actor, images, clips
@router.post("/{pid}/actor", status_code=202)
def make_actor(p: dict = Depends(owned_project)):
    need_script(p)
    jobs.actor(p["id"])
    return {"ok": True}


@router.post("/{pid}/scenes/{j}/image", status_code=202)
def make_scene_image(j: int, p: dict = Depends(owned_project)):
    check_index(need_script(p)["scenes"], j, "Scene")
    jobs.scene_image(p["id"], j)
    return {"ok": True}


@router.post("/{pid}/scenes/{j}/clip", status_code=202)
def make_scene_clip(j: int, p: dict = Depends(owned_project)):
    check_index(need_script(p)["scenes"], j, "Scene")
    jobs.scene_clip(p["id"], j)
    return {"ok": True}


@router.post("/{pid}/images/all", status_code=202)
def make_all_images(p: dict = Depends(owned_project)):
    for j, s in enumerate(need_script(p)["scenes"]):
        if not s["image"] and s["st_image"] != "running":
            jobs.scene_image(p["id"], j)
    return {"ok": True}


@router.post("/{pid}/clips/all", status_code=202)
def make_all_clips(p: dict = Depends(owned_project)):
    for j, s in enumerate(need_script(p)["scenes"]):
        if s["image"] and not s["clip"] and s["st_clip"] != "running":
            jobs.scene_clip(p["id"], j)
    return {"ok": True}


# ---------------------------------------------------------------- music & final video
@router.post("/{pid}/music")
async def add_music(audio: UploadFile = File(...), p: dict = Depends(owned_project)):
    d = store.pdir(p["id"])
    dst = d / "uploads" / f"music{audio_ext(audio)}"
    await save_upload(audio, dst, MAX_AUDIO)
    with store.edit(p["id"]) as pp:
        pp["music"] = str(dst.relative_to(d))
    return present(p["id"])


@router.delete("/{pid}/music")
def remove_music(p: dict = Depends(owned_project)):
    with store.edit(p["id"]) as pp:
        pp["music"] = ""
    return present(p["id"])


@router.post("/{pid}/final", status_code=202)
def build_video(p: dict = Depends(owned_project)):
    need_script(p)
    jobs.final(p["id"])
    return {"ok": True}
