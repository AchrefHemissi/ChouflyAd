"""Health check for the server / load balancer: is the app up and the database reachable."""
from fastapi import APIRouter
from fastapi.responses import JSONResponse

from .. import db
from ..services import media

router = APIRouter(tags=["health"])


@router.get("/healthz", include_in_schema=False)
def healthz():
    try:
        ok_db = db.ping()
    except Exception:  # noqa: BLE001
        ok_db = False
    body = {"ok": ok_db, "database": ok_db, "ffmpeg": media.check_ffmpeg()}
    return JSONResponse(body, status_code=200 if ok_db else 503)
