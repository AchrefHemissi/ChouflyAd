"""The user's own data: consent, download everything, delete everything."""
import time

from fastapi import APIRouter, Depends, Request
from fastapi.responses import FileResponse
from starlette.background import BackgroundTask

from ..deps import current_user
from ..schemas import ConsentIn, DeleteAccountIn
from ...services import accounts, assistant, credits
from ...services.errors import AppError

router = APIRouter(prefix="/api/account", tags=["account"])


@router.post("/consent")
def give_consent(body: ConsentIn, user: dict = Depends(current_user)):
    return accounts.give_consent(user["id"], body.kind)


@router.get("/export")
def export_data(user: dict = Depends(current_user)):
    """A zip with the account, each ad's progress, and all its files."""
    path = accounts.export_zip(user["id"])
    return FileResponse(path, media_type="application/zip", filename=f"chouflyad-export-{time.strftime('%Y%m%d')}.zip",
                        background=BackgroundTask(path.unlink, missing_ok=True))


@router.delete("")
def delete_account(body: DeleteAccountIn, request: Request, user: dict = Depends(current_user)):
    """Deletes the account, every ad and every file. Needs the password, can't be undone."""
    try:
        accounts.delete_account(user["id"], body.password)
    except accounts.TooManyAttempts as e:
        raise AppError("too_many_attempts", **e.params)
    except accounts.BadPassword:
        raise AppError("bad_password")
    except accounts.AdsBusy:
        raise AppError("ads_busy")
    request.session.clear()
    return {"ok": True}


@router.get("/credits")
def my_credits(user: dict = Depends(current_user)):
    """Balance, packs and how many ads that makes, for the sidebar and the settings page."""
    return credits.status(user["id"])


@router.get("/usage")
def my_usage(user: dict = Depends(current_user)):
    """Settings › Usage: balance, plan, credits used this month and per ad, and the assistant's messages today."""
    return {**credits.usage(user["id"]), "assistant": assistant.usage(user["id"])}
