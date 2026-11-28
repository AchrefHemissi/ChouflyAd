"""The cost page's data: what the AI providers cost us, per user and per ad. Admins only."""
from fastapi import APIRouter, Depends, Query

from ..deps import admin_user
from ...services import costs

router = APIRouter(prefix="/api/admin", tags=["admin"], dependencies=[Depends(admin_user)])


@router.get("/costs")
def cost_summary(days: int = Query(30, ge=1, le=366)):
    return costs.summary(days)


@router.get("/costs/users/{uid}")
def user_calls(uid: int):
    return costs.calls_for_user(uid)


@router.post("/costs/confirm")
def confirm_now():
    """Check our fal lines against fal's billing records right away."""
    return costs.confirm_fal(days=2)
