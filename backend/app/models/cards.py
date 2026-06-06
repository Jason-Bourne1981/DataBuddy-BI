"""Card models for the Contract (需求分析契约) — Sprint 2 + Sprint 3.

Sprint 2: MetricCard + SourceRef + ExtractionMethod (rule/llm/manual).
Sprint 3 Task 3.1: adds DimensionCard, ConstraintCard, TaskCard.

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


class DimensionType(str, Enum):
    ENUM = "enum"
    CONTINUOUS = "continuous"
    DATE = "date"
    GEO = "geo"


class Granularity(str, Enum):
    DAY = "day"
    WEEK = "week"
    MONTH = "month"
    QUARTER = "quarter"
    YEAR = "year"


class TaskType(str, Enum):
    DESCRIBE = "describe"
    COMPARE_MOM = "compare_mom"
    COMPARE_SAME_PERIOD = "compare_same_period"
    RANK = "rank"
    TOPN = "topn"


class OutputFormat(str, Enum):
    VALUE = "value"
    TABLE = "table"
    CHART = "chart"


class SourceRef(BaseModel):
    """Where in the original Excel a card field came from (spec §4.4)."""
    sheet_name: str
    cell_address: str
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
    confidence: float = 0.0
    source_ref: SourceRef
    linked_dims: list[UUID] = Field(default_factory=list)


class DimensionCard(BaseModel):
    """维度卡 (spec §4.2)."""
    id: UUID = Field(default_factory=uuid4)
    name: str
    hierarchy: str = ""                      # "全国/省/市" — using / as path sep
    dimension_type: DimensionType
    value_range: str = ""                    # for enum: "北京,广东,江苏"
    confidence: float = 0.0
    source_ref: SourceRef
    linked_metrics: list[UUID] = Field(default_factory=list)


class ConstraintCard(BaseModel):
    """约束卡 (spec §4.2)."""
    id: UUID = Field(default_factory=uuid4)
    filter: str = ""                          # SQL WHERE
    time_window_start: datetime | None = None
    time_window_end: datetime | None = None
    granularity: Granularity | None = None
    sample_limit: int | None = None
    confidence: float = 0.0
    source_ref: SourceRef


class TaskCard(BaseModel):
    """任务卡 (spec §4.2)."""
    id: UUID = Field(default_factory=uuid4)
    task_type: TaskType
    method: str = ""                          # e.g. "GROUP BY province_code"
    output_format: OutputFormat = OutputFormat.TABLE
    confidence: float = 0.0
    source_ref: SourceRef
    linked_metrics: list[UUID] = Field(default_factory=list)
