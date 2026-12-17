"""Everything about one user's ads: create, edit, generate, delete."""
import contextvars
import json
import logging
import queue
import threading
import uuid
from pathlib import Path

from fastapi import APIRouter, Depends, File, Form, UploadFile
from fastapi.responses import StreamingResponse
from pydantic import ValidationError
from starlette.concurrency import run_in_threadpool

from ..deps import current_user, owned_project
from ..schemas import AskIn, ActorIn, PlaceIn, ProjectUpdate, ScriptIn, SceneActorIn, SceneLibPlaceIn, ScenePlaceIn, TextIn, UseActorIn, UsePlaceIn
from ...infrastructure import config
from ...services import actors, assistant, background, brands, credits, crew, jobs, limits, places, projects, script_writer
from ...services.errors import AppError, for_client

router = APIRouter(prefix="/api/projects", tags=["projects"])

IMAGE_TYPES = {".jpg", ".jpeg", ".png", ".webp"}
AUDIO_TYPES = {".webm", ".ogg", ".wav", ".mp3", ".m4a", ".mp4", ".aac"}
MAX_IMAGE = 15 * 1024 * 1024
MAX_AUDIO = 30 * 1024 * 1024


# ---------------------------------------------------------------- helpers (HTTP: validating and receiving files)
async def save_upload(up: UploadFile, dst: Path, max_bytes: int) -> None:
    size = 0
    with open(dst, "wb") as f:
        while chunk := await up.read(1 << 20):
            size += len(chunk)
            if size > max_bytes:
                f.close()
                dst.unlink(missing_ok=True)
                raise AppError("file_too_large", mb=max_bytes // (1024 * 1024))
            f.write(chunk)


def check_photo_count(photos: list[UploadFile]) -> None:
    """Before anything is saved: each photo is at most 15 MB, so keep one request reasonable."""
    if len(photos) > limits.MAX_PHOTOS_PER_UPLOAD:
        raise AppError("too_many_files", max=limits.MAX_PHOTOS_PER_UPLOAD)


async def save_photos(pid: str, photos: list[UploadFile]) -> list[str]:
    check_photo_count(photos)
    saved = []
    for up in photos:
        ext = Path(up.filename or "").suffix.lower()
        if ext not in IMAGE_TYPES:
            continue
        dst, rel = projects.new_media_file(pid, "uploads", ext, stem=f"product_{uuid.uuid4().hex[:8]}")
        await save_upload(up, dst, MAX_IMAGE)
        saved.append(rel)
    return saved


def audio_ext(up: UploadFile, default: str = "") -> str:
    ext = Path(up.filename or "").suffix.lower() or default
    if ext not in AUDIO_TYPES:
        raise AppError("bad_audio_type")
    return ext


def need_script(p: dict) -> dict:
    if not p["script"]:
        raise AppError("script_first")
    return p["script"]


def check_index(items: list, i: int, what: str) -> None:
    if not 0 <= i < len(items):
        raise AppError("not_found")


# ---------------------------------------------------------------- list / create / read / update / delete
@router.get("")
def list_projects(user: dict = Depends(current_user)):
    return projects.summaries_for(user["id"])


def _look_at_photos(pid: str) -> None:
    """What the photos show and what is worth showing (#100), known by the time Copilot writes the scenes."""
    photos = projects.load(pid)["photos"]
    if photos and not config.MOCK_MODE:
        background.start(crew.strengths(pid, photos))


@router.post("", status_code=201)
async def create_project(name: str = Form(""), brand: str = Form(""), info: str = Form(""),
                         photos: list[UploadFile] = File(default=[]), user: dict = Depends(current_user)):
    check_photo_count(photos)                   # before the ad is made, so a refusal leaves nothing behind
    p = projects.new_project(name[:120], brand[:120], info[:5000], owner_id=user["id"])
    projects.add_photos(p["id"], await save_photos(p["id"], photos))
    _look_at_photos(p["id"])
    return projects.view(p["id"])


@router.get("/{pid}")
def get_project(p: dict = Depends(owned_project)):
    return projects.view(p["id"])


@router.put("/{pid}")
def update_project(body: ProjectUpdate, p: dict = Depends(owned_project), user: dict = Depends(current_user)):
    fields = body.model_dump(exclude_none=True)
    if fields.get("quality") == "hd" and not credits.hd_allowed(user["id"]):
        raise AppError("hd_paid_only")             # HD comes with a pack; the free trial makes Standard
    if fields.get("brand_id"):                     # one of the person's own brands: the ad takes its name
        fields["brand"] = brands.get_for(user["id"], fields["brand_id"])["name"]
    projects.update_details(p["id"], fields)
    assistant.confirm(p["id"], fields)              # chosen by hand: Copilot won't ask it (#80)
    return projects.view(p["id"])


@router.delete("/{pid}")
def delete_project(p: dict = Depends(owned_project)):
    if projects.is_busy(p):
        raise AppError("ad_busy")
    projects.delete_project(p["id"])
    return {"ok": True}


# ---------------------------------------------------------------- photos
@router.post("/{pid}/photos")
async def add_photos(photos: list[UploadFile] = File(...), p: dict = Depends(owned_project)):
    projects.add_photos(p["id"], await save_photos(p["id"], photos))
    _look_at_photos(p["id"])
    return projects.view(p["id"])


@router.delete("/{pid}/photos/{k}")
def delete_photo(k: int, p: dict = Depends(owned_project)):
    check_index(p["photos"], k, "Photo")
    projects.remove_photo(p["id"], k)
    return projects.view(p["id"])


# ---------------------------------------------------------------- script
@router.post("/{pid}/script/generate", status_code=202)
def generate_script(p: dict = Depends(owned_project)):
    if not config.SCRIPT_AI:
        raise AppError("script_ai_off")
    jobs.script(p["id"])
    return {"ok": True}


@router.post("/{pid}/script/split")
def split_script(body: TextIn, p: dict = Depends(owned_project)):
    """The whole text pasted at once -> lines and scenes, for the person to check before saving."""
    return script_writer.split_text(body.text, body.size)


@router.put("/{pid}/script")
def save_script(body: ScriptIn, p: dict = Depends(owned_project)):
    script = body.model_dump()
    script_writer.validate(script)   # raises AppError("line_empty", n=2) and so on
    projects.set_script(p["id"], script, refuse_busy=True)
    return projects.view(p["id"])


# ---------------------------------------------------------------- the assistant (#54)
def _assistant_savers(pid: str):
    """How the assistant's changes are saved: the same checks as the person's own edits."""
    def save_script(script: dict) -> None:
        try:
            script = ScriptIn(**script).model_dump()
        except ValidationError as e:                  # too many scenes, a field too long: refused, never a crash
            raise AppError("invalid_input") from e
        if script["scenes"]:
            script_writer.validate(script)
        projects.set_script(pid, script, refuse_busy=True)

    def save_details(fields: dict) -> None:
        projects.update_details(pid, fields)
    return save_script, save_details


def _cast(body: AskIn) -> dict | None:
    return body.cast.model_dump() if body.cast else None


def _chat(pid: str, data: dict) -> dict:
    return {"messages": data["messages"], "can_undo": bool(data.get("undo")), "project": projects.view(pid)}


@router.get("/{pid}/assistant")
def assistant_chat(p: dict = Depends(owned_project)):
    return _chat(p["id"], assistant.load(p["id"]))


@router.post("/{pid}/assistant")
def assistant_ask(body: AskIn, p: dict = Depends(owned_project), user: dict = Depends(current_user)):
    """The seller's message -> the AI's answer; its changes are applied at once (free, a daily limit)."""
    return _chat(p["id"], assistant.ask(p["id"], user["id"], body.message, body.lang,
                                        *_assistant_savers(p["id"]), cast=_cast(body)))


@router.post("/{pid}/assistant/stream")
def assistant_stream(body: AskIn, p: dict = Depends(owned_project), user: dict = Depends(current_user)):
    """The same, with the reply sent while the AI writes it: one JSON line per piece ({"t": "text", "text": the
    reply so far}), then {"t": "done", ...the chat} or {"t": "error", "detail": code, "params": {}}."""
    assistant.check(p["id"], user["id"])               # the day's limit, a busy ad: a plain error, before the stream
    pid, out = p["id"], queue.Queue()

    def work():
        try:
            data = assistant.ask(pid, user["id"], body.message, body.lang, *_assistant_savers(pid),
                                 on_reply=lambda text: out.put({"t": "text", "text": text}), cast=_cast(body))
            out.put({"t": "done", **_chat(pid, data)})
        except AppError as e:
            shown = for_client({"code": e.code, "params": e.params})
            out.put({"t": "error", "detail": shown["code"], "params": shown.get("params") or {}})
        except Exception:  # noqa: BLE001  (logged with the request's id, shown as "try again")
            logging.getLogger("choufly.assistant").exception("assistant stream failed pid=%s", pid)
            out.put({"t": "error", "detail": "try_again", "params": {}})
    threading.Thread(target=contextvars.copy_context().run, args=(work,), daemon=True).start()

    def lines():
        while True:
            ev = out.get()
            yield json.dumps(ev) + "\n"           # escaped: a stray half-emoji can never break the stream
            if ev["t"] != "text":
                return
    return StreamingResponse(lines(), media_type="application/x-ndjson", headers={"X-Accel-Buffering": "no"})


@router.post("/{pid}/assistant/undo")
def assistant_undo(p: dict = Depends(owned_project)):
    return _chat(p["id"], assistant.undo(p["id"], *_assistant_savers(p["id"])))


# ---------------------------------------------------------------- voice
@router.post("/{pid}/lines/{i}/recording")
async def upload_recording(i: int, audio: UploadFile = File(...), p: dict = Depends(owned_project),
                           user: dict = Depends(current_user)):
    if not user["voice_consent"]:
        raise AppError("voice_consent_required")
    check_index(need_script(p)["lines"], i, "Line")
    sid = projects.sid_of_line(p, i)                   # named by its scene's id, as every new file
    dst, rel = projects.new_media_file(p["id"], "audio", audio_ext(audio, ".webm"), stem=f"{sid}_rec")
    await save_upload(audio, dst, MAX_AUDIO)
    await run_in_threadpool(projects.attach_recording, p["id"], i, rel)   # ffmpeg: off the event loop
    # not converted yet: the person listens first, and pays only for the take they keep
    return projects.view(p["id"])


@router.post("/{pid}/take")
async def upload_take(audio: UploadFile = File(...), p: dict = Depends(owned_project),
                      user: dict = Depends(current_user)):
    """The whole script read in one go: cut into lines after the voice conversion."""
    if not user["voice_consent"]:
        raise AppError("voice_consent_required")
    need_script(p)
    dst, rel = projects.new_media_file(p["id"], "audio", audio_ext(audio, ".webm"), stem="take_rec")
    await save_upload(audio, dst, MAX_AUDIO)
    await run_in_threadpool(projects.attach_take, p["id"], rel)
    return projects.view(p["id"])     # converted only once the person confirms it


@router.post("/{pid}/take/convert", status_code=202)
def convert_take(p: dict = Depends(owned_project)):
    """The person listened to their take and keeps it: AI voice, then cut into lines."""
    need_script(p)
    if not p.get("take"):
        raise AppError("record_first", n=1)
    jobs.take(p["id"])
    return {"ok": True}


@router.post("/{pid}/lines/{i}/convert", status_code=202)
def convert_line(i: int, p: dict = Depends(owned_project)):
    check_index(need_script(p)["lines"], i, "Line")
    jobs.voice(p["id"], i)
    return {"ok": True}


# ---------------------------------------------------------------- actor, images, clips
@router.post("/{pid}/actor", status_code=202)
def make_actor(body: ActorIn | None = None, p: dict = Depends(owned_project)):
    """Without a description: the default actor (free once it exists). With one: a new face, paid once,
    then kept in the account's actor library."""
    need_script(p)
    jobs.actor(p["id"], body.description if body and body.description is not None else None)
    assistant.offer_used(p["id"], "new_actor")
    return {"ok": True}


@router.post("/{pid}/place", status_code=202)
def make_place(body: PlaceIn | None = None, p: dict = Depends(owned_project)):
    """The place of the ad, as pictures to choose from. Every scene picture is then made in it."""
    jobs.place(p["id"], body.description if body else None)
    assistant.offer_used(p["id"], "new_place")
    return {"ok": True}


@router.post("/{pid}/place/use")
def use_place(body: UsePlaceIn, p: dict = Depends(owned_project), user: dict = Depends(current_user)):
    """A place from the person's library (free)."""
    places.use(p["id"], user["id"], body.place_id)
    return projects.view(p["id"])


@router.delete("/{pid}/places/{k}")
def remove_place(k: int, p: dict = Depends(owned_project)):
    """Takes one of the ad's places out (its scenes go to the first place)."""
    projects.remove_place(p["id"], k)
    return projects.view(p["id"])


@router.put("/{pid}/scenes/{j}/place")
def set_scene_place(j: int, body: ScenePlaceIn, p: dict = Depends(owned_project)):
    """Which of the ad's places this scene happens in."""
    projects.scene_place(p["id"], j, body.place)
    return projects.view(p["id"])


@router.put("/{pid}/scenes/{j}/place-from-library")
def set_scene_library_place(j: int, body: SceneLibPlaceIn, p: dict = Depends(owned_project), user: dict = Depends(current_user)):
    """One of the person's places for this scene (it joins the ad; places no scene uses leave it)."""
    places.set_for_scene(p["id"], user["id"], j, body.place_id)
    return projects.view(p["id"])


@router.put("/{pid}/scenes/{j}/actor-from-library")
def set_scene_library_actor(j: int, body: SceneActorIn, p: dict = Depends(owned_project), user: dict = Depends(current_user)):
    """One of the person's actors plays this scene (or, with every, every scene). Free."""
    actors.use_for_scene(p["id"], user["id"], j, body.actor_id, body.every)
    return projects.view(p["id"])


@router.post("/{pid}/place/pick/{k}")
def pick_place(k: int, p: dict = Depends(owned_project)):
    jobs.pick_place(p["id"], k)
    return projects.view(p["id"])


@router.post("/{pid}/actor/pick/{k}")
def pick_actor(k: int, p: dict = Depends(owned_project)):
    """Choose one of the faces just made (free)."""
    jobs.pick_actor(p["id"], k)
    return projects.view(p["id"])


@router.post("/{pid}/actor/photo", status_code=202)
async def actor_from_photo(photo: UploadFile = File(...), consent: bool = Form(False), improve: bool = Form(True),
                           p: dict = Depends(owned_project), user: dict = Depends(current_user)):
    """The actor from a real person's photo. The person must confirm that person agreed to appear in ads."""
    if not consent:
        raise AppError("person_consent_required")
    ext = Path(photo.filename or "").suffix.lower()
    if ext not in IMAGE_TYPES:
        raise AppError("bad_image")
    dst, rel = projects.new_media_file(p["id"], "uploads", ext, stem=f"person_{uuid.uuid4().hex[:8]}")
    await save_upload(photo, dst, MAX_IMAGE)
    await run_in_threadpool(jobs.actor_from_photo, p["id"], user["id"], rel, improve)
    return projects.view(p["id"])


@router.post("/{pid}/actor/use")
def use_actor(body: UseActorIn, p: dict = Depends(owned_project), user: dict = Depends(current_user)):
    """An actor from the library: free, nothing is made."""
    need_script(p)
    actors.use(p["id"], user["id"], body.actor_id)
    return projects.view(p["id"])


@router.post("/{pid}/scenes/{j}/image", status_code=202)
def make_scene_image(j: int, p: dict = Depends(owned_project)):
    check_index(need_script(p)["scenes"], j, "Scene")
    jobs.scene_image(p["id"], j)
    assistant.offer_used(p["id"], "picture", j + 1)
    return {"ok": True}


@router.post("/{pid}/scenes/{j}/pick/{k}")
def pick_scene_image(j: int, k: int, p: dict = Depends(owned_project)):
    """Choose one of the scene's starting pictures (free)."""
    check_index(need_script(p)["scenes"], j, "Scene")
    jobs.pick_image(p["id"], j, k)
    return projects.view(p["id"])


@router.post("/{pid}/scenes/{j}/keep")
def keep_scene_image(j: int, p: dict = Depends(owned_project)):
    """The picture has a warning (the product doesn't look the same): keep it as it is."""
    check_index(need_script(p)["scenes"], j, "Scene")
    projects.keep_picture(p["id"], j)
    return projects.view(p["id"])


@router.post("/{pid}/scenes/{j}/clip", status_code=202)
def make_scene_clip(j: int, p: dict = Depends(owned_project)):
    check_index(need_script(p)["scenes"], j, "Scene")
    jobs.scene_clip(p["id"], j)
    assistant.offer_used(p["id"], "clip", j + 1)
    return {"ok": True}


@router.post("/{pid}/images/all", status_code=202)
def make_all_images(p: dict = Depends(owned_project)):
    need_script(p)
    jobs.all_missing_images(p["id"])
    assistant.offer_used(p["id"], "pictures")
    return {"ok": True}


@router.post("/{pid}/clips/all", status_code=202)
def make_all_clips(p: dict = Depends(owned_project)):
    need_script(p)
    jobs.all_missing_clips(p["id"])
    assistant.offer_used(p["id"], "clips")
    return {"ok": True}


# ---------------------------------------------------------------- music & final video
@router.post("/{pid}/music")
async def add_music(audio: UploadFile = File(...), p: dict = Depends(owned_project)):
    dst, rel = projects.new_media_file(p["id"], "uploads", audio_ext(audio), stem="music")
    await save_upload(audio, dst, MAX_AUDIO)
    await run_in_threadpool(projects.set_music, p["id"], rel)
    return projects.view(p["id"])


@router.delete("/{pid}/music")
def remove_music(p: dict = Depends(owned_project)):
    projects.set_music(p["id"], "")
    return projects.view(p["id"])


@router.post("/{pid}/preview")
def prepare_preview(p: dict = Depends(owned_project)):
    """Measures what the live preview still lacks (faces, voice loudness, the place's sound). Free.
    It runs on the job loop: the place's sound uses that loop's provider limits and HTTP client."""
    from ...services import background, preview
    background.run(preview.prepare(p["id"]))
    return projects.view(p["id"])


@router.post("/{pid}/final", status_code=202)
def build_video(p: dict = Depends(owned_project)):
    need_script(p)
    jobs.final(p["id"])
    return {"ok": True}
