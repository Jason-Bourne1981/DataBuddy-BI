"""POST /api/nlq — natural language question → SQL preview.

Sprint 1 Task 1.10.

Request:  { "question": str, "time_window": {start, end, granularity} }
Response: { "sql": str, "metric": str, "lineage": {...} }

Pipeline (per spec §5.1 step 3):
  NLQ → Caliber.normalize() → QueryGenerator.generate() → LogicalPlan
"""
from __future__ import annotations

from datetime import date
from pathlib import Path
from typing import Literal

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, field_validator

from app.modules.caliber.registry import CaliberRegistry
from app.modules.llm.client import LLMClient
from app.modules.query.generator import QueryGenerator

router = APIRouter()

# Module-level singletons. In production these would be created in lifespan
# startup; for v0.1 this is fine because (a) caliber is read-only and (b) the
# LLM client is stateless except for usage log.
_CALIBER_PATH = Path(__file__).resolve().parents[3] / "caliber" / "telecom" / "metrics.json"
_caliber = CaliberRegistry(path=str(_CALIBER_PATH))
_llm = LLMClient(primary="claude", fallback="qwen")
_gen = QueryGenerator(caliber=_caliber, llm=_llm)


class TimeWindow(BaseModel):
    start: date
    end: date
    granularity: Literal["day", "week", "month", "quarter", "year"] = "month"

    @field_validator("end")
    @classmethod
    def end_after_start(cls, v: date, info) -> date:
        start = info.data.get("start")
        if start and v < start:
            raise ValueError("end must be on or after start")
        return v


class NLQRequest(BaseModel):
    question: str
    time_window: TimeWindow


class NLQResponse(BaseModel):
    sql: str
    metric: str
    intent: str
    lineage: dict


@router.post("/api/nlq", response_model=NLQResponse)
def nlq(req: NLQRequest) -> NLQResponse:
    """Convert a natural-language question to a Doris SQL preview.

    v0.1: assumes the question names a known metric (or its synonym).
    Real NLQ → metric extraction (LLM-powered) ships in Sprint 2.
    """
    plan = _gen.generate(
        intent="describe",
        metric=req.question,
        time_window={
            "start": req.time_window.start.isoformat(),
            "end": req.time_window.end.isoformat(),
            "granularity": req.time_window.granularity,
        },
    )
    if plan is None:
        raise HTTPException(
            status_code=400,
            detail=f"unknown metric: {req.question!r}. "
                   f"Try one of: MAU, ARPU, 携号转网数, DoU, ...",
        )
    return NLQResponse(
        sql=plan.sql,
        metric=plan.metric,
        intent=plan.intent,
        lineage=plan.lineage,
    )
