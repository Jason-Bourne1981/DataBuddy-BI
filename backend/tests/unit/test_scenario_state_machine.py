"""Unit tests for ScenarioStateMachine — Entry3-P0 T007.

Per data-model.md L197-216 (6-state machine + 3.25 bounce-back rule).
"""
from __future__ import annotations

from types import SimpleNamespace
from typing import Any

import pytest

from app.models.scenario import ScenarioStatus
from app.modules.scenario.state_machine import (
    InvalidTransition,
    ScenarioStateMachine,
)


def _make_template(status: str = "DRAFT") -> SimpleNamespace:
    """Lightweight template object exposing .status / .revisions / .last_error.

    State machine uses attribute access (per contract state_machine.py convention).
    """
    return SimpleNamespace(status=status, revisions=[], last_error=None)


# ============================================================================
# Happy-path transitions (data-model.md L207-216)
# ============================================================================

class TestForwardTransitions:
    def test_t1_draft_to_binding_pending(self) -> None:
        sm = ScenarioStateMachine()
        t = _make_template("DRAFT")
        sm.transition(t, to=ScenarioStatus.SEMANTIC_BINDING_PENDING, by_user="zhang", note="slots done")
        assert t.status == ScenarioStatus.SEMANTIC_BINDING_PENDING
        assert len(t.revisions) == 1
        rev = t.revisions[0]
        assert rev["from_status"] == "DRAFT"
        assert rev["to_status"] == "SEMANTIC_BINDING_PENDING"
        assert rev["by_user"] == "zhang"
        assert rev["note"] == "slots done"
        assert rev["trigger"] == "user"

    def test_t2_binding_pending_to_confirmed(self) -> None:
        sm = ScenarioStateMachine()
        t = _make_template("SEMANTIC_BINDING_PENDING")
        sm.transition(t, to=ScenarioStatus.BINDING_CONFIRMED, by_user="zhang")
        assert t.status == ScenarioStatus.BINDING_CONFIRMED

    def test_t3_confirmed_to_preview_ready(self) -> None:
        sm = ScenarioStateMachine()
        t = _make_template("BINDING_CONFIRMED")
        sm.transition(t, to=ScenarioStatus.PREVIEW_READY, by_user="system", note="preview ok")
        assert t.status == ScenarioStatus.PREVIEW_READY

    def test_t4_confirmed_to_preview_failed(self) -> None:
        sm = ScenarioStateMachine()
        t = _make_template("BINDING_CONFIRMED")
        sm.transition(t, to=ScenarioStatus.PREVIEW_FAILED, by_user="system", note="Doris error")
        assert t.status == ScenarioStatus.PREVIEW_FAILED

    def test_t5_preview_failed_back_to_confirmed(self) -> None:
        """User re-edits bindings after a failed preview."""
        sm = ScenarioStateMachine()
        t = _make_template("PREVIEW_FAILED")
        sm.transition(t, to=ScenarioStatus.BINDING_CONFIRMED, by_user="zhang", note="rebind")
        assert t.status == ScenarioStatus.BINDING_CONFIRMED

    def test_t6_preview_ready_to_archived(self) -> None:
        sm = ScenarioStateMachine()
        t = _make_template("PREVIEW_READY")
        sm.transition(t, to=ScenarioStatus.ARCHIVED, by_user="zhang")
        assert t.status == ScenarioStatus.ARCHIVED

    def test_t7_preview_failed_to_archived(self) -> None:
        sm = ScenarioStateMachine()
        t = _make_template("PREVIEW_FAILED")
        sm.transition(t, to=ScenarioStatus.ARCHIVED, by_user="zhang")
        assert t.status == ScenarioStatus.ARCHIVED


# ============================================================================
# Illegal transitions — must reject, not silently fix
# ============================================================================

