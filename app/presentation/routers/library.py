"""The account's libraries, outside any ad: make actors and places once, reuse them in every ad.
Generations run in the account's hidden workspace (same credits, costs and resume as in an ad)."""
import uuid
from pathlib import Path

from fastapi import APIRouter, Depends, File, Form, UploadFile
from fastapi.responses import FileResponse
from pydantic import BaseModel

from ..deps import current_user
from ..schemas import ActorIn, PlaceIn
from ...services import jobs, places, projects
from ...services.errors import AppError
from .projects import IMAGE_TYPES, MAX_IMAGE, save_upload

router = APIRouter(tags=["library"])


def _ws(user: dict) -> str:
    return projects.workspace(user["id"])


def _state(pid: str) -> dict:
    v = projects.view(pid)
    return {"pid": pid, "actor": v["actor"], "place": v.get("place") or {}}


@router.get("/api/library")
def workspace(user: dict = Depends(current_user)):
    """What is being made in the workspace right now (to show its choices and follow its progress)."""
    return _state(_ws(user))


@router.post("/api/library/actor", status_code=202)
def make_actor(body: ActorIn, user: dict = Depends(current_user)):
    if not (body.description or "").strip():
        raise AppError("actor_description_needed")
    pid = _ws(user)
    jobs.actor(pid, body.description)
    return _state(pid)


@router.post("/api/library/actor/pick/{k}")
def pick_actor(k: int, user: dict = Depends(current_user)):
    pid = _ws(user)
    jobs.pick_actor(pid, k)
    return _state(pid)


@router.post("/api/library/actor/photo", status_code=202)
async def actor_from_photo(photo: UploadFile = File(...), consent: bool = Form(False), improve: bool = Form(True),
                           user: dict = Depends(current_user)):
    if not consent:
        raise AppError("person_consent_required")
    ext = Path(photo.filename or "").suffix.lower()
    if ext not in IMAGE_TYPES:
        raise AppError("bad_image")
    pid = _ws(user)
    dst, rel = projects.new_media_file(pid, "uploads", ext, stem=f"person_{uuid.uuid4().hex[:8]}")
    await save_upload(photo, dst, MAX_IMAGE)
    jobs.actor_from_photo(pid, user["id"], rel, improve)
    return _state(pid)


@router.post("/api/library/place", status_code=202)
def make_place(body: PlaceIn, user: dict = Depends(current_user)):
    if not (body.description or "").strip():
        raise AppError("place_description_needed")
    pid = _ws(user)
    jobs.place(pid, body.description)
    return _state(pid)


@router.post("/api/library/place/pick/{k}")
def pick_place(k: int, user: dict = Depends(current_user)):
    pid = _ws(user)
    jobs.pick_place(pid, k)
    return _state(pid)


# ---- the places library
@router.get("/api/places")
def my_places(user: dict = Depends(current_user)):
    return places.of_user(user["id"])


@router.get("/api/places/{place_id}/image")
def place_picture(place_id: int, user: dict = Depends(current_user)):
    return FileResponse(places.file_for(user["id"], place_id), headers={"Cache-Control": "private, max-age=60"})


class PlaceRenameIn(BaseModel):
    name: str | None = None
    tags: list[str] | None = None


@router.patch("/api/places/{place_id}")
def rename_place(place_id: int, body: PlaceRenameIn, user: dict = Depends(current_user)):
    places.rename(user["id"], place_id, body.name, body.tags)
    return places.of_user(user["id"])


@router.delete("/api/places/{place_id}")
def remove_place(place_id: int, user: dict = Depends(current_user)):
    places.remove(user["id"], place_id)
    return {"ok": True}
