"""CaliberRegistry — load + query the semantic model.

Two indexes:
- _by_canonical: metric_name → MetricEntry (the spec says "canonical_name")
- _by_synonym:   any_synonym    → MetricEntry (covers MAU → 月活用户数 etc.)

Public API:
    reg = CaliberRegistry(path="caliber/telecom/metrics.json")
    reg.normalize("MAU")              # → "月活用户数"  or None
    reg.get_caliber("月活用户数")     # → MetricEntry(...)
    reg.all_entries()                 # → list[MetricEntry]
    reg.size()                        # → int
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Iterator

from pydantic import BaseModel, Field


class PhysicalSpec(BaseModel):
    table: str
    column: str
    aggregation: str  # COUNT | COUNT_DISTINCT | SUM | AVG | MIN | MAX | RATIO
    default_filter: str | None = None
    time_column: str | None = None
    grain: str | None = None  # day | week | month | quarter | year


class MetricEntry(BaseModel):
    metric_name: str
    synonyms: list[str] = Field(default_factory=list)
    physical: PhysicalSpec
    caliber: str
    version: int = 1


class CaliberRegistry:
    def __init__(self, path: str) -> None:
        self._by_canonical: dict[str, MetricEntry] = {}
        self._by_synonym: dict[str, MetricEntry] = {}
        self._load(path)

    def _load(self, path: str) -> None:
        raw = json.loads(Path(path).read_text(encoding="utf-8"))
        if not isinstance(raw, list):
            raise ValueError(f"caliber file must be a JSON list, got {type(raw).__name__}")
        for m in raw:
            entry = MetricEntry(**m)
            if entry.metric_name in self._by_canonical:
                raise ValueError(f"duplicate canonical name: {entry.metric_name}")
            self._by_canonical[entry.metric_name] = entry
            for syn in entry.synonyms:
                # synonyms are case-insensitive on lookup but stored as-is
                self._by_synonym.setdefault(syn.lower(), entry)

    def normalize(self, business_name: str) -> str | None:
        """Resolve a business name (or any of its synonyms) to the canonical name."""
        if not business_name:
            return None
        if business_name in self._by_canonical:
            return business_name
        entry = self._by_synonym.get(business_name.lower())
        return entry.metric_name if entry else None

    def get_caliber(self, canonical_name: str) -> MetricEntry | None:
        return self._by_canonical.get(canonical_name)

    def all_entries(self) -> list[MetricEntry]:
        return list(self._by_canonical.values())

    def size(self) -> int:
        return len(self._by_canonical)

    def __iter__(self) -> Iterator[MetricEntry]:
        return iter(self.all_entries())

    def __len__(self) -> int:
        return self.size()

    def __repr__(self) -> str:
        return f"<CaliberRegistry {self.size()} metrics>"
