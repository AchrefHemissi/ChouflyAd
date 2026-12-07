"""The cost page's data: what the AI providers cost us, per user and per ad. Admins only."""
from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel

from ..deps import admin_user
from ...services import accounts, costs, credits
from ...services.errors import AppError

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


class PackIn(BaseModel):
    pack: str
    note: str = ""


@router.post("/users/{uid}/packs")
def give_pack(uid: int, body: PackIn):
    """Give a user a pack of credits (a gift, or a payment received outside the app)."""
    if not accounts.get(uid):
        raise AppError("not_found")
    credits.give_pack(uid, body.pack, source="admin", note=body.note)
    return credits.status(uid)


@router.get("/refunds")
def refunds():
    """Paid steps whose result could not be saved: waiting for review, and given back in the last 30 days."""
    out = credits.unsaved_steps(30)
    for rows in out.values():
        for h in rows:
            u = accounts.get(h["user_id"])
            h["email"] = u["email"] if u else ""
    return out


@router.post("/refunds/{hold_id}")
def refund(hold_id: int):
    """Give back a paid step that could not be saved (one waiting for review)."""
    return credits.refund_by_admin(hold_id)
