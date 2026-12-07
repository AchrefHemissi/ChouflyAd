"""Read-only access to data left by older versions: the first SQLite database and the project.json files."""
import json
import sqlite3
from pathlib import Path
from typing import Iterator

from ..infrastructure.config import LEGACY_DB_PATH, MEDIA_DIR


def find_user(email: str) -> dict | None:
    """{name, password_hash} for this email in the old database, if it exists there."""
    if not LEGACY_DB_PATH.is_file():
        return None
    try:
        con = sqlite3.connect(LEGACY_DB_PATH)
        row = con.execute("SELECT name, password_hash FROM users WHERE email = ?", (email,)).fetchone()
        con.close()
    except sqlite3.Error:
        return None
    return {"name": row[0], "password_hash": row[1]} if row else None


def project_files() -> Iterator[tuple[str, Path, dict | None]]:
    """(ad id, file, its content or None if unreadable) for every old-style project.json."""
    for f in sorted(MEDIA_DIR.glob("*/project.json")):
        try:
            state = json.loads(f.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            state = None
        yield f.parent.name, f, state
