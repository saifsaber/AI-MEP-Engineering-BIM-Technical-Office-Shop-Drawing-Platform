"""One deterministic import report for the speculative T-005 DXF path."""
from __future__ import annotations

from dataclasses import dataclass

from adapters.dxf.minimal_ascii import DxfDocument
from engines.geometry.normalize import GeometryBlocked, ScaleResolution, resolve_scale
from engines.input.dxf_audit import Audit, AuditIssue, audit


@dataclass(frozen=True)
class ImportReport:
    status: str
    audit: Audit
    scale: ScaleResolution | None
    issues: tuple[AuditIssue, ...]

    @property
    def calculation_ready(self) -> bool:
        return self.status != "BLOCKED" and self.scale is not None


def inspect_import(
    doc: DxfDocument,
    known_dimension: tuple[float, float] | None = None,
) -> ImportReport:
    capability = audit(doc)
    issues = list(capability.issues)
    try:
        scale = resolve_scale(doc, known_dimension=known_dimension)
    except GeometryBlocked as exc:
        issues.append(
            AuditIssue(
                code="SCALE_UNRESOLVED",
                severity="blocker",
                detail=str(exc),
            )
        )
        return ImportReport("BLOCKED", capability, None, tuple(issues))

    status = "WARN" if issues else "PASS"
    return ImportReport(status, capability, scale, tuple(issues))
