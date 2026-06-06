"""Unit test for mock data generator — Sprint 1 Task 1.5.

Pure-Python; no DB needed. Validates schema of generated rows and
that row counts match the spec (4 DWD × 20K = 80K rows for fast unit test;
the spec target is 1M when run at full scale).
"""
from datetime import date

from app.data.generate import (
    PROVINCES,
    gen_user_active,
    gen_order,
    gen_bill,
    gen_churn,
    gen_dim_province,
    gen_dim_product,
    gen_dim_channel,
)


def test_provinces_count_is_31():
    assert len(PROVINCES) == 31


def test_gen_user_active_schema_and_count():
    rows = gen_user_active(n_users=100, n_days=3, start="2026-05-01", seed=42)
    assert len(rows) == 300  # 100 users × 3 days
    row = rows[0]
    assert set(row.keys()) >= {"user_id", "dt", "is_active", "province_code"}
    assert isinstance(row["user_id"], int)
    assert isinstance(row["dt"], str)
    assert isinstance(row["is_active"], bool)
    assert row["province_code"] in PROVINCES


def test_gen_user_active_dates_within_window():
    rows = gen_user_active(n_users=50, n_days=2, start="2026-04-15", seed=7)
    dts = {r["dt"] for r in rows}
    assert dts == {"2026-04-15", "2026-04-16"}


def test_gen_order_schema():
    rows = gen_order(n_rows=10, seed=1)
    assert len(rows) == 10
    row = rows[0]
    assert set(row.keys()) >= {"order_id", "user_id", "dt", "amount", "channel_code", "product_id"}


def test_gen_bill_schema():
    rows = gen_bill(n_rows=10, seed=1)
    assert len(rows) == 10
    row = rows[0]
    assert set(row.keys()) >= {"bill_id", "user_id", "dt", "amount", "bill_type"}


def test_gen_churn_schema():
    rows = gen_churn(n_rows=10, seed=1)
    assert len(rows) == 10
    row = rows[0]
    assert set(row.keys()) >= {"churn_id", "user_id", "dt", "from_operator", "to_operator"}


def test_gen_dim_province_count():
    rows = gen_dim_province()
    assert len(rows) == 31
    assert {r["code"] for r in rows} == set(PROVINCES)


def test_gen_dim_product_count_and_schema():
    rows = gen_dim_product(n=100)
    assert len(rows) == 100
    assert {"product_id", "name", "category"} <= rows[0].keys()


def test_gen_dim_channel_count_and_schema():
    rows = gen_dim_channel(n=20)
    assert len(rows) == 20
    assert {"channel_code", "name", "type"} <= rows[0].keys()


def test_seed_makes_results_deterministic():
    """Same seed → same output (so tests don't flake)."""
    a = gen_user_active(n_users=10, n_days=2, start="2026-05-01", seed=99)
    b = gen_user_active(n_users=10, n_days=2, start="2026-05-01", seed=99)
    assert a == b
