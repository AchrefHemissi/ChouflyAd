"""Is the app able to work: database reachable, FFmpeg installed."""
from ..repositories import system
from . import media


def status() -> dict:
    ok_db = system.database_ok()
    return {"ok": ok_db, "database": ok_db, "ffmpeg": media.check_ffmpeg()}
