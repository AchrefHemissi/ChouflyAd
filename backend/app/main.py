"""chouflyAd web server.  Run:  python run.py   then open http://127.0.0.1:8000"""
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.staticfiles import StaticFiles
from starlette.middleware.sessions import SessionMiddleware

from .infrastructure import config, db, logs
from .presentation import errors
from .presentation.routers import account, actors, admin, auth, brands, files, health, library, pages, projects, system
from .services import costs, credits
from .services import projects as project_service

logs.setup()
log = logging.getLogger("choufly")


@asynccontextmanager
async def lifespan(_: FastAPI):
    db.migrate()
    project_service.name_unnamed_ads()
    n = project_service.recover_interrupted()
    given_back = credits.release_open()
    if given_back:
        log.warning("Gave back the credits of %d step(s) interrupted by the last shutdown.", given_back)
    if n:
        log.warning("Marked %d ad(s) with steps interrupted by the last shutdown.", n)
    if config.SECRET_KEY_IS_DEFAULT:
        log.warning("SECRET_KEY is not set in .env. Fine on your own computer; set it before anyone else uses the app.")
    costs.start_confirming()
    log.info("chouflyAd started mode=%s database=%s", "test" if config.MOCK_MODE else "live",
             config.DATABASE_URL.split(":", 1)[0])
    yield
    log.info("chouflyAd stopped")


def create_app() -> FastAPI:
    app = FastAPI(title="chouflyAd", lifespan=lifespan, docs_url="/api/docs", redoc_url=None)

    # Request ids, access log and clean error responses (see presentation/errors.py).
    errors.install(app)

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

    # Added last so it runs first: the request logger above can then see who is logged in.
    app.add_middleware(
        SessionMiddleware,
        secret_key=config.SECRET_KEY,
        session_cookie=config.SESSION_COOKIE,
        max_age=config.SESSION_MAX_AGE,
        same_site="lax",
        https_only=config.SESSION_HTTPS_ONLY,
    )

    for r in (health.router, auth.router, account.router, admin.router, system.router, projects.router, actors.router,
              brands.router, library.router, files.router, pages.router):
        app.include_router(r)
    app.mount("/static", StaticFiles(directory=config.WEB_DIR), name="static")
    return app


app = create_app()
