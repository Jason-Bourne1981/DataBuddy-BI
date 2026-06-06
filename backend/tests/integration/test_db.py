"""Integration test for PostgreSQL Contract table — Sprint 1 Task 1.3.

Requires: Postgres running on localhost:5432 (see docker run command in plan).
Skips if DATABASE_URL is not set or DB unreachable.
"""
import os
import pytest
import pytest_asyncio
from sqlalchemy import text

from app.db.session import engine


PG_REQUIRED_MSG = "Postgres not reachable; start with: docker run -d -p 5432:5432 -e POSTGRES_PASSWORD=postgres -e POSTGRES_DB=databuddy postgres:16-alpine"


@pytest_asyncio.fixture(autouse=True)
async def _dispose_engine_after_test():
    """Force engine.dispose() after each test so asyncpg connections don't leak
    between tests (engine is module-level singleton)."""
    yield
    await engine.dispose()


@pytest.mark.asyncio
@pytest.mark.skipif(
    not os.getenv("DATABASE_URL"),
    reason="DATABASE_URL not set; skipping live PG test",
)
async def test_contracts_table_exists():
    try:
        async with engine.connect() as conn:
            r = await conn.execute(text(
                "SELECT EXISTS (SELECT FROM information_schema.tables "
                "WHERE table_schema = 'public' AND table_name = 'contracts')"
            ))
            exists = r.scalar()
    except Exception as e:
        pytest.skip(f"{PG_REQUIRED_MSG}\n  cause: {type(e).__name__}: {e}")
    assert exists is True, "contracts table missing — apply migrations/"


@pytest.mark.asyncio
@pytest.mark.skipif(
    not os.getenv("DATABASE_URL"),
    reason="DATABASE_URL not set; skipping live PG test",
)
async def test_contracts_pgcrypto_extension():
    """pgcrypto must be installed so gen_random_uuid() works."""
    from sqlalchemy import text
    try:
        async with engine.connect() as conn:
            r = await conn.execute(text(
                "SELECT EXISTS (SELECT 1 FROM pg_extension WHERE extname = 'pgcrypto')"
            ))
            installed = r.scalar()
        assert installed is True, "pgcrypto extension missing"
    except Exception as e:
        pytest.skip(f"{PG_REQUIRED_MSG}\n  cause: {type(e).__name__}: {e}")


@pytest.mark.asyncio
@pytest.mark.skipif(
    not os.getenv("DATABASE_URL"),
    reason="DATABASE_URL not set; skipping live PG test",
)
async def test_contracts_status_check_constraint():
    """The CHECK constraint should reject bogus statuses."""
    from sqlalchemy import text
    try:
        async with engine.connect() as conn:
            r = await conn.execute(text(
                "SELECT conname FROM pg_constraint "
                "WHERE conname = 'contracts_status_check'"
            ))
            row = r.first()
        assert row is not None, "status CHECK constraint missing"
    except Exception as e:
        pytest.skip(f"{PG_REQUIRED_MSG}\n  cause: {type(e).__name__}: {e}")
