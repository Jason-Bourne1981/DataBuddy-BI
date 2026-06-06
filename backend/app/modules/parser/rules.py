"""Rule-based label-value extractor for indicator cards.

Sprint 2 Task 2.2.

Strategy: walk cells in order. When a cell value matches a known label
("指标" / "口径" / "单位" / "公式"), the *next* cell is the value for
that field. Creates a new MetricCard on the first "指标" label, then
appends caliber/unit/formula to the most recent card.

This is the deterministic, high-confidence (≥0.85) path. Low-confidence
fallback to LLM is in Task 2.3.
"""
from __future__ import annotations

from datetime import datetime
from uuid import UUID, uuid4

from app.models.cards import ExtractionMethod, MetricCard, SourceRef
from app.modules.parser.reader import CellRef


class RuleExtractor:
    """Maps known label cells to their following value cell."""

    # Label value → MetricCard field name
    LABEL_MAP: dict[str, str] = {
        "指标": "name",
        "口径": "caliber",
        "单位": "unit",
        "公式": "formula",
    }

    # Confidence for rule-extracted cards (vs LLM fallback 0.6-0.8)
    RULE_CONFIDENCE: float = 0.85

    def extract(self, cells: list[CellRef]) -> list[MetricCard]:
        cards: list[MetricCard] = []
        for i, c in enumerate(cells):
            if c.value not in self.LABEL_MAP:
                continue
            if i + 1 >= len(cells):
                # label at the end of the list — no value follows
                break
            field = self.LABEL_MAP[c.value]
            val_cell = cells[i + 1]

            if field == "name":
                # start a new card
                card = MetricCard(
                    id=uuid4(),
                    name=str(val_cell.value),
                    confidence=self.RULE_CONFIDENCE,
                    source_ref=SourceRef(
                        sheet_name=val_cell.sheet,
                        cell_address=val_cell.address,
                        raw_value=val_cell.value,
                        extraction_method=ExtractionMethod.RULE,
                        extracted_at=datetime.now(),
                    ),
                )
                cards.append(card)
            elif cards:
                # append to the most recent card; do NOT overwrite
                # source_ref (which points to the card's name cell)
                last = cards[-1]
                setattr(last, field, str(val_cell.value))
        return cards
