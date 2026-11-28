"""chouflyAd web server.  Run:  python run.py   then open http://127.0.0.1:8000"""
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from starlette.middleware.sessions import SessionMiddleware

from .infrastructure import config, db
from .presentation.routers import account, auth, files, health, pages, projects, system
from .services import projects as project_service

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
log = logging.getLogger("choufly")


@asynccontextmanager
async def lifespan(_: FastAPI):
    db.migrate()
    project_service.name_unnamed_ads()
    n = project_service.recover_interrupted()
    if n:
        log.warning("Marked %d ad(s) with steps interrupted by the last shutdown.", n)
    if config.SECRET_KEY_IS_DEFAULT:
        log.warning("SECRET_KEY is not set in .env. Fine on your own computer; set it before anyone else uses the app.")
    yield


def create_app() -> FastAPI:
    app = FastAPI(title="chouflyAd", lifespan=lifespan, docs_url="/api/docs", redoc_url=None)

    app.add_middleware(
        SessionMiddleware,
        secret_key=config.SECRET_KEY,
        session_cookie=config.SESSION_COOKIE,
        max_age=config.SESSION_MAX_AGE,
        same_site="lax",
        https_only=config.SESSION_HTTPS_ONLY,
    )

    @app.middleware("http")
    async def security_headers(request: Request, call_next):
        response = await call_next(request)
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault("Referrer-Policy", "same-origin")
        # The browser must check for a newer copy of CSS/JS on every visit (cheap: it gets
        # "304 Not Modified" when nothing changed), so an update never mixes old and new files.
        if request.url.path.startswith("/static/"):
            response.headers["Cache-Control"] = "no-cache"
        return response

    @app.exception_handler(RequestValidationError)
    async def validation_error(_: Request, exc: RequestValidationError):
        # Our validators raise short codes ("bad_email", "weak_password"); send the first one back as `detail`.
        msg = str(exc.errors()[0].get("msg", "invalid_input")) if exc.errors() else "invalid_input"
        return JSONResponse({"detail": msg.removeprefix("Value error, ")}, status_code=422)

    for r in (health.router, auth.router, account.router, system.router, projects.router, files.router, pages.router):
        app.include_router(r)
    app.mount("/static", StaticFiles(directory=config.WEB_DIR), name="static")
    return app


app = create_app()
