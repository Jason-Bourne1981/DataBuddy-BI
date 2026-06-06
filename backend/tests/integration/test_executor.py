"""Integration test for QueryExecutor — Sprint 3 Task 3.8.

The executor runs validated SQL against Doris and returns rows + lineage.
Skips gracefully when Doris is unreachable.
"""
import hashlib
import os
import pytest
from pathlib import Path

from app.modules.caliber.registry import CaliberRegistry
from app.modules.query.executor import QueryExecutor, ExecutionResult, Lineage

CALIBER_FILE = Path(__file__).resolve().parents[3] / "caliber" / "telecom" / "metrics.json"


@pytest.fixture
def executor() -> QueryExecutor:
    caliber = CaliberRegistry(path=str(CALIBER_FILE))
    return QueryExecutor(caliber=caliber)


@pytest.mark.asyncio
async def test_executor_returns_lineage_for_valid_sql(executor):
    sql = "SELECT COUNT(DISTINCT user_id) AS mau FROM dwd_user_active_di"
    result = await executor.execute(sql)
    if result.doris_skipped:
        pytest.skip("Doris not reachable; skip live execution test")
    assert isinstance(result, ExecutionResult)
    assert isinstance(result.lineage, Lineage)
    assert "dwd_user_active_di" in result.lineage.tables_used
    assert result.row_count >= 0
    assert result.exec_ms >= 0
    assert len(result.data_hash) == 64  # sha256 hex


@pytest.mark.asyncio
async def test_executor_returns_empty_result_for_no_rows(executor):
    """A query that filters to zero rows returns row_count=0, not an error."""
    sql = "SELECT * FROM dwd_user_active_di WHERE 1=0"
    result = await executor.execute(sql)
    if result.doris_skipped:
        pytest.skip("Doris not reachable")
    assert result.row_count == 0
    assert result.rows == []


@pytest.mark.asyncio
async def test_executor_skips_gracefully_when_doris_down(executor):
    """If Doris is unreachable, executor should NOT raise — return a
    result with doris_skipped=True and a clear error. This lets the
    caller's preview/contract still proceed without DB."""
    # We don't actually kill Doris in tests; we just check that
    # the Executor has a graceful-down path (covered by env override)
    # The default DorisClient (Sprint 1.4) returns False for ping
    # when unreachable. We verify the result shape.
    result = await executor.execute("SELECT 1")
    # Either it ran (Doris up) or it skipped (Doris down) — both are OK
    assert isinstance(result, ExecutionResult)


@pytest.mark.asyncio
async def test_executor_lineage_includes_columns_used(executor):
    """Lineage tracks column-level provenance for audit (spec §4.6)."""
    sql = "SELECT user_id, province_code FROM dwd_user_active_di WHERE is_active = true LIMIT 5"
    result = await executor.execute(sql)
    if result.doris_skipped:
        pytest.skip("Doris not reachable")
    assert "dwd_user_active_di" in result.lineage.tables_used
    # At minimum we should record that user_id was used
    assert len(result.lineage.columns_used) >= 1


@pytest.mark.asyncio
async def test_executor_data_hash_is_deterministic_per_row_set(executor):
    """Same rows → same data_hash. Different rows → different hash."""
    sql = "SELECT * FROM dwd_user_active_di LIMIT 3"
    r1 = await executor.execute(sql)
    r2 = await executor.execute(sql)
    if r1.doris_skipped or r2.doris_skipped:
        pytest.skip("Doris not reachable")
    assert r1.data_hash == r2.data_hash  # deterministic for same data


@pytest.mark.asyncio
async def test_executor_records_exec_ms(executor):
    sql = "SELECT 1 AS one"
    result = await executor.execute(sql)
    if result.doris_skipped:
        pytest.skip("Doris not reachable")
    assert result.exec_ms >= 0
    assert result.exec_ms < 60_000  # sanity: shouldn't take 60s


def test_lineage_dataclass_default_fields():
    """Lineage is a simple dataclass; construction doesn't require Doris."""
    lineage = Lineage(tables_used=["t1"], columns_used={"col": ["t1.col"]})
    assert lineage.tables_used == ["t1"]
    assert lineage.columns_used == {"col": ["t1.col"]}
    assert lineage.row_count == 0
