"""Unit test for rule-based indicator card extractor — Sprint 2 Task 2.2."""
import pytest

from app.modules.parser.reader import CellRef
from app.modules.parser.rules import RuleExtractor
from app.models.cards import ExtractionMethod


def test_extracts_metric_from_label_value_pair():
    cells = [
        CellRef("Sheet1", "A1", "指标"), CellRef("Sheet1", "B1", "月活"),
        CellRef("Sheet1", "A2", "口径"), CellRef("Sheet1", "B2", "登录去重"),
    ]
    cards = RuleExtractor().extract(cells)
    assert len(cards) == 1
    assert cards[0].name == "月活"
    assert cards[0].caliber == "登录去重"
    assert cards[0].source_ref.cell_address == "B1"
    assert cards[0].source_ref.extraction_method == ExtractionMethod.RULE


def test_extracts_multiple_metrics_in_sequence():
    cells = [
        CellRef("S", "A1", "指标"), CellRef("S", "B1", "MAU"),
        CellRef("S", "A2", "口径"), CellRef("S", "B2", "登录去重"),
        CellRef("S", "A5", "指标"), CellRef("S", "B5", "ARPU"),
        CellRef("S", "A6", "口径"), CellRef("S", "B6", "出账/活跃"),
    ]
    cards = RuleExtractor().extract(cells)
    assert len(cards) == 2
    assert [c.name for c in cards] == ["MAU", "ARPU"]
    assert [c.caliber for c in cards] == ["登录去重", "出账/活跃"]


def test_extracts_all_label_fields():
    """指标 + 口径 + 单位 + 公式 → 4 fields populated on the same card."""
    cells = [
        CellRef("S", "A1", "指标"), CellRef("S", "B1", "MAU"),
        CellRef("S", "A2", "口径"), CellRef("S", "B2", "去重登录"),
        CellRef("S", "A3", "单位"), CellRef("S", "B3", "人"),
        CellRef("S", "A4", "公式"), CellRef("S", "B4", "COUNT(DISTINCT user_id)"),
    ]
    cards = RuleExtractor().extract(cells)
    assert len(cards) == 1
    c = cards[0]
    assert c.name == "MAU"
    assert c.caliber == "去重登录"
    assert c.unit == "人"
    assert c.formula == "COUNT(DISTINCT user_id)"


def test_ignores_non_label_cells():
    """Random text cells without label markers should not create cards."""
    cells = [
        CellRef("S", "A1", "随便写写"),
        CellRef("S", "A2", "数据"),
    ]
    cards = RuleExtractor().extract(cells)
    assert cards == []


def test_label_at_end_of_list_is_ignored():
    """A label without a following value cell can't produce a card."""
    cells = [CellRef("S", "A1", "指标")]  # no value cell after
    cards = RuleExtractor().extract(cells)
    assert cards == []


def test_extraction_method_is_rule():
    cells = [
        CellRef("S", "A1", "指标"), CellRef("S", "B1", "X"),
    ]
    cards = RuleExtractor().extract(cells)
    assert cards[0].source_ref.extraction_method == ExtractionMethod.RULE


def test_confidence_is_high_for_rule_extraction():
    cells = [
        CellRef("S", "A1", "指标"), CellRef("S", "B1", "X"),
    ]
    cards = RuleExtractor().extract(cells)
    # Rule-extracted cards get ≥ 0.85 confidence (LLM fallback gets 0.6-0.8)
    assert cards[0].confidence >= 0.85


def test_source_ref_records_sheet_and_cell():
    cells = [
        CellRef("KPI指标", "B3", "指标"), CellRef("KPI指标", "C3", "月活"),
    ]
    cards = RuleExtractor().extract(cells)
    assert cards[0].source_ref.sheet_name == "KPI指标"
    assert cards[0].source_ref.cell_address == "C3"
    assert cards[0].source_ref.raw_value == "月活"
