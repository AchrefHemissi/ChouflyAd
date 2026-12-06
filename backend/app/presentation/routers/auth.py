"""Sign up, log in, log out, who am I."""
from fastapi import APIRouter, Depends, Request

from ..deps import current_user
from ..schemas import LoginIn, SignupIn
from ...services import accounts
from ...services.errors import AppError

router = APIRouter(prefix="/api/auth", tags=["auth"])


def _start_session(request: Request, user: dict) -> dict:
    request.session.clear()          # new session after login (no session fixation)
    request.session["uid"] = user["id"]
    return user


@router.post("/signup", status_code=201)
def signup(body: SignupIn, request: Request):
    try:
        user = accounts.sign_up(body.email, body.name, body.password, accepted_terms=body.accept_terms)
    except accounts.EmailTaken:
        raise AppError("email_taken")
    return _start_session(request, user)


@router.post("/login")
def login(body: LoginIn, request: Request):
    try:
        user = accounts.log_in(body.email, body.password, client_key=request.client.host if request.client else "?")
    except accounts.TooManyAttempts:
        raise AppError("too_many_attempts")
    except accounts.BadCredentials:
        raise AppError("bad_credentials")
    return _start_session(request, user)


@router.post("/logout")
def logout(request: Request):
    request.session.clear()
    return {"ok": True}


@router.get("/me")
def me(user: dict = Depends(current_user)):
    return user
