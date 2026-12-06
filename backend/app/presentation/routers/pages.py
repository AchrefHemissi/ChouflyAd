"""HTML pages: public homepage, login / sign-up, and the app itself (logged-in only)."""
from fastapi import APIRouter, Request
from fastapi.responses import FileResponse, RedirectResponse

from ...infrastructure.config import WEB_DIR
from ...services import accounts

router = APIRouter(include_in_schema=False)


def _logged_in(request: Request) -> bool:
    uid = request.session.get("uid")
    return bool(uid and accounts.get(uid))


def _page(name: str) -> FileResponse:
    return FileResponse(WEB_DIR / name, headers={"Cache-Control": "no-cache"})


@router.get("/")
def home():
    return _page("index.html")


@router.get("/privacy")
def privacy():
    return _page("privacy.html")


@router.get("/terms")
def terms():
    return _page("terms.html")


@router.get("/login")
@router.get("/signup")
def auth_page(request: Request):
    if _logged_in(request):
        return RedirectResponse("/app", 303)
    return _page("auth.html")


@router.get("/admin")
def admin_page(request: Request):
    uid = request.session.get("uid")
    user = accounts.get(uid) if uid else None
    if not user:
        return RedirectResponse("/login", 303)
    if not user["is_admin"]:
        return RedirectResponse("/app", 303)
    return _page("admin.html")


@router.get("/app")
def app_page(request: Request):
    if not _logged_in(request):
        return RedirectResponse("/login", 303)
    return _page("app.html")
