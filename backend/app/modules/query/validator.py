"""SQL validation pipeline — Sprint 3 Task 3.7.

Per spec §6.5, three stages:
  1) sqlglot.parse    — syntax
  2) Doris EXPLAIN   — semantic (skipped if Doris not reachable)
  3) column name check vs Caliber schema

ValidationResult carries per-stage outcomes. Callers can decide
whether to raise, log, or display.
"""
from __future__ import annotations

import logging
from dataclasses import dataclass, field

import sqlglot
from sqlglot import exp

from app.modules.caliber.registry import CaliberRegistry

log = logging.getLogger(__name__)


class SQLValidationError(ValueError):
    """Base for all SQL validation errors."""


class ColumnNotFound(SQLValidationError):
    """Raised when SQL references a column not in the Caliber-known schema."""


@dataclass
class ValidationResult:
    """Aggregated result of the 3-stage pipeline."""
    sql: str
    parse_ok: bool = True
    parse_error: str | None = None
    explain_ok: bool = True
    explain_error: str | None = None
    explain_skipped: bool = False     # True if Doris was unreachable
    column_check_ok: bool = True
    column_errors: list[str] = field(default_factory=list)

    @property
    def is_valid(self) -> bool:
        """All required stages passed. EXPLAIN is a soft requirement
        (skipped doesn't invalidate)."""
        return (
            self.parse_ok
            and self.explain_ok
            and self.column_check_ok
        )


# Curated column sets per table. In production this would come from
# Doris INFORMATION_SCHEMA; for v0.1 we hardcode the columns we know
# are referenced in caliber.json (so the validator can catch typos).
_KNOWN_COLUMNS: dict[str, set[str]] = {
    "dwd_user_active_di": {"user_id", "dt", "is_active", "province_code",
                            "user_type", "network_type", "product_category"},
    "dwd_order_di":       {"order_id", "user_id", "dt", "amount",
                            "channel_code", "product_id", "order_type"},
    "dwd_bill_di":        {"bill_id", "user_id", "dt", "amount", "bill_type"},
    "dwd_churn_di":       {"churn_id", "user_id", "dt",
                            "from_operator", "to_operator"},
}


class SQLValidator:
    """3-stage SQL validation pipeline."""

    def __init__(self, caliber: CaliberRegistry) -> None:
        self._caliber = caliber
        # Build a quick lookup: table -> set of columns (union of
        # all physical specs that reference this table)
        self._columns: dict[str, set[str]] = dict(_KNOWN_COLUMNS)
        # Augment with anything we know from Caliber (in case the
        # physical spec mentions a table that isn't in the curated set)
        for entry in caliber.all_entries():
            t = entry.physical.table
            if t not in self._columns:
                self._columns[t] = set()
            self._columns[t].add(entry.physical.column)
            if entry.physical.time_column:
                self._columns[t].add(entry.physical.time_column)
            if entry.physical.default_filter:
                # crude column extraction: take identifiers from the filter
                for ident in _extract_identifiers(entry.physical.default_filter):
                    self._columns[t].add(ident)
        self._known_tables = set(self._columns.keys())

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def validate(self, sql: str) -> ValidationResult:
        result = ValidationResult(sql=sql)
        # Stage 1: parse
        result.parse_ok, result.parse_error = self._parse(sql)
        if not result.parse_ok:
            return result

        # Stage 2: EXPLAIN (skipped if Doris unavailable; real impl in
        # Sprint 4 when we wire Doris EXPLAIN through DorisClient)
        result.explain_ok, result.explain_error, result.explain_skipped = (
            self._explain(sql)
        )

        # Stage 3: column name check
        result.column_check_ok, result.column_errors = self._check_columns(sql)
        return result

    def validate_or_raise(self, sql: str) -> ValidationResult:
        """Validate and raise the first error encountered. Returns the
        ValidationResult on success (with all stages ok)."""
        result = self.validate(sql)
        if not result.parse_ok:
            raise SQLValidationError(
                f"SQL parse error: {result.parse_error}"
            )
        if not result.column_check_ok:
            # raise the first column error
            raise ColumnNotFound(result.column_errors[0])
        if not result.explain_ok and not result.explain_skipped:
            raise SQLValidationError(
                f"Doris EXPLAIN error: {result.explain_error}"
            )
        return result

    # ------------------------------------------------------------------
    # Stages
    # ------------------------------------------------------------------

    def _parse(self, sql: str) -> tuple[bool, str | None]:
        try:
            sqlglot.parse_one(sql, dialect="mysql")  # Doris is MySQL-compatible
            return True, None
        except Exception as e:
            return False, f"{type(e).__name__}: {e}"

    def _explain(self, sql: str) -> tuple[bool, str | None, bool]:
        """Stage 2 — wire to DorisClient.explain() in Sprint 4.
        For now: skip (Doris not always available in unit tests)."""
        return True, None, True

    def _check_columns(self, sql: str) -> tuple[bool, list[str]]:
        """Walk the AST and verify every column reference points to a
        known table (or a CTE). Collect errors, don't raise immediately
        so the caller sees all issues at once.

        For unqualified columns, infer the table from the FROM clause
        (single-table case) — standard SQL semantics.
        """
        try:
            tree = sqlglot.parse_one(sql, dialect="mysql")
        except Exception:
            return True, []  # parse error already reported

        errors: list[str] = []

        # Collect all table references (FROM + JOINs, excluding CTEs)
        table_names: list[str] = []
        for table in tree.find_all(exp.Table):
            name = table.name
            if name:
                table_names.append(name)

        # Single-table queries: unqualified columns belong to that table
        default_table = table_names[0] if len(table_names) == 1 else None

        # Collect column references
        for col in tree.find_all(exp.Column):
            col_name = col.name
            if col_name == "*":
                continue  # wildcard — can't validate individual cols

            table_alias = col.table or ""

            # Resolve target table
            if table_alias:
                target = table_alias
            elif default_table:
                target = default_table
            else:
                # Multi-table query, unqualified column — can't resolve
                # (e.g. SELECT col FROM a, b) — skip to avoid false positives
                continue

            # If target is a CTE alias (not in our known tables), skip
            if target not in self._known_tables:
                continue

            known_cols = self._columns.get(target, set())
            if col_name not in known_cols:
                errors.append(
                    f"column {col_name!r} not found in table {target!r} "
                    f"(known: {sorted(known_cols)})"
                )

        # Check FROM/JOIN tables exist
        for tn in table_names:
            if tn not in self._known_tables:
                errors.append(f"table {tn!r} not in Caliber schema")

        return (len(errors) == 0), errors


# ----------------------------------------------------------------------------
# Helpers
# ----------------------------------------------------------------------------

def _extract_identifiers(expr: str) -> set[str]:
    """Crude identifier extractor from a SQL expression string."""
    import re
    # match bare identifiers (letters/digits/underscore, no leading digit,
    # not quoted) — good enough for the few default_filters in our Caliber
    return set(re.findall(r"\b[a-zA-Z_][a-zA-Z0-9_]*\b", expr))
