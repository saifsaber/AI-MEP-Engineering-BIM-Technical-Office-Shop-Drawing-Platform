"""Deterministic content/BIM preflight. No native Revit calls occur here."""
from __future__ import annotations

from dataclasses import dataclass

from domain.content.manifest import FamilyContentManifest


@dataclass(frozen=True)
class CircuitSnapshot:
    voltage: float
    unit: str
    basis: str
    phases: int


@dataclass(frozen=True)
class Finding:
    code: str
    detail: str


def validate_content_request(request: dict[str, object], manifest: FamilyContentManifest,
                             host_version: str, circuit: CircuitSnapshot | None) -> tuple[Finding, ...]:
    out: list[Finding] = []
    if request.get("family_version_id") != f"{manifest.content_id}@{manifest.version}":
        out.append(Finding("CONTENT_VERSION_MISMATCH", "requested family version does not match manifest"))
    if not manifest.approved:
        out.append(Finding("CONTENT_NOT_APPROVED", "content version is not approved"))
    if host_version not in manifest.supported_hosts:
        out.append(Finding("HOST_VERSION_UNSUPPORTED", f"Revit host {host_version} is not in the manifest matrix"))
    type_id = request.get("type_id")
    if type_id not in manifest.type_ids:
        out.append(Finding("TYPE_NOT_IN_FAMILY", f"type {type_id!r} is not in this content version"))
    for write in request.get("parameter_writes", []) or []:
        name = write.get("name")
        binding = write.get("binding")
        expected = manifest.parameter_bindings.get(name)
        if expected is None:
            out.append(Finding("PARAMETER_NOT_DECLARED", f"parameter {name!r} is not declared by the manifest"))
        elif binding != expected:
            out.append(Finding("PARAMETER_BINDING_MISMATCH", f"{name!r} requires {expected} binding"))
    if circuit is not None:
        conn = manifest.connector
        if conn is None:
            out.append(Finding("CONNECTOR_DATA_MISSING", "manifest has no electrical connector data"))
        else:
            same = (conn.unit == circuit.unit and conn.basis == circuit.basis and
                    abs(conn.voltage - circuit.voltage) <= 1e-9 and conn.phases == circuit.phases)
            if not same:
                out.append(Finding("CIRCUIT_INCOMPATIBLE", "manifest connector and target circuit differ"))
    return tuple(out)
