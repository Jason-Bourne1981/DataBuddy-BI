"""Unit tests for ScenarioTemplate ORM — Entry3-P0 T001.

Per specs/001-entry3-p0-templates/data-model.md:
- ScenarioCategory (seed-only, 8 fixed categories)
- ScenarioTemplate (core entity, 6-state machine + time_grain + slots references)
"""
from __future__ import annotations

from datetime import datetime
from pathlib import Path
from uuid import UUID

import pytest
from pydantic import ValidationError

# These imports are intentionally failing RED — the module does not exist yet.
# Once scenario.py is implemented, this test suite should go GREEN.
from app.models.scenario import (
    ScenarioCategory,
    ScenarioTemplate,
    ScenarioStatus,
    TimeGrain,
)


# ============================================================================
# ScenarioStatus enum — must match the 6-state machine in data-model.md L197-216
# ============================================================================

class TestScenarioStatus:
    def test_status_has_six_states(self) -> None:
        assert len(ScenarioStatus) == 6, "spec mandates 6 states"

    def test_status_contains_all_required_states(self) -> None:
        required = {
            "DRAFT", "SEMANTIC_BINDING_PENDING", "BINDING_CONFIRMED",
            "PREVIEW_READY", "PREVIEW_FAILED", "ARCHIVED",
        }
        actual = {s.value for s in ScenarioStatus}
        assert actual == required

    def test_status_values_are_uppercase_strings(self) -> None:
        for s in ScenarioStatus:
            assert s.value == s.value.upper()
            assert isinstance(s.value, str)


# ============================================================================
# TimeGrain enum — data-model.md L57 (day/week/month/quarter/year)
# ============================================================================

class TestTimeGrain:
    def test_grain_has_five_values(self) -> None:
        assert len(TimeGrain) == 5

    def test_grain_contains_all_required_values(self) -> None:
        expected = {"day", "week", "month", "quarter", "year"}
        actual = {g.value for g in TimeGrain}
        assert actual == expected


# ============================================================================
# ScenarioCategory — pre-seeded, not user-creatable in P0
# ============================================================================

class TestScenarioCategory:
    def test_category_minimal_create(self) -> None:
        cat = ScenarioCategory(name="收入分析", sort_order=1, enabled=True)
        assert cat.name == "收入分析"
        assert cat.sort_order == 1
        assert cat.enabled is True
        assert cat.description is None  # optional

    def test_category_id_is_uuid_by_default(self) -> None:
        cat = ScenarioCategory(name="客户离网分析", sort_order=2, enabled=True)
        assert isinstance(cat.id, UUID)

    def test_category_ids_are_unique_across_instances(self) -> None:
        c1 = ScenarioCategory(name="A", sort_order=1, enabled=True)
        c2 = ScenarioCategory(name="A", sort_order=1, enabled=True)
        assert c1.id != c2.id

    def test_category_rejects_missing_required_fields(self) -> None:
        with pytest.raises(ValidationError):
            ScenarioCategory()  # type: ignore[call-arg]


# ============================================================================
# ScenarioTemplate — core entity, data-model.md L45-72
# ============================================================================

class TestScenarioTemplate:
    def _category_id(self) -> UUID:
        return UUID("00000000-0000-0000-0000-000000000001")

    def test_template_creates_with_minimal_required_fields(self) -> None:
        tpl = ScenarioTemplate(
            name="本月出账收入分析",
            category_id=self._category_id(),
            owner_id=UUID("00000000-0000-0000-0000-0000000000aa"),
        )
        assert tpl.name == "本月出账收入分析"
        assert tpl.category_id == self._category_id()
        assert tpl.status == ScenarioStatus.DRAFT  # default
        assert tpl.time_grain == TimeGrain.MONTH  # sensible default for telecom
        assert tpl.description is None
        assert tpl.default_filters == {}
        assert tpl.latest_preview_id is None

    def test_template_id_is_uuid(self) -> None:
        tpl = ScenarioTemplate(
            name="X",
            category_id=self._category_id(),
            owner_id=UUID("00000000-0000-0000-0000-0000000000bb"),
        )
        assert isinstance(tpl.id, UUID)

    def test_template_timestamps_are_set_on_creation(self) -> None:
        tpl = ScenarioTemplate(
            name="X",
            category_id=self._category_id(),
            owner_id=UUID("00000000-0000-0000-0000-0000000000cc"),
        )
        assert isinstance(tpl.created_at, datetime)
        assert isinstance(tpl.updated_at, datetime)
        assert tpl.created_at <= tpl.updated_at

    def test_template_rejects_invalid_status(self) -> None:
        with pytest.raises(ValidationError):
            ScenarioTemplate(
                name="X",
                category_id=self._category_id(),
                owner_id=UUID("00000000-0000-0000-0000-0000000000dd"),
                status="NOT_A_REAL_STATUS",  # type: ignore[arg-type]
            )

    def test_template_rejects_invalid_time_grain(self) -> None:
        with pytest.raises(ValidationError):
            ScenarioTemplate(
                name="X",
                category_id=self._category_id(),
                owner_id=UUID("00000000-0000-0000-0000-0000000000ee"),
                time_grain="fortnight",  # type: ignore[arg-type]
            )

    def test_template_default_filters_accept_dict(self) -> None:
        tpl = ScenarioTemplate(
            name="X",
            category_id=self._category_id(),
            owner_id=UUID("00000000-0000-0000-0000-0000000000ff"),
            default_filters={"region": "GD", "dt_range": ["2026-05-01", "2026-05-31"]},
        )
        assert tpl.default_filters["region"] == "GD"
        assert tpl.default_filters["dt_range"] == ["2026-05-01", "2026-05-31"]

    def test_template_serializes_to_json(self) -> None:
        """Templates are persisted as JSONB — round-trip must work."""
        tpl = ScenarioTemplate(
            name="Round-trip",
            category_id=self._category_id(),
            owner_id=UUID("00000000-0000-0000-0000-0000000000aa"),
        )
        dumped = tpl.model_dump_json()
        assert "Round-trip" in dumped
        # JSONB store will give us back dict; ensure parse works
        import json
        parsed = json.loads(dumped)
        assert parsed["name"] == "Round-trip"
        assert parsed["status"] == "DRAFT"

    def test_template_slots_default_to_empty_lists(self) -> None:
        """Slots are managed in separate tables; we expose list refs for UI."""
        tpl = ScenarioTemplate(
            name="X",
            category_id=self._category_id(),
            owner_id=UUID("00000000-0000-0000-0000-0000000000ab"),
        )
        assert tpl.metric_slots == []
        assert tpl.dimension_slots == []
        assert tpl.filter_slots == []
        assert tpl.business_calibers == []
        assert tpl.semantic_bindings == []


# ============================================================================
# Migration file exists — TDD step 1 contract: 003_scenario.sql must be present
# ============================================================================

class TestMigrationFile:
    def test_003_migration_file_exists(self) -> None:
        path = Path(__file__).resolve().parents[2] / "app" / "db" / "migrations" / "003_scenario.sql"
        assert path.exists(), f"missing migration file: {path}"

    def test_003_migration_creates_scenario_categories(self) -> None:
        path = Path(__file__).resolve().parents[2] / "app" / "db" / "migrations" / "003_scenario.sql"
        content = path.read_text(encoding="utf-8").lower()
        assert "create table" in content
        assert "scenario_categories" in content

    def test_003_migration_creates_scenario_templates(self) -> None:
        path = Path(__file__).resolve().parents[2] / "app" / "db" / "migrations" / "003_scenario.sql"
        content = path.read_text(encoding="utf-8").lower()
        assert "scenario_templates" in content
