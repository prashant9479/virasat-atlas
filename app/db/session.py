"""Async engine and session factory. Works with both PostgreSQL and SQLite."""
from typing import AsyncIterator

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.core.config import settings

# Free hosted databases allow only a few connections and close idle ones, so keep the pool small and test connections before use.
_pool_args = {"pool_size": 4, "max_overflow": 4, "pool_pre_ping": True, "pool_recycle": 280} if settings.is_postgres else {}
_connect_args = settings.db_connect_args()

engine = create_async_engine(settings.DATABASE_URL, echo=False, connect_args=_connect_args, **_pool_args)

AsyncSessionLocal = async_sessionmaker(
    bind=engine,
    class_=AsyncSession,
    expire_on_commit=False,
)


async def get_db() -> AsyncIterator[AsyncSession]:
    """FastAPI dependency yielding one session per request."""
    async with AsyncSessionLocal() as session:
        yield session
