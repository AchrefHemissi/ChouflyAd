"""The account's actor library: faces made once, reusable in any ad for free."""
from fastapi import APIRouter, Depends
from fastapi.responses import FileResponse
from pydantic import BaseModel

from ..deps import admin_user, current_user
from ...services import actors

router = APIRouter(prefix="/api/actors", tags=["actors"])


@router.get("")
def library(user: dict = Depends(current_user)):
    return actors.visible_to(user["id"])


@router.get("/{actor_id}/image")
def picture(actor_id: int, user: dict = Depends(current_user)):
    return FileResponse(actors.file_for(user["id"], actor_id), headers={"Cache-Control": "private, max-age=86400"})


@router.delete("/{actor_id}")
def remove(actor_id: int, user: dict = Depends(current_user)):
    actors.remove(user["id"], actor_id)
    return {"ok": True}


class ShareIn(BaseModel):
    shared: bool


@router.post("/{actor_id}/share")
def share(actor_id: int, body: ShareIn, user: dict = Depends(admin_user)):
    """Admins: put one of your actors in the ready-made gallery every account can pick (or take it out)."""
    actors.share(user["id"], actor_id, body.shared)
    return actors.visible_to(user["id"])


class RenameIn(BaseModel):
    name: str | None = None
    tags: list[str] | None = None
    gender: str | None = None


@router.patch("/{actor_id}")
def rename(actor_id: int, body: RenameIn, user: dict = Depends(current_user)):
    """Your own name and tags for one of your actors."""
    actors.rename(user["id"], actor_id, body.name, body.tags, body.gender)
    return actors.visible_to(user["id"])
