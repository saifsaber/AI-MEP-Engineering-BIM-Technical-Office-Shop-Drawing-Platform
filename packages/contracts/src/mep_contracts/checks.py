"""Unified Check envelope and issue-gate evaluation (plan p.29; ADR-0004).

Every engine (codes, calculations, QA, BIM, submission) reports checks in this one envelope. The gate is deterministic:
a required check passes only when it is CURRENT, VERIFIED, has no unresolved conflict, and is PASS or a justified
NOT_APPLICABLE. Unsupported checks are NOT_EVALUATED, never PASS.
"""
from __future__ import annotations

from enum import Enum

from pydantic import BaseModel, ConfigDict, Field, model_validator


class Outcome(str, Enum):
    PASS = "PASS"
    FAIL = "FAIL"
    NOT_EVALUATED = "NOT_EVALUATED"
    BLOCKED = "BLOCKED"
    NOT_APPLICABLE = "NOT_APPLICABLE"


class Verification(str, Enum):
    VERIFIED = "VERIFIED"
    UNVERIFIED = "UNVERIFIED"
    REQUIRES_REVIEW = "REQUIRES_REVIEW"


class Freshness(str, Enum):
    CURRENT = "CURRENT"
    STALE = "STALE"


class Conflict(str, Enum):
    NONE = "NONE"
    RESOLVED = "RESOLVED"
    UNRESOLVED = "UNRESOLVED"


CODE_VERIFICATION_REQUIRED = "CODE_VERIFICATION_REQUIRED"


class Check(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    check_id: str = Field(min_length=1)
    object_ids: list[str]
    outcome: Outcome
    verification: Verification
    freshness: Freshness = Freshness.CURRENT
    conflict: Conflict = Conflict.NONE
    required_for_issue: bool
    reason_code: str | None = None
    baseline_set_id: str | None = None
    input_revision: str | None = None
    evidence_refs: list[str] = Field(default_factory=list)

    @model_validator(mode="after")
    def _consistency(self) -> "Check":
        if self.outcome is Outcome.PASS and self.verification is Verification.UNVERIFIED:
            raise ValueError("an UNVERIFIED source cannot PASS; use BLOCKED with CODE_VERIFICATION_REQUIRED")
        if self.verification is Verification.UNVERIFIED and not self.reason_code:
            raise ValueError("UNVERIFIED checks need a reason_code (e.g. CODE_VERIFICATION_REQUIRED)")
        if self.outcome is Outcome.NOT_APPLICABLE and not self.evidence_refs:
            raise ValueError("NOT_APPLICABLE needs applicability evidence in evidence_refs")
        if self.outcome in (Outcome.BLOCKED, Outcome.NOT_EVALUATED, Outcome.FAIL) and not self.reason_code:
            raise ValueError(f"{self.outcome.value} needs a reason_code")
        return self

    def mark_stale(self) -> "Check":
        """Inputs changed: keep the historical outcome, but it no longer counts for issue."""
        return self.model_copy(update={"freshness": Freshness.STALE})


class GateBlocker(BaseModel):
    model_config = ConfigDict(frozen=True)

    check_id: str | None
    reason: str


class GateResult(BaseModel):
    model_config = ConfigDict(frozen=True)

    passed: bool
    blockers: list[GateBlocker]


def evaluate_gate(checks: list[Check], approvals_complete: bool) -> GateResult:
    """Issue gate (ADR-0004). Never averages: one unmet required check blocks the whole gate."""
    blockers: list[GateBlocker] = []
    required = [c for c in checks if c.required_for_issue]
    if not required:
        blockers.append(GateBlocker(check_id=None, reason="NO_REQUIRED_CHECKS"))
    for c in required:
        if c.freshness is not Freshness.CURRENT:
            blockers.append(GateBlocker(check_id=c.check_id, reason="STALE"))
        if c.verification is not Verification.VERIFIED:
            blockers.append(GateBlocker(check_id=c.check_id, reason=f"VERIFICATION_{c.verification.value}"))
        if c.conflict is Conflict.UNRESOLVED:
            blockers.append(GateBlocker(check_id=c.check_id, reason="CONFLICT_UNRESOLVED"))
        if c.outcome not in (Outcome.PASS, Outcome.NOT_APPLICABLE):
            blockers.append(GateBlocker(check_id=c.check_id, reason=f"OUTCOME_{c.outcome.value}"))
    if not approvals_complete:
        blockers.append(GateBlocker(check_id=None, reason="APPROVALS_MISSING"))
    return GateResult(passed=not blockers, blockers=blockers)
