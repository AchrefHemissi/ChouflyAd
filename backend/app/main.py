"""chouflyAd API server.  Run:  python run.py   (the pages: frontend/, see README "Run")"""
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request

from .infrastructure import config, db, logs
from .presentation import errors, ratelimits
from .presentation.sessions import SessionMiddleware      # the login cookie carries its deadline (#14)
from .presentation.routers import account, actors, admin, auth, brands, files, health, library, preview, projects, system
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
    for d in config.OLD_PLACES:
        log.warning("Using %s (where older versions kept it). Move it into backend/ (docs/setup.md, Updating from an older version).", d)
    if config.SECRET_KEY_IS_DEFAULT:
        log.warning("SECRET_KEY is not set in .env: using a random key kept in the data folder. "
                    "Fine on your own computer; set SECRET_KEY before anyone else uses the app.")
    costs.start_confirming()
    log.info("chouflyAd started mode=%s database=%s", "test" if config.MOCK_MODE else "live",
             config.DATABASE_URL.split(":", 1)[0])
    yield
    log.info("chouflyAd stopped")


def create_app() -> FastAPI:
    docs = config.API_DOCS          # off when live: the docs are a map of every route (config.API_DOCS)
    app = FastAPI(title="chouflyAd", lifespan=lifespan, redoc_url=None,
                  docs_url="/api/docs" if docs else None, openapi_url="/api/openapi.json" if docs else None)

    # The rate limits first, so they run inside the request logger installed next (presentation/ratelimits.py).
    ratelimits.install(app)
    # Request ids, access log and clean error responses (see presentation/errors.py).
    errors.install(app)

    @app.middleware("http")
    async def security_headers(request: Request, call_next):
        response = await call_next(request)
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault("Referrer-Policy", "same-origin")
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
              brands.router, library.router, files.router, preview.router):
        app.include_router(r)
    return app


app = create_app()
