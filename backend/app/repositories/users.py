"""Users table."""
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError

from ..infrastructure import db
from ..infrastructure.models import Project, User


class EmailTaken(Exception):
    pass


def _to_dict(u: User | None) -> dict | None:
    if u is None:
        return None
    return {"id": u.id, "email": u.email, "name": u.name, "created_at": u.created_at,
            "terms_accepted_at": u.terms_accepted_at, "voice_consent_at": u.voice_consent_at,
            "password_changed_at": u.password_changed_at}


def insert(email: str, name: str, password_hash: str, created_at: float, terms_accepted_at: float | None) -> dict:
    try:
        with db.session() as s:
            u = User(email=email, name=name, password_hash=password_hash, created_at=created_at,
                     terms_accepted_at=terms_accepted_at)
            s.add(u)
            s.flush()
            return _to_dict(u)
    except IntegrityError as e:
        raise EmailTaken() from e


def get(uid: int) -> dict | None:
    with db.session() as s:
        return _to_dict(s.get(User, uid))


def get_by_email(email: str) -> dict | None:
    with db.session() as s:
        return _to_dict(s.scalar(select(User).where(User.email == email)))


def get_password_hash(email: str) -> tuple[dict | None, str | None]:
    with db.session() as s:
        u = s.scalar(select(User).where(User.email == email))
        return (_to_dict(u), u.password_hash) if u else (None, None)


def set_password_hash(email: str, password_hash: str, changed_at: float) -> bool:
    with db.session() as s:
        u = s.scalar(select(User).where(User.email == email))
        if u is None:
            return False
        u.password_hash = password_hash
        u.password_changed_at = changed_at
        return True


def set_timestamp(uid: int, column: str, value: float) -> dict | None:
    """column: 'terms_accepted_at' or 'voice_consent_at'."""
    if column not in ("terms_accepted_at", "voice_consent_at"):
        raise ValueError(column)
    with db.session() as s:
        u = s.get(User, uid)
        if u is None:
            return None
        setattr(u, column, value)
        return _to_dict(u)


def delete(uid: int) -> None:
    with db.session() as s:
        u = s.get(User, uid)
        if u is not None:
            s.delete(u)


def list_with_ad_counts() -> list[dict]:
    with db.session() as s:
        rows = s.execute(
            select(User.id, User.email, User.name, User.created_at, func.count(Project.id))
            .outerjoin(Project, Project.owner_id == User.id).group_by(User.id).order_by(User.id)
        ).all()
        return [{"id": r[0], "email": r[1], "name": r[2], "created_at": r[3], "ads": r[4]} for r in rows]
