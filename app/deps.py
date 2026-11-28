"""Shared FastAPI dependencies: who is logged in, and may they touch this ad."""
from fastapi import Depends, HTTPException, Request

from .services import store, users


def current_user(request: Request) -> dict:
    uid = request.session.get("uid")
    user = users.get(uid) if uid else None
    if not user:
        request.session.clear()
        raise HTTPException(401, "not_logged_in")
    return user


def owned_project(pid: str, user: dict = Depends(current_user)) -> dict:
    """Loads the ad if it belongs to the user. Someone else's ad looks exactly like a missing one."""
    if not users.owns(user["id"], pid):
        raise HTTPException(404, "Project not found")
    try:
        return store.load(pid)
    except (FileNotFoundError, ValueError):
        raise HTTPException(404, "Project not found")
