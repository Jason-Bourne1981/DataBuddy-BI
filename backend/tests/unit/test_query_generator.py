"""Unit test for Query Engine template generator — Sprint 1 Task 1.9.

Validates that Contract semantics get turned into valid Doris SQL via the
template+caliber pipeline. LLM fallback is mocked.
"""
import pytest
from pathlib import Path

from app.modules.caliber.registry import CaliberRegistry
from app.modules.llm.client import LLMClient, TaskType
from app.modules.query.generator import QueryGenerator, LogicalPlan


CALIBER_FILE = Path(__file__).resolve().parents[3] / "caliber" / "telecom" / "metrics.json"


@pytest.fixture
def reg() -> CaliberRegistry:
    return CaliberRegistry(path=str(CALIBER_FILE))


@pytest.fixture
def llm() -> LLMClient:
    return LLMClient(primary="claude", fallback="qwen")


@pytest.fixture
def gen(reg: CaliberRegistry, llm: LLMClient) -> QueryGenerator:
    return QueryGenerator(caliber=reg, llm=llm)


def test_describe_template_includes_count_distinct(gen):
    plan = gen.generate(
        intent="describe",
        metric="MAU",
        time_window={"start": "2026-05-01", "end": "2026-05-31", "granularity": "month"},
    )
    assert isinstance(plan, LogicalPlan)
    assert "COUNT(DISTINCT user_id)" in plan.sql
    assert "dwd_user_active_di" in plan.sql
    assert "2026-05-01" in plan.sql
    assert "2026-05-31" in plan.sql
    assert plan.lineage["tables_used"] == ["dwd_user_active_di"]


def test_compare_mom_template_has_two_ctes(gen):
    plan = gen.generate(
        intent="compare_mom",
        metric="月活",
        time_window={"start": "2026-05-01", "end": "2026-05-31", "granularity": "month"},
    )
    assert "WITH" in plan.sql.upper()
    # Should reference both current and previous month windows
    assert "2026-04-01" in plan.sql
    assert "2026-04-30" in plan.sql
    assert "growth_rate" in plan.sql


def test_unknown_intent_falls_back_to_llm(gen, monkeypatch):
    """For intents beyond templates (compare_same_period, rank, topn),
    we delegate to the LLM. The mock records that it was called."""
    calls: list[tuple] = []

    async def fake_qwen(prompt: str) -> str:
        calls.append(("qwen", prompt))
        return "SELECT 1 -- mocked LLM SQL"

    gen.llm._call_qwen = fake_qwen  # noqa: SLF001
    # SQL_GENERATION goes to claude (primary) — patch claude instead
    async def fake_claude(prompt: str) -> str:
        calls.append(("claude", prompt))
        return "SELECT 1 -- mocked LLM SQL"

    gen.llm._call_claude = fake_claude  # noqa: SLF001

    # Use an intent not in the template switch
    plan = gen.generate(
        intent="compare_same_period",
        metric="MAU",
        time_window={"start": "2026-05-01", "end": "2026-05-31", "granularity": "year"},
    )
    assert any("claude" in c[0] for c in calls)
    assert "mocked" in plan.sql


def test_unknown_metric_returns_none(gen):
    plan = gen.generate(
        intent="describe",
        metric="totally_made_up_metric_xyz",
        time_window={"start": "2026-05-01", "end": "2026-05-31", "granularity": "month"},
    )
    assert plan is None


def test_logical_plan_has_lineage(gen):
    plan = gen.generate(
        intent="describe",
        metric="ARPU",
        time_window={"start": "2026-05-01", "end": "2026-05-31", "granularity": "month"},
    )
    assert "tables_used" in plan.lineage
    assert "columns_used" in plan.lineage
    assert "dwd_bill_di" in plan.lineage["tables_used"]


def test_default_filter_applied(gen):
    plan = gen.generate(
        intent="describe",
        metric="MAU",
        time_window={"start": "2026-05-01", "end": "2026-05-31", "granularity": "month"},
    )
    # MAU caliber says default_filter = "is_active = true"
    assert "is_active = true" in plan.sql
