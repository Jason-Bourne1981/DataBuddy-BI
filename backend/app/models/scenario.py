"""Scenario analysis template ORM models — Entry3-P0 T001.

Reuses Sprint 1-4 conventions: Pydantic v2 BaseModel + str Enum + UUID + Field.
Per specs/001-entry3-p0-templates/data-model.md L33-72 (ScenarioCategory +
ScenarioTemplate core entities) and L197-216 (6-state machine).

T001 scope: ScenarioCategory + ScenarioTemplate ONLY. Slot/Caliber/Binding/Plan
entities are added in T002-T004.
"""
from __future__ import annotations

from datetime import datetime
from enum import Enum
from uuid import UUID, uuid4

from pydantic import BaseModel, Field


class ScenarioStatus(str, Enum):
    """6-state machine (data-model.md L197-216, FR-023).

    Transition rules enforced by ScenarioStateMachine in T007.
    """
    DRAFT = "DRAFT"
    SEMANTIC_BINDING_PENDING = "SEMANTIC_BINDING_PENDING"
    BINDING_CONFIRMED = "BINDING_CONFIRMED"
    PREVIEW_READY = "PREVIEW_READY"
    PREVIEW_FAILED = "PREVIEW_FAILED"
    ARCHIVED = "ARCHIVED"


class TimeGrain(str, Enum):
    """Time granularity (data-model.md L57)."""
    DAY = "day"
    WEEK = "week"
    MONTH = "month"
    QUARTER = "quarter"
    YEAR = "year"


class ScenarioCategory(BaseModel):
    """Pre-set category (seeded, not user-creatable in P0). data-model.md L33-43."""
    id: UUID = Field(default_factory=uuid4)
    name: str
    description: str | None = None
    sort_order: int
    enabled: bool = True
    created_at: datetime = Field(default_factory=datetime.now)


class ScenarioTemplate(BaseModel):
    """Core entity — one scenario analysis template. data-model.md L45-72.

    Invariants (enforced by ScenarioStateMachine + Repository, not here):
    - status transitions MUST follow the 6-state machine (FR-023)
    - business_calibers MUST be confirmed before status can leave
      SEMANTIC_BINDING_PENDING
    - All required slots MUST be bound before PREVIEW_READY
    """
    id: UUID = Field(default_factory=uuid4)
    name: str
    description: str | None = None
    category_id: UUID
    owner_id: UUID

    status: ScenarioStatus = ScenarioStatus.DRAFT
    time_grain: TimeGrain = TimeGrain.MONTH  # sensible default for telecom KPI
    default_filters: dict = Field(default_factory=dict)
    latest_preview_id: UUID | None = None

    # Slot/caliber/binding references — managed in separate tables (T002-T004)
    # Exposed as list refs here so the UI can render overview without joins.
    metric_slots: list = Field(default_factory=list)
    dimension_slots: list = Field(default_factory=list)
    filter_slots: list = Field(default_factory=list)
    business_calibers: list = Field(default_factory=list)
    semantic_bindings: list = Field(default_factory=list)

    created_at: datetime = Field(default_factory=datetime.now)
    updated_at: datetime = Field(default_factory=datetime.now)


# ---------------------------------------------------------------------------
# Slot models (T002) — data-model.md L73-111
# ---------------------------------------------------------------------------

class _BaseSlot(BaseModel):
    """Shared slot fields (private mixin — not exported)."""
    id: UUID = Field(default_factory=uuid4)
    template_id: UUID
    label: str
    binding_status: str = "unbound"  # unbound | pending | confirmed
    binding_id: UUID | None = None


class MetricSlot(_BaseSlot):
    """Metric slot — one numeric measure (e.g. 本月出账收入). data-model.md L73-85."""
    metric_type: str  # atomic | derived
    aggregation: str  # sum | count | count_distinct | avg | ratio
    format: str  # int | decimal2 | pct | currency
    need_compare: bool = False


class DimensionSlot(_BaseSlot):
    """Dimension slot — one row/grouping axis (e.g. 地市). data-model.md L87-97."""
    hierarchy_level: str  # city | district | grid (and others)
    role: str  # row | grouping


