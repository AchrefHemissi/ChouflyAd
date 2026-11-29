"""Brands table."""
import time

from sqlalchemy import select

from ..infrastructure import db
from ..infrastructure.models import Brand


def _to_dict(b: Brand | None) -> dict | None:
    if b is None:
        return None
    return {"id": b.id, "owner_id": b.owner_id, "name": b.name, "description": b.description, "logo": b.logo,
            "created_at": b.created_at}


def insert(owner_id: int, name: str, description: str) -> dict:
    with db.session() as s:
        b = Brand(owner_id=owner_id, name=name[:120], description=description[:1000], logo="", created_at=time.time())
        s.add(b)
        s.flush()
        return _to_dict(b)


def get(brand_id: int) -> dict | None:
    with db.session() as s:
        return _to_dict(s.get(Brand, brand_id))


def of_owner(owner_id: int) -> list[dict]:
    with db.session() as s:
        return [_to_dict(b) for b in s.scalars(select(Brand).where(Brand.owner_id == owner_id).order_by(Brand.name))]


def update(brand_id: int, **fields) -> None:
    with db.session() as s:
        b = s.get(Brand, brand_id)
        for k, v in fields.items():
            setattr(b, k, v)


def delete(brand_id: int) -> None:
    with db.session() as s:
        b = s.get(Brand, brand_id)
        if b:
            s.delete(b)
