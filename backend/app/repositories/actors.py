"""Actor library table."""
import time

from sqlalchemy import or_, select

from ..infrastructure import db
from ..infrastructure.models import Actor


def _to_dict(a: Actor | None) -> dict | None:
    if a is None:
        return None
    return {"id": a.id, "owner_id": a.owner_id, "shared": bool(a.shared), "prompt": a.prompt, "file": a.file,
            "created_at": a.created_at, "name": a.name, "tags": a.tags, "gender": a.gender, "description": a.description}


def insert(file: str, prompt: str, owner_id: int | None, shared: bool) -> dict:
    with db.session() as s:
        a = Actor(file=file, prompt=prompt[:1000], owner_id=owner_id, shared=int(shared), created_at=time.time())
        s.add(a)
        s.flush()
        return _to_dict(a)


def get(actor_id: int) -> dict | None:
    with db.session() as s:
        return _to_dict(s.get(Actor, actor_id))


def visible_to(user_id: int) -> list[dict]:
    """The shared actors first (oldest = the default), then the account's own, newest first."""
    with db.session() as s:
        rows = s.scalars(select(Actor).where(or_(Actor.shared == 1, Actor.owner_id == user_id)))
        out = [_to_dict(a) for a in rows]
    return sorted(out, key=lambda a: (not a["shared"], a["id"] if a["shared"] else -a["id"]))


def shared_default() -> dict | None:
    with db.session() as s:
        return _to_dict(s.scalars(select(Actor).where(Actor.shared == 1).order_by(Actor.id).limit(1)).first())


def update(actor_id: int, **fields) -> None:
    with db.session() as s:
        a = s.get(Actor, actor_id)
        for k, v in fields.items():
            setattr(a, k, v)


def set_shared(actor_id: int, shared: bool) -> None:
    with db.session() as s:
        s.get(Actor, actor_id).shared = int(shared)


def set_file(actor_id: int, file: str) -> None:
    with db.session() as s:
        s.get(Actor, actor_id).file = file


def delete(actor_id: int) -> None:
    with db.session() as s:
        a = s.get(Actor, actor_id)
        if a:
            s.delete(a)
