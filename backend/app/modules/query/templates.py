"""SQL templates per intent type. Each template takes a small context dict
and returns a string of Doris SQL.

Dialect: Apache Doris 2.x (MySQL-compatible).
"""
from __future__ import annotations

from datetime import date, timedelta


def _agg_expr(aggregation: str, column: str) -> str:
    """Translate Caliber aggregation tag → SQL aggregation expression.

    Caliber uses COUNT_DISTINCT (sentinel) → SQL is COUNT(DISTINCT col).
    RATIO is handled by the template itself (no inner aggregation).
    """
    if aggregation == "COUNT_DISTINCT":
        return f"COUNT(DISTINCT {column})"
    if aggregation == "COUNT":
        return f"COUNT({column})"
    if aggregation in ("SUM", "AVG", "MIN", "MAX"):
        return f"{aggregation}({column})"
    if aggregation == "RATIO":
        # RATIO needs both numerator and denominator; templates handle it inline.
        return f"-- RATIO requires inline numerator/denominator in template"
    return f"{aggregation}({column})"


def _shift_month_back(start: str, end: str) -> tuple[str, str]:
    """Return (start', end') = (start − 1 month, end − 1 month)."""
    s = date.fromisoformat(start)
    e = date.fromisoformat(end)
    # First day of current month
    cur_first = s.replace(day=1)
    # Last day of previous month
    prev_last = cur_first - timedelta(days=1)
    # First day of previous month
    prev_first = prev_last.replace(day=1)
    return prev_first.isoformat(), prev_last.isoformat()


def _shift_year_back(start: str, end: str) -> tuple[str, str]:
    """Return (start', end') = (start − 1 year, end − 1 year)."""
    s = date.fromisoformat(start)
    e = date.fromisoformat(end)
    return s.replace(year=s.year - 1).isoformat(), e.replace(year=e.year - 1).isoformat()


def render_describe(ctx: dict) -> str:
    """Single-period metric value. SELECT agg FROM t WHERE time window."""
    p = ctx["physical"]
    tw = ctx["time_window"]
    flt = p.default_filter or "1=1"
    agg_sql = _agg_expr(p.aggregation, p.column)
    return (
        f"SELECT {agg_sql} AS {ctx['alias']}\n"
        f"FROM {p.table}\n"
        f"WHERE {p.time_column} BETWEEN '{tw['start']}' AND '{tw['end']}'\n"
        f"  AND {flt}"
    )


def render_compare_mom(ctx: dict) -> str:
    """Current period vs previous period, return growth_rate %."""
    p = ctx["physical"]
    tw = ctx["time_window"]
    flt = p.default_filter or "1=1"
    prev_start, prev_end = _shift_month_back(tw["start"], tw["end"])
    alias = ctx["alias"]
    agg_sql = _agg_expr(p.aggregation, p.column)
    return (
        "WITH current_period AS (\n"
        f"  SELECT {agg_sql} AS v\n"
        f"  FROM {p.table}\n"
        f"  WHERE {p.time_column} BETWEEN '{tw['start']}' AND '{tw['end']}'\n"
        f"    AND {flt}\n"
        "), prev_period AS (\n"
        f"  SELECT {agg_sql} AS v\n"
        f"  FROM {p.table}\n"
        f"  WHERE {p.time_column} BETWEEN '{prev_start}' AND '{prev_end}'\n"
        f"    AND {flt}\n"
        ")\n"
        "SELECT\n"
        "  c.v AS current_value,\n"
        "  p.v AS prev_value,\n"
        "  c.v - p.v AS diff,\n"
        "  ROUND((c.v - p.v) * 100.0 / NULLIF(p.v, 0), 2) AS growth_rate\n"
        f"FROM current_period c, prev_period p"
    )


def render_compare_same_period(ctx: dict) -> str:
    """Current period vs same period last year (YoY). Uses DATE_SUB trick
    so the same metric column can be aliased for both periods."""
    p = ctx["physical"]
    tw = ctx["time_window"]
    flt = p.default_filter or "1=1"
    prev_start, prev_end = _shift_year_back(tw["start"], tw["end"])
    alias = ctx["alias"]
    agg_sql = _agg_expr(p.aggregation, p.column)
    return (
        "WITH current_year AS (\n"
        f"  SELECT {agg_sql} AS v FROM {p.table}\n"
        f"  WHERE {p.time_column} BETWEEN '{tw['start']}' AND '{tw['end']}' AND {flt}\n"
        "), last_year AS (\n"
        f"  SELECT {agg_sql} AS v FROM {p.table}\n"
        f"  WHERE {p.time_column} BETWEEN '{prev_start}' AND '{prev_end}' AND {flt}\n"
        ")\n"
        "SELECT\n"
        "  c.v AS current_value,\n"
        "  l.v AS last_year_value,\n"
        "  c.v - l.v AS diff,\n"
        "  ROUND((c.v - l.v) * 100.0 / NULLIF(l.v, 0), 2) AS yoy_growth_pct\n"
        f"FROM current_year c, last_year l"
    )


def render_rank(ctx: dict) -> str:
    """RANK() OVER (ORDER BY metric DESC) — ranks rows by the metric."""
    p = ctx["physical"]
    tw = ctx["time_window"]
    flt = p.default_filter or "1=1"
    agg_sql = _agg_expr(p.aggregation, p.column)
    return (
        f"SELECT province_code, {agg_sql} AS {ctx['alias']},\n"
        f"  RANK() OVER (ORDER BY {ctx['alias']} DESC) AS rank_pos\n"
        f"FROM {p.table}\n"
        f"WHERE {p.time_column} BETWEEN '{tw['start']}' AND '{tw['end']}' AND {flt}\n"
        "GROUP BY province_code\n"
        "ORDER BY rank_pos"
    )


def render_topn(ctx: dict, n: int = 10) -> str:
    """Top N by metric DESC. Default N=10 (overridable via ctx['topn'])."""
    p = ctx["physical"]
    tw = ctx["time_window"]
    flt = p.default_filter or "1=1"
    agg_sql = _agg_expr(p.aggregation, p.column)
    limit = int(ctx.get("topn", n))
    return (
        f"SELECT province_code, {agg_sql} AS {ctx['alias']}\n"
        f"FROM {p.table}\n"
        f"WHERE {p.time_column} BETWEEN '{tw['start']}' AND '{tw['end']}' AND {flt}\n"
        "GROUP BY province_code\n"
        f"ORDER BY {ctx['alias']} DESC\n"
        f"LIMIT {limit}"
    )
