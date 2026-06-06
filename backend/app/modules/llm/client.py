"""LLM Gateway — dual-provider async client with task-aware routing.

Per spec §6.5 LLM 兜底校验流程:
- SQL_GENERATION / CALIBER_DISAMBIG  → Claude (复杂推理)
- SYNONYM / REPORT_SUMMARY           → Qwen (简单任务,降本)

If the primary provider raises, we fall back to the other (per plan).
Every chat() call records token usage for billing/observability.
"""
from __future__ import annotations

import logging
from enum import Enum
from typing import Literal

from app.config import settings

log = logging.getLogger(__name__)


class TaskType(str, Enum):
    """What kind of work we're asking the LLM to do."""
    SQL_GENERATION = "sql_generation"      # → primary (Claude)
    CALIBER_DISAMBIG = "caliber_disambig"  # → primary (Claude)
    SYNONYM = "synonym"                    # → fallback (Qwen)
    REPORT_SUMMARY = "report_summary"      # → fallback (Qwen)


# Routing table: which task types go to the primary provider.
# Everything else goes to the fallback. This is the spec's cost/quality
# split — Claude for reasoning-heavy, Qwen for simple/cheap.
_PRIMARY_TASKS: frozenset[TaskType] = frozenset({
    TaskType.SQL_GENERATION,
    TaskType.CALIBER_DISAMBIG,
})


ProviderName = Literal["claude", "qwen"]


class LLMClient:
    """Async LLM client with provider routing + auto-fallback + usage log.

    Real provider calls (Claude / Qwen) are implemented as AsyncMethods
    that subclasses or test doubles can override via monkeypatch.
    """

    def __init__(
        self,
        primary: ProviderName = "claude",
        fallback: ProviderName = "qwen",
    ) -> None:
        if primary == fallback:
            raise ValueError("primary and fallback must differ")
        self.primary = primary
        self.fallback = fallback
        self._usage_log: list[dict] = []

    def _pick_provider(self, task: TaskType) -> ProviderName:
        """Decide which provider handles this task type."""
        return self.primary if task in _PRIMARY_TASKS else self.fallback

    async def chat(self, task: TaskType, prompt: str) -> str:
        """Send a prompt to the right provider. Auto-fallback on error."""
        provider = self._pick_provider(task)
        try:
            if provider == "claude":
                response = await self._call_claude(prompt)
            else:
                response = await self._call_qwen(prompt)
        except Exception as primary_err:
            log.warning("LLM primary (%s) failed: %s; falling back to %s",
                        provider, primary_err, self.fallback)
            provider = self.fallback  # type: ignore[assignment]
            if provider == "claude":
                response = await self._call_claude(prompt)
            else:
                response = await self._call_qwen(prompt)

        self._record_usage(provider, task, prompt, response)
        return response

    def chat_sync(self, task: TaskType, prompt: str) -> str:
        """Sync wrapper around chat() for callers that can't await (e.g. sync endpoints).

        Spawns a new event loop. Safe in unit tests; in production prefer await chat().
        """
        import asyncio
        try:
            loop = asyncio.get_running_loop()
        except RuntimeError:
            loop = None
        if loop is None:
            return asyncio.run(self.chat(task, prompt))
        # Already in an async context — caller should await chat() directly
        raise RuntimeError(
            "chat_sync() called from within a running event loop; use 'await chat()' instead"
        )

    # ---------- provider impls (overridable in tests) ----------

    async def _call_claude(self, prompt: str) -> str:
        """Call Anthropic Claude via the official SDK. Real impl in Sprint 2-3."""
        try:
            from anthropic import AsyncAnthropic
        except ImportError as e:
            raise RuntimeError("anthropic package not installed") from e

        if not settings.claude_api_key:
            raise RuntimeError("CLAUDE_API_KEY not set")

        client = AsyncAnthropic(api_key=settings.claude_api_key)
        msg = await client.messages.create(
            model=settings.claude_model,
            max_tokens=1024,
            messages=[{"role": "user", "content": prompt}],
        )
        # Extract text from the first content block
        return msg.content[0].text

    async def _call_qwen(self, prompt: str) -> str:
        """Call Qwen via OpenAI-compatible endpoint (vLLM or DashScope)."""
        try:
            from openai import AsyncOpenAI
        except ImportError as e:
            raise RuntimeError("openai package not installed") from e

        client = AsyncOpenAI(
            base_url=settings.qwen_base_url,
            api_key="EMPTY",  # vLLM doesn't need a key; DashScope uses env
        )
        resp = await client.chat.completions.create(
            model=settings.qwen_model,
            messages=[{"role": "user", "content": prompt}],
            max_tokens=512,
        )
        return resp.choices[0].message.content or ""

    # ---------- usage accounting ----------

    def _record_usage(
        self,
        provider: str,
        task: TaskType,
        prompt: str,
        response: str,
    ) -> None:
        """Best-effort token estimate (chars/4). Real impl will use SDK counts."""
        est_prompt = max(1, len(prompt) // 4)
        est_resp = max(1, len(response) // 4)
        self._usage_log.append({
            "provider": provider,
            "task": task.value,
            "est_prompt_tokens": est_prompt,
            "est_response_tokens": est_resp,
            "est_total_tokens": est_prompt + est_resp,
        })

    def get_usage_log(self) -> list[dict]:
        return list(self._usage_log)