class FilterSlot(_BaseSlot):
    """Filter slot — one filterable parameter (e.g. 统计月份). data-model.md L99-111."""
    data_type: str  # date | string | enum | number
    required: bool = True
    default_value: object | None = None
    option_source: str | None = None  # e.g. "dim_province"


# ---------------------------------------------------------------------------
# Caliber + Binding models (T003) — data-model.md L113-144
# ---------------------------------------------------------------------------

class BusinessCaliber(BaseModel):
    """NL→DSL caliber description. data-model.md L115-127.

    Invariant: confirmed_by_user MUST be true before template can leave
    SEMANTIC_BINDING_PENDING (FR-008).
    """
    id: UUID = Field(default_factory=uuid4)
    template_id: UUID
    natural_language: str
    parsed_dsl: dict = Field(default_factory=dict)
    parse_confidence: float = 0.0
    confirmed_by_user: bool = False
    confirmed_at: datetime | None = None
    status: str = "pending"  # pending | confirmed | rejected
    created_at: datetime = Field(default_factory=datetime.now)


class SemanticBinding(BaseModel):
    """Slot↔Registry binding. data-model.md L129-144."""
    id: UUID = Field(default_factory=uuid4)
    template_id: UUID
    slot_type: str  # metric | dimension | filter
    slot_id: UUID
    target_type: str  # AtomicMetric | DerivedMetric | Modifier | Dimension | BusinessCaliber | etc.
    target_id: str
    target_name: str
    confidence: float = 0.0
    alternatives: list[dict] = Field(default_factory=list)
    confirmed: bool = False
    confirmed_by: str | None = None
    confirmed_at: datetime | None = None
    created_at: datetime = Field(default_factory=datetime.now)


# ---------------------------------------------------------------------------
# Query-layer models (T004) — data-model.md L148-194
# ---------------------------------------------------------------------------

class SemanticQueryPlan(BaseModel):
    """Logical plan from bindings (pre-SQL). data-model.md L150-163.

    Generated by plan_generator (T011/T041), consumed by QueryCompiler.
    SQL Compiler is the sole SQL source — this model MUST NOT contain SQL.
    """
    id: UUID = Field(default_factory=uuid4)
    template_id: UUID
    metric_bindings: list[dict] = Field(default_factory=list)
    dimension_bindings: list[dict] = Field(default_factory=list)
    filter_bindings: list[dict] = Field(default_factory=list)
    caliber_rules: list[dict] = Field(default_factory=list)
    data_model_bindings: list[dict] = Field(default_factory=list)
    group_by: list[str] = Field(default_factory=list)
    filters: list[dict] = Field(default_factory=list)
    measures: list[dict] = Field(default_factory=list)
    time_grain: str = "month"
    lineage_preview: dict = Field(default_factory=dict)
    created_at: datetime = Field(default_factory=datetime.now)


class QueryTask(BaseModel):
    """Unit of execution with compiled SQL. data-model.md L165-178."""
    id: UUID = Field(default_factory=uuid4)
    template_id: UUID
    plan_id: UUID
    sql: str
    bind_params: dict = Field(default_factory=dict)
    status: str = "pending"  # pending | running | succeeded | failed
    started_at: datetime | None = None
    finished_at: datetime | None = None
    duration_ms: int = 0
    row_count: int | None = None
    error_message: str | None = None


class TemplatePreview(BaseModel):
    """Preview execution record (front-end display). data-model.md L180-194."""
    id: UUID = Field(default_factory=uuid4)
    template_id: UUID
    plan_id: UUID
    query_task_id: UUID
    result_rows: list[dict] = Field(default_factory=list)
    result_columns: list[dict] = Field(default_factory=list)
    sql_summary: str = ""
    plan_summary: dict = Field(default_factory=dict)
    data_sources: list[str] = Field(default_factory=list)
    duration_ms: int = 0
    warning_messages: list[str] = Field(default_factory=list)
    created_at: datetime = Field(default_factory=datetime.now)
