"""Contract (需求分析契约) wrapper + status + revisions + executions.

Sprint 3 Task 3.1. Spec §4.1 / §4.5 / §4.6.
"""
from __future__ import annotations

from datetime import datetime
from enum import Enum
from typing import Any
from uuid import UUID, uuid4

from pydantic import BaseModel, Field

from app.models.cards import (
    DimensionCard, ConstraintCard, MetricCard, TaskCard,
)


class ContractStatus(str, Enum):
    """Spec §4.5: 5-state machine."""
    DRAFT = "DRAFT"
    REVIEW = "REVIEW"
    REVISED = "REVISED"
    LOCKED = "LOCKED"
    EXECUTED = "EXECUTED"


class RevisionLog(BaseModel):
    """Audit log of state transitions (spec §4.6)."""
    rev_id: UUID = Field(default_factory=uuid4)
    by_user: str
    from_status: ContractStatus
    to_status: ContractStatus
    at: datetime
    note: str = ""


class ExecutionRecord(BaseModel):
    """One execution of a locked contract (spec §4.6)."""
    exec_id: UUID = Field(default_factory=uuid4)
    by_user: str
    at: datetime
    sql: str
    row_count: int = 0
    exec_ms: int = 0
    data_hash: str = ""
    download_paths: list[str] = Field(default_factory=list)  # [.xlsx, .pdf]


# Discriminated union type for cards (Pydantic v2 doesn't have a clean
# discriminated union out of the box; we use Any + runtime type check
# in the state machine and repository layers).
AnyCard = MetricCard | DimensionCard | ConstraintCard | TaskCard


def card_kind(card: BaseModel) -> str:
    """Return 'M' / 'D' / 'C' / 'T' for the 4 card types (per spec display)."""
    if isinstance(card, MetricCard):
        return "M"
    if isinstance(card, DimensionCard):
        return "D"
    if isinstance(card, ConstraintCard):
        return "C"
    if isinstance(card, TaskCard):
        return "T"
    return "?"


class Contract(BaseModel):
    """需求分析契约 — the system keystone (spec §4.1)."""
    id: UUID = Field(default_factory=uuid4)
    version: int = 1
    status: ContractStatus = ContractStatus.DRAFT
    industry: str = "telecom"
    payload: dict[str, Any] = Field(default_factory=dict)  # source_file, original_filename, etc.

    cards: list[AnyCard] = Field(default_factory=list)

    revisions: list[RevisionLog] = Field(default_factory=list)
    executions: list[ExecutionRecord] = Field(default_factory=list)

    created_at: datetime = Field(default_factory=datetime.now)
    locked_at: datetime | None = None
    locked_signature: str | None = None  # SHA-256 of normalized cards
