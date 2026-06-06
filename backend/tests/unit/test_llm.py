"""Unit test for LLM Gateway — Sprint 1 Task 1.7.

Tests routing logic and prompt shape. Real Claude/Qwen API calls are NEVER
made in unit tests — both providers are mocked via monkeypatch.
"""
import pytest

from app.modules.llm.client import LLMClient, TaskType


def test_claude_route_for_sql_generation():
    c = LLMClient(primary="claude", fallback="qwen")
    assert c._pick_provider(TaskType.SQL_GENERATION) == "claude"


def test_qwen_route_for_synonym_lookup():
    c = LLMClient(primary="claude", fallback="qwen")
    assert c._pick_provider(TaskType.SYNONYM) == "qwen"


def test_qwen_route_for_simple_classification():
    c = LLMClient(primary="claude", fallback="qwen")
    assert c._pick_provider(TaskType.REPORT_SUMMARY) == "qwen"


@pytest.mark.asyncio
async def test_chat_dispatches_to_correct_provider(monkeypatch):
    calls: list[tuple[str, str]] = []

    async def fake_claude(prompt: str) -> str:
        calls.append(("claude", prompt))
        return "CLAUDE_RESPONSE"

    async def fake_qwen(prompt: str) -> str:
        calls.append(("qwen", prompt))
        return "QWEN_RESPONSE"

    # Patch as instance attrs; Python calls these as plain functions
    # (not bound methods), so signatures take only (prompt).
    c = LLMClient(primary="claude", fallback="qwen")
    c._call_claude = fake_claude  # noqa: SLF001 (intentional test override)
    c._call_qwen = fake_qwen      # noqa: SLF001

    sql_resp = await c.chat(TaskType.SQL_GENERATION, "SELECT 1")
    syn_resp = await c.chat(TaskType.SYNONYM, "MAU")

    assert sql_resp == "CLAUDE_RESPONSE"
    assert syn_resp == "QWEN_RESPONSE"
    assert ("claude", "SELECT 1") in calls
    assert ("qwen", "MAU") in calls


@pytest.mark.asyncio
async def test_falls_back_to_alternate_on_error():
    """If primary provider raises, chat() should fall back to the other."""
    async def boom(prompt: str) -> str:
        raise RuntimeError("claude rate limit")

    async def ok_qwen(prompt: str) -> str:
        return "QWEN_FALLBACK"

    c = LLMClient(primary="claude", fallback="qwen")
    c._call_claude = boom   # noqa: SLF001
    c._call_qwen = ok_qwen  # noqa: SLF001

    # SQL_GENERATION normally goes to claude, but claude raised → fall back to qwen
    out = await c.chat(TaskType.SQL_GENERATION, "x")
    assert out == "QWEN_FALLBACK"


def test_token_count_is_recorded(monkeypatch):
    """Each chat() call should record token usage on the LLMTokenLog."""
    c = LLMClient(primary="claude", fallback="qwen")
    c._record_usage(provider="claude", task=TaskType.SQL_GENERATION, prompt="x", response="y")
    c._record_usage(provider="qwen", task=TaskType.SYNONYM, prompt="a", response="b")
    log = c.get_usage_log()
    assert len(log) == 2
    assert log[0]["provider"] == "claude"
    assert log[1]["provider"] == "qwen"
