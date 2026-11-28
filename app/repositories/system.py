"""Infrastructure checks."""
from ..infrastructure import db


def database_ok() -> bool:
    try:
        return db.ping()
    except Exception:  # noqa: BLE001
        return False
