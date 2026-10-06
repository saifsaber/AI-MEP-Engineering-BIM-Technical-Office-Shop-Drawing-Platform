"""Deterministic capability/loss audit for the narrow T-005 DXF preflight."""
from __future__ import annotations

from collections import Counter
from dataclasses import dataclass

from adapters.dxf.minimal_ascii import DxfDocument

SUPPORTED = {"LINE", "LWPOLYLINE", "TEXT"}


@dataclass(frozen=True)
class AuditIssue:
    code: str
    severity: str
    detail: str


@dataclass(frozen=True)
class Audit:
    counts: dict[str, int]
    supported: dict[str, int]
    converted: dict[str, int]
    rejected: dict[str, int]
    status: str
    issues: tuple[AuditIssue, ...]


def audit(doc: DxfDocument) -> Audit:
    counts = Counter(e.kind for e in doc.entities)
    supported = {k: v for k, v in sorted(counts.items()) if k in SUPPORTED}
    converted: dict[str, int] = {}
    rejected = {k: v for k, v in sorted(counts.items()) if k not in SUPPORTED}
    issues = tuple(
        AuditIssue(
            code="UNSUPPORTED_ENTITY",
            severity="warning",
            detail=f"{kind}: {count} entity/entities are not handled by the narrow preflight",
        )
        for kind, count in rejected.items()
    )
    return Audit(
        counts=dict(sorted(counts.items())),
        supported=supported,
        converted=converted,
        rejected=rejected,
        status="WARN" if issues else "PASS",
        issues=issues,
    )
