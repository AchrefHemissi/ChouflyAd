"""Sign up, log in, log out, who am I."""
from fastapi import APIRouter, Depends, HTTPException, Request

from .. import security
from ..deps import current_user
from ..schemas import LoginIn, SignupIn
from ..services import users

router = APIRouter(prefix="/api/auth", tags=["auth"])


def _start_session(request: Request, user: dict) -> dict:
    request.session.clear()          # new session id after login (no session fixation)
    request.session["uid"] = user["id"]
    return user


@router.post("/signup", status_code=201)
def signup(body: SignupIn, request: Request):
    try:
        user = users.create(body.email, body.name, security.hash_password(body.password), terms_accepted=body.accept_terms)
    except users.EmailTaken:
        raise HTTPException(409, "email_taken")
    return _start_session(request, user)


@router.post("/login")
def login(body: LoginIn, request: Request):
    key = f"{request.client.host if request.client else '?'}|{body.email}"
    if security.login_throttle.blocked(key):
        raise HTTPException(429, "too_many_attempts")
    user, pw_hash = users.get_login(body.email)
    if not user:
        security.burn_time(body.password)
    if not user or not security.verify_password(body.password, pw_hash):
        security.login_throttle.fail(key)
        raise HTTPException(401, "bad_credentials")
    security.login_throttle.reset(key)
    return _start_session(request, user)


@router.post("/logout")
def logout(request: Request):
    request.session.clear()
    return {"ok": True}


@router.get("/me")
def me(user: dict = Depends(current_user)):
    return user
