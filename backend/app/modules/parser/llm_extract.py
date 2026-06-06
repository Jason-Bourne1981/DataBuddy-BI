"""LLM-fallback extractor for low-confidence Excel cells.

Sprint 2 Task 2.3.

When `RuleExtractor` produces nothing (no label-value pairs found) or
when the user marks results as "low confidence", we ship the cell text
to the LLM Gateway (Qwen primary per spec §1.7) and ask it to produce
structured MetricCard fields as JSON.

Per Sprint 1 rule: **LLM never directly produces SQL.** Same principle
applies here — the LLM only suggests *structured field values*; the
MetricCard is constructed by us, the LLM's only job is the value.
"""
from __future__ import annotations

import json
import re
from datetime import datetime
from uuid import uuid4

from app.models.cards import ExtractionMethod, MetricCard, SourceRef
from app.modules.llm.client import LLMClient, TaskType
from app.modules.parser.reader import CellRef


# Confidence range for LLM-extracted cards (per plan §Task 2.3: 0.6-0.8)
LLM_CONFIDENCE = 0.7


class LLMExtractor:
    """Use the LLM Gateway to infer MetricCard fields from raw cell text."""

    def __init__(self, llm: LLMClient | None = None) -> None:
        self.llm = llm or LLMClient(primary="claude", fallback="qwen")

    async def extract_async(self, cells: list[CellRef]) -> list[MetricCard]:
        """Async variant — use when called from async contexts (Sprint 4 endpoints)."""
        if not cells:
            return []
        prompt = self._build_prompt(cells)
        raw = await self.llm.chat(TaskType.CALIBER_DISAMBIG, prompt)
        return self._parse_response(raw, cells)

    def extract(self, cells: list[CellRef]) -> list[MetricCard]:
        """Sync wrapper — calls extract_async via asyncio.run().

        Suitable for unit tests and one-shot CLI use. Production code
        should use extract_async() inside its running event loop.
        """
        if not cells:
            return []
        import asyncio
        try:
            loop = asyncio.get_running_loop()
        except RuntimeError:
            loop = None
        if loop is not None:
            raise RuntimeError(
                "LLMExtractor.extract() called from a running event loop; "
                "use 'await extract_async()' instead."
            )
        return asyncio.run(self.extract_async(cells))

    def _build_prompt(self, cells: list[CellRef]) -> str:
        cell_lines = [f"- {c.sheet}!{c.address}: {c.value!r}" for c in cells]
        joined = "\n".join(cell_lines)
        return (
            "You are an expert at extracting business metric definitions from "
            "Excel cell text. Given the cell snippets below, return a JSON list "
            "of metrics. Each item must have 'name' (业务名) and 'caliber' "
            "(业务口径描述). Use Chinese if the inputs are Chinese.\n\n"
            f"CELLS:\n{joined}\n\n"
            "OUTPUT FORMAT (JSON only, no markdown, no explanation):\n"
            '[{"name": "...", "caliber": "..."}, ...]'
        )

    def _parse_response(self, raw: str, source_cells: list[CellRef]) -> list[MetricCard]:
        cleaned = self._strip_markdown_fence(raw)
        try:
            data = json.loads(cleaned)
        except json.JSONDecodeError as e:
            raise ValueError(f"LLM returned non-JSON: {raw[:100]!r}") from e

        if not isinstance(data, list):
            raise ValueError(f"LLM JSON must be a list, got {type(data).__name__}")

        cards: list[MetricCard] = []
        first_cell = source_cells[0]
        for item in data:
            if not isinstance(item, dict):
                continue
            name = str(item.get("name", "")).strip()
            caliber = str(item.get("caliber", "")).strip()
            if not name:
                continue
            cards.append(MetricCard(
                id=uuid4(),
                name=name,
                caliber=caliber,
                confidence=LLM_CONFIDENCE,
                source_ref=SourceRef(
                    sheet_name=first_cell.sheet,
                    cell_address=first_cell.address,
                    raw_value=first_cell.value,
                    extraction_method=ExtractionMethod.LLM,
                    extracted_at=datetime.now(),
                ),
            ))
        return cards

    @staticmethod
    def _strip_markdown_fence(text: str) -> str:
        """Strip ```json ... ``` fences that LLMs sometimes add."""
        m = re.search(r"```(?:json)?\s*(.*?)```", text, flags=re.DOTALL)
        if m:
            return m.group(1).strip()
        return text.strip()
