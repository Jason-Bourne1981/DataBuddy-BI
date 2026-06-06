"""Integration test for ContractRepository — Sprint 3 Task 3.3.

Tests roundtrip create / get / update_card / lock / list operations
against the live Postgres from Sprint 1.3.
"""
import os
import uuid
import pytest
import pytest_asyncio
from sqlalchemy import delete

from app.db.models import Contract
from app.db.session import SessionLocal, engine
from app.models.cards import (
    MetricCard, DimensionCard, ConstraintCard, TaskCard,
    SourceRef, ExtractionMethod, DimensionType, Granularity, TaskType, OutputFormat,
)
from app.models.contract import ContractStatus
from app.modules.contract.repository import ContractRepository, ContractNotFound


PG_REQUIRED = "DATABASE_URL not set; docker run databuddy-pg first"


@pytest_asyncio.fixture(autouse=True)
async def _dispose_engine():
    yield
    await engine.dispose()


@pytest_asyncio.fixture
async def repo():
    r = ContractRepository()
    yield r
    # cleanup any test rows we created
    async with SessionLocal() as s:
        await s.execute(delete(Contract).where(Contract.industry == "test_repo"))
        await s.commit()


def _mk_metric(name: str = "MAU") -> MetricCard:
    return MetricCard(
        id=uuid.uuid4(),
        name=name,
        caliber="登录去重",
        formula="COUNT(DISTINCT user_id)",
        unit="人",
        confidence=0.85,
        source_ref=SourceRef(
            sheet_name="KPI", cell_address="B1", raw_value=name,
            extraction_method=ExtractionMethod.RULE,
        ),
    )


def _mk_dimension() -> DimensionCard:
    return DimensionCard(
        id=uuid.uuid4(),
        name="省份",
        hierarchy="全国/省",
        dimension_type=DimensionType.ENUM,
        value_range="北京,广东,江苏",
        confidence=0.9,
        source_ref=SourceRef(
            sheet_name="KPI", cell_address="A5", raw_value="省份",
            extraction_method=ExtractionMethod.RULE,
        ),
    )


@pytest.mark.asyncio
@pytest.mark.skipif(not os.getenv("DATABASE_URL"), reason=PG_REQUIRED)
async def test_create_and_get_roundtrip(repo):
    contract_id = await repo.create(
        industry="test_repo",
        source_file="/tmp/test.xlsx",
        original_filename="test.xlsx",
    )
    assert isinstance(contract_id, uuid.UUID)
    fetched = await repo.get(contract_id)
    assert fetched["id"] == contract_id
    assert fetched["status"] == "DRAFT"
    assert fetched["industry"] == "test_repo"
    assert fetched["payload"]["source_file"] == "/tmp/test.xlsx"
    assert fetched["version"] == 1


@pytest.mark.asyncio
@pytest.mark.skipif(not os.getenv("DATABASE_URL"), reason=PG_REQUIRED)
async def test_get_unknown_id_raises(repo):
    with pytest.raises(ContractNotFound):
        await repo.get(uuid.uuid4())


@pytest.mark.asyncio
@pytest.mark.skipif(not os.getenv("DATABASE_URL"), reason=PG_REQUIRED)
async def test_update_card_replaces_card_in_payload(repo):
    cid = await repo.create(industry="test_repo", source_file="x.xlsx", original_filename="x.xlsx")
    metric = _mk_metric("MAU")
    dim = _mk_dimension()
    await repo.update_cards(cid, [metric, dim])

    # Now update the metric's caliber
    metric.caliber = "去重(剔除测试号)"
    await repo.update_cards(cid, [metric, dim])

    fetched = await repo.get(cid)
    cards = fetched["payload"]["cards"]
    assert len(cards) == 2
    names = [c["name"] for c in cards]
    assert "MAU" in names and "省份" in names
    m = next(c for c in cards if c["name"] == "MAU")
    assert m["caliber"] == "去重(剔除测试号)"
    assert fetched["version"] == 3  # 1 (create) + 1 (first update) + 1 (second update)


@pytest.mark.asyncio
@pytest.mark.skipif(not os.getenv("DATABASE_URL"), reason=PG_REQUIRED)
async def test_update_status_persists(repo):
    cid = await repo.create(industry="test_repo", source_file="x.xlsx", original_filename="x.xlsx")
    await repo.update_status(cid, "REVIEW")
    fetched = await repo.get(cid)
    assert fetched["status"] == "REVIEW"


@pytest.mark.asyncio
@pytest.mark.skipif(not os.getenv("DATABASE_URL"), reason=PG_REQUIRED)
async def test_lock_sets_signature_and_timestamp(repo):
    cid = await repo.create(industry="test_repo", source_file="x.xlsx", original_filename="x.xlsx")
    await repo.lock(cid, signature="deadbeef" * 8)
    fetched = await repo.get(cid)
    assert fetched["status"] == "LOCKED"
    assert fetched["locked_signature"] == "deadbeef" * 8
    assert fetched["locked_at"] is not None


@pytest.mark.asyncio
@pytest.mark.skipif(not os.getenv("DATABASE_URL"), reason=PG_REQUIRED)
async def test_list_by_industry(repo):
    cid1 = await repo.create(industry="test_repo", source_file="a.xlsx", original_filename="a.xlsx")
    cid2 = await repo.create(industry="test_repo", source_file="b.xlsx", original_filename="b.xlsx")
    listed = await repo.list_by_industry("test_repo", limit=10)
    ids = {c["id"] for c in listed}
    assert cid1 in ids and cid2 in ids


@pytest.mark.asyncio
@pytest.mark.skipif(not os.getenv("DATABASE_URL"), reason=PG_REQUIRED)
async def test_get_handles_4_card_kinds(repo):
    """Sprint 3.1 added 3 card types — repo must handle all 4."""
    cid = await repo.create(industry="test_repo", source_file="x.xlsx", original_filename="x.xlsx")
    metric = _mk_metric("MAU")
    dim = _mk_dimension()
    constraint = ConstraintCard(
        id=uuid.uuid4(),
        filter="is_active = true",
        time_window_start=None,
        time_window_end=None,
        granularity=Granularity.MONTH,
        sample_limit=1000,
        confidence=0.85,
        source_ref=SourceRef(
            sheet_name="KPI", cell_address="C1", raw_value="is_active=true",
            extraction_method=ExtractionMethod.RULE,
        ),
    )
    task = TaskCard(
        id=uuid.uuid4(),
        task_type=TaskType.DESCRIBE,
        method="SELECT 1",
        output_format=OutputFormat.TABLE,
        confidence=0.9,
        source_ref=SourceRef(
            sheet_name="KPI", cell_address="D1", raw_value="describe",
            extraction_method=ExtractionMethod.RULE,
        ),
    )
    await repo.update_cards(cid, [metric, dim, constraint, task])
    fetched = await repo.get(cid)
    kinds = {c.get("source_ref", {}).get("extraction_method") for c in fetched["payload"]["cards"]}
    assert all(k == "rule" for k in kinds)
    assert len(fetched["payload"]["cards"]) == 4
