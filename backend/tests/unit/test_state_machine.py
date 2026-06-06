"""Unit test for Contract state machine — Sprint 3 Task 3.2.

Per spec §4.5:
  DRAFT → REVIEW
  REVIEW → REVISED | LOCKED
  REVISED → REVIEW
  LOCKED → EXECUTED
  EXECUTED (terminal; new executions append, don't transition)

Bounce-back rules (spec §4.7):
  SQL syntax error → REVIEW
  Sample < threshold → REVIEW
  Lock-time hash mismatch → reject
"""
import pytest

from app.models.contract import Contract, ContractStatus, RevisionLog
from app.modules.contract.state_machine import (
    ContractStateMachine, InvalidTransition, HashMismatch,
)


def _mk_contract(status: ContractStatus = ContractStatus.DRAFT) -> Contract:
    return Contract(status=status, industry="telecom", payload={"cards": []})


# ============================================================================
# Happy path transitions
# ============================================================================

def test_draft_to_review():
    sm = ContractStateMachine()
    c = _mk_contract(ContractStatus.DRAFT)
    sm.transition(c, to=ContractStatus.REVIEW, by_user="zhang", note="initial parse")
    assert c.status == ContractStatus.REVIEW
    assert c.revisions[-1].from_status == ContractStatus.DRAFT
    assert c.revisions[-1].to_status == ContractStatus.REVIEW
    assert c.revisions[-1].by_user == "zhang"


def test_review_to_locked():
    sm = ContractStateMachine()
    c = _mk_contract(ContractStatus.REVIEW)
    c.payload["hash"] = "abc123"
    sm.lock(c, by_user="zhang", signature="abc123")
    assert c.status == ContractStatus.LOCKED
    assert c.locked_at is not None
    assert c.locked_signature == "abc123"


def test_locked_to_executed():
    sm = ContractStateMachine()
    c = _mk_contract(ContractStatus.LOCKED)
    c.locked_signature = "abc123"
    sm.mark_executed(c, by_user="zhang")
    assert c.status == ContractStatus.EXECUTED


def test_review_to_revised():
    sm = ContractStateMachine()
    c = _mk_contract(ContractStatus.REVIEW)
    sm.transition(c, to=ContractStatus.REVISED, by_user="zhang", note="needs edit")
    assert c.status == ContractStatus.REVISED


def test_revised_to_review():
    sm = ContractStateMachine()
    c = _mk_contract(ContractStatus.REVISED)
    sm.transition(c, to=ContractStatus.REVIEW, by_user="zhang", note="re-submitted")
    assert c.status == ContractStatus.REVIEW


# ============================================================================
# Invalid transitions
# ============================================================================

def test_cannot_lock_from_draft():
    sm = ContractStateMachine()
    c = _mk_contract(ContractStatus.DRAFT)
    with pytest.raises(InvalidTransition):
        sm.lock(c, by_user="zhang", signature="x")


def test_cannot_skip_review_to_executed():
    sm = ContractStateMachine()
    c = _mk_contract(ContractStatus.REVIEW)
    with pytest.raises(InvalidTransition):
        sm.mark_executed(c, by_user="zhang")


def test_cannot_lock_with_wrong_signature():
    sm = ContractStateMachine()
    c = _mk_contract(ContractStatus.REVIEW)
    c.payload["hash"] = "expected_hash"
    with pytest.raises(HashMismatch):
        sm.lock(c, by_user="zhang", signature="different_hash")


def test_cannot_transition_to_unknown_state():
    sm = ContractStateMachine()
    c = _mk_contract(ContractStatus.DRAFT)
    with pytest.raises(InvalidTransition):
        sm.transition(c, to=ContractStatus.EXECUTED, by_user="zhang", note="skip")


# ============================================================================
# Bounce-back (spec §4.7)
# ============================================================================

def test_bounce_back_from_executed_to_review():
    """When query execution fails (e.g. SQL syntax error), bounce back to REVIEW.

    Spec §4.7: 'SQL 语法错 → REVIEW (附错误明细)'."""
    sm = ContractStateMachine()
    c = _mk_contract(ContractStatus.EXECUTED)
    sm.bounce_back(c, to=ContractStatus.REVIEW, by_user="system",
                   reason="SQL syntax error at line 5")
    assert c.status == ContractStatus.REVIEW
    assert "SQL syntax error" in c.revisions[-1].note


def test_bounce_back_from_locked_to_review_for_low_sample():
    """Spec §4.7: '样本量 < 阈值 → REVIEW'"""
    sm = ContractStateMachine()
    c = _mk_contract(ContractStatus.LOCKED)
    c.locked_signature = "x"
    sm.bounce_back(c, to=ContractStatus.REVIEW, by_user="system",
                   reason="sample 23 rows < threshold 1000")
    assert c.status == ContractStatus.REVIEW


# ============================================================================
# Versioning
# ============================================================================

def test_each_transition_appends_revision():
    sm = ContractStateMachine()
    c = _mk_contract(ContractStatus.DRAFT)
    sm.transition(c, to=ContractStatus.REVIEW, by_user="a", note="1")
    sm.transition(c, to=ContractStatus.REVISED, by_user="b", note="2")
    sm.transition(c, to=ContractStatus.REVIEW, by_user="c", note="3")
    assert len(c.revisions) == 3
    assert [r.by_user for r in c.revisions] == ["a", "b", "c"]
    assert [r.note for r in c.revisions] == ["1", "2", "3"]


def test_initial_draft_has_no_revisions():
    c = _mk_contract(ContractStatus.DRAFT)
    assert c.revisions == []


# ============================================================================
# Allowed transitions map
# ============================================================================

def test_allowed_transitions_from_each_state():
    sm = ContractStateMachine()
    # Forward transitions (user-driven)
    assert sm.allowed_from(ContractStatus.DRAFT) == {ContractStatus.REVIEW}
    assert ContractStatus.LOCKED in sm.allowed_from(ContractStatus.REVIEW)
    assert ContractStatus.EXECUTED in sm.allowed_from(ContractStatus.LOCKED)
    # EXECUTED is terminal for forward transitions; bounce-back uses
    # the separate bounce_back() method (system-driven, not in allowed_from)
    assert sm.allowed_from(ContractStatus.EXECUTED) == frozenset()
    assert sm.bounce_back_targets() == {
        ContractStatus.EXECUTED: {ContractStatus.REVIEW},
        ContractStatus.LOCKED: {ContractStatus.REVIEW},
    }
