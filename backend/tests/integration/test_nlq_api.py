"""Integration test for POST /api/nlq — Sprint 1 Task 1.10.

End-to-end: client → FastAPI → QueryGenerator → LogicalPlan.
The LLM is patched at module level so we never hit a real API.
"""
import pytest
from httpx import AsyncClient, ASGITransport

import app.modules.llm.client as llm_mod
from app.main import app


@pytest.mark.asyncio
async def test_nlq_endpoint_returns_sql_and_metric():
    # Patch _call_claude to return a stub so chat() works without real API
    async def fake_claude(prompt: str) -> str:
        return "SELECT 1 -- stub"

    original = llm_mod.LLMClient._call_claude
    llm_mod.LLMClient._call_claude = fake_claude  # noqa: SLF001
    try:
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://t") as c:
            r = await c.post("/api/nlq", json={
                "question": "MAU",
                "time_window": {
                    "start": "2026-05-01",
                    "end": "2026-05-31",
                    "granularity": "month",
                },
            })
        assert r.status_code == 200, r.text
        body = r.json()
        assert "sql" in body
        assert body["metric"] == "月活用户数"  # MAU normalized
        assert "COUNT(DISTINCT user_id)" in body["sql"]
        assert body["lineage"]["tables_used"] == ["dwd_user_active_di"]
    finally:
        llm_mod.LLMClient._call_claude = original


@pytest.mark.asyncio
async def test_nlq_endpoint_unknown_metric_returns_400():
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://t") as c:
        r = await c.post("/api/nlq", json={
            "question": "不存在的指标xyz",
            "time_window": {"start": "2026-05-01", "end": "2026-05-31", "granularity": "month"},
        })
    assert r.status_code == 400
    assert "unknown" in r.json()["detail"].lower()


@pytest.mark.asyncio
async def test_nlq_endpoint_validates_time_window():
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://t") as c:
        r = await c.post("/api/nlq", json={
            "question": "MAU",
            "time_window": {"start": "not-a-date", "end": "2026-05-31", "granularity": "month"},
        })
    assert r.status_code == 422  # pydantic validation error
