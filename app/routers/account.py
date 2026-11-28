"""The user's own data: consent, download everything, delete everything."""
import json
import tempfile
import time
import zipfile
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import FileResponse
from starlette.background import BackgroundTask

from .. import config, security
from ..deps import current_user
from ..schemas import ConsentIn, DeleteAccountIn
from ..services import store, users

router = APIRouter(prefix="/api/account", tags=["account"])

# Internal working data that is not the user's content.
_PRIVATE_KEYS = {"fal_urls", "_version"}
_SKIP_DIRS = {"tmp"}


@router.post("/consent")
def give_consent(body: ConsentIn, user: dict = Depends(current_user)):
    return users.record_consent(user["id"], body.kind)


@router.get("/export")
def export_data(user: dict = Depends(current_user)):
    """A zip with the account, each ad's progress, and all its files."""
    tmp = tempfile.NamedTemporaryFile(prefix="choufly-export-", suffix=".zip", dir=config.DATA_DIR, delete=False)
    tmp.close()
    path = Path(tmp.name)
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("account.json", json.dumps(users.export_record(user["id"]), ensure_ascii=False, indent=2))
        z.writestr("README.txt", "chouflyAd data export\n\naccount.json: your account\n"
                   "ads/<id>/progress.json: each ad (script, scenes, statuses, costs)\n"
                   "ads/<id>/...: the ad's photos, recordings, images, clips and videos\n")
        for pid in store.ids_for(user["id"]):
            state = {k: v for k, v in store.load(pid).items() if k not in _PRIVATE_KEYS}
            z.writestr(f"ads/{pid}/progress.json", json.dumps(state, ensure_ascii=False, indent=2))
            d = store.pdir(pid)
            for f in sorted(d.rglob("*")):
                rel = f.relative_to(d)
                if f.is_file() and rel.parts[0] not in _SKIP_DIRS and f.name != "project.json":
                    z.write(f, f"ads/{pid}/{rel.as_posix()}")
    name = f"chouflyad-export-{time.strftime('%Y%m%d')}.zip"
    return FileResponse(path, media_type="application/zip", filename=name,
                        background=BackgroundTask(path.unlink, missing_ok=True))


@router.delete("")
def delete_account(body: DeleteAccountIn, request: Request, user: dict = Depends(current_user)):
    """Deletes the account, every ad and every file. Needs the password, can't be undone."""
    _, pw_hash = users.get_login(user["email"])
    if not security.verify_password(body.password, pw_hash):
        raise HTTPException(403, "bad_password")
    ids = store.ids_for(user["id"])
    if any(store.is_busy(store.load(pid)) for pid in ids):
        raise HTTPException(409, "ads_busy")
    for pid in ids:
        store.delete_project(pid)
    users.delete(user["id"])
    request.session.clear()
    return {"ok": True}
