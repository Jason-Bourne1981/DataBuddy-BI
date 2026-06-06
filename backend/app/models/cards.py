"""Card models for the Contract (需求分析契约) — Sprint 2 + Sprint 3.

Sprint 2 ships MetricCard + SourceRef (what the parser produces).
Sprint 3 Task 3.1 adds DimensionCard, ConstraintCard, TaskCard.

Per spec §4.2 / §4.4.
"""
from __future__ import annotations

from datetime import datetime
from enum import Enum
from typing import Any
from uuid import UUID, uuid4

from pydantic import BaseModel, Field


class ExtractionMethod(str, Enum):
    RULE = "rule"        # extracted by deterministic rules (Task 2.2)
    LLM = "llm"          # extracted by LLM fallback (Task 2.3)
    MANUAL = "manual"    # human-typed


class SourceRef(BaseModel):
    """Where in the original Excel a card field came from (spec §4.4)."""
    sheet_name: str
    cell_address: str              # e.g. "B3"
    raw_value: Any
    extraction_method: ExtractionMethod
    extracted_at: datetime = Field(default_factory=datetime.now)


class MetricCard(BaseModel):
    """指标卡 (spec §4.2)."""
    id: UUID = Field(default_factory=uuid4)
    name: str
    caliber: str = ""
    formula: str = ""
    unit: str = ""
    synonyms: list[str] = Field(default_factory=list)
    confidence: float = 0.0        # 0-1, set by extractor
    source_ref: SourceRef
    linked_dims: list[UUID] = Field(default_factory=list)
