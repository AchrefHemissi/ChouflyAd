"""Usage ledger: one row per paid AI call. Rows are only added or confirmed, never edited otherwise."""
import time

from sqlalchemy import case, func, select, update

from ..infrastructure import db
from ..infrastructure.models import UsageEvent, User

_FIELDS = ("id", "created_at", "user_id", "ad_id", "ad_name", "step", "provider", "model", "request_id",
           "quantity", "unit", "unit_price_usd", "cost_usd", "status", "confirmed_cost_usd", "confirmed_at", "detail")


def _to_dict(e: UsageEvent) -> dict:
    return {f: getattr(e, f) for f in _FIELDS}


def insert(**row) -> dict:
    with db.session() as s:
        e = UsageEvent(created_at=time.time(), **row)
        s.add(e)
        s.flush()
        return _to_dict(e)


def for_ad(ad_id: str) -> list[dict]:
    with db.session() as s:
        rows = s.scalars(select(UsageEvent).where(UsageEvent.ad_id == ad_id).order_by(UsageEvent.id))
        return [_to_dict(e) for e in rows]


def for_user(user_id: int) -> list[dict]:
    with db.session() as s:
        rows = s.scalars(select(UsageEvent).where(UsageEvent.user_id == user_id).order_by(UsageEvent.id))
        return [_to_dict(e) for e in rows]


def recent(limit: int = 50, user_id: int | None = None) -> list[dict]:
    with db.session() as s:
        q = select(UsageEvent).order_by(UsageEvent.id.desc()).limit(limit)
        if user_id is not None:
            q = q.where(UsageEvent.user_id == user_id)
        return [_to_dict(e) for e in s.scalars(q)]


def to_confirm(provider: str, since: float) -> list[dict]:
    """Rows of one provider, with a request id, that the provider hasn't confirmed yet."""
    with db.session() as s:
        rows = s.scalars(select(UsageEvent).where(
            UsageEvent.provider == provider, UsageEvent.status == "measured",
            UsageEvent.request_id.is_not(None), UsageEvent.created_at >= since))
        return [_to_dict(e) for e in rows]


def confirm(request_id: str, cost_usd: float) -> int:
    with db.session() as s:
        r = s.execute(update(UsageEvent).where(UsageEvent.request_id == request_id, UsageEvent.status == "measured")
                      .values(status="confirmed", confirmed_cost_usd=cost_usd, confirmed_at=time.time()))
        return r.rowcount or 0


# What we paid: the provider's confirmed figure when we have it, else our measured one.
_PAID = func.coalesce(UsageEvent.confirmed_cost_usd, UsageEvent.cost_usd)
_REAL = case((UsageEvent.status == "test", 0.0), else_=_PAID)
_TEST = case((UsageEvent.status == "test", UsageEvent.cost_usd), else_=0.0)


def totals_by_user(since: float) -> list[dict]:
    with db.session() as s:
        rows = s.execute(
            select(UsageEvent.user_id, User.email, User.name, func.count(UsageEvent.id),
                   func.count(func.distinct(UsageEvent.ad_id)), func.sum(_REAL), func.sum(_TEST))
            .join(User, User.id == UsageEvent.user_id, isouter=True)
            .where(UsageEvent.created_at >= since)
            .group_by(UsageEvent.user_id, User.email, User.name)
            .order_by(func.sum(_REAL).desc()))
        return [{"user_id": uid, "email": email, "name": name, "calls": calls, "ads": ads,
                 "cost_usd": real or 0.0, "test_usd": test or 0.0}
                for uid, email, name, calls, ads, real, test in rows]


def totals_by_ad(since: float, limit: int = 100) -> list[dict]:
    with db.session() as s:
        rows = s.execute(
            select(UsageEvent.ad_id, func.max(UsageEvent.ad_name), func.max(UsageEvent.user_id),
                   func.count(UsageEvent.id), func.sum(_REAL), func.sum(_TEST), func.max(UsageEvent.created_at))
            .where(UsageEvent.created_at >= since)
            .group_by(UsageEvent.ad_id)
            .order_by(func.max(UsageEvent.created_at).desc()).limit(limit))
        return [{"ad_id": a, "ad_name": n, "user_id": u, "calls": c, "cost_usd": r or 0.0, "test_usd": t or 0.0,
                 "last_at": last} for a, n, u, c, r, t, last in rows]


def totals_by_provider(since: float) -> list[dict]:
    with db.session() as s:
        rows = s.execute(
            select(UsageEvent.provider, func.count(UsageEvent.id), func.sum(_REAL), func.sum(_TEST),
                   func.sum(case((UsageEvent.status == "confirmed", 1), else_=0)))
            .where(UsageEvent.created_at >= since).group_by(UsageEvent.provider))
        return [{"provider": p, "calls": c, "cost_usd": r or 0.0, "test_usd": t or 0.0, "confirmed": conf or 0}
                for p, c, r, t, conf in rows]
