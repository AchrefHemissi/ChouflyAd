"""The account's actor library: faces made once, reusable in any ad for free."""
from fastapi import APIRouter, Depends
from fastapi.responses import FileResponse

from ..deps import current_user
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
