from collections.abc import Generator

from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.config import settings

# Build the engine. SQLite (used by the test suite) needs a couple of extra
# options so a single in-memory database is shared across connections/threads.
_url = settings.database_url
_connect_args: dict = {}
_engine_kwargs: dict = {"pool_pre_ping": True}
if _url.startswith("sqlite"):
    _connect_args["check_same_thread"] = False
    if ":memory:" in _url:
        _engine_kwargs["poolclass"] = StaticPool

engine = create_engine(_url, connect_args=_connect_args, **_engine_kwargs)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


class Base(DeclarativeBase):
    """Declarative base for all ORM models."""


def get_db() -> Generator[Session, None, None]:
    """FastAPI dependency that yields a database session and closes it after the request."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
