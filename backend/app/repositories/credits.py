"""Credit packs (grants) and the credits set aside while a step runs (holds).

Taking credits locks the user's grants (SELECT … FOR UPDATE on PostgreSQL; SQLite has one writer at
a time), so two steps started at the same moment can never spend the same credits twice.
"""
import time

from sqlalchemy import func, select

from ..infrastructure import db
from ..infrastructure.models import CreditGrant, CreditHold

_GRANT = ("id", "user_id", "pack", "source", "credits", "left", "price_tnd", "created_at", "expires_at", "note")
_HOLD = ("id", "user_id", "ad_id", "step", "credits", "status", "split", "trial", "created_at", "settled_at")


def _g(x: CreditGrant) -> dict:
    return {f: getattr(x, f) for f in _GRANT}


def _h(x: CreditHold) -> dict:
    return {f: getattr(x, f) for f in _HOLD}


def add_grant(user_id: int, pack: str, source: str, credits: int, expires_at: float,
              price_tnd: float = 0.0, note: str = "") -> dict:
    with db.session() as s:
        g = CreditGrant(user_id=user_id, pack=pack, source=source, credits=credits, left=credits,
                        price_tnd=price_tnd, created_at=time.time(), expires_at=expires_at, note=note[:200])
        s.add(g)
        s.flush()
        return _g(g)


def grants(user_id: int) -> list[dict]:
    with db.session() as s:
        rows = s.scalars(select(CreditGrant).where(CreditGrant.user_id == user_id).order_by(CreditGrant.created_at))
        return [_g(g) for g in rows]


def balance(user_id: int, now: float) -> int:
    with db.session() as s:
        return int(s.scalar(select(func.coalesce(func.sum(CreditGrant.left), 0))
                            .where(CreditGrant.user_id == user_id, CreditGrant.expires_at > now)) or 0)


def held(user_id: int) -> int:
    with db.session() as s:
        return int(s.scalar(select(func.coalesce(func.sum(CreditHold.credits), 0))
                            .where(CreditHold.user_id == user_id, CreditHold.status == "held")) or 0)


def take(user_id: int, ad_id: str, step: str, credits: int, now: float) -> tuple[dict | None, int]:
    """Sets `credits` aside from the grants that expire first. Returns (hold, balance before);
    hold is None when the balance is too low (nothing is taken then)."""
    with db.session() as s:
        live = list(s.scalars(select(CreditGrant)
                              .where(CreditGrant.user_id == user_id, CreditGrant.expires_at > now, CreditGrant.left > 0)
                              .order_by(CreditGrant.expires_at, CreditGrant.id).with_for_update()))
        have = sum(g.left for g in live)
        if have < credits:
            return None, have
        split, need, trial = [], credits, 0
        for g in live:
            if need <= 0:
                break
            n = min(g.left, need)
            g.left -= n
            need -= n
            split.append({"grant": g.id, "n": n})
            if g.pack == "essai":
                trial += n
        h = CreditHold(user_id=user_id, ad_id=ad_id, step=step[:60], credits=credits, status="held",
                       split=split, trial=trial, created_at=now)
        s.add(h)
        s.flush()
        return _h(h), have


def settle(hold_id: int, status: str) -> dict | None:
    """captured: the credits are spent. released: they go back to the grants they came from."""
    with db.session() as s:
        h = s.scalars(select(CreditHold).where(CreditHold.id == hold_id).with_for_update()).first()
        if h is None or h.status != "held":
            return None                        # already settled (or gone with the account)
        if status == "released":
            for part in h.split:
                g = s.scalars(select(CreditGrant).where(CreditGrant.id == part["grant"]).with_for_update()).first()
                if g is not None:
                    g.left += part["n"]
        h.status, h.settled_at = status, time.time()
        return _h(h)


# Spent: paid for, whatever happened next (unsaved steps stay spent until an admin gives them back).
SPENT = ("captured", "unsaved")


