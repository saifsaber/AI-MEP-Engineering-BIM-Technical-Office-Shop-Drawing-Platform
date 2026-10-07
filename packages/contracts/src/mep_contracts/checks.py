"""Unified Check envelope, approvals and issue-gate evaluation (plan pp.28–29, 111; ADR-0004).

Every engine (codes, calculations, QA, BIM, submission) reports checks in this one envelope. The envelope rejects
contradictory states (ADR-0004 mapping rules). Each required check belongs to one of the two gates, which are never
averaged together (MASTER invariant 10). A gate is evaluated for one revision, one baseline set and one input
snapshot: checks computed against anything else, stale checks, and approvals whose inputs changed all block it
(p.28 "approval -> invalidated if its dependency set changed"; p.111 "one immutable revision snapshot and pinned
baseline set").
"""
from __future__ import annotations

from datetime import datetime
from enum import Enum

from pydantic import BaseModel, ConfigDict, Field, model_validator

from ._schema import non_empty, present, rule, rules, when, when_in
from ._immutable import freeze

SNAPSHOT_HASH = r"^sha256:[0-9a-f]{64}$"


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


class GateKind(str, Enum):
    """The two issue gates (MASTER invariant 10). They are evaluated separately and never averaged."""
    ENGINEERING_COMPLIANCE = "ENGINEERING_COMPLIANCE"
    PACKAGE_COMPLETENESS = "PACKAGE_COMPLETENESS"


CODE_VERIFICATION_REQUIRED = "CODE_VERIFICATION_REQUIRED"

_CHECK_RULES = rules(
    rule(when("verification", "UNVERIFIED"),
         {"properties": {"outcome": {"const": "BLOCKED"}, "reason_code": {"const": CODE_VERIFICATION_REQUIRED}},
          "required": ["reason_code"]}),
    rule(when("conflict", "UNRESOLVED"), {"properties": {"outcome": {"const": "BLOCKED"}}}),
    rule(when("outcome", "NOT_APPLICABLE"), non_empty("evidence_refs")),
    rule(when_in("outcome", ["FAIL", "BLOCKED", "NOT_EVALUATED"]), non_empty("reason_code")),
    rule(when("required_for_issue", True), {"allOf": [present("gate"), non_empty("object_ids")]}),
)


