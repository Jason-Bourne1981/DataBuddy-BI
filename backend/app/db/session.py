"""Async SQLAlchemy engine + session factory.

The engine is module-level so tests can share it. URL comes from settings.database_url
which is loaded from env / .env (see app.config).
"""
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.config import settings


def _async_url(url: str) -> str:
    """Ensure the URL uses the asyncpg driver.

    `postgresql://...`  →  `postgresql+asyncpg://...`
    `postgresql+psycopg2://...`  →  `postgresql+asyncpg://...`
    Already-async URLs are returned unchanged.
    """
    if url.startswith("postgresql+asyncpg://"):
        return url
    if url.startswith("postgresql://"):
        return url.replace("postgresql://", "postgresql+asyncpg://", 1)
    if url.startswith("postgres://"):
        return url.replace("postgres://", "postgresql+asyncpg://", 1)
    return url


# echo=False in production; flip to True for SQL debugging
engine = create_async_engine(
    _async_url(settings.database_url),
    echo=False,
    pool_pre_ping=True,
    pool_size=5,
    max_overflow=10,
)

SessionLocal = async_sessionmaker(
    engine,
    class_=AsyncSession,
    expire_on_commit=False,
    autoflush=False,
)


async def get_session() -> AsyncSession:
    """FastAPI dependency — yields a session and ensures cleanup."""
    async with SessionLocal() as session:
        yield session
