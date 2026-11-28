"""Serves an ad's media files (photos, recordings, images, clips, videos) to its owner only."""
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse

from ..deps import owned_project
from ..services import store

router = APIRouter(tags=["files"])


@router.get("/files/{pid}/{rel:path}")
def project_file(rel: str, p: dict = Depends(owned_project)):
    d = store.pdir(p["id"])
    f = (d / rel).resolve()
    if d not in f.parents or not f.is_file() or f.name == "project.json":
        raise HTTPException(404)
    return FileResponse(f, headers={"Cache-Control": "private, max-age=3600"})
