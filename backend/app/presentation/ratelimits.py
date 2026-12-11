"""Applies the rate limits of services/limits.py (the RULES table) to every request, in one place."""
from fastapi import FastAPI, Request

from ..services import limits
from ..services.errors import AppError
from .errors import error_response, retry_after, status_for


def client_ip(request: Request) -> str:
    """The visitor's address: the one nginx took from the connection and passed on (deploy/nginx/proxy.inc). uvicorn
    accepts it only from nginx's own address (FORWARDED_ALLOW_IPS, docker-compose.yml), so a visitor can't choose it."""
    return request.client.host if request.client else "?"


def install(app: FastAPI) -> None:
    """Install it before errors.install(app): it then runs inside the request logger, so refusals are logged."""
    @app.middleware("http")
    async def rate_limits(request: Request, call_next):
        uid = (request.scope.get("session") or {}).get("uid")    # from the signed login cookie: can't be made up
        try:
            limits.request(client_ip(request), uid, request.method, request.url.path)
        except AppError as e:
            return error_response(status_for(e.code), e.code, e.params, headers=retry_after(e))
        return await call_next(request)
