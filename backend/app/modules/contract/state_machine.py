"""Contract state machine — Sprint 3 Task 3.2.

Per spec §4.5 / §4.7:

  Allowed forward transitions:
    DRAFT    → REVIEW
    REVIEW   → REVISED | LOCKED
    REVISED  → REVIEW
    LOCKED   → EXECUTED

  Bounce-back (system-driven, not user):
    EXECUTED → REVIEW   (on SQL error / sample-too-low)
    LOCKED   → REVIEW   (on hash mismatch at lock time)

Terminal:
    EXECUTED (only bounce-back allowed from here)

Key invariant (3.25 principle): the machine never silently transitions;
every transition appends a RevisionLog and records by_user.
"""
from __future__ import annotations

from datetime import datetime
from typing import Iterable

from app.models.contract import Contract, ContractStatus, RevisionLog


class InvalidTransition(ValueError):
    """Raised when a transition is not allowed by the state graph."""


class HashMismatch(ValueError):
    """Raised when a lock attempt's signature doesn't match the contract's hash."""


# Adjacency list: from_state -> set of allowed next states.
# Per spec §4.5. Bounce-back is encoded explicitly (EXECUTED → REVIEW)
# so callers can see the path.
_ALLOWED: dict[ContractStatus, frozenset[ContractStatus]] = {
    ContractStatus.DRAFT:    frozenset({ContractStatus.REVIEW}),
    ContractStatus.REVIEW:   frozenset({ContractStatus.REVISED, ContractStatus.LOCKED}),
    ContractStatus.REVISED:  frozenset({ContractStatus.REVIEW}),
    ContractStatus.LOCKED:   frozenset({ContractStatus.EXECUTED}),
    # EXECUTED is reachable only from LOCKED; bounce-back goes to REVIEW
    # but is system-driven (via bounce_back()), not via transition().
    ContractStatus.EXECUTED: frozenset(),
}


class ContractStateMachine:
    """State machine with revision log and bounce-back."""

    def allowed_from(self, state: ContractStatus) -> frozenset[ContractStatus]:
        return _ALLOWED.get(state, frozenset())

    def bounce_back_targets(self) -> dict[ContractStatus, frozenset[ContractStatus]]:
        """System-driven rollback targets. Separate from forward allowed_from()
        so the UI can show "user can do X" vs "system can do Y" distinctly.
        """
        return {
            ContractStatus.EXECUTED: frozenset({ContractStatus.REVIEW}),
            ContractStatus.LOCKED:   frozenset({ContractStatus.REVIEW}),
        }

    # ------------------------------------------------------------------
    # Forward transitions
    # ------------------------------------------------------------------

    def transition(
        self,
        contract: Contract,
        *,
        to: ContractStatus,
        by_user: str,
        note: str = "",
    ) -> Contract:
        """Move contract to `to` state. Raises InvalidTransition if not allowed."""
        if to not in self.allowed_from(contract.status):
            allowed = sorted(s.value for s in self.allowed_from(contract.status))
            raise InvalidTransition(
                f"cannot transition {contract.status.value} → {to.value}; "
                f"allowed: {allowed}"
            )
        self._record(contract, to=to, by_user=by_user, note=note)
        return contract

    def lock(
        self,
        contract: Contract,
        *,
        by_user: str,
        signature: str,
    ) -> Contract:
        """Lock a REVIEW contract. Verifies signature against payload hash.

        Signature comes from the client; the expected hash is in
        contract.payload["hash"] (computed by the client at lock time
        and verified server-side to enforce immutability).
        """
        if ContractStatus.LOCKED not in self.allowed_from(contract.status):
            raise InvalidTransition(
                f"cannot lock from {contract.status.value}; must be REVIEW"
            )
        expected = contract.payload.get("hash")
        if expected is not None and expected != signature:
            raise HashMismatch(
                f"signature mismatch: expected {expected!r}, got {signature!r}"
            )
        self._record(contract, to=ContractStatus.LOCKED, by_user=by_user,
                     note=f"locked with signature {signature[:8]}…")
        contract.locked_at = datetime.now()
        contract.locked_signature = signature
        return contract

    def mark_executed(self, contract: Contract, *, by_user: str) -> Contract:
        """Mark a LOCKED contract as EXECUTED. Appends an ExecutionRecord (caller fills in details)."""
        if ContractStatus.EXECUTED not in self.allowed_from(contract.status):
            raise InvalidTransition(
                f"cannot mark executed from {contract.status.value}; must be LOCKED"
            )
        self._record(contract, to=ContractStatus.EXECUTED, by_user=by_user,
                     note="first execution")
        return contract

    # ------------------------------------------------------------------
    # Bounce-back (system-driven, not user-driven)
    # ------------------------------------------------------------------

    def bounce_back(
        self,
        contract: Contract,
        *,
        to: ContractStatus,
        by_user: str,
        reason: str,
    ) -> Contract:
        """System-driven rollback. Allowed only for EXECUTED → REVIEW and
        LOCKED → REVIEW. Cannot be used to silently bypass the forward
        transitions (3.25 principle: nothing is silent).
        """
        if contract.status not in (ContractStatus.EXECUTED, ContractStatus.LOCKED):
            raise InvalidTransition(
                f"bounce_back only allowed from EXECUTED or LOCKED, got {contract.status.value}"
            )
        if to != ContractStatus.REVIEW:
            raise InvalidTransition(
                f"bounce_back must target REVIEW, got {to.value}"
            )
        self._record(contract, to=to, by_user=f"system:{by_user}", note=reason)
        # If we bounce from LOCKED, clear the lock
        if contract.status == ContractStatus.LOCKED:
            contract.locked_at = None
            contract.locked_signature = None
        return contract

    # ------------------------------------------------------------------
    # Internal
    # ------------------------------------------------------------------

    def _record(
        self,
        contract: Contract,
        *,
        to: ContractStatus,
        by_user: str,
        note: str,
    ) -> None:
        from_status = contract.status
        contract.status = to
        contract.version += 1
        contract.revisions.append(RevisionLog(
            by_user=by_user,
            from_status=from_status,
            to_status=to,
            at=datetime.now(),
            note=note,
        ))
