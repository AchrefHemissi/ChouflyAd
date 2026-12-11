"""Shared FastAPI dependencies: who is logged in, and may they touch this ad."""
from fastapi import Depends, Request

from ..services import accounts, projects
from ..services.errors import AppError


def session_user(request: Request) -> dict | None:
    """The account the login cookie names, or None. The cookie also carries when that account was made: a deleted
    account's number can be given again to a new one (SQLite), and its old cookie must not open the new account.
    And when its password last changed: a new password logs out every other device."""
    uid = request.session.get("uid")
    user = accounts.get(uid) if uid else None
    if user and (request.session.get("since") != user["created_at"]
                 or request.session.get("pw") != user["password_changed_at"]):
        return None
    return user


def current_user(request: Request) -> dict:
    user = session_user(request)
    if not user:
        request.session.clear()
        raise AppError("not_logged_in")
    return user


def admin_user(user: dict = Depends(current_user)) -> dict:
    """Only the emails in ADMIN_EMAILS may see what the providers cost us."""
    if not user.get("is_admin"):
        raise AppError("forbidden")
    return user


def owned_project(pid: str, user: dict = Depends(current_user)) -> dict:
    """Loads the ad if it belongs to the user. Someone else's ad looks exactly like a missing one."""
    if not projects.owns(user["id"], pid):
        raise AppError("not_found")
    try:
        return projects.load(pid)
    except projects.NotFound:
        raise AppError("not_found")