def mark_unsaved(hold_id: int) -> dict | None:
    """A captured step whose result could not be saved, kept for an admin to look at."""
    with db.session() as s:
        h = s.scalars(select(CreditHold).where(CreditHold.id == hold_id).with_for_update()).first()
        if h is None or h.status != "captured":
            return None
        h.status = "unsaved"
        return _h(h)


def refund(hold_id: int, valid_until: float) -> dict | None:
    """Gives a paid step back (captured or unsaved -> refunded), once. Credits return to the packs they came from;
    the part of a pack that has expired since comes back as a new "refund" pack valid until `valid_until`."""
    now = time.time()
    with db.session() as s:
        h = s.scalars(select(CreditHold).where(CreditHold.id == hold_id).with_for_update()).first()
        if h is None or h.status not in SPENT:
            return None
        lost = 0
        for part in h.split:
            g = s.scalars(select(CreditGrant).where(CreditGrant.id == part["grant"]).with_for_update()).first()
            if g is not None and g.expires_at > now:
                g.left += part["n"]
            else:
                lost += part["n"]
        if lost:
            s.add(CreditGrant(user_id=h.user_id, pack="refund", source="refund", credits=lost, left=lost,
                              price_tnd=0.0, created_at=now, expires_at=valid_until, note=f"hold {h.id}"))
        h.status, h.settled_at = "refunded", now
        return _h(h)


def refunds_since(user_id: int, since: float) -> int:
    with db.session() as s:
        return int(s.scalar(select(func.count()).select_from(CreditHold)
                            .where(CreditHold.user_id == user_id, CreditHold.status == "refunded",
                                   CreditHold.settled_at >= since)) or 0)


def with_status(status: str, since: float = 0.0, limit: int = 100) -> list[dict]:
    with db.session() as s:
        rows = s.scalars(select(CreditHold).where(CreditHold.status == status, CreditHold.created_at >= since)
                         .order_by(CreditHold.id.desc()).limit(limit))
        return [_h(h) for h in rows]


def holds_for_ad(ad_id: str) -> list[dict]:
    with db.session() as s:
        return [_h(h) for h in s.scalars(select(CreditHold).where(CreditHold.ad_id == ad_id).order_by(CreditHold.id))]


def holds_for_user(user_id: int, limit: int = 200) -> list[dict]:
    with db.session() as s:
        rows = s.scalars(select(CreditHold).where(CreditHold.user_id == user_id).order_by(CreditHold.id.desc()).limit(limit))
        return [_h(h) for h in rows]


def open_holds() -> list[dict]:
    with db.session() as s:
        return [_h(h) for h in s.scalars(select(CreditHold).where(CreditHold.status == "held"))]


def spent_by_user(since: float) -> dict[int, int]:
    with db.session() as s:
        rows = s.execute(select(CreditHold.user_id, func.sum(CreditHold.credits))
                         .where(CreditHold.status.in_(SPENT), CreditHold.created_at >= since)
                         .group_by(CreditHold.user_id))
        return {uid: int(n or 0) for uid, n in rows}


def used_by_ad(user_id: int) -> list[dict]:
    """Credits spent (or set aside) per ad, newest activity first."""
    with db.session() as s:
        rows = s.execute(select(CreditHold.ad_id, func.sum(CreditHold.credits), func.max(CreditHold.created_at))
                         .where(CreditHold.user_id == user_id, CreditHold.status.in_((*SPENT, "held")))
                         .group_by(CreditHold.ad_id).order_by(func.max(CreditHold.created_at).desc()))
        return [{"ad_id": a, "credits": int(n or 0), "last_at": last} for a, n, last in rows]


def used_since(user_id: int, since: float) -> int:
    with db.session() as s:
        return int(s.scalar(select(func.coalesce(func.sum(CreditHold.credits), 0))
                            .where(CreditHold.user_id == user_id, CreditHold.status.in_((*SPENT, "held")),
                                   CreditHold.created_at >= since)) or 0)
