"""QueryExecutor — runs validated SQL against Doris + records lineage.

Sprint 3 Task 3.8.

Strategy:
  - Try Doris ping (Sprint 1.4 client)
  - If down: return ExecutionResult with doris_skipped=True and an
    explanatory error (so callers can still produce a preview without
    live data — they'd show the SQL + lineage + a "Doris unreachable"
    banner)
  - If up: run SQL, capture row_count + exec_ms + data_hash
  - Lineage pulled from the SQL AST (tables + columns used) — same logic
    as SQLValidator, so the audit trail is consistent
"""
from __future__ import annotations

import hashlib
import json
import logging
import time
from dataclasses import dataclass, field
from typing import Any

import sqlglot
from sqlglot import exp

from app.doris.client import DorisClient
from app.modules.caliber.registry import CaliberRegistry

log = logging.getLogger(__name__)


@dataclass
class Lineage:
    """Audit trail for what tables/columns the query touched."""
    tables_used: list[str] = field(default_factory=list)
    columns_used: dict[str, list[str]] = field(default_factory=dict)
    row_count: int = 0
    data_hash: str = ""


@dataclass
class ExecutionResult:
    """Output of QueryExecutor.execute() — never raises on Doris-down."""
    sql: str
    lineage: Lineage
    rows: list[dict] = field(default_factory=list)
    row_count: int = 0
    column_meta: list[dict] = field(default_factory=list)
    exec_ms: int = 0
    data_hash: str = ""
    error: str | None = None
    doris_skipped: bool = False


class QueryExecutor:
    """Async query executor. All errors are caught + returned, never raised."""

    def __init__(self, caliber: CaliberRegistry, doris: DorisClient | None = None) -> None:
        self._caliber = caliber
        self._doris = doris or DorisClient()
        self._known_tables: set[str] = set()
        # Build a quick lookup: table -> known columns
        self._columns: dict[str, set[str]] = {}
        for entry in caliber.all_entries():
            self._known_tables.add(entry.physical.table)
            self._columns.setdefault(entry.physical.table, set()).add(entry.physical.column)
            if entry.physical.time_column:
                self._columns[entry.physical.table].add(entry.physical.time_column)

    async def execute(self, sql: str) -> ExecutionResult:
        """Execute the SQL. Returns an ExecutionResult; never raises on
        Doris-down (set doris_skipped=True + error string)."""
        lineage = self._extract_lineage(sql)
        result = ExecutionResult(sql=sql, lineage=lineage)

        # 1) Check Doris reachability
        try:
            up = await self._doris.ping()
        except Exception as e:
            up = False
            result.error = f"ping error: {type(e).__name__}: {e}"
        if not up:
            result.doris_skipped = True
            result.error = result.error or "Doris unreachable"
            return result

        # 2) Execute
        t0 = time.perf_counter()
        try:
            raw_rows = await self._doris.execute(sql)
        except Exception as e:
            result.error = f"execute error: {type(e).__name__}: {e}"
            result.exec_ms = int((time.perf_counter() - t0) * 1000)
            return result
        t1 = time.perf_counter()
        result.exec_ms = int((t1 - t0) * 1000)

        # 3) aiomysql returns list[tuple]; convert to list[dict]
        if raw_rows:
            # We don't have column names from aiomysql.execute (it doesn't
            # populate cursor.description for non-SELECT). For v0.1, use
            # the column_meta inferred from the SELECT clause in the SQL.
            col_names = self._extract_select_columns(sql)
            result.column_meta = [{"name": n} for n in col_names]
            result.rows = [
                dict(zip(col_names, row)) for row in raw_rows
            ]
        result.row_count = len(result.rows)
        result.lineage.row_count = result.row_count
        result.lineage.data_hash = self._hash_rows(result.rows)
        result.data_hash = result.lineage.data_hash
        return result

    # ------------------------------------------------------------------
    # Internals
    # ------------------------------------------------------------------

    def _extract_lineage(self, sql: str) -> Lineage:
        """Parse the SQL and pull out tables/columns for the audit trail."""
        lineage = Lineage()
        try:
            tree = sqlglot.parse_one(sql, dialect="mysql")
        except Exception:
            return lineage

        tables: list[str] = []
        for table in tree.find_all(exp.Table):
            if table.name:
                tables.append(table.name)
        lineage.tables_used = sorted(set(tables))

        # For each known table, list columns actually selected
        for table_name in lineage.tables_used:
            cols: list[str] = []
            for col in tree.find_all(exp.Column):
                col_name = col.name
                col_table = col.table or ""
                if col_name == "*":
                    cols.append("*")
                    continue
                if col_table == table_name or (not col_table and len(tables) == 1):
                    cols.append(col_name)
            if cols:
                lineage.columns_used[table_name] = sorted(set(cols))
        return lineage

    def _extract_select_columns(self, sql: str) -> list[str]:
        """Best-effort: list column names from the SELECT clause.
        Returns ['*'] if wildcard, or the alias list."""
        try:
            tree = sqlglot.parse_one(sql, dialect="mysql")
        except Exception:
            return []
        select = tree.args.get("expressions") or []
        names: list[str] = []
        for expr in select:
            if isinstance(expr, exp.Star):
                names.append("*")
            elif isinstance(expr, exp.Alias):
                names.append(expr.alias)
            elif isinstance(expr, exp.Column):
                names.append(expr.name)
            else:
                # function or literal — use SQL text
                names.append(expr.sql())
        return names

    def _hash_rows(self, rows: list[dict]) -> str:
        if not rows:
            return hashlib.sha256(b"[]").hexdigest()
        # Sort keys for determinism
        canonical = json.dumps(rows, sort_keys=True, ensure_ascii=False, default=str)
        return hashlib.sha256(canonical.encode("utf-8")).hexdigest()
