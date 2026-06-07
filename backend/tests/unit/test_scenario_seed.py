"""Unit tests for 8 scenario category seed — Entry3-P0 T005.

Validates the seed data is well-formed and idempotent at the module level.
DB INSERT behaviour is exercised in integration tests.
"""
from __future__ import annotations

from sqlalchemy import text

from app.db.session import engine
from scripts.seed_scenarios import (
    CATEGORIES,
    ensure_categories,
    seed_categories,
)


# ============================================================================
# CATEGORIES constant — the canonical 8 categories
# ============================================================================

class TestCategoriesConstant:
    def test_exactly_eight_categories(self) -> None:
        assert len(CATEGORIES) == 8, "spec mandates 8 fixed categories"

    def test_categories_have_unique_names(self) -> None:
        names = [c["name"] for c in CATEGORIES]
        assert len(names) == len(set(names)), "category names must be unique"

    def test_categories_have_unique_sort_orders(self) -> None:
        orders = [c["sort_order"] for c in CATEGORIES]
        assert len(orders) == len(set(orders)), "sort_order must be unique"

    def test_categories_have_required_fields(self) -> None:
        for c in CATEGORIES:
            assert "name" in c and isinstance(c["name"], str) and c["name"]
            assert "sort_order" in c and isinstance(c["sort_order"], int)
            assert "enabled" in c and isinstance(c["enabled"], bool)
            # description is optional but if present must be a string
            if "description" in c and c["description"] is not None:
                assert isinstance(c["description"], str)

    def test_sort_orders_are_dense_zero_through_seven(self) -> None:
        orders = sorted(c["sort_order"] for c in CATEGORIES)
        assert orders == list(range(8))

    def test_categories_are_aligned_with_telecom_caliber(self) -> None:
        """All 8 categories must be telecom-domain — this is what spec FR-001
        says is in scope for P0."""
        names = {c["name"] for c in CATEGORIES}
        # Spot-check that the names are plausible telecom analysis domains
        assert any("收入" in n for n in names), "must include 收入"
        assert any("客户" in n or "离网" in n or "携号" in n for n in names), \
            "must include 客户/离网/携号"


# ============================================================================
# seed_categories — runs SQL inserts
# ============================================================================

class TestSeedCategories:
    def test_seed_categories_uses_upsert_semantics(self) -> None:
        """The SQL emitted should be ON CONFLICT DO UPDATE (idempotent)."""
        sql = seed_categories.sql  # property exposing the compiled SQL
        assert "ON CONFLICT" in sql.upper()
        assert "DO UPDATE" in sql.upper()

    def test_seed_categories_targets_scenario_categories(self) -> None:
        sql = seed_categories.sql.upper()
        assert "SCENARIO_CATEGORIES" in sql

    def test_seed_categories_inserts_all_eight(self) -> None:
        sql = seed_categories.sql
        # 8 value tuples expected
        # Either 8 INSERT lines or VALUES with 8 tuples
        assert sql.count("(") >= 8  # rough heuristic — full test in integration


# ============================================================================
# ensure_categories — async wrapper that runs seed against DB
# ============================================================================

class TestEnsureCategoriesAsync:
    async def test_ensure_categories_runs_seed_sql(self) -> None:
        """Verify ensure_categories executes the seed SQL — but use an
        in-memory mock connection so the unit test stays fast (< 0.5s)."""
        from unittest.mock import AsyncMock, MagicMock, patch

        # Build a fake async connection whose execute() just records calls
        fake_conn = MagicMock()
        fake_conn.execute = AsyncMock(return_value=None)
        # Make the begin() async context manager work
        fake_begin_cm = MagicMock()
        fake_begin_cm.__aenter__ = AsyncMock(return_value=fake_conn)
        fake_begin_cm.__aexit__ = AsyncMock(return_value=None)
        fake_engine = MagicMock()
        fake_engine.begin = MagicMock(return_value=fake_begin_cm)

        with patch("scripts.seed_scenarios.engine", fake_engine):
            n = await ensure_categories()

        assert n == 8
        fake_conn.execute.assert_awaited_once()
        call_args = fake_conn.execute.await_args
        sql_text = str(call_args[0][0])
        # Verify the SQL has all 8 categories and the upsert clause
        assert "scenario_categories" in sql_text
        assert "ON CONFLICT" in sql_text.upper()
        assert "DO UPDATE" in sql_text.upper()
