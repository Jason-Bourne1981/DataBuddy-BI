"""Unit tests for slot ORM models — Entry3-P0 T002.

Per specs/001-entry3-p0-templates/data-model.md L73-111:
- MetricSlot (L73-85)
- DimensionSlot (L87-97)
- FilterSlot (L99-111)
"""
from __future__ import annotations

from uuid import UUID

import pytest
from pydantic import ValidationError

# These imports are intentionally failing RED — T002 to implement.
from app.models.scenario import (
    DimensionSlot,
    FilterSlot,
    MetricSlot,
)


# ============================================================================
# MetricSlot — data-model.md L73-85
# ============================================================================

class TestMetricSlot:
    def _template_id(self) -> UUID:
        return UUID("00000000-0000-0000-0000-000000000aaa")

    def test_metric_slot_minimal_create(self) -> None:
        slot = MetricSlot(
            template_id=self._template_id(),
            label="本月出账收入",
            metric_type="atomic",
            aggregation="sum",
            format="currency",
        )
        assert slot.label == "本月出账收入"
        assert slot.metric_type == "atomic"
        assert slot.aggregation == "sum"
        assert slot.format == "currency"
        assert slot.need_compare is False  # default
        assert slot.binding_status == "unbound"  # default
        assert slot.binding_id is None  # default

    def test_metric_slot_id_is_uuid(self) -> None:
        slot = MetricSlot(
            template_id=self._template_id(),
            label="MAU", metric_type="atomic",
            aggregation="count_distinct", format="int",
        )
        assert isinstance(slot.id, UUID)

    def test_metric_slot_ids_are_unique(self) -> None:
        s1 = MetricSlot(template_id=self._template_id(), label="A",
                         metric_type="atomic", aggregation="sum", format="int")
        s2 = MetricSlot(template_id=self._template_id(), label="A",
                         metric_type="atomic", aggregation="sum", format="int")
        assert s1.id != s2.id

    def test_metric_slot_supports_derived_type(self) -> None:
        slot = MetricSlot(
            template_id=self._template_id(),
            label="ARPU", metric_type="derived",
            aggregation="ratio", format="decimal2",
        )
        assert slot.metric_type == "derived"
        assert slot.aggregation == "ratio"

    def test_metric_slot_need_compare_true(self) -> None:
        slot = MetricSlot(
            template_id=self._template_id(),
            label="收入环比", metric_type="atomic",
            aggregation="sum", format="currency",
            need_compare=True,
        )
        assert slot.need_compare is True

    def test_metric_slot_binding_status_can_be_confirmed(self) -> None:
        slot = MetricSlot(
            template_id=self._template_id(),
            label="X", metric_type="atomic",
            aggregation="sum", format="int",
            binding_status="confirmed",
            binding_id=UUID("00000000-0000-0000-0000-000000000bbb"),
        )
        assert slot.binding_status == "confirmed"
        assert slot.binding_id == UUID("00000000-0000-0000-0000-000000000bbb")

    def test_metric_slot_rejects_missing_required(self) -> None:
        with pytest.raises(ValidationError):
            MetricSlot()  # type: ignore[call-arg]


# ============================================================================
# DimensionSlot — data-model.md L87-97
# ============================================================================

class TestDimensionSlot:
    def _template_id(self) -> UUID:
        return UUID("00000000-0000-0000-0000-000000000ccc")

    def test_dimension_slot_minimal_create(self) -> None:
        slot = DimensionSlot(
            template_id=self._template_id(),
            label="地市",
            hierarchy_level="city",
            role="row",
        )
        assert slot.label == "地市"
        assert slot.hierarchy_level == "city"
        assert slot.role == "row"
        assert slot.binding_status == "unbound"
        assert slot.binding_id is None

    def test_dimension_slot_id_is_uuid(self) -> None:
        slot = DimensionSlot(
            template_id=self._template_id(),
            label="省份", hierarchy_level="province", role="grouping",
        )
        assert isinstance(slot.id, UUID)

    def test_dimension_slot_supports_grid_hierarchy(self) -> None:
        slot = DimensionSlot(
            template_id=self._template_id(),
            label="网格", hierarchy_level="grid", role="row",
        )
        assert slot.hierarchy_level == "grid"

    def test_dimension_slot_rejects_missing_required(self) -> None:
        with pytest.raises(ValidationError):
            DimensionSlot()  # type: ignore[call-arg]


# ============================================================================
# FilterSlot — data-model.md L99-111
# ============================================================================

class TestFilterSlot:
    def _template_id(self) -> UUID:
        return UUID("00000000-0000-0000-0000-000000000ddd")

    def test_filter_slot_minimal_create(self) -> None:
        slot = FilterSlot(
            template_id=self._template_id(),
            label="统计月份",
            data_type="date",
            required=True,
        )
        assert slot.label == "统计月份"
        assert slot.data_type == "date"
        assert slot.required is True
        assert slot.default_value is None
        assert slot.option_source is None
        assert slot.binding_status == "unbound"

    def test_filter_slot_id_is_uuid(self) -> None:
        slot = FilterSlot(
            template_id=self._template_id(),
            label="区域", data_type="string", required=False,
        )
        assert isinstance(slot.id, UUID)

    def test_filter_slot_with_default_value(self) -> None:
        slot = FilterSlot(
            template_id=self._template_id(),
            label="区域", data_type="enum", required=True,
            default_value={"code": "GD", "name": "广东"},
            option_source="dim_province",
        )
        assert slot.default_value == {"code": "GD", "name": "广东"}
        assert slot.option_source == "dim_province"

    def test_filter_slot_optional_required_false(self) -> None:
        slot = FilterSlot(
            template_id=self._template_id(),
            label="备注", data_type="string", required=False,
        )
        assert slot.required is False

    def test_filter_slot_supports_number_type(self) -> None:
        slot = FilterSlot(
            template_id=self._template_id(),
            label="ARPU阈值", data_type="number", required=False,
            default_value=50.0,
        )
        assert slot.data_type == "number"
        assert slot.default_value == 50.0

    def test_filter_slot_rejects_missing_required(self) -> None:
        with pytest.raises(ValidationError):
            FilterSlot()  # type: ignore[call-arg]