class Check(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid", json_schema_extra=_CHECK_RULES)

    check_id: str = Field(min_length=1)
    object_ids: list[str]
    outcome: Outcome
    verification: Verification
    freshness: Freshness = Freshness.CURRENT
    conflict: Conflict = Conflict.NONE
    required_for_issue: bool
    gate: GateKind | None = None
    reason_code: str | None = None
    baseline_set_id: str | None = None
    input_revision: str | None = None
    input_snapshot_hash: str | None = Field(default=None, pattern=SNAPSHOT_HASH)
    evidence_refs: list[str] = Field(default_factory=list)

    @model_validator(mode="after")
    def _consistency(self) -> "Check":
        if self.verification is Verification.UNVERIFIED and (
                self.outcome is not Outcome.BLOCKED or self.reason_code != CODE_VERIFICATION_REQUIRED):
            raise ValueError("an UNVERIFIED source never PASSes: it maps to BLOCKED with reason "
                             "CODE_VERIFICATION_REQUIRED (ADR-0004)")
        if self.conflict is Conflict.UNRESOLVED and self.outcome is not Outcome.BLOCKED:
            raise ValueError("an unresolved conflict maps to BLOCKED (ADR-0004)")
        if self.outcome is Outcome.NOT_APPLICABLE and not self.evidence_refs:
            raise ValueError("NOT_APPLICABLE needs applicability evidence in evidence_refs")
        if self.outcome in (Outcome.BLOCKED, Outcome.NOT_EVALUATED, Outcome.FAIL) and not self.reason_code:
            raise ValueError(f"{self.outcome.value} needs a reason_code")
        if self.required_for_issue and (self.gate is None or not self.object_ids):
            raise ValueError("a check required for issue names its gate and at least one object")
        return freeze(self)

    def mark_stale(self) -> "Check":
        """Inputs changed: keep the historical outcome, but it no longer counts for issue."""
        return self.model_copy(update={"freshness": Freshness.STALE})


class Approval(BaseModel):
    """An approval is bound to the exact inputs it saw. Any change to them invalidates it (p.28)."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    approval_id: str = Field(min_length=1)
    gate: GateKind
    approved_by: str = Field(min_length=1)
    approved_at: datetime
    revision_id: str = Field(min_length=1)
    baseline_set_id: str = Field(min_length=1)
    input_snapshot_hash: str = Field(pattern=SNAPSHOT_HASH)

    def invalidated_by(self, revision_id: str, baseline_set_id: str, input_snapshot_hash: str) -> list[str]:
        """Reasons this approval no longer holds for the given inputs (empty list: still valid)."""
        reasons = []
        if self.revision_id != revision_id:
            reasons.append("REVISION_CHANGED")
        if self.baseline_set_id != baseline_set_id:
            reasons.append("BASELINE_CHANGED")
        if self.input_snapshot_hash != input_snapshot_hash:
            reasons.append("INPUTS_CHANGED")
        return reasons


class GateBlocker(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    reason: str
    check_id: str | None = None
    approval_id: str | None = None


class GateResult(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    gate: GateKind
    revision_id: str
    baseline_set_id: str
    input_snapshot_hash: str = Field(pattern=SNAPSHOT_HASH)
    passed: bool
    blockers: list[GateBlocker]


def evaluate_gate(checks: list[Check], *, gate: GateKind, revision_id: str, baseline_set_id: str,
                  input_snapshot_hash: str, approvals: list[Approval]) -> GateResult:
    """Issue gate (ADR-0004). Never averages: one unmet required check blocks the whole gate.

    Only the required checks of `gate` count; the other gate is evaluated on its own. A check computed for another
    revision or baseline (or for none) blocks, as does an approval whose revision, baseline or inputs changed. At
    least one valid approval for this gate is required.
    """
    blockers: list[GateBlocker] = []
    required = [c for c in checks if c.required_for_issue and c.gate is gate]
    if not required:
        blockers.append(GateBlocker(reason="NO_REQUIRED_CHECKS"))
    for c in required:
        if c.input_revision != revision_id:
            blockers.append(GateBlocker(check_id=c.check_id, reason="REVISION_MISMATCH"))
        if c.baseline_set_id != baseline_set_id:
            blockers.append(GateBlocker(check_id=c.check_id, reason="BASELINE_MISMATCH"))
        if c.input_snapshot_hash != input_snapshot_hash:
            blockers.append(GateBlocker(check_id=c.check_id, reason="INPUT_SNAPSHOT_MISMATCH"))
        if c.freshness is not Freshness.CURRENT:
            blockers.append(GateBlocker(check_id=c.check_id, reason="STALE"))
        if c.verification is not Verification.VERIFIED:
            blockers.append(GateBlocker(check_id=c.check_id, reason=f"VERIFICATION_{c.verification.value}"))
        if c.conflict is Conflict.UNRESOLVED:
            blockers.append(GateBlocker(check_id=c.check_id, reason="CONFLICT_UNRESOLVED"))
        if c.outcome not in (Outcome.PASS, Outcome.NOT_APPLICABLE):
            blockers.append(GateBlocker(check_id=c.check_id, reason=f"OUTCOME_{c.outcome.value}"))
    invalidated: list[GateBlocker] = []
    valid = 0
    for a in approvals:
        if a.gate is not gate:
            continue
        reasons = a.invalidated_by(revision_id, baseline_set_id, input_snapshot_hash)
        invalidated += [GateBlocker(approval_id=a.approval_id, reason=f"APPROVAL_INVALIDATED_{r}") for r in reasons]
        valid += not reasons
    if not valid:  # say why earlier approvals no longer count
        blockers += invalidated
        blockers.append(GateBlocker(reason="APPROVALS_MISSING"))
    return GateResult(gate=gate, revision_id=revision_id, baseline_set_id=baseline_set_id,
                      input_snapshot_hash=input_snapshot_hash, passed=not blockers, blockers=blockers)
