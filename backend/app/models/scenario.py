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
