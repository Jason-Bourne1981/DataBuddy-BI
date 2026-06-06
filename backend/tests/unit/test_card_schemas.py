"""Unit test for the full 4-card family + Contract schema — Sprint 3 Task 3.1.

Sprint 2 already created MetricCard. This test verifies the other 3
card types (Dimension / Constraint / Task) plus the wrapper Contract.
"""
import json
import pytest
from uuid import uuid4
from datetime import datetime

from app.models.cards import (
    MetricCard, DimensionCard, ConstraintCard, TaskCard,
    DimensionType, TaskType, Granularity, SourceRef, ExtractionMethod,
)
from app.models.contract import (
    Contract, ContractStatus, RevisionLog, ExecutionRecord,
)


# ============================================================================
# DimensionCard
# ============================================================================

def test_dimension_card_round_trips_to_json():
    c = DimensionCard(
        id=uuid4(),
        name="省份",
        hierarchy="全国/省/市",
        dimension_type=DimensionType.ENUM,
        value_range="北京,广东,江苏",
        confidence=0.95,
        source_ref=SourceRef(
            sheet_name="KPI",
            cell_address="A5",
            raw_value="省份",
            extraction_method=ExtractionMethod.RULE,
        ),
        linked_metrics=[uuid4()],
    )
    blob = c.model_dump_json()
    restored = DimensionCard.model_validate_json(blob)
    assert restored.name == "省份"
    assert restored.dimension_type == DimensionType.ENUM
    assert restored.value_range == "北京,广东,江苏"
    assert restored.confidence == 0.95
    assert restored.source_ref.cell_address == "A5"


def test_dimension_type_enum_values():
    """Expose the 4 dimension kinds per spec §4.2."""
    assert DimensionType.ENUM.value == "enum"
    assert DimensionType.CONTINUOUS.value == "continuous"
    assert DimensionType.DATE.value == "date"
    assert DimensionType.GEO.value == "geo"


# ============================================================================
# ConstraintCard
# ============================================================================

def test_constraint_card_with_time_window():
    c = ConstraintCard(
        id=uuid4(),
        filter="is_active = true AND product_category = '宽带'",
        time_window_start=datetime(2026, 5, 1),
        time_window_end=datetime(2026, 5, 31),
        granularity=Granularity.MONTH,
        sample_limit=1000,
        confidence=0.9,
        source_ref=SourceRef(
            sheet_name="KPI",
            cell_address="C2",
            raw_value="统计月份",
            extraction_method=ExtractionMethod.RULE,
        ),
    )
    blob = c.model_dump_json()
    restored = ConstraintCard.model_validate_json(blob)
    assert restored.granularity == Granularity.MONTH
    assert restored.sample_limit == 1000
    assert restored.time_window_start.year == 2026


def test_granularity_enum_values():
    assert {g.value for g in Granularity} == {"day", "week", "month", "quarter", "year"}


# ============================================================================
# TaskCard
# ============================================================================

def test_task_card_describe_with_table_output():
    c = TaskCard(
        id=uuid4(),
        task_type=TaskType.DESCRIBE,
        method="SELECT COUNT(DISTINCT user_id) FROM dwd_user_active_di",
        output_format="table",
        confidence=0.95,
        source_ref=SourceRef(
            sheet_name="KPI",
            cell_address="D3",
            raw_value="分组聚合",
            extraction_method=ExtractionMethod.RULE,
        ),
        linked_metrics=[uuid4()],
    )
    blob = c.model_dump_json()
    restored = TaskCard.model_validate_json(blob)
    assert restored.task_type == TaskType.DESCRIBE
    assert restored.output_format == "table"


def test_task_type_enum_values():
    assert {t.value for t in TaskType} == {
        "describe", "compare_mom", "compare_same_period", "rank", "topn",
    }


# ============================================================================
# Contract wrapper
# ============================================================================

def test_contract_round_trip_preserves_all_fields():
    mid = uuid4()
    did = uuid4()
    c = Contract(
        id=uuid4(),
        version=2,
        status=ContractStatus.REVIEW,
        industry="telecom",
        cards=[
            MetricCard(
                id=mid, name="MAU", caliber="登录去重", formula="COUNT(DISTINCT user_id)",
                unit="人", synonyms=["月活"], confidence=0.85,
                source_ref=SourceRef(
                    sheet_name="KPI", cell_address="B1", raw_value="MAU",
                    extraction_method=ExtractionMethod.RULE,
                ),
            ),
            DimensionCard(
                id=did, name="省份", hierarchy="全国/省",
                dimension_type=DimensionType.ENUM, value_range="北京,广东",
                confidence=0.9,
                source_ref=SourceRef(
                    sheet_name="KPI", cell_address="A5", raw_value="省份",
                    extraction_method=ExtractionMethod.RULE,
                ),
                linked_metrics=[mid],
            ),
        ],
        revisions=[
            RevisionLog(
                rev_id=uuid4(), by_user="zhang", from_status=ContractStatus.DRAFT,
                to_status=ContractStatus.REVIEW, at=datetime(2026, 6, 6, 12, 0),
                note="initial parser output",
            ),
        ],
    )
    blob = c.model_dump_json()
    restored = Contract.model_validate_json(blob)
    assert restored.version == 2
    assert restored.status == ContractStatus.REVIEW
    assert len(restored.cards) == 2
    assert restored.cards[0].name == "MAU"
    assert restored.cards[1].name == "省份"
    assert restored.revisions[0].by_user == "zhang"


def test_contract_status_enum_values():
    """Spec §4.5: 5 states."""
    assert {s.value for s in ContractStatus} == {
        "DRAFT", "REVIEW", "REVISED", "LOCKED", "EXECUTED",
    }


def test_metric_card_json_compatible_with_existing_parser_output():
    """Sprint 2's RuleExtractor produces dicts via model_dump(mode='json').
    Ensure the Sprint 2 shape is forward-compatible with the new wrapper."""
    from app.models.cards import MetricCard
    c = MetricCard(
        id=uuid4(), name="MAU", caliber="登录去重",
        confidence=0.85,
        source_ref=SourceRef(
            sheet_name="S", cell_address="B1", raw_value="MAU",
            extraction_method=ExtractionMethod.RULE,
        ),
    )
    d = c.model_dump(mode="json")
    assert d["source_ref"]["extraction_method"] == "rule"
    assert d["confidence"] == 0.85
