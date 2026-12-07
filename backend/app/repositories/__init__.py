"""Data access layer: the only code that talks to the database, the media folder and old-version files.

Repositories return plain dicts (never ORM objects) and contain no business rules.
"""
from sqlalchemy.exc import OperationalError as _OperationalError

# Errors that can pass if the same thing is tried again a moment later: the disk, the database (locked, connection lost).
PASSING_ERRORS: tuple[type[Exception], ...] = (OSError, _OperationalError)
