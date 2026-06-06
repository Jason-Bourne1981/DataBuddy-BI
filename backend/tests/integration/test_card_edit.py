"""Integration test for PATCH /api/contracts/{id}/cards/{cid} — Sprint 3 Task 3.4."""
import os
import pytest
import pytest_asyncio
import uuid
from httpx import AsyncClient, ASGITransport

from app.main import app
from app.modules.contract.repository import ContractRepository
from app.db.session import engine


PG_REQUIRED = "DATABASE_URL not set; docker run databuddy-pg first"


@pytest_asyncio.fixture(autouse=True)
async def _dispose_engine():
    """Force engine dispose after each test (see Sprint 1.3 note in dev-notes)."""
    yield
    await engine.dispose()


@pytest_asyncio.fixture
async def contract_id():
    repo = ContractRepository()
    cid = await repo.create(
        industry="test_patch",
        source_file="x.xlsx",
        original_filename="x.xlsx",
    )
    yield cid
    # cleanup: delete by raw SQL is fine, ORM cascade not set up
    from app.db.session import SessionLocal
    from app.db.models import Contract
    from sqlalchemy import delete
    async with SessionLocal() as s:
        await s.execute(delete(Contract).where(Contract.id == cid))
        await s.commit()


@pytest.mark.asyncio
@pytest.mark.skipif(not os.getenv("DATABASE_URL"), reason=PG_REQUIRED)
async def test_patch_card_updates_field(contract_id):
    repo = ContractRepository()
    from app.models.cards import MetricCard, SourceRef, ExtractionMethod
    from app.db.session import SessionLocal
    from sqlalchemy import update as sql_update
    from app.db.models import Contract

    # Pre-populate with a card
    metric = MetricCard(
        id=uuid.uuid4(),
        name="MAU",
        caliber="登录去重",
        formula="COUNT(DISTINCT user_id)",
        confidence=0.85,
        source_ref=SourceRef(
            sheet_name="KPI", cell_address="B1", raw_value="MAU",
            extraction_method=ExtractionMethod.RULE,
        ),
    )
    async with SessionLocal() as s:
        await s.execute(sql_update(Contract).where(Contract.id == contract_id)
                       .values(payload={"source_file": "x.xlsx",
                                       "original_filename": "x.xlsx",
                                       "cards": [metric.model_dump(mode="json")]}))
        await s.commit()

    # Now PATCH
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://t") as c:
        r = await c.patch(
            f"/api/contracts/{contract_id}/cards/{metric.id}",
            json={"caliber": "登录去重(剔除测试号)", "unit": "人"},
        )
    if r.status_code == 503:
        pytest.skip("DB unavailable")
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["status"] == "REVIEW"  # state machine: DRAFT → REVIEW on first edit
    card = next(c for c in body["payload"]["cards"] if c["id"] == str(metric.id))
    assert card["caliber"] == "登录去重(剔除测试号)"
    assert card["unit"] == "人"


@pytest.mark.asyncio
@pytest.mark.skipif(not os.getenv("DATABASE_URL"), reason=PG_REQUIRED)
async def test_patch_unknown_card_returns_404(contract_id):
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://t") as c:
        r = await c.patch(
            f"/api/contracts/{contract_id}/cards/{uuid.uuid4()}",
            json={"caliber": "x"},
        )
    if r.status_code == 503:
        pytest.skip("DB unavailable")
    assert r.status_code == 404


@pytest.mark.asyncio
@pytest.mark.skipif(not os.getenv("DATABASE_URL"), reason=PG_REQUIRED)
async def test_patch_on_locked_contract_returns_409(contract_id):
    """Spec §4.5: LOCKED contracts are immutable. 409 not 200."""
    from app.modules.contract.repository import ContractRepository
    repo = ContractRepository()
    await repo.update_status(contract_id, "LOCKED")  # bypass state machine for test

    # Need a card to patch
    from app.models.cards import MetricCard, SourceRef, ExtractionMethod
    metric = MetricCard(
        id=uuid.uuid4(), name="X", confidence=0.85,
        source_ref=SourceRef(
            sheet_name="S", cell_address="A1", raw_value="X",
            extraction_method=ExtractionMethod.RULE,
        ),
    )
    from app.db.session import SessionLocal
    from sqlalchemy import update as sql_update
    from app.db.models import Contract
    async with SessionLocal() as s:
        await s.execute(sql_update(Contract).where(Contract.id == contract_id)
                       .values(payload={"source_file": "x", "original_filename": "x",
                                       "cards": [metric.model_dump(mode="json")],
                                       "lock_blocking": True}))
        await s.commit()

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://t") as c:
        r = await c.patch(
            f"/api/contracts/{contract_id}/cards/{metric.id}",
            json={"name": "Y"},
        )
    if r.status_code == 503:
        pytest.skip("DB unavailable")
    assert r.status_code == 409


@pytest.mark.asyncio
@pytest.mark.skipif(not os.getenv("DATABASE_URL"), reason=PG_REQUIRED)
async def test_patch_returns_updated_contract_with_bumped_version(contract_id):
    repo = ContractRepository()
    from app.models.cards import MetricCard, SourceRef, ExtractionMethod
    metric = MetricCard(
        id=uuid.uuid4(), name="MAU", confidence=0.85,
        source_ref=SourceRef(
            sheet_name="S", cell_address="A1", raw_value="MAU",
            extraction_method=ExtractionMethod.RULE,
        ),
    )
    initial = await repo.update_cards(contract_id, [metric])
    initial_version = initial["version"]

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://t") as c:
        r = await c.patch(
            f"/api/contracts/{contract_id}/cards/{metric.id}",
            json={"name": "MAU_updated"},
        )
    if r.status_code == 503:
        pytest.skip("DB unavailable")
    assert r.json()["version"] > initial_version
