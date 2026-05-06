"""Database session — sync psycopg2 driver wrapped with asyncio.to_thread().

Python 3.14 has broken async event loop policies that asyncpg and psycopg3
depend on. We use synchronous psycopg2 via SQLAlchemy and wrap every DB
call in asyncio.to_thread() so the FastAPI event loop stays unblocked.
"""
import asyncio
from contextlib import contextmanager
from typing import Generator

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, Session

from backend.config import settings
from backend.database.models import Base


def _build_sync_url(url: str) -> str:
    """Convert any postgres URL variant to a psycopg2 sync URL."""
    for prefix in (
        "postgresql+asyncpg://",
        "postgresql+psycopg://",
        "postgresql+psycopg2://",
    ):
        if url.startswith(prefix):
            return "postgresql+psycopg2://" + url[len(prefix):]
    if url.startswith("postgresql://"):
        return "postgresql+psycopg2://" + url[len("postgresql://"):]
    return url


_sync_url = _build_sync_url(settings.postgres_url)

engine = create_engine(
    _sync_url,
    pool_size=10,
    max_overflow=20,
    pool_pre_ping=True,
    echo=False,
)

SyncSessionLocal = sessionmaker(
    bind=engine,
    autocommit=False,
    autoflush=False,
)


def init_db_sync() -> None:
    Base.metadata.create_all(bind=engine)


async def init_db() -> None:
    await asyncio.to_thread(init_db_sync)


@contextmanager
def get_sync_session() -> Generator[Session, None, None]:
    session = SyncSessionLocal()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()


async def get_db():
    """FastAPI dependency — yields a sync Session run inside a thread."""
    # We yield the session directly; callers must NOT await DB operations,
    # they go through asyncio.to_thread in the crud layer.
    with get_sync_session() as session:
        yield session


# Keep backward compat: some background tasks use AsyncSessionLocal
class _FakeAsyncSession:
    """Thin shim wrapping a sync Session for background tasks."""

    def __init__(self):
        self._session = SyncSessionLocal()

    async def __aenter__(self):
        return self._session

    async def __aexit__(self, *args):
        if args[1] is None:
            self._session.commit()
        else:
            self._session.rollback()
        self._session.close()


class _AsyncSessionLocalFactory:
    def __call__(self):
        return _FakeAsyncSession()


AsyncSessionLocal = _AsyncSessionLocalFactory()
