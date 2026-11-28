"""Accounts and ad ownership (database access only)."""
import sqlite3
import time

from .. import db
from . import store


class EmailTaken(Exception):
    pass


def _public(row: sqlite3.Row | None) -> dict | None:
    return {"id": row["id"], "email": row["email"], "name": row["name"]} if row else None


def create(email: str, name: str, password_hash: str) -> dict:
    with db.session() as c:
        try:
            cur = c.execute("INSERT INTO users (email, name, password_hash, created_at) VALUES (?, ?, ?, ?)",
                            (email, name, password_hash, time.time()))
        except sqlite3.IntegrityError as e:
            raise EmailTaken() from e
        uid = cur.lastrowid
        first = c.execute("SELECT COUNT(*) FROM users").fetchone()[0] == 1
    if first:
        adopt_unowned_projects(uid)
    return get(uid)


def get(uid: int) -> dict | None:
    with db.session() as c:
        return _public(c.execute("SELECT * FROM users WHERE id = ?", (uid,)).fetchone())


def get_login(email: str) -> tuple[dict | None, str | None]:
    """Returns (user, password_hash) for an email, or (None, None)."""
    with db.session() as c:
        row = c.execute("SELECT * FROM users WHERE email = ?", (email,)).fetchone()
    return (_public(row), row["password_hash"]) if row else (None, None)


# ---------------------------------------------------------------- ownership
def add_project(pid: str, owner_id: int) -> None:
    with db.session() as c:
        c.execute("INSERT INTO projects (id, owner_id, created_at) VALUES (?, ?, ?)", (pid, owner_id, time.time()))


def remove_project(pid: str) -> None:
    with db.session() as c:
        c.execute("DELETE FROM projects WHERE id = ?", (pid,))


def owns(uid: int, pid: str) -> bool:
    with db.session() as c:
        return c.execute("SELECT 1 FROM projects WHERE id = ? AND owner_id = ?", (pid, uid)).fetchone() is not None


def project_ids(uid: int) -> list[str]:
    with db.session() as c:
        return [r["id"] for r in c.execute("SELECT id FROM projects WHERE owner_id = ?", (uid,))]


def adopt_unowned_projects(uid: int) -> int:
    """Ads made before accounts existed belong to the first account created."""
    with db.session() as c:
        known = {r["id"] for r in c.execute("SELECT id FROM projects")}
        new = [pid for pid in store.all_project_ids() if pid not in known]
        now = time.time()
        c.executemany("INSERT INTO projects (id, owner_id, created_at) VALUES (?, ?, ?)", [(p, uid, now) for p in new])
    return len(new)
