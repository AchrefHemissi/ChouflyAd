"""Health check for the server / load balancer: is the app up and the database reachable."""
from fastapi import APIRouter
from fastapi.responses import JSONResponse

from ...services import health

router = APIRouter(tags=["health"])


@router.get("/healthz", include_in_schema=False)
def healthz():
    body = health.status()
    return JSONResponse(body, status_code=200 if body["ok"] else 503)
