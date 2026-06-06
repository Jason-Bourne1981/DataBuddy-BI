"""QueryGenerator — turns (intent, metric, time_window) into a LogicalPlan
with concrete Doris SQL.

Strategy (per spec §6.1):
- Layer 2: normalize metric name via Caliber (业务名 → canonical)
- Layer 3: render SQL via template (DESCRIBE, COMPARE_MOM) OR call LLM
           (for any intent not yet templated: COMPARE_SAME_PERIOD, RANK, TOPN)
- Always return a LogicalPlan with lineage (tables_used, columns_used)
"""
from __future__ import annotations

import logging
from dataclasses import dataclass, field

from app.modules.caliber.registry import CaliberRegistry
from app.modules.llm.client import LLMClient, TaskType
from . import templates

log = logging.getLogger(__name__)


@dataclass
class LogicalPlan:
    intent: str
    metric: str
    sql: str
    lineage: dict = field(default_factory=dict)


class QueryGenerator:
    # Maps intent → template function
    _TEMPLATES = {
        "describe": templates.render_describe,
        "compare_mom": templates.render_compare_mom,
        "compare_same_period": templates.render_compare_same_period,
        "rank": templates.render_rank,
        "topn": templates.render_topn,
    }

    def __init__(self, caliber: CaliberRegistry, llm: LLMClient) -> None:
        self.caliber = caliber
        self.llm = llm

    def generate(
        self,
        intent: str,
        metric: str,
        time_window: dict,
    ) -> LogicalPlan | None:
        canonical = self.caliber.normalize(metric)
        if canonical is None:
            log.warning("Unknown metric: %s", metric)
            return None

        entry = self.caliber.get_caliber(canonical)
        if entry is None:
            return None

        ctx = {
            "alias": canonical,
            "physical": entry.physical,
            "time_window": time_window,
        }

        # Try template first
        tmpl = self._TEMPLATES.get(intent)
        if tmpl is not None:
            sql = tmpl(ctx)
        else:
            # Fallback to LLM (sync wrapper for sync callers)
            prompt = self._build_llm_prompt(intent, canonical, ctx, time_window)
            sql = self.llm.chat_sync(TaskType.SQL_GENERATION, prompt)

        lineage = self._build_lineage(canonical, entry)
        return LogicalPlan(intent=intent, metric=canonical, sql=sql, lineage=lineage)

    def _build_llm_prompt(self, intent: str, canonical: str, ctx: dict, time_window: dict) -> str:
        p = ctx["physical"]
        return (
            f"Generate Apache Doris 2.x SQL for the following analytics request.\n"
            f"Intent: {intent}\n"
            f"Metric: {canonical} (table={p.table}, column={p.column}, agg={p.aggregation})\n"
            f"Time window: {time_window}\n"
            f"Default filter: {p.default_filter or 'none'}\n"
            f"Output only the SQL — no markdown, no explanation."
        )

    def _build_lineage(self, canonical: str, entry) -> dict:
        p = entry.physical
        return {
            "metric": canonical,
            "tables_used": [p.table],
            "columns_used": {
                canonical: [f"{p.table}.{p.column}"],
            },
            "aggregation": p.aggregation,
        }
