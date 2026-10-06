"""Deterministic content/BIM preflight for T-007.

Native command validity remains owned by the canonical T-002 validate_command function.
This module adds family-content concerns that are outside the BimCommand contract:
supported Revit host version and declared type/instance parameter bindings.
"""
from __future__ import annotations

from dataclasses import dataclass

from mep_contracts.checks import Check, Outcome, Verification
from mep_contracts.commands import (
    BimCommand,
    CircuitInfo,
    ModelContext,
    validate_command,
)

from domain.content.manifest import FamilyContentManifest


@dataclass(frozen=True)
class ParameterWriteIntent:
    name: str
    binding: str


def _finding(command: BimCommand, code: str) -> Check:
    return Check(
        check_id=f"{command.command_id}:{code}",
        object_ids=[command.object_id],
        outcome=Outcome.BLOCKED,
        verification=Verification.VERIFIED,
        required_for_issue=False,
        reason_code=code,
        input_revision=command.expected_model_revision,
    )


def validate_content_manifest(
    command: BimCommand,
    manifest: FamilyContentManifest,
    *,
    host_version: str,
    parameter_writes: tuple[ParameterWriteIntent, ...] = (),
) -> list[Check]:
    findings: list[Check] = []
    if command.family_version_id is not None and command.family_version_id != manifest.family_version_id:
        findings.append(_finding(command, "CONTENT_VERSION_MISMATCH"))
    if not manifest.approved:
        findings.append(_finding(command, "CONTENT_NOT_APPROVED"))
    if host_version not in manifest.supported_hosts:
        findings.append(_finding(command, "HOST_VERSION_UNSUPPORTED"))
    if command.type_id is not None and command.type_id not in manifest.type_ids:
        findings.append(_finding(command, "TYPE_NOT_IN_FAMILY"))

    for write in parameter_writes:
        expected = manifest.parameter_bindings.get(write.name)
        if expected is None:
            findings.append(_finding(command, "PARAMETER_NOT_DECLARED"))
        elif write.binding != expected:
            findings.append(_finding(command, "PARAMETER_BINDING_MISMATCH"))
    return findings


def build_context(
    *,
    model_id: str,
    model_revision: str,
    manifest: FamilyContentManifest,
    host_object_ids: set[str],
    level_ids: set[str],
    circuits: dict[str, CircuitInfo] | None = None,
) -> ModelContext:
    return ModelContext(
        model_id=model_id,
        model_revision=model_revision,
        host_object_ids=host_object_ids,
        level_ids=level_ids,
        circuits=circuits or {},
        families={manifest.family_version_id: manifest.to_family_info()},
    )


def validate_bim_intent(
    command: BimCommand,
    context: ModelContext,
    manifest: FamilyContentManifest,
    *,
    host_version: str,
    parameter_writes: tuple[ParameterWriteIntent, ...] = (),
) -> list[Check]:
    """One deterministic preflight: canonical command checks plus content-manifest checks."""
    return [
        *validate_command(command, context),
        *validate_content_manifest(
            command,
            manifest,
            host_version=host_version,
            parameter_writes=parameter_writes,
        ),
    ]
