"""Files the live preview plays that don't belong to one ad: the ad's font, the place sounds, the default music
(decision 010). The ad's own files come from /files/<ad>/..."""
from fastapi import APIRouter, Depends
from fastapi.responses import FileResponse

from ..deps import current_user
from ...infrastructure import config
from ...services import preview
from ...services.errors import AppError

router = APIRouter(prefix="/api/preview", tags=["preview"])


@router.get("/font")
def font():
    """The font of the ad's on-screen text, the same file the final video is drawn with."""
    return FileResponse(config.AD_FONT, media_type="font/ttf", headers={"Cache-Control": "public, max-age=86400"})


@router.get("/ambience/{kind}")
def ambience(kind: str, user: dict = Depends(current_user)):
    f = preview.ambience_file(kind)
    if not kind.isalpha() or not f.is_file():
        raise AppError("not_found")
    return FileResponse(f, media_type="audio/mpeg", headers={"Cache-Control": "private, max-age=86400"})


@router.get("/music")
def music(user: dict = Depends(current_user)):
    if not config.DEFAULT_MUSIC.is_file():
        raise AppError("not_found")
    return FileResponse(config.DEFAULT_MUSIC, headers={"Cache-Control": "private, max-age=86400"})
