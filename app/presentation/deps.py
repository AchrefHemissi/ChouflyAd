"""Shared FastAPI dependencies: who is logged in, and may they touch this ad."""
from fastapi import Depends, HTTPException, Request

from ..services import accounts, projects


def current_user(request: Request) -> dict:
    uid = request.session.get("uid")
    user = accounts.get(uid) if uid else None
    if not user:
        request.session.clear()
        raise HTTPException(401, "not_logged_in")
    return user


def owned_project(pid: str, user: dict = Depends(current_user)) -> dict:
    """Loads the ad if it belongs to the user. Someone else's ad looks exactly like a missing one."""
    if not projects.owns(user["id"], pid):
        raise HTTPException(404, "Project not found")
    try:
        return projects.load(pid)
    except projects.NotFound:
        raise HTTPException(404, "Project not found")
