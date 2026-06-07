"""Unit tests for SemanticQueryPlan + QueryTask + TemplatePreview — Entry3-P0 T004.

Per specs/001-entry3-p0-templates/data-model.md L148-194.
"""
from __future__ import annotations

from datetime import datetime
from uuid import UUID

import pytest
from pydantic import ValidationError

from app.models.scenario import (
    QueryTask,
    SemanticQueryPlan,
    TemplatePreview,
)


# ============================================================================
# SemanticQueryPlan — data-model.md L150-163
# ============================================================================

class TestSemanticQueryPlan:
    def _template_id(self) -> UUID:
        return UUID("00000000-0000-0000-0000-0000000000c1")

    def test_plan_minimal_create(self) -> None:
        plan = SemanticQueryPlan(template_id=self._template_id())
        assert plan.template_id == self._template_id()
        assert plan.metric_bindings == []
        assert plan.dimension_bindings == []
        assert plan.filter_bindings == []
        assert plan.caliber_rules == []
        assert plan.data_model_bindings == []
        assert plan.group_by == []
        assert plan.filters == []
        assert plan.measures == []
        assert plan.time_grain == "month"  # sensible default
        assert plan.lineage_preview == {}
        assert isinstance(plan.created_at, datetime)

    def test_plan_id_is_uuid(self) -> None:
        plan = SemanticQueryPlan(template_id=self._template_id())
        assert isinstance(plan.id, UUID)

    def test_plan_with_full_logical_plan(self) -> None:
        plan = SemanticQueryPlan(
            template_id=self._template_id(),
            metric_bindings=[{"slot_id": "x", "target_id": "dwd_bill_di.amount", "agg": "sum"}],
            dimension_bindings=[{"slot_id": "y", "target_id": "dim_city.city_name"}],
            filter_bindings=[{"slot_id": "z", "predicate": "dt >= '2026-05-01'"}],
            caliber_rules=[{"op": "exclude", "predicate": "status = 'test'"}],
            data_model_bindings=[{"table": "dwd_bill_di", "alias": "b"}],
            group_by=["city_name"],
            filters=[{"column": "dt", "op": ">=", "value": "2026-05-01"}],
            measures=[{"agg": "SUM", "column": "amount", "alias": "total_amount"}],
            time_grain="day",
            lineage_preview={"tables_used": ["dwd_bill_di"], "columns_used": ["amount", "dt"]},
        )
        assert len(plan.metric_bindings) == 1
        assert plan.time_grain == "day"
        assert "dwd_bill_di" in plan.lineage_preview["tables_used"]

    def test_plan_rejects_missing_template_id(self) -> None:
        with pytest.raises(ValidationError):
            SemanticQueryPlan()  # type: ignore[call-arg]


# ============================================================================
# QueryTask — data-model.md L165-178
# ============================================================================

class TestQueryTask:
    def _ids(self) -> tuple[UUID, UUID]:
        return (
            UUID("00000000-0000-0000-0000-0000000000d1"),
            UUID("00000000-0000-0000-0000-0000000000d2"),
        )

    def test_task_minimal_create(self) -> None:
        tmpl, plan = self._ids()
        task = QueryTask(
            template_id=tmpl, plan_id=plan,
            sql="SELECT 1",
        )
        assert task.template_id == tmpl
        assert task.plan_id == plan
        assert task.sql == "SELECT 1"
        assert task.bind_params == {}
        assert task.status == "pending"  # default
        assert task.started_at is None
        assert task.finished_at is None
        assert task.duration_ms == 0
        assert task.row_count is None
        assert task.error_message is None

    def test_task_id_is_uuid(self) -> None:
        tmpl, plan = self._ids()
        task = QueryTask(template_id=tmpl, plan_id=plan, sql="SELECT 1")
        assert isinstance(task.id, UUID)

    def test_task_running_state(self) -> None:
        tmpl, plan = self._ids()
        now = datetime.now()
        task = QueryTask(
            template_id=tmpl, plan_id=plan, sql="SELECT 1",
            status="running", started_at=now,
        )
        assert task.status == "running"
        assert task.started_at == now

    def test_task_succeeded_state(self) -> None:
        tmpl, plan = self._ids()
        start = datetime.now()
        end = datetime.now()
        task = QueryTask(
            template_id=tmpl, plan_id=plan, sql="SELECT 1",
            status="succeeded",
            started_at=start, finished_at=end,
            duration_ms=1234, row_count=42,
        )
        assert task.status == "succeeded"
        assert task.duration_ms == 1234
        assert task.row_count == 42

    def test_task_failed_state(self) -> None:
        tmpl, plan = self._ids()
        task = QueryTask(
            template_id=tmpl, plan_id=plan, sql="SELECT 1",
            status="failed",
            error_message="Doris connection refused",
        )
        assert task.status == "failed"
        assert "Doris" in task.error_message

    def test_task_rejects_missing_required(self) -> None:
        with pytest.raises(ValidationError):
            QueryTask()  # type: ignore[call-arg]


# ============================================================================
# TemplatePreview — data-model.md L180-194
# ============================================================================

class TestTemplatePreview:
    def _ids(self) -> tuple[UUID, UUID, UUID]:
        return (
            UUID("00000000-0000-0000-0000-0000000000e1"),
            UUID("00000000-0000-0000-0000-0000000000e2"),
            UUID("00000000-0000-0000-0000-0000000000e3"),
        )

    def test_preview_minimal_create(self) -> None:
        tmpl, plan, qt = self._ids()
        p = TemplatePreview(
            template_id=tmpl, plan_id=plan, query_task_id=qt,
        )
        assert p.template_id == tmpl
        assert p.result_rows == []
        assert p.result_columns == []
        assert p.sql_summary == ""
        assert p.plan_summary == {}
        assert p.data_sources == []
        assert p.duration_ms == 0
        assert p.warning_messages == []

    def test_preview_id_is_uuid(self) -> None:
        tmpl, plan, qt = self._ids()
        p = TemplatePreview(template_id=tmpl, plan_id=plan, query_task_id=qt)
        assert isinstance(p.id, UUID)

    def test_preview_with_full_data(self) -> None:
        tmpl, plan, qt = self._ids()
        p = TemplatePreview(
            template_id=tmpl, plan_id=plan, query_task_id=qt,
            result_rows=[{"city": "广州", "amount": 1234.5}, {"city": "深圳", "amount": 2345.6}],
            result_columns=[
                {"name": "city", "type": "string"},
                {"name": "amount", "type": "decimal2"},
            ],
            sql_summary="SELECT city, SUM(amount) FROM dwd_bill_di ...",
            plan_summary={"measures": ["SUM(amount)"], "group_by": ["city"]},
            data_sources=["dwd_bill_di", "dim_city"],
            duration_ms=2345,
            warning_messages=["样本量小于 30，统计显著性低"],
        )
        assert len(p.result_rows) == 2
        assert "dwd_bill_di" in p.data_sources
        assert "样本量" in p.warning_messages[0]

    def test_preview_rejects_missing_required(self) -> None:
        with pytest.raises(ValidationError):
            TemplatePreview()  # type: ignore[call-arg]
