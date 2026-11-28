"""Serves an ad's media files (photos, recordings, images, clips, videos) to its owner only."""
from fastapi import APIRouter, Depends
from fastapi.responses import FileResponse

from ..deps import owned_project
from ...services import projects
from ...services.errors import AppError

router = APIRouter(tags=["files"])


@router.get("/files/{pid}/{rel:path}")
def project_file(rel: str, p: dict = Depends(owned_project)):
    f = projects.public_file(p["id"], rel)
    if f is None:
        raise AppError("not_found")
    return FileResponse(f, headers={"Cache-Control": "private, max-age=3600"})
