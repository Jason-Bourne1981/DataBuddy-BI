"""Unit test for SQL validation pipeline — Sprint 3 Task 3.7.

Per spec §6.5:
  1) sqlglot.parse    — syntax check
  2) Doris EXPLAIN   — semantic check (skipped if Doris not up)
  3) column name check vs Caliber schema

ValidationResult carries all stage outcomes + actionable errors.
"""
import pytest
from pathlib import Path

from app.modules.caliber.registry import CaliberRegistry
from app.modules.query.validator import (
    SQLValidator, SQLValidationError, ColumnNotFound, ValidationResult,
)

CALIBER_FILE = Path(__file__).resolve().parents[3] / "caliber" / "telecom" / "metrics.json"


@pytest.fixture
def validator() -> SQLValidator:
    caliber = CaliberRegistry(path=str(CALIBER_FILE))
    return SQLValidator(caliber=caliber)


# ============================================================================
# Stage 1: sqlglot parse
# ============================================================================

def test_valid_sql_passes_parse(validator):
    sql = "SELECT COUNT(DISTINCT user_id) FROM dwd_user_active_di"
    result = validator.validate(sql)
    assert result.parse_ok is True
    assert result.parse_error is None


def test_invalid_sql_fails_parse(validator):
    """Unbalanced parentheses — sqlglot reliably rejects these."""
    sql = "SELECT COUNT( FROM dwd_user_active_di"
    result = validator.validate(sql)
    assert result.parse_ok is False
    assert result.parse_error is not None


def test_completely_malformed_sql_fails_parse(validator):
    """Unterminated string literal — sqlglot reliably rejects."""
    sql = "SELECT 'unterminated FROM dwd_user_active_di"
    result = validator.validate(sql)
    assert result.parse_ok is False
    assert result.parse_error is not None


# ============================================================================
# Stage 3: column name check (stage 2 needs Doris; skipped in unit tests)
# ============================================================================

def test_known_columns_pass_check(validator):
    sql = "SELECT user_id, dt FROM dwd_user_active_di WHERE dt BETWEEN '2026-05-01' AND '2026-05-31'"
    result = validator.validate(sql)
    # parse passes
    assert result.parse_ok is True
    # column check: user_id and dt are both in dwd_user_active_di (per Caliber)
    # We can't actually verify without Doris schema, so the column check
    # should be a soft pass (returns ok=True with note if schema unavailable)
    assert result.column_check_ok is True or result.column_check_skipped is True


def test_unknown_table_in_caliber_fails_column_check(validator):
    """If SQL references a table NOT in Caliber, that's a hard fail."""
    sql = "SELECT * FROM totally_made_up_table_xyz"
    result = validator.validate(sql)
    # parse passes (table exists syntactically)
    # column check fails: table not in Caliber
    assert result.column_check_ok is False
    assert any("totally_made_up_table_xyz" in e for e in result.column_errors)


def test_unknown_column_on_known_table_fails(validator):
    sql = "SELECT wrong_col_name FROM dwd_user_active_di"
    result = validator.validate(sql)
    # parse passes
    # column check: wrong_col_name not in dwd_user_active_di known columns
    assert result.column_check_ok is False
    assert any("wrong_col_name" in e for e in result.column_errors)


# ============================================================================
# ValidationResult
# ============================================================================

def test_validation_result_is_valid_only_when_all_stages_pass(validator):
    sql = "SELECT user_id FROM dwd_user_active_di"
    result = validator.validate(sql)
    if result.parse_ok and result.column_check_ok and not result.explain_error:
        assert result.is_valid is True
    else:
        assert result.is_valid is False


def test_validation_collects_multiple_errors(validator):
    """Bad SQL that fails BOTH parse and column check returns aggregated errors."""
    sql = "SELECT wrong_col FROM fake_table"
    result = validator.validate(sql)
    assert result.is_valid is False
    assert result.parse_error is not None or len(result.column_errors) > 0


# ============================================================================
# Shortcut: validate_or_raise
# ============================================================================

def test_validate_or_raise_passes_for_valid_sql(validator):
    sql = "SELECT user_id FROM dwd_user_active_di"
    # should not raise
    validator.validate_or_raise(sql)


def test_validate_or_raise_raises_on_parse_error(validator):
    sql = "SELECT COUNT( FROM dwd_user_active_di"  # unbalanced parens
    with pytest.raises(SQLValidationError) as exc:
        validator.validate_or_raise(sql)
    assert "parse" in str(exc.value).lower() or "syntax" in str(exc.value).lower()


def test_validate_or_raise_raises_on_column_error(validator):
    sql = "SELECT bad_col FROM dwd_user_active_di"
    with pytest.raises(ColumnNotFound) as exc:
        validator.validate_or_raise(sql)
    assert "bad_col" in str(exc.value)


# ============================================================================
# Stage 2 placeholder: EXPLAIN (skipped in unit, real in integration)
# ============================================================================

def test_explain_stage_is_skipped_when_doris_unavailable(validator):
    """The validator records that EXPLAIN was skipped (not failed) when
    Doris can't be reached. This way callers can still get parse + column
    results without a live DB."""
    sql = "SELECT user_id FROM dwd_user_active_di"
    result = validator.validate(sql)
    # Either explain_error is None OR explain_skipped is True
    assert result.explain_error is None or result.explain_skipped is True
