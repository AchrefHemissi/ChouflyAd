"""Database connection (SQLAlchemy). SQLite locally, PostgreSQL in production; same code for both.

The schema is created and upgraded by Alembic migrations (migrations/), run automatically at startup.
"""
from contextlib import contextmanager
from pathlib import Path

from sqlalchemy import create_engine, event, text
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from . import config

ROOT = Path(__file__).resolve().parents[2]  # the backend folder (alembic.ini, migrations/)
IS_SQLITE = config.DATABASE_URL.startswith("sqlite")

engine = create_engine(
    config.DATABASE_URL,
    pool_pre_ping=True,
    future=True,
    # background jobs use the database from several threads
    connect_args={"check_same_thread": False, "timeout": 15} if IS_SQLITE else {},
)

if IS_SQLITE:
    @event.listens_for(engine, "connect")
    def _sqlite_pragmas(dbapi_conn, _):
        cur = dbapi_conn.cursor()
        cur.execute("PRAGMA foreign_keys = ON")
        cur.execute("PRAGMA journal_mode = WAL")   # readers don't block the writer
        cur.execute("PRAGMA busy_timeout = 15000")
        cur.close()

SessionLocal = sessionmaker(engine, expire_on_commit=False, future=True)


class Base(DeclarativeBase):
    pass


@contextmanager
def session() -> Session:
    """with db.session() as s: ...   -> commits on success, rolls back on error."""
    s = SessionLocal()
    try:
        yield s
        s.commit()
    except Exception:
        s.rollback()
        raise
    finally:
        s.close()


def migrate() -> None:
    """Bring the database schema up to date (alembic upgrade head)."""
    import logging

    from alembic import command
    from alembic.config import Config

    for name in ("alembic", "alembic.runtime.plugins", "alembic.runtime.migration"):
        logging.getLogger(name).setLevel(logging.WARNING)

    cfg = Config(str(ROOT / "alembic.ini"))
    cfg.set_main_option("script_location", str(ROOT / "migrations"))
    cfg.set_main_option("sqlalchemy.url", config.DATABASE_URL.replace("%", "%%"))
    command.upgrade(cfg, "head")


def ping() -> bool:
    with engine.connect() as c:
        return c.execute(text("SELECT 1")).scalar() == 1
