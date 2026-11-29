"""The account's brands: name, description and logo, picked on the Product step."""
import tempfile
from pathlib import Path

from fastapi import APIRouter, Depends, File, Form, UploadFile
from fastapi.responses import FileResponse

from ..deps import current_user
from ...services import brands
from ...services.errors import AppError
from .projects import IMAGE_TYPES, MAX_IMAGE, save_upload

router = APIRouter(prefix="/api/brands", tags=["brands"])


async def _logo(up: UploadFile | None) -> Path | None:
    if not up or not up.filename:
        return None
    ext = Path(up.filename).suffix.lower()
    if ext not in IMAGE_TYPES:
        raise AppError("bad_image")
    dst = Path(tempfile.mkdtemp(prefix="logo-")) / f"logo{ext}"
    await save_upload(up, dst, MAX_IMAGE)
    return dst


@router.get("")
def mine(user: dict = Depends(current_user)):
    return brands.of_user(user["id"])


@router.post("", status_code=201)
async def create(name: str = Form(...), description: str = Form(""), logo: UploadFile | None = File(None),
                 user: dict = Depends(current_user)):
    return brands.create(user["id"], name[:120], description[:1000], await _logo(logo))


@router.put("/{brand_id}")
async def update(brand_id: int, name: str | None = Form(None), description: str | None = Form(None),
                 logo: UploadFile | None = File(None), user: dict = Depends(current_user)):
    return brands.update(user["id"], brand_id, name, description, await _logo(logo))


@router.delete("/{brand_id}")
def remove(brand_id: int, user: dict = Depends(current_user)):
    brands.remove(user["id"], brand_id)
    return {"ok": True}


@router.get("/{brand_id}/logo")
def logo(brand_id: int, user: dict = Depends(current_user)):
    return FileResponse(brands.logo_file(user["id"], brand_id), headers={"Cache-Control": "private, max-age=60"})
