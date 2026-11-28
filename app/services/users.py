"""Accounts (database access only)."""
import time

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError

from .. import db
from ..models import Project, User


class EmailTaken(Exception):
    pass


CONSENTS = {"terms": "terms_accepted_at", "voice": "voice_consent_at"}


def _public(u: User | None) -> dict | None:
    if not u:
        return None
    return {"id": u.id, "email": u.email, "name": u.name, "created_at": u.created_at,
            "terms_accepted": u.terms_accepted_at is not None, "voice_consent": u.voice_consent_at is not None}


def create(email: str, name: str, password_hash: str, terms_accepted: bool = False) -> dict:
    try:
        with db.session() as s:
            now = time.time()
            u = User(email=email.strip().lower(), name=name, password_hash=password_hash, created_at=now,
                     terms_accepted_at=now if terms_accepted else None)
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


def record_consent(uid: int, kind: str) -> dict:
    with db.session() as s:
        u = s.get(User, uid)
        setattr(u, CONSENTS[kind], time.time())
        return _public(u)


def export_record(uid: int) -> dict:
    """Everything stored about the account itself (no password hash)."""
    with db.session() as s:
        u = s.get(User, uid)
        return {"id": u.id, "email": u.email, "name": u.name, "created_at": u.created_at,
                "terms_accepted_at": u.terms_accepted_at, "voice_consent_at": u.voice_consent_at}


def delete(uid: int) -> None:
    """Deletes the account row. Its ads must be deleted first (store.delete_project) to remove their files."""
    with db.session() as s:
        u = s.get(User, uid)
        if u is not None:
            s.delete(u)
