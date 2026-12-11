"""Sign up, log in, log out, who am I."""
from fastapi import APIRouter, Depends, Request, Response

from ..deps import current_user, session_user
from ..ratelimits import client_ip
from ..schemas import LoginIn, SignupIn
from ...services import accounts
from ...services.errors import AppError

router = APIRouter(prefix="/api/auth", tags=["auth"])


def _start_session(request: Request, user: dict) -> dict:
    request.session.clear()          # new session after login (no session fixation)
    request.session["uid"] = user["id"]
    request.session["since"] = user["created_at"]   # ties the cookie to this account (see deps.session_user)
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
        user = accounts.log_in(body.email, body.password, client_key=client_ip(request))
    except accounts.TooManyAttempts as e:
        raise AppError("too_many_attempts", **e.params)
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


# The web server in front (deploy/nginx/nginx.conf) asks this before it serves a page, so the pages keep their
# redirects: /app and /admin need a login (401: to /login), /admin needs an admin and /login, /signup are for
# people not logged in yet (403: to /app). 204: show the page.
@router.get("/gate/{page}", include_in_schema=False)
def gate(page: str, request: Request):
    user = session_user(request)
    if page == "app":
        code = 204 if user else 401
    elif page == "admin":
        code = 401 if not user else 204 if user["is_admin"] else 403
    elif page == "login":
        code = 403 if user else 204
    else:
        code = 404
    return Response(status_code=code)
