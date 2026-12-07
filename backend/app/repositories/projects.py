"""Projects table: one row per ad, its progress in the `state` JSON column.

Updates go through edit(), which locks the row (per-process lock + SELECT ... FOR UPDATE on PostgreSQL)
so parallel background jobs don't overwrite each other, and bumps `version` on every save.
"""
import copy
import threading
import time
from contextlib import contextmanager
from typing import Callable, Iterator

from sqlalchemy import select

from ..infrastructure import db
from ..infrastructure.models import Project

_locks: dict[str, threading.RLock] = {}
_locks_guard = threading.Lock()


class NotFound(Exception):
    pass


def _lock(pid: str) -> threading.RLock:
    with _locks_guard:
        return _locks.setdefault(pid, threading.RLock())


def _write(row: Project, state: dict) -> None:
    state = {k: v for k, v in state.items() if k != "_version"}
    row.state = state                      # a new dict, so SQLAlchemy sees the change
    row.name = (state.get("name") or "")[:120]
    row.version += 1
    row.updated_at = time.time()


def insert(state: dict) -> None:
    now = time.time()
    with db.session() as s:
        s.add(Project(id=state["id"], owner_id=state["owner_id"], name=(state.get("name") or "")[:120],
                      state=state, version=1, created_at=state.get("created", now), updated_at=now))


def exists(pid: str) -> bool:
    with db.session() as s:
        return s.get(Project, pid) is not None


def owner_of(pid: str) -> int | None:
    with db.session() as s:
        return s.scalar(select(Project.owner_id).where(Project.id == pid))


def get(pid: str) -> dict:
    """A copy of the ad's state, with its current version as `_version`."""
    with db.session() as s:
        row = s.get(Project, pid)
        if row is None:
            raise NotFound(pid)
        state, version = copy.deepcopy(row.state), row.version
    state["_version"] = version
    return state


def save(state: dict) -> None:
    with _lock(state["id"]), db.session() as s:
        row = s.get(Project, state["id"])
        if row is None:
            raise NotFound(state["id"])
        _write(row, copy.deepcopy(state))


@contextmanager
def edit(pid: str) -> Iterator[dict]:
    """with edit(pid) as state: state["x"] = 1   -> load, change, save, in one locked transaction."""
    with _lock(pid), db.session() as s:
        row = s.execute(select(Project).where(Project.id == pid).with_for_update()).scalar_one_or_none()
        if row is None:
            raise NotFound(pid)
        state = copy.deepcopy(row.state)
        yield state
        _write(row, state)


def delete(pid: str) -> None:
    with db.session() as s:
        row = s.get(Project, pid)
        if row is not None:
            s.delete(row)


def ids_for_owner(owner_id: int) -> list[str]:
    with db.session() as s:
        return list(s.scalars(select(Project.id).where(Project.owner_id == owner_id)))


def states_for_owner(owner_id: int) -> list[dict]:
    """Every ad of the owner, newest first."""
    with db.session() as s:
        rows = s.scalars(select(Project).where(Project.owner_id == owner_id).order_by(Project.created_at.desc())).all()
        return [copy.deepcopy(r.state) for r in rows]


def update_all(change: Callable[[dict], bool]) -> int:
    """Applies change(state) to every ad; saves the ones where it returns True. Returns how many."""
    n = 0
    with db.session() as s:
        for row in s.scalars(select(Project)).all():
            state = copy.deepcopy(row.state)
            if change(state):
                _write(row, state)
                n += 1
    return n
