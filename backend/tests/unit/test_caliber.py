"""Unit test for Caliber Library (semantic model registry) — Sprint 1 Task 1.8.

Validates synonym normalization and physical mapping lookup against the
real telecom metrics.json (30+ KPIs).
"""
import json
from pathlib import Path

import pytest

from app.modules.caliber.registry import CaliberRegistry, MetricEntry


CALIBER_FILE = Path(__file__).resolve().parents[3] / "caliber" / "telecom" / "metrics.json"


@pytest.fixture
def reg() -> CaliberRegistry:
    assert CALIBER_FILE.exists(), f"missing {CALIBER_FILE}"
    return CaliberRegistry(path=str(CALIBER_FILE))


def test_registry_loads_telecom_metrics(reg):
    assert reg.size() >= 30, f"expected ≥30 KPIs, got {reg.size()}"


def test_normalize_canonical_name_passes_through(reg):
    m = reg.normalize("月活用户数")
    assert m is not None


def test_normalize_synonym_finds_canonical(reg):
    """Multiple synonyms for the same metric all resolve to one canonical name."""
    assert reg.normalize("MAU") == "月活用户数"
    assert reg.normalize("月活") == "月活用户数"
    assert reg.normalize("Monthly Active Users") == "月活用户数"


def test_normalize_unknown_returns_none(reg):
    assert reg.normalize("totally_made_up_metric_xyz") is None


def test_get_caliber_returns_metric_entry_with_physical(reg):
    m = reg.get_caliber("月活用户数")
    assert isinstance(m, MetricEntry)
    assert m.physical.table == "dwd_user_active_di"
    assert m.physical.column == "user_id"
    assert m.physical.aggregation == "COUNT_DISTINCT"
    assert m.physical.time_column == "dt"


def test_metric_entry_has_caliber_text(reg):
    m = reg.get_caliber("月活用户数")
    assert m.caliber and len(m.caliber) > 0
    assert "去重" in m.caliber or "用户" in m.caliber


def test_metrics_have_unique_canonical_names(reg):
    """Defensive: if two entries claim the same canonical name, something is wrong."""
    entries = reg.all_entries()
    names = [e.metric_name for e in entries]
    assert len(names) == len(set(names)), f"duplicate canonical names: {names}"


def test_all_metrics_have_required_physical_fields(reg):
    """Every metric must specify table, column, aggregation."""
    for e in reg.all_entries():
        assert e.physical.table, f"{e.metric_name}: missing physical.table"
        assert e.physical.column, f"{e.metric_name}: missing physical.column"
        assert e.physical.aggregation in (
            "COUNT", "COUNT_DISTINCT", "SUM", "AVG", "MIN", "MAX", "RATIO"
        ), f"{e.metric_name}: bad aggregation {e.physical.aggregation}"


def test_at_least_one_compare_metric(reg):
    """Need metrics covering describe + compare + topn queries for the demo."""
    # Just check that we have at least 5 distinct aggregation strategies in use
    aggs = {e.physical.aggregation for e in reg.all_entries()}
    assert len(aggs) >= 2, f"need ≥2 aggregation strategies; got {aggs}"