class TestIllegalTransitions:
    def test_draft_cannot_jump_to_preview_ready(self) -> None:
        sm = ScenarioStateMachine()
        t = _make_template("DRAFT")
        with pytest.raises(InvalidTransition):
            sm.transition(t, to=ScenarioStatus.PREVIEW_READY, by_user="zhang")

    def test_archived_is_terminal(self) -> None:
        sm = ScenarioStateMachine()
        t = _make_template("ARCHIVED")
        with pytest.raises(InvalidTransition):
            sm.transition(t, to=ScenarioStatus.DRAFT, by_user="zhang")

    def test_binding_pending_cannot_jump_to_preview(self) -> None:
        sm = ScenarioStateMachine()
        t = _make_template("SEMANTIC_BINDING_PENDING")
        with pytest.raises(InvalidTransition):
            sm.transition(t, to=ScenarioStatus.PREVIEW_READY, by_user="zhang")

    def test_self_loop_rejected(self) -> None:
        sm = ScenarioStateMachine()
        t = _make_template("DRAFT")
        with pytest.raises(InvalidTransition):
            sm.transition(t, to=ScenarioStatus.DRAFT, by_user="zhang")


# ============================================================================
# 3.25 bounce-back — system-driven rollback on error
# ============================================================================

class TestBounceBack:
    def test_bounce_back_to_binding_pending_from_preview_failed(self) -> None:
        """3.25: error path goes back to SEMANTIC_BINDING_PENDING (not silently fix)."""
        sm = ScenarioStateMachine()
        t = _make_template("PREVIEW_FAILED")
        sm.bounce_back(t, error="SQL syntax error", by_user="system")
        assert t.status == ScenarioStatus.SEMANTIC_BINDING_PENDING
        assert t.last_error == "SQL syntax error"
        # Should still log the transition in revisions
        last_rev = t.revisions[-1]
        assert last_rev["trigger"] == "system"
        assert last_rev["note"] == "SQL syntax error"

    def test_bounce_back_from_preview_ready(self) -> None:
        sm = ScenarioStateMachine()
        t = _make_template("PREVIEW_READY")
        sm.bounce_back(t, error="downstream Doris connection lost", by_user="system")
        assert t.status == ScenarioStatus.SEMANTIC_BINDING_PENDING
        assert "Doris" in t.last_error

    def test_bounce_back_from_archived_rejected(self) -> None:
        """Terminal state: cannot bounce back."""
        sm = ScenarioStateMachine()
        t = _make_template("ARCHIVED")
        with pytest.raises(InvalidTransition):
            sm.bounce_back(t, error="oops", by_user="system")


# ============================================================================
# Revision log integrity
# ============================================================================

class TestRevisionLog:
    def test_revisions_have_timestamps(self) -> None:
        sm = ScenarioStateMachine()
        t = _make_template("DRAFT")
        sm.transition(t, to=ScenarioStatus.SEMANTIC_BINDING_PENDING, by_user="zhang")
        assert "at" in t.revisions[0]
        assert t.revisions[0]["at"] is not None

    def test_revisions_append_in_order(self) -> None:
        sm = ScenarioStateMachine()
        t = _make_template("DRAFT")
        sm.transition(t, to=ScenarioStatus.SEMANTIC_BINDING_PENDING, by_user="z")
        sm.transition(t, to=ScenarioStatus.BINDING_CONFIRMED, by_user="z")
        sm.transition(t, to=ScenarioStatus.PREVIEW_READY, by_user="system")
        assert len(t.revisions) == 3
        # Verify chain
        states = [r["to_status"] for r in t.revisions]
        assert states == ["SEMANTIC_BINDING_PENDING", "BINDING_CONFIRMED", "PREVIEW_READY"]


# ============================================================================
# allowed_from API
# ============================================================================

class TestAllowedFromAPI:
    def test_draft_allowed_targets(self) -> None:
        sm = ScenarioStateMachine()
        allowed = sm.allowed_from(ScenarioStatus.DRAFT)
        assert ScenarioStatus.SEMANTIC_BINDING_PENDING in allowed

    def test_archived_allowed_targets_empty(self) -> None:
        sm = ScenarioStateMachine()
        allowed = sm.allowed_from(ScenarioStatus.ARCHIVED)
        assert allowed == frozenset()
