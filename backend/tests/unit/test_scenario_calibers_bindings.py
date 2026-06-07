"""Unit tests for BusinessCaliber + SemanticBinding — Entry3-P0 T003.

Per specs/001-entry3-p0-templates/data-model.md L113-144.
"""
from __future__ import annotations

from datetime import datetime
from uuid import UUID

import pytest
from pydantic import ValidationError

from app.models.scenario import (
    BusinessCaliber,
    SemanticBinding,
)


# ============================================================================
# BusinessCaliber — data-model.md L115-127
# ============================================================================

class TestBusinessCaliber:
    def _template_id(self) -> UUID:
        return UUID("00000000-0000-0000-0000-0000000000a1")

    def test_caliber_minimal_create(self) -> None:
        c = BusinessCaliber(
            template_id=self._template_id(),
            natural_language="本月离网客户包含当月主动销户和被客服挽留失败的用户",
        )
        assert c.natural_language.startswith("本月离网")
        assert c.parsed_dsl == {}  # default
        assert c.parse_confidence == 0.0  # default
        assert c.confirmed_by_user is False  # default
        assert c.confirmed_at is None
        assert c.status == "pending"  # default

    def test_caliber_id_is_uuid(self) -> None:
        c = BusinessCaliber(
            template_id=self._template_id(),
            natural_language="X",
        )
        assert isinstance(c.id, UUID)

    def test_caliber_with_parsed_dsl(self) -> None:
        dsl = {
            "ops": [
                {"op": "include", "predicate": "status = 'churned'"},
                {"op": "attribution", "to": "customer_initiated"},
            ],
            "time_range": ["2026-05-01", "2026-05-31"],
        }
        c = BusinessCaliber(
            template_id=self._template_id(),
            natural_language="X",
            parsed_dsl=dsl,
            parse_confidence=0.85,
        )
        assert c.parsed_dsl == dsl
        assert c.parse_confidence == 0.85

    def test_caliber_confirmed_state(self) -> None:
        now = datetime.now()
        c = BusinessCaliber(
            template_id=self._template_id(),
            natural_language="X",
            parsed_dsl={"ops": []},
            parse_confidence=0.95,
            confirmed_by_user=True,
            confirmed_at=now,
            status="confirmed",
        )
        assert c.confirmed_by_user is True
        assert c.confirmed_at == now
        assert c.status == "confirmed"

    def test_caliber_can_be_rejected(self) -> None:
        c = BusinessCaliber(
            template_id=self._template_id(),
            natural_language="X",
            status="rejected",
        )
        assert c.status == "rejected"

    def test_caliber_rejects_missing_required(self) -> None:
        with pytest.raises(ValidationError):
            BusinessCaliber()  # type: ignore[call-arg]


# ============================================================================
# SemanticBinding — data-model.md L129-144
# ============================================================================

class TestSemanticBinding:
    def _template_id(self) -> UUID:
        return UUID("00000000-0000-0000-0000-0000000000b1")

    def test_binding_minimal_create(self) -> None:
        slot_id = UUID("00000000-0000-0000-0000-0000000000b2")
        b = SemanticBinding(
            template_id=self._template_id(),
            slot_type="metric",
            slot_id=slot_id,
            target_type="AtomicMetric",
            target_id="dwd_bill_di.amount",
            target_name="出账金额",
        )
        assert b.slot_type == "metric"
        assert b.slot_id == slot_id
        assert b.target_type == "AtomicMetric"
        assert b.target_id == "dwd_bill_di.amount"
        assert b.target_name == "出账金额"
        assert b.confidence == 0.0
        assert b.alternatives == []
        assert b.confirmed is False
        assert b.confirmed_by is None
        assert b.confirmed_at is None

    def test_binding_id_is_uuid(self) -> None:
        b = SemanticBinding(
            template_id=self._template_id(),
            slot_type="metric",
            slot_id=UUID("00000000-0000-0000-0000-0000000000b3"),
            target_type="AtomicMetric",
            target_id="x",
            target_name="X",
        )
        assert isinstance(b.id, UUID)

    def test_binding_with_alternatives_and_confidence(self) -> None:
        b = SemanticBinding(
            template_id=self._template_id(),
            slot_type="dimension",
            slot_id=UUID("00000000-0000-0000-0000-0000000000b4"),
            target_type="Dimension",
            target_id="dim_city.city_name",
            target_name="城市",
            confidence=0.92,
            alternatives=[
                {"target_id": "dim_province.province_name", "target_name": "省份", "confidence": 0.65},
            ],
        )
        assert b.confidence == 0.92
        assert len(b.alternatives) == 1
        assert b.alternatives[0]["target_id"] == "dim_province.province_name"

    def test_binding_confirmed_state(self) -> None:
        now = datetime.now()
        b = SemanticBinding(
            template_id=self._template_id(),
            slot_type="filter",
            slot_id=UUID("00000000-0000-0000-0000-0000000000b5"),
            target_type="Modifier",
            target_id="time_range.dt",
            target_name="统计日期",
            confidence=0.99,
            confirmed=True,
            confirmed_by="zhang",
            confirmed_at=now,
        )
        assert b.confirmed is True
        assert b.confirmed_by == "zhang"
        assert b.confirmed_at == now

    def test_binding_supports_all_three_slot_types(self) -> None:
        for st in ("metric", "dimension", "filter"):
            b = SemanticBinding(
                template_id=self._template_id(),
                slot_type=st,
                slot_id=UUID("00000000-0000-0000-0000-0000000000b6"),
                target_type="X",
                target_id="x",
                target_name="X",
            )
            assert b.slot_type == st

    def test_binding_rejects_missing_required(self) -> None:
        with pytest.raises(ValidationError):
            SemanticBinding()  # type: ignore[call-arg]
