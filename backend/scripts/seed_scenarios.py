"""Seed 8 fixed scenario categories — Entry3-P0 T005.

Idempotent: ON CONFLICT (name) DO UPDATE. Safe to re-run.

Usage:
    python -m scripts.seed_scenarios
"""
from __future__ import annotations

import asyncio
from typing import Any

from sqlalchemy import text
from sqlalchemy.dialects.postgresql import insert as pg_insert

from app.db.session import engine


# ---------------------------------------------------------------------------
# Canonical 8 categories — telecom domain (spec FR-001 P0 scope)
# ---------------------------------------------------------------------------

CATEGORIES: list[dict[str, Any]] = [
    {
        "name": "收入分析",
        "description": "出账收入、收入结构、收入趋势",
        "sort_order": 0,
        "enabled": True,
    },
    {
        "name": "客户离网分析",
        "description": "主动销户、客服挽留失败、携号转网",
        "sort_order": 1,
        "enabled": True,
    },
    {
        "name": "用户活跃分析",
        "description": "MAU / DoU / 月度活跃用户数 / 日均在线",
        "sort_order": 2,
        "enabled": True,
    },
    {
        "name": "ARPU 分析",
        "description": "用户人均收入、ARPU 趋势、ARPU 异动",
        "sort_order": 3,
        "enabled": True,
    },
    {
        "name": "出账分析",
        "description": "出账金额、出账结构、欠费分析",
        "sort_order": 4,
        "enabled": True,
    },
    {
        "name": "携号转网分析",
        "description": "携入携出、净增、竞品对标",
        "sort_order": 5,
        "enabled": True,
    },
    {
        "name": "增值业务分析",
        "description": "增值业务订购、流量包、彩铃、短信",
        "sort_order": 6,
        "enabled": True,
    },
    {
        "name": "套餐渗透分析",
        "description": "套餐分布、套餐升级、套餐降档",
        "sort_order": 7,
        "enabled": True,
    },
]


# ---------------------------------------------------------------------------
# SQL builder — returns compiled upsert SQL for unit tests + runtime use
# ---------------------------------------------------------------------------

def build_seed_sql() -> str:
    """Build idempotent multi-row UPSERT for 8 categories.

    Returns a single INSERT statement with 8 VALUES tuples + ON CONFLICT.
    Parameters use :name_N / :description_N / :sort_order_N / :enabled_N
    so the same SQL can be bound once per category in ensure_categories().
    """
    values = ",\n    ".join(
        f"(:name_{i}, :description_{i}, :sort_order_{i}, :enabled_{i})"
        for i in range(len(CATEGORIES))
    )
    return (
        "INSERT INTO scenario_categories "
        "(name, description, sort_order, enabled)\n"
        f"    VALUES {values}\n"
        "ON CONFLICT (name) DO UPDATE SET\n"
        "    description = EXCLUDED.description,\n"
        "    sort_order = EXCLUDED.sort_order,\n"
        "    enabled = EXCLUDED.enabled"
    )


def _params_for(cat: dict[str, Any], index: int) -> dict[str, Any]:
    return {
        f"name_{index}": cat["name"],
        f"description_{index}": cat["description"],
        f"sort_order_{index}": cat["sort_order"],
        f"enabled_{index}": cat["enabled"],
    }


class _SeedStatement:
    """Lazy SQL builder — exposes .sql for unit tests without DB connection."""

    @property
    def sql(self) -> str:
        return build_seed_sql()


seed_categories = _SeedStatement()


# ---------------------------------------------------------------------------
# Async runner — connects to DB and applies the seed
# ---------------------------------------------------------------------------

async def ensure_categories() -> int:
    """Upsert all 8 categories. Returns row count affected.

    Safe to call repeatedly (idempotent).
    """
    sql = build_seed_sql()
    async with engine.begin() as conn:
        await conn.execute(
            text(sql),
            [_params_for(cat, i) for i, cat in enumerate(CATEGORIES)],
        )
    return len(CATEGORIES)


async def main() -> None:
    """CLI entry point: python -m scripts.seed_scenarios"""
    n = await ensure_categories()
    print(f"seeded {n} scenario categories")


if __name__ == "__main__":
    asyncio.run(main())
