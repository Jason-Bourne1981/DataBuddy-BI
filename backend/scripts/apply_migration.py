"""Apply SQL migration files to the configured Postgres.

Usage:
    DATABASE_URL=postgresql://... python -m scripts.apply_migration app/db/migrations/001_init.sql
"""
import asyncio
import sys
from pathlib import Path

from sqlalchemy import text

from app.db.session import engine


def split_sql(sql: str) -> list[str]:
    """Split a multi-statement SQL file on `;` (skips `--` comment lines first).

    Naive but works for our migrations: no string literals containing `;`,
    no PL/pgSQL function bodies, no `BEGIN...END;` blocks.
    """
    # strip line comments first
    cleaned_lines: list[str] = []
    for line in sql.splitlines():
        stripped = line.lstrip()
        if stripped.startswith("--"):
            continue  # drop comment lines entirely
        cleaned_lines.append(line)
    cleaned = "\n".join(cleaned_lines)
    # now split on `;`
    out: list[str] = []
    for chunk in cleaned.split(";"):
        stmt = chunk.strip()
        if stmt:
            out.append(stmt)
    return out


async def apply(path: str) -> None:
    sql = Path(path).read_text(encoding="utf-8")
    statements = split_sql(sql)
    print(f"applying {len(statements)} statements from {path}")
    async with engine.begin() as conn:
        for i, stmt in enumerate(statements, 1):
            await conn.execute(text(stmt))
            first_line = stmt.splitlines()[0][:60]
            print(f"  [{i}/{len(statements)}] {first_line}")
    print("done.")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        print("usage: python -m scripts.apply_migration <path.sql>", file=sys.stderr)
        sys.exit(2)
    asyncio.run(apply(sys.argv[1]))
