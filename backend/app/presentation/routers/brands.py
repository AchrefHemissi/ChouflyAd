"""The account's brands: name, description and logo, picked on the Product step."""
import shutil
import tempfile
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import APIRouter, Depends, File, Form, UploadFile
from fastapi.responses import FileResponse
from starlette.concurrency import run_in_threadpool

from ..deps import current_user
from ...services import brands
from ...services.errors import AppError
from .projects import IMAGE_TYPES, MAX_IMAGE, save_upload

router = APIRouter(prefix="/api/brands", tags=["brands"])


@asynccontextmanager
async def _logo(up: UploadFile | None):
    """The uploaded logo in a temporary folder, removed once the brand has its own copy (or the request failed)."""
    if not up or not up.filename:
        yield None
        return
    ext = Path(up.filename).suffix.lower()
    if ext not in IMAGE_TYPES:
        raise AppError("bad_image")
    tmp = Path(tempfile.mkdtemp(prefix="logo-"))
    try:
        dst = tmp / f"logo{ext}"
        await save_upload(up, dst, MAX_IMAGE)
        yield dst
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


@router.get("")
def mine(user: dict = Depends(current_user)):
    return brands.of_user(user["id"])


@router.post("", status_code=201)
async def create(name: str = Form(...), description: str = Form(""), logo: UploadFile | None = File(None),
                 user: dict = Depends(current_user)):
    async with _logo(logo) as path:
        return await run_in_threadpool(brands.create, user["id"], name[:120], description[:1000], path)


@router.put("/{brand_id}")
async def update(brand_id: int, name: str | None = Form(None), description: str | None = Form(None),
                 logo: UploadFile | None = File(None), user: dict = Depends(current_user)):
    brands.get_for(user["id"], brand_id)          # someone else's brand: refused before the upload is read
    async with _logo(logo) as path:
        return await run_in_threadpool(brands.update, user["id"], brand_id, name, description, path)


@router.delete("/{brand_id}")
def remove(brand_id: int, user: dict = Depends(current_user)):
    brands.remove(user["id"], brand_id)
    return {"ok": True}


@router.get("/{brand_id}/logo")
def logo(brand_id: int, user: dict = Depends(current_user)):
    return FileResponse(brands.logo_file(user["id"], brand_id), headers={"Cache-Control": "private, max-age=60"})
