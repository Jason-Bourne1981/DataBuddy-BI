"""CLI: generate mock data and write to local JSONL files (one per table).

Usage:
    python -m scripts.generate_data --out data/fixtures/ --scale 1.0

Output:
    data/fixtures/dwd_user_active_di.jsonl
    data/fixtures/dwd_order_di.jsonl
    ...
    data/fixtures/dim_province.jsonl
    ...

Each line is one JSON object. Doris can stream these via stream load
or you can do a bulk INSERT with aiomysql.executemany.

Sprint 1 Task 1.5.
"""
import argparse
import json
import sys
from pathlib import Path

from app.data.generate import all_tables


def main() -> int:
    p = argparse.ArgumentParser(description="Generate DataBuddy-BI mock data")
    p.add_argument("--out", default="data/fixtures/", help="output directory")
    p.add_argument("--scale", type=float, default=1.0, help="row scale (1.0 ≈ 1M rows)")
    p.add_argument("--tables", nargs="*", default=None, help="subset of tables (default: all)")
    args = p.parse_args()

    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)

    tables = all_tables(scale=args.scale)
    if args.tables:
        tables = {k: v for k, v in tables.items() if k in args.tables}

    total = 0
    for name, rows in tables.items():
        path = out / f"{name}.jsonl"
        with path.open("w", encoding="utf-8") as f:
            for r in rows:
                f.write(json.dumps(r, ensure_ascii=False) + "\n")
        n = len(rows)
        total += n
        print(f"  {name:24s}  {n:>10,d} rows  →  {path}")
    print(f"\ntotal: {total:,d} rows across {len(tables)} tables")
    return 0


if __name__ == "__main__":
    sys.exit(main())
