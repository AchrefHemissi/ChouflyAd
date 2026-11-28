"""Accounts (database access only)."""
import time

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError

from .. import db
from ..models import Project, User


class EmailTaken(Exception):
    pass


def _public(u: User | None) -> dict | None:
    return {"id": u.id, "email": u.email, "name": u.name} if u else None


def create(email: str, name: str, password_hash: str) -> dict:
    try:
        with db.session() as s:
            u = User(email=email.strip().lower(), name=name, password_hash=password_hash, created_at=time.time())
            s.add(u)
            s.flush()
            return _public(u)
    except IntegrityError as e:
        raise EmailTaken() from e


def get(uid: int) -> dict | None:
    with db.session() as s:
        return _public(s.get(User, uid))


def get_by_email(email: str) -> dict | None:
    with db.session() as s:
        return _public(s.scalar(select(User).where(User.email == email.strip().lower())))


def get_login(email: str) -> tuple[dict | None, str | None]:
    """Returns (user, password_hash) for an email, or (None, None)."""
    with db.session() as s:
        u = s.scalar(select(User).where(User.email == email.strip().lower()))
        return (_public(u), u.password_hash) if u else (None, None)


def set_password(email: str, password_hash: str) -> bool:
    with db.session() as s:
        u = s.scalar(select(User).where(User.email == email.strip().lower()))
        if not u:
            return False
        u.password_hash = password_hash
        return True


def list_with_counts() -> list[dict]:
    with db.session() as s:
        rows = s.execute(
            select(User.id, User.email, User.name, User.created_at, func.count(Project.id))
            .outerjoin(Project, Project.owner_id == User.id).group_by(User.id).order_by(User.id)
        ).all()
        return [{"id": r[0], "email": r[1], "name": r[2], "created_at": r[3], "ads": r[4]} for r in rows]


def owns(uid: int, pid: str) -> bool:
    with db.session() as s:
        return s.scalar(select(func.count()).select_from(Project).where(Project.id == pid, Project.owner_id == uid)) == 1
