"""Integration test for POST /api/contracts/{id}/lock — Sprint 3 Task 3.5.

The client computes SHA-256 of the normalized cards, posts it with the
lock request, server verifies and stores. Hash mismatch = 409.
"""
import hashlib
import json
import os
import uuid
import pytest
import pytest_asyncio
from httpx import AsyncClient, ASGITransport
from sqlalchemy import update as sql_update

from app.main import app
from app.modules.contract.repository import ContractRepository
from app.db.session import SessionLocal, engine
from app.db.models import Contract


PG_REQUIRED = "DATABASE_URL not set; docker run databuddy-pg first"


@pytest_asyncio.fixture(autouse=True)
async def _dispose_engine():
    yield
    await engine.dispose()


def _hash_cards(cards: list[dict]) -> str:
    """SHA-256 of canonical-JSON-serialized cards (sorted keys)."""
    canonical = json.dumps(cards, sort_keys=True, ensure_ascii=False, default=str)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


@pytest_asyncio.fixture
async def contract_with_cards():
    """Create a contract in REVIEW state with cards pre-populated."""
    repo = ContractRepository()
    cid = await repo.create(industry="test_lock", source_file="x.xlsx", original_filename="x.xlsx")
    cards = [{
        "id": str(uuid.uuid4()),
        "name": "MAU",
        "caliber": "登录去重",
        "formula": "COUNT(DISTINCT user_id)",
        "unit": "人",
        "synonyms": ["月活"],
        "confidence": 0.85,
        "source_ref": {"sheet_name": "KPI", "cell_address": "B1", "raw_value": "MAU",
                       "extraction_method": "rule",
                       "extracted_at": "2026-06-06T12:00:00"},
    }]
    await repo.update_cards(cid, cards)
    await repo.update_status(cid, "REVIEW")
    yield {"contract_id": cid, "cards": cards}
    # cleanup
    from sqlalchemy import delete
    async with SessionLocal() as s:
        await s.execute(delete(Contract).where(Contract.id == cid))
        await s.commit()


@pytest.mark.asyncio
@pytest.mark.skipif(not os.getenv("DATABASE_URL"), reason=PG_REQUIRED)
async def test_lock_with_correct_hash_succeeds(contract_with_cards):
    expected = _hash_cards(contract_with_cards["cards"])
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://t") as c:
        r = await c.post(
            f"/api/contracts/{contract_with_cards['contract_id']}/lock",
            json={"signature": expected},
        )
    if r.status_code == 503:
        pytest.skip("DB unavailable")
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["status"] == "LOCKED"
    assert body["locked_signature"] == expected


@pytest.mark.asyncio
@pytest.mark.skipif(not os.getenv("DATABASE_URL"), reason=PG_REQUIRED)
async def test_lock_with_wrong_hash_returns_409(contract_with_cards):
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://t") as c:
        r = await c.post(
            f"/api/contracts/{contract_with_cards['contract_id']}/lock",
            json={"signature": "0" * 64},
        )
    if r.status_code == 503:
        pytest.skip("DB unavailable")
    assert r.status_code == 409
    assert "mismatch" in r.json()["detail"].lower() or "hash" in r.json()["detail"].lower()


@pytest.mark.asyncio
@pytest.mark.skipif(not os.getenv("DATABASE_URL"), reason=PG_REQUIRED)
async def test_lock_on_draft_returns_409(contract_with_cards):
    """Locking requires REVIEW state. DRAFT is not allowed."""
    from app.modules.contract.repository import ContractRepository
    repo = ContractRepository()
    await repo.update_status(contract_with_cards["contract_id"], "DRAFT")
    # actually the contract was set to REVIEW above, force back to DRAFT
    # by using the update_status — but state machine would block. Use raw.
    from sqlalchemy import update as sql_update
    from app.db.models import Contract as C
    async with SessionLocal() as s:
        await s.execute(sql_update(C).where(C.id == contract_with_cards["contract_id"])
                       .values(status="DRAFT", version=C.version + 1))
        await s.commit()

    sig = _hash_cards(contract_with_cards["cards"])
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://t") as c:
        r = await c.post(
            f"/api/contracts/{contract_with_cards['contract_id']}/lock",
            json={"signature": sig},
        )
    if r.status_code == 503:
        pytest.skip("DB unavailable")
    assert r.status_code == 409


@pytest.mark.asyncio
@pytest.mark.skipif(not os.getenv("DATABASE_URL"), reason=PG_REQUIRED)
async def test_lock_unknown_contract_returns_404():
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://t") as c:
        r = await c.post(
            f"/api/contracts/{uuid.uuid4()}/lock",
            json={"signature": "abc"},
        )
    if r.status_code == 503:
        pytest.skip("DB unavailable")
    assert r.status_code == 404


@pytest.mark.asyncio
@pytest.mark.skipif(not os.getenv("DATABASE_URL"), reason=PG_REQUIRED)
async def test_double_lock_returns_409(contract_with_cards):
    expected = _hash_cards(contract_with_cards["cards"])
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://t") as c:
        r1 = await c.post(
            f"/api/contracts/{contract_with_cards['contract_id']}/lock",
            json={"signature": expected},
        )
        r2 = await c.post(
            f"/api/contracts/{contract_with_cards['contract_id']}/lock",
            json={"signature": expected},
        )
    if r1.status_code == 503:
        pytest.skip("DB unavailable")
    assert r1.status_code == 200
    assert r2.status_code == 409  # already locked
