"""Synthetic-only deterministic rules evaluator for T-006.

No real jurisdiction/code limit lives here. DEMO_NON_REGULATORY values exist only to
prove software behavior. External-facing outcomes use the canonical T-002 Check envelope.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable

from mep_contracts.checks import (
    CODE_VERIFICATION_REQUIRED,
    Check,
    Conflict,
    GateKind,
    Outcome,
    Verification,
)


@dataclass(frozen=True)
class Rule:
    rule_id: str
    field: str
    operator: str
    value: float | str
    mandatory: bool
    source_verified: bool
    source_ref: str
    source_kind: str

    def __post_init__(self) -> None:
        if self.source_kind not in {"demo", "client", "authority", "code", "internal"}:
            raise ValueError(f"unsupported source_kind {self.source_kind!r}")
        if self.operator not in {">=", "<=", "=="}:
            raise ValueError(f"unsupported operator {self.operator!r}")


@dataclass(frozen=True)
class Finding:
    code: str
    rule_id: str | None
    field: str | None
    detail: str
    source_refs: tuple[str, ...] = ()


@dataclass(frozen=True)
class Evaluation:
    passed: bool
    findings: tuple[Finding, ...]


def detect_conflicts(rules: Iterable[Rule]) -> list[Finding]:
    """Detect deterministic mandatory contradictions without inventing precedence."""
    grouped: dict[str, list[Rule]] = {}
    for rule in rules:
        if rule.mandatory:
            grouped.setdefault(rule.field, []).append(rule)

    out: list[Finding] = []
    for field, items in grouped.items():
        mins = [float(rule.value) for rule in items if rule.operator == ">="]
        maxs = [float(rule.value) for rule in items if rule.operator == "<="]
        eqs = [rule.value for rule in items if rule.operator == "=="]
        source_kinds = ",".join(sorted({rule.source_kind for rule in items}))
        source_refs = tuple(sorted({rule.source_ref for rule in items}))

        if mins and maxs and max(mins) > min(maxs):
            out.append(
                Finding(
                    "REQUIREMENT_CONFLICT",
                    None,
                    field,
                    f"mandatory minimum {max(mins)} exceeds mandatory maximum {min(maxs)}; "
                    f"sources={source_kinds}; manual resolution/waiver required",
                    source_refs,
                )
            )
        if len(set(map(str, eqs))) > 1:
            out.append(
                Finding(
                    "REQUIREMENT_CONFLICT",
                    None,
                    field,
                    f"mandatory equality requirements disagree; sources={source_kinds}; "
                    "manual resolution/waiver required",
                    source_refs,
                )
            )
    return out


def _satisfies(actual: object, operator: str, expected: object) -> bool:
    if operator == ">=":
        return float(actual) >= float(expected)
    if operator == "<=":
        return float(actual) <= float(expected)
    if operator == "==":
        return actual == expected
    raise ValueError(f"unsupported operator {operator!r}")


def evaluate(rules: Iterable[Rule], facts: dict[str, object]) -> Evaluation:
    """Low-level deterministic evaluation used by the canonical Check adapter."""
    rules = tuple(rules)
    findings = detect_conflicts(rules)
    conflict_fields = {finding.field for finding in findings if finding.code == "REQUIREMENT_CONFLICT"}

    for rule in rules:
        if rule.field in conflict_fields:
            continue
        if not rule.source_verified:
            findings.append(
                Finding(
                    CODE_VERIFICATION_REQUIRED,
                    rule.rule_id,
                    rule.field,
                    f"source {rule.source_ref} is not verified",
                    (rule.source_ref,),
                )
            )
            continue
        if rule.field not in facts:
            findings.append(
                Finding(
                    "MISSING_INPUT",
                    rule.rule_id,
                    rule.field,
                    "required fact is missing; missing is not zero",
                    (rule.source_ref,),
                )
            )
            continue
        if not _satisfies(facts[rule.field], rule.operator, rule.value):
            findings.append(
                Finding(
                    "RULE_FAIL",
                    rule.rule_id,
                    rule.field,
                    f"fact does not satisfy {rule.operator} {rule.value}",
                    (rule.source_ref,),
                )
            )
    return Evaluation(passed=not findings, findings=tuple(findings))


def engineering_checks(
    rules: Iterable[Rule],
    facts: dict[str, object],
    *,
    object_id: str,
    revision_id: str,
    baseline_set_id: str,
) -> list[Check]:
    """Map deterministic rule outcomes into the one canonical Check envelope."""
    rules = tuple(rules)
    evaluation = evaluate(rules, facts)
    checks: list[Check] = []

    for index, finding in enumerate(evaluation.findings, start=1):
        if finding.code == CODE_VERIFICATION_REQUIRED:
            verification = Verification.UNVERIFIED
            conflict = Conflict.NONE
            outcome = Outcome.BLOCKED
            reason = CODE_VERIFICATION_REQUIRED
        elif finding.code == "REQUIREMENT_CONFLICT":
            verification = Verification.REQUIRES_REVIEW
            conflict = Conflict.UNRESOLVED
            outcome = Outcome.BLOCKED
            reason = "REQUIREMENT_CONFLICT"
        elif finding.code == "MISSING_INPUT":
            verification = Verification.VERIFIED
            conflict = Conflict.NONE
            outcome = Outcome.BLOCKED
            reason = "MISSING_INPUT"
        else:
            verification = Verification.VERIFIED
            conflict = Conflict.NONE
            outcome = Outcome.FAIL
            reason = finding.code

        checks.append(
            Check(
                check_id=f"rule-check:{object_id}:{index}",
                object_ids=[object_id],
                outcome=outcome,
                verification=verification,
                conflict=conflict,
                required_for_issue=True,
                gate=GateKind.ENGINEERING_COMPLIANCE,
                reason_code=reason,
                baseline_set_id=baseline_set_id,
                input_revision=revision_id,
                evidence_refs=list(finding.source_refs),
            )
        )

    if not checks:
        evidence = sorted({rule.source_ref for rule in rules})
        checks.append(
            Check(
                check_id=f"rule-check:{object_id}:pass",
                object_ids=[object_id],
                outcome=Outcome.PASS,
                verification=Verification.VERIFIED,
                required_for_issue=True,
                gate=GateKind.ENGINEERING_COMPLIANCE,
                baseline_set_id=baseline_set_id,
                input_revision=revision_id,
                evidence_refs=evidence,
            )
        )
    return checks


@dataclass(frozen=True)
class PackageProfile:
    package_id: str
    required_artifacts: frozenset[str]


def package_check(
    profile: PackageProfile,
    artifact_kinds: set[str],
    *,
    revision_id: str,
    baseline_set_id: str,
) -> Check:
    """Package completeness is a different canonical gate from engineering compliance."""
    missing = tuple(sorted(profile.required_artifacts - artifact_kinds))
    if missing:
        return Check(
            check_id=f"package-check:{profile.package_id}",
            object_ids=[profile.package_id],
            outcome=Outcome.BLOCKED,
            verification=Verification.VERIFIED,
            required_for_issue=True,
            gate=GateKind.PACKAGE_COMPLETENESS,
            reason_code="PACKAGE_INCOMPLETE",
            baseline_set_id=baseline_set_id,
            input_revision=revision_id,
            evidence_refs=[f"missing:{item}" for item in missing],
        )

    return Check(
        check_id=f"package-check:{profile.package_id}",
        object_ids=[profile.package_id],
        outcome=Outcome.PASS,
        verification=Verification.VERIFIED,
        required_for_issue=True,
        gate=GateKind.PACKAGE_COMPLETENESS,
        baseline_set_id=baseline_set_id,
        input_revision=revision_id,
        evidence_refs=[f"artifact-kind:{item}" for item in sorted(artifact_kinds)],
    )
