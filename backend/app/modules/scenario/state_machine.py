"""ScenarioStateMachine — 6-state machine for scenario templates (Entry3-P0 T007).

Per data-model.md L197-216:

  Allowed forward transitions:
    DRAFT                  → SEMANTIC_BINDING_PENDING    (T1)
    SEMANTIC_BINDING_PENDING → BINDING_CONFIRMED         (T2)
    BINDING_CONFIRMED      → PREVIEW_READY               (T3)
    BINDING_CONFIRMED      → PREVIEW_FAILED              (T4)
    PREVIEW_FAILED         → BINDING_CONFIRMED           (T5, re-edit)
    PREVIEW_READY          → ARCHIVED                    (T6)
    PREVIEW_FAILED         → ARCHIVED                    (T7)

  Bounce-back (system-driven, 3.25 rule):
    any non-terminal state → SEMANTIC_BINDING_PENDING  (on error)

  Terminal: ARCHIVED

The state machine operates on any object that exposes:
- status: a ScenarioStatus value (str)
- revisions: list (the machine appends a dict per transition)
- last_error: optional[str] (the machine sets this on bounce_back)
"""
from __future__ import annotations

from datetime import datetime
from typing import Any, Protocol

from app.models.scenario import ScenarioStatus


class InvalidTransition(ValueError):
    """Raised when a transition is not allowed by the state graph."""


class _TemplateProtocol(Protocol):
    """Duck-typed interface — state machine doesn't bind to Pydantic class."""
    status: str
    revisions: list
    last_error: str | None


# Forward allowed transitions (data-model.md L207-216)
_ALLOWED: dict[ScenarioStatus, frozenset[ScenarioStatus]] = {
    ScenarioStatus.DRAFT: frozenset({
        ScenarioStatus.SEMANTIC_BINDING_PENDING,
    }),
    ScenarioStatus.SEMANTIC_BINDING_PENDING: frozenset({
        ScenarioStatus.BINDING_CONFIRMED,
    }),
    ScenarioStatus.BINDING_CONFIRMED: frozenset({
        ScenarioStatus.PREVIEW_READY,
        ScenarioStatus.PREVIEW_FAILED,
    }),
    ScenarioStatus.PREVIEW_READY: frozenset({
        ScenarioStatus.ARCHIVED,
    }),
    ScenarioStatus.PREVIEW_FAILED: frozenset({
        ScenarioStatus.BINDING_CONFIRMED,  # re-edit
        ScenarioStatus.ARCHIVED,
    }),
    ScenarioStatus.ARCHIVED: frozenset(),  # terminal
}

# Bounce-back target: always SEMANTIC_BINDING_PENDING (3.25 rule)
# Allowed from any non-terminal state.
_BOUNCE_BACK_ALLOWED_FROM: frozenset[ScenarioStatus] = frozenset({
    ScenarioStatus.DRAFT,
    ScenarioStatus.SEMANTIC_BINDING_PENDING,
    ScenarioStatus.BINDING_CONFIRMED,
    ScenarioStatus.PREVIEW_READY,
    ScenarioStatus.PREVIEW_FAILED,
})
_BOUNCE_BACK_TARGET: ScenarioStatus = ScenarioStatus.SEMANTIC_BINDING_PENDING


class ScenarioStateMachine:
    """6-state machine with revision log + 3.25 bounce-back."""

    def allowed_from(self, state: ScenarioStatus) -> frozenset[ScenarioStatus]:
        return _ALLOWED.get(state, frozenset())

    def bounce_back_targets(self) -> dict[ScenarioStatus, ScenarioStatus]:
        """System-driven rollback targets (separate from forward allowed_from)."""
        return {
            s: _BOUNCE_BACK_TARGET
            for s in _BOUNCE_BACK_ALLOWED_FROM
        }

    # ------------------------------------------------------------------
    # Forward transition (user-driven)
    # ------------------------------------------------------------------
    def transition(
        self,
        template: _TemplateProtocol,
        *,
        to: ScenarioStatus,
        by_user: str,
        note: str = "",
    ) -> None:
        """Move template to `to` state. Raises InvalidTransition if not allowed."""
        current = self._resolve_status(template.status)
        if to not in self.allowed_from(current):
            allowed = sorted(s.value for s in self.allowed_from(current))
            raise InvalidTransition(
                f"cannot transition {current.value} → {to.value}; "
                f"allowed from {current.value}: {allowed}"
            )
        self._record(template, from_state=current, to_state=to,
                     by_user=by_user, note=note, trigger="user")
        template.status = to.value

    # ------------------------------------------------------------------
    # Bounce-back (system-driven, 3.25)
    # ------------------------------------------------------------------
    def bounce_back(
        self,
        template: _TemplateProtocol,
        *,
        error: str,
        by_user: str = "system",
    ) -> None:
        """Roll template back to SEMANTIC_BINDING_PENDING on error.

        Records the error on the template and appends a system-driven revision.
        Rejects if the template is already in a terminal state.
        """
        current = self._resolve_status(template.status)
        if current not in _BOUNCE_BACK_ALLOWED_FROM:
            raise InvalidTransition(
                f"cannot bounce_back from terminal state {current.value}"
            )
        self._record(template, from_state=current, to_state=_BOUNCE_BACK_TARGET,
                     by_user=by_user, note=error, trigger="system")
        template.status = _BOUNCE_BACK_TARGET.value
        template.last_error = error

    # ------------------------------------------------------------------
    # Internals
    # ------------------------------------------------------------------
    def _resolve_status(self, value: Any) -> ScenarioStatus:
        """Accept both enum and string for flexibility."""
        if isinstance(value, ScenarioStatus):
            return value
        return ScenarioStatus(value)

    def _record(
        self,
        template: _TemplateProtocol,
        *,
        from_state: ScenarioStatus,
        to_state: ScenarioStatus,
        by_user: str,
        note: str,
        trigger: str,
    ) -> None:
        template.revisions.append({
            "from_status": from_state.value,
            "to_status": to_state.value,
            "by_user": by_user,
            "at": datetime.now(),
            "note": note,
            "trigger": trigger,  # user | system
        })
