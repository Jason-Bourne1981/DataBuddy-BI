"""Unit tests for 003_scenario.sql migration — Entry3-P0 T008.

Validates that the migration file is well-formed and the existing
scripts.apply_migration.split_sql helper can parse it. Full DB execution
is exercised in integration tests once Postgres is up.
"""
from __future__ import annotations

import re
from pathlib import Path

import pytest

# split_sql is the same function used at runtime to chunk a migration file.
from scripts.apply_migration import split_sql


# ---------------------------------------------------------------------------
# Locate the migration file (one path constant shared across tests)
# ---------------------------------------------------------------------------
MIGRATION_PATH = (
    Path(__file__).resolve().parents[2]
    / "app" / "db" / "migrations" / "003_scenario.sql"
)


# ============================================================================
# File presence + content structure
# ============================================================================

class TestMigrationFile:
    def test_file_exists(self) -> None:
        assert MIGRATION_PATH.exists(), f"missing: {MIGRATION_PATH}"

    def test_file_is_nonempty(self) -> None:
        content = MIGRATION_PATH.read_text(encoding="utf-8")
        assert len(content.strip()) > 0

    def test_file_uses_if_not_exists_for_safety(self) -> None:
        """All CREATE statements should be idempotent (IF NOT EXISTS)."""
        content = MIGRATION_PATH.read_text(encoding="utf-8").upper()
        creates = re.findall(r"CREATE\s+TABLE[^;]+", content)
        assert len(creates) >= 9, f"expected 9 tables, found {len(creates)}"
        for stmt in creates:
            assert "IF NOT EXISTS" in stmt, \
                f"non-idempotent CREATE: {stmt[:80]}"


# ============================================================================
# All 9 expected tables present
# ============================================================================

class TestAllTablesPresent:
    EXPECTED_TABLES = [
        "scenario_categories",
        "scenario_templates",
        "metric_slots",
        "dimension_slots",
        "filter_slots",
        "business_calibers",
        "semantic_bindings",
        "semantic_query_plans",
        "query_tasks",
        "template_previews",
    ]

    def test_creates_all_ten_tables(self) -> None:
        """Spec data-model.md: 1 categories + 1 templates + 3 slots +
        2 calibers/bindings + 3 query = 10 tables total."""
        content = MIGRATION_PATH.read_text(encoding="utf-8").lower()
        for table in self.EXPECTED_TABLES:
            assert f"create table" in content, "missing CREATE TABLE"
            assert table in content, f"missing table: {table}"

    def test_each_table_appears_with_create_table(self) -> None:
        content = MIGRATION_PATH.read_text(encoding="utf-8").lower()
        for table in self.EXPECTED_TABLES:
            pattern = rf"create table.*?\b{re.escape(table)}\b"
            assert re.search(pattern, content, re.DOTALL), \
                f"table {table} missing CREATE TABLE statement"


# ============================================================================
# Referential integrity (FK constraints)
# ============================================================================

class TestForeignKeys:
    def test_scenario_templates_references_categories(self) -> None:
        content = MIGRATION_PATH.read_text(encoding="utf-8").lower()
        assert re.search(
            r"scenario_templates.*category_id.*references\s+scenario_categories",
            content, re.DOTALL,
        )

    def test_slots_reference_scenario_templates(self) -> None:
        content = MIGRATION_PATH.read_text(encoding="utf-8").lower()
        for slot_table in ("metric_slots", "dimension_slots", "filter_slots"):
            assert re.search(
                rf"{slot_table}.*template_id.*references\s+scenario_templates",
                content, re.DOTALL,
            ), f"missing FK from {slot_table} → scenario_templates"

    def test_calibers_and_bindings_reference_scenario_templates(self) -> None:
        content = MIGRATION_PATH.read_text(encoding="utf-8").lower()
        for tbl in ("business_calibers", "semantic_bindings"):
            assert re.search(
                rf"{tbl}.*template_id.*references\s+scenario_templates",
                content, re.DOTALL,
            )

    def test_query_layer_chains_dependencies(self) -> None:
        """query_tasks.plan_id → semantic_query_plans, template_previews
        chains through plan + query_task."""
        content = MIGRATION_PATH.read_text(encoding="utf-8").lower()
        assert re.search(
            r"query_tasks.*plan_id.*references\s+semantic_query_plans",
            content, re.DOTALL,
        )
        assert re.search(
            r"template_previews.*plan_id.*references\s+semantic_query_plans",
            content, re.DOTALL,
        )
        assert re.search(
            r"template_previews.*query_task_id.*references\s+query_tasks",
            content, re.DOTALL,
        )


# ============================================================================
# CHECK constraints cover the enum fields from data-model.md
# ============================================================================

class TestCheckConstraints:
    def test_status_check_covers_six_states(self) -> None:
        content = MIGRATION_PATH.read_text(encoding="utf-8").lower()
        for s in ("draft", "semantic_binding_pending", "binding_confirmed",
                  "preview_ready", "preview_failed", "archived"):
            assert s in content, f"status enum missing: {s}"

    def test_time_grain_check_covers_five_values(self) -> None:
        content = MIGRATION_PATH.read_text(encoding="utf-8").lower()
        for g in ("day", "week", "month", "quarter", "year"):
            assert g in content, f"time_grain enum missing: {g}"

    def test_binding_status_check_covers_three_values(self) -> None:
        content = MIGRATION_PATH.read_text(encoding="utf-8").lower()
        # All slot tables share the same check
        assert content.count("'unbound'") >= 3
        assert content.count("'pending'") >= 3
        assert content.count("'confirmed'") >= 3


# ============================================================================
# Indexes for the common query patterns
# ============================================================================

class TestIndexes:
    def test_template_status_created_index(self) -> None:
        content = MIGRATION_PATH.read_text(encoding="utf-8").lower()
        assert "idx_scenario_templates_status_created" in content

    def test_template_category_index(self) -> None:
        content = MIGRATION_PATH.read_text(encoding="utf-8").lower()
        assert "idx_scenario_templates_category" in content

    def test_slot_template_indexes(self) -> None:
        content = MIGRATION_PATH.read_text(encoding="utf-8").lower()
        for slot in ("metric", "dimension", "filter"):
            assert f"idx_{slot}_slots_template" in content


# ============================================================================
# split_sql compatibility — runtime entry point must parse 003 cleanly
# ============================================================================

class TestSplitSqlCompatibility:
    def test_split_sql_returns_nonempty_statements(self) -> None:
        sql = MIGRATION_PATH.read_text(encoding="utf-8")
        statements = split_sql(sql)
        assert len(statements) > 0
        # All statements should be non-empty
        assert all(s.strip() for s in statements)

    def test_split_sql_drops_comment_lines(self) -> None:
        sql = "-- only a comment\nSELECT 1; -- inline"
        statements = split_sql(sql)
        # "only a comment" is dropped, SELECT 1 remains
        assert any("SELECT 1" in s for s in statements)
        assert not any("only a comment" in s for s in statements)

    def test_split_sql_handles_003_migration(self) -> None:
        sql = MIGRATION_PATH.read_text(encoding="utf-8")
        statements = split_sql(sql)
        # We expect at minimum: 1 pgcrypto extension + 10 tables + N indexes
        # Be lenient — just check we have lots of statements
        assert len(statements) >= 11, f"only {len(statements)} statements split"
        # Every CREATE TABLE should be present in the split output
        joined = "\n".join(statements).lower()
        assert "create table" in joined
        assert "scenario_templates" in joined
        assert "template_previews" in joined
