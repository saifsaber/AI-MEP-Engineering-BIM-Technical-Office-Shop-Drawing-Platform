"""Synthetic-only deterministic rules evaluator for T-006 preflight.

It intentionally contains no real jurisdiction/code limits. Values in DEMO_NON_REGULATORY
fixtures are invented for software tests and must never be presented as engineering requirements.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable

CODE_VERIFICATION_REQUIRED = "CODE_VERIFICATION_REQUIRED"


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


@dataclass(frozen=True)
class Finding:
    code: str
    rule_id: str | None
    field: str | None
    detail: str


@dataclass(frozen=True)
class Evaluation:
    passed: bool
    findings: tuple[Finding, ...]


def detect_conflicts(rules: Iterable[Rule]) -> list[Finding]:
    """Detect deterministic min/max/equals contradictions without precedence guessing."""
    grouped: dict[str, list[Rule]] = {}
    for rule in rules:
        if rule.mandatory:
            grouped.setdefault(rule.field, []).append(rule)
    out: list[Finding] = []
    for field, items in grouped.items():
        mins = [float(r.value) for r in items if r.operator == ">="]
        maxs = [float(r.value) for r in items if r.operator == "<="]
        eqs = [r.value for r in items if r.operator == "=="]
        source_kinds = ",".join(sorted({r.source_kind for r in items}))
        if mins and maxs and max(mins) > min(maxs):
            out.append(
                Finding(
                    "REQUIREMENT_CONFLICT",
                    None,
                    field,
                    f"mandatory minimum {max(mins)} exceeds mandatory maximum {min(maxs)}; sources={source_kinds}; manual resolution/waiver required",
                )
            )
        if len(set(map(str, eqs))) > 1:
            out.append(
                Finding(
                    "REQUIREMENT_CONFLICT",
                    None,
                    field,
                    f"mandatory equality requirements disagree; sources={source_kinds}; manual resolution/waiver required",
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
    rules = tuple(rules)
    findings = detect_conflicts(rules)
    conflict_fields = {f.field for f in findings if f.code == "REQUIREMENT_CONFLICT"}
    for rule in rules:
        if rule.field in conflict_fields:
            continue
        if not rule.source_verified:
            findings.append(Finding(CODE_VERIFICATION_REQUIRED, rule.rule_id, rule.field,
                                    f"source {rule.source_ref} is not verified"))
            continue
        if rule.field not in facts:
            findings.append(Finding("MISSING_INPUT", rule.rule_id, rule.field,
                                    "required fact is missing; missing is not zero"))
            continue
        if not _satisfies(facts[rule.field], rule.operator, rule.value):
            findings.append(Finding("RULE_FAIL", rule.rule_id, rule.field,
                                    f"fact does not satisfy {rule.operator} {rule.value}"))
    return Evaluation(passed=not findings, findings=tuple(findings))


@dataclass(frozen=True)
class PackageProfile:
    package_id: str
    required_artifacts: frozenset[str]


@dataclass(frozen=True)
class PackageGate:
    package_id: str
    ready: bool
    missing: tuple[str, ...]


def package_gate(profile: PackageProfile, artifact_kinds: set[str]) -> PackageGate:
    missing = tuple(sorted(profile.required_artifacts - artifact_kinds))
    return PackageGate(package_id=profile.package_id, ready=not missing, missing=missing)


@dataclass(frozen=True)
class EngineeringGate:
    ready: bool
    blocking_codes: tuple[str, ...]


def engineering_gate(*evaluations: Evaluation) -> EngineeringGate:
    blockers = sorted({finding.code for result in evaluations for finding in result.findings})
    return EngineeringGate(ready=not blockers, blocking_codes=tuple(blockers))


@dataclass(frozen=True)
class IssueDecision:
    ready: bool
    engineering_ready: bool
    package_ready: bool


def issue_decision(engineering: EngineeringGate, package: PackageGate) -> IssueDecision:
    return IssueDecision(
        ready=engineering.ready and package.ready,
        engineering_ready=engineering.ready,
        package_ready=package.ready,
    )
