"""Integration test for Apache Doris (MySQL protocol) client — Sprint 1 Task 1.4.

Requires: Doris running on localhost:9030.
Skips if DORIS_HOST not set or DB unreachable.
"""
import os
import pytest

from app.doris.client import DorisClient


DORIS_REQUIRED_MSG = (
    "Doris not reachable; start with:\n"
    "  docker run -d --name databuddy-doris -p 9030:9030 -p 8030:8030 "
    "-e FE_SERVERS='fe1:127.0.0.1:9010' apache/doris:2.0.2\n"
    "See plan Task 1.6 for the production docker-compose version."
)


@pytest.fixture
def client() -> DorisClient:
    return DorisClient()


@pytest.mark.asyncio
async def test_doris_ping_when_unreachable_returns_false(client):
    """If Doris is not up, ping() returns False instead of raising."""
    # Force a bad host/port to ensure we don't accidentally hit a real one
    import os
    os.environ["DORIS_HOST"] = "127.0.0.1"
    os.environ["DORIS_PORT"] = "1"  # nothing listens here
    c = DorisClient()
    ok = await c.ping()
    assert ok is False


@pytest.mark.asyncio
async def test_doris_ping_when_reachable_returns_true():
    """If Doris IS up, ping() returns True (skipped if not)."""
    from app.doris.client import DorisClient
    c = DorisClient()
    ok = await c.ping()
    if not ok:
        pytest.skip(DORIS_REQUIRED_MSG)
    assert ok is True


@pytest.mark.asyncio
async def test_doris_execute_simple_select():
    """If Doris is up, SELECT 1 should return [(1,)]."""
    from app.doris.client import DorisClient
    c = DorisClient()
    try:
        rows = await c.execute("SELECT 1 AS one")
    except Exception as e:
        pytest.skip(f"{DORIS_REQUIRED_MSG}\n  cause: {type(e).__name__}: {e}")
    assert rows == [(1,)]
