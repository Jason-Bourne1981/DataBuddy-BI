"""Unit test for LLM-fallback extractor — Sprint 2 Task 2.3.

The LLM is patched at the module level so we never hit a real API.
"""
import json
import pytest
from unittest.mock import AsyncMock

from app.modules.parser.reader import CellRef
from app.modules.parser.llm_extract import LLMExtractor
from app.models.cards import ExtractionMethod


def test_llm_extractor_returns_metric_cards_from_json(monkeypatch):
    # monkeypatch LLMClient.chat to return a JSON list of metrics
    async def fake_chat(*args, **kwargs):
        return json.dumps([
            {"name": "ARPU", "caliber": "人均收入"},
            {"name": "5G用户", "caliber": "使用5G网络的当月活跃用户数"},
        ], ensure_ascii=False)

    from app.modules.llm import client as llm_mod
    monkeypatch.setattr(llm_mod.LLMClient, "chat", fake_chat)

    cells = [CellRef("S", "A1", "ARPU"), CellRef("S", "A2", "5G用户")]
    cards = LLMExtractor().extract(cells)
    assert len(cards) == 2
    assert cards[0].name == "ARPU"
    assert cards[0].caliber == "人均收入"
    assert cards[1].name == "5G用户"
    assert cards[1].caliber == "使用5G网络的当月活跃用户数"


def test_llm_extractor_marks_extraction_method_as_llm(monkeypatch):
    async def fake_chat(*args, **kwargs):
        return json.dumps([{"name": "X", "caliber": "Y"}])

    from app.modules.llm import client as llm_mod
    monkeypatch.setattr(llm_mod.LLMClient, "chat", fake_chat)

    cells = [CellRef("S", "A1", "X")]
    cards = LLMExtractor().extract(cells)
    assert cards[0].source_ref.extraction_method == ExtractionMethod.LLM


def test_llm_extractor_confidence_is_below_rule(monkeypatch):
    async def fake_chat(*args, **kwargs):
        return json.dumps([{"name": "X", "caliber": "Y"}])

    from app.modules.llm import client as llm_mod
    monkeypatch.setattr(llm_mod.LLMClient, "chat", fake_chat)

    cards = LLMExtractor().extract([CellRef("S", "A1", "X")])
    # 0.6-0.8 range; rule is 0.85
    assert 0.6 <= cards[0].confidence <= 0.8


def test_llm_extractor_handles_json_wrapped_in_markdown(monkeypatch):
    """LLMs sometimes return ```json ... ``` blocks. Strip them."""
    async def fake_chat(*args, **kwargs):
        return '```json\n[{"name":"X","caliber":"Y"}]\n```'

    from app.modules.llm import client as llm_mod
    monkeypatch.setattr(llm_mod.LLMClient, "chat", fake_chat)

    cards = LLMExtractor().extract([CellRef("S", "A1", "X")])
    assert len(cards) == 1
    assert cards[0].name == "X"


def test_llm_extractor_handles_empty_cell_list(monkeypatch):
    """Empty input → no LLM call → empty result."""
    called = []

    async def fake_chat(*args, **kwargs):
        called.append(args)
        return "[]"

    from app.modules.llm import client as llm_mod
    monkeypatch.setattr(llm_mod.LLMClient, "chat", fake_chat)
    cards = LLMExtractor().extract([])
    assert cards == []
    assert called == []  # no LLM call for empty input


def test_llm_extractor_raises_on_invalid_json(monkeypatch):
    async def fake_chat(*args, **kwargs):
        return "not json at all"

    from app.modules.llm import client as llm_mod
    monkeypatch.setattr(llm_mod.LLMClient, "chat", fake_chat)

    with pytest.raises(ValueError, match="JSON"):
        LLMExtractor().extract([CellRef("S", "A1", "X")])


def test_llm_extractor_uses_first_cell_as_source_ref(monkeypatch):
    async def fake_chat(*args, **kwargs):
        return json.dumps([{"name": "X", "caliber": "Y"}])

    from app.modules.llm import client as llm_mod
    monkeypatch.setattr(llm_mod.LLMClient, "chat", fake_chat)

    cells = [CellRef("KPI指标", "B5", "X"), CellRef("KPI指标", "B6", "Y")]
    cards = LLMExtractor().extract(cells)
    # LLM has no per-cell source; we record the first cell as a placeholder
    assert cards[0].source_ref.sheet_name == "KPI指标"
    assert cards[0].source_ref.raw_value == "X"


def test_llm_extractor_passes_cell_text_to_prompt(monkeypatch):
    """The LLMExtractor should send the cell text (joined as context) to the LLM."""
    captured = []

    async def fake_chat(self, task, prompt):
        captured.append((task, prompt))
        return json.dumps([{"name": "X", "caliber": "Y"}])

    from app.modules.llm import client as llm_mod
    monkeypatch.setattr(llm_mod.LLMClient, "chat", fake_chat)

    LLMExtractor().extract([
        CellRef("S", "A1", "ARPU"),
        CellRef("S", "A2", "5G用户"),
    ])
    assert len(captured) == 1
    task, prompt = captured[0]
    # The prompt should contain the cell text as context
    assert "ARPU" in prompt
    assert "5G用户" in prompt
