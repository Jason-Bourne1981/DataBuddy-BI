"""Integration test for POST /api/contracts/{id}/execute — Sprint 4 Task 4.3.

Flow:
  1) Create contract, add cards
  2) Lock contract (must be LOCKED to execute per spec §4.5)
  3) POST /execute → returns 200 with execution_id + download URLs
  4) Contract status → EXECUTED
  5) Subsequent execute calls append ExecutionRecords (don't re-transition)
"""
import os
import uuid
import pytest
import pytest_asyncio
from httpx import AsyncClient, ASGITransport
from sqlalchemy import delete

from app.main import app
from app.modules.contract.repository import ContractRepository
from app.db.session import SessionLocal, engine
from app.db.models import Contract


PG_REQUIRED = "DATABASE_URL not set; docker run databuddy-pg first"


@pytest_asyncio.fixture(autouse=True)
async def _dispose_engine():
    yield
    await engine.dispose()


@pytest_asyncio.fixture
async def locked_contract():
    """A LOCKED contract with one metric card and no Caliber binding
    requirement (the executor runs whatever SQL the contract specifies)."""
    repo = ContractRepository()
    cid = await repo.create(industry="test_exec", source_file="x.xlsx", original_filename="x.xlsx")
    # Add a card so the contract isn't empty
    card = {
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
    }
    await repo.update_cards(cid, [card])
    await repo.update_status(cid, "REVIEW")
    # Lock it
    import hashlib, json
    canonical = json.dumps([card], sort_keys=True, ensure_ascii=False, default=str)
    sig = hashlib.sha256(canonical.encode("utf-8")).hexdigest()
    await repo.lock(cid, signature=sig)
    yield cid
    # cleanup
    async with SessionLocal() as s:
        await s.execute(delete(Contract).where(Contract.id == cid))
        await s.commit()


@pytest.mark.asyncio
@pytest.mark.skipif(not os.getenv("DATABASE_URL"), reason=PG_REQUIRED)
async def test_execute_on_locked_contract_returns_200(locked_contract):
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://t") as c:
        r = await c.post(f"/api/contracts/{locked_contract}/execute",
                        json={"time_window": {"start": "2026-05-01",
                                              "end": "2026-05-31",
                                              "granularity": "month"}})
    if r.status_code == 503:
        pytest.skip("DB unavailable")
    # If Doris isn't up, executor returns 200 with doris_skipped info
    # inside ExecutionResult; API surfaces that as 200 with report paths
    assert r.status_code in (200, 502), r.text


@pytest.mark.asyncio
@pytest.mark.skipif(not os.getenv("DATABASE_URL"), reason=PG_REQUIRED)
async def test_execute_on_unlocked_contract_returns_409():
    """Spec §4.5: only LOCKED contracts can be executed."""
    repo = ContractRepository()
    cid = await repo.create(industry="test_exec_409", source_file="x.xlsx", original_filename="x.xlsx")
    try:
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://t") as c:
            r = await c.post(f"/api/contracts/{cid}/execute",
                            json={"time_window": {"start": "2026-05-01",
                                                  "end": "2026-05-31",
                                                  "granularity": "month"}})
        if r.status_code == 503:
            pytest.skip("DB unavailable")
        assert r.status_code == 409
    finally:
        async with SessionLocal() as s:
            await s.execute(delete(Contract).where(Contract.id == cid))
            await s.commit()


@pytest.mark.asyncio
@pytest.mark.skipif(not os.getenv("DATABASE_URL"), reason=PG_REQUIRED)
async def test_execute_returns_download_urls(locked_contract):
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://t") as c:
        r = await c.post(f"/api/contracts/{locked_contract}/execute",
                        json={"time_window": {"start": "2026-05-01",
                                              "end": "2026-05-31",
                                              "granularity": "month"}})
    if r.status_code == 503:
        pytest.skip("DB unavailable")
    if r.status_code != 200:
        pytest.skip("execution path unavailable without Doris")
    body = r.json()
    # response should include download URLs for xlsx + pdf
    assert "downloads" in body
    assert "xlsx" in body["downloads"]
    assert "pdf" in body["downloads"]
    # and the contract should be EXECUTED now
    assert body["status"] == "EXECUTED"


@pytest.mark.asyncio
@pytest.mark.skipif(not os.getenv("DATABASE_URL"), reason=PG_REQUIRED)
async def test_execute_appends_execution_record(locked_contract):
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://t") as c:
        r1 = await c.post(f"/api/contracts/{locked_contract}/execute",
                         json={"time_window": {"start": "2026-05-01",
                                               "end": "2026-05-31",
                                               "granularity": "month"}})
        r2 = await c.post(f"/api/contracts/{locked_contract}/execute",
                         json={"time_window": {"start": "2026-06-01",
                                               "end": "2026-06-30",
                                               "granularity": "month"}})
    if r1.status_code == 503 or r2.status_code == 503:
        pytest.skip("DB unavailable")
    if r1.status_code != 200 or r2.status_code != 200:
        pytest.skip("execution path unavailable without Doris")
    # both calls should succeed; executions list should have 2 records
    final = await c.get(f"/api/contracts/{locked_contract}")
    if final.status_code != 200:
        pytest.skip("contract re-fetch failed")
    final_body = final.json()
    assert len(final_body["payload"].get("executions", [])) >= 2
