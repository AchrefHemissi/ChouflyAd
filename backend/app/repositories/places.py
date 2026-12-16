"""Places library table."""
import time

from sqlalchemy import select

from ..infrastructure import db
from ..infrastructure.models import Place


def _to_dict(p: Place | None) -> dict | None:
    if p is None:
        return None
    return {"id": p.id, "owner_id": p.owner_id, "description": p.description, "file": p.file, "created_at": p.created_at, "name": p.name, "tags": p.tags, "seen": p.seen}


def insert(owner_id: int, description: str) -> dict:
    with db.session() as s:
        p = Place(owner_id=owner_id, description=description[:300], file="pending", created_at=time.time())
        s.add(p)
        s.flush()
        return _to_dict(p)


def get(place_id: int) -> dict | None:
    with db.session() as s:
        return _to_dict(s.get(Place, place_id))


def of_owner(owner_id: int) -> list[dict]:
    with db.session() as s:
        rows = s.scalars(select(Place).where(Place.owner_id == owner_id).order_by(Place.id.desc()))
        return [_to_dict(p) for p in rows]


def update(place_id: int, **fields) -> None:
    with db.session() as s:
        p = s.get(Place, place_id)
        for k, v in fields.items():
            setattr(p, k, v)


def set_file(place_id: int, file: str) -> None:
    with db.session() as s:
        s.get(Place, place_id).file = file


def delete(place_id: int) -> None:
    with db.session() as s:
        p = s.get(Place, place_id)
        if p:
            s.delete(p)
