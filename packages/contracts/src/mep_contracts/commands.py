"""Validated native commands (plan pp.36–37; MASTER invariant 8).

AI produces intent; a translator produces a `BimCommand`; this module validates the command against the schema and
against model context before any deterministic engine touches a native model. Unknown fields, ambiguous units and
missing approvals are structured errors, never guesses.
"""
from __future__ import annotations

from enum import Enum

from pydantic import BaseModel, ConfigDict, Field, model_validator

from .checks import Check, Outcome, Verification
from .objects import NativeBinding, Point3
from .quantities import Dimension, Quantity, require_dimension


class BimOperation(str, Enum):
    PLACE_FIXTURE = "PlaceFixture"
    SET_PARAMETERS = "SetParameters"
    ASSIGN_CIRCUIT = "AssignCircuit"
    CREATE_ROUTE = "CreateRoute"
    DELETE_ELEMENT = "DeleteElement"


class BimCommand(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    command_id: str = Field(min_length=1)
    idempotency_key: str = Field(min_length=8)
    project_id: str = Field(min_length=1)
    model_id: str = Field(min_length=1)
    expected_model_revision: str = Field(min_length=1)
    actor_id: str = Field(min_length=1)
    operation: BimOperation
    object_id: str = Field(min_length=1)
    family_version_id: str | None = None
    type_id: str | None = None
    host_object_id: str | None = None
    position: Point3 | None = None
    level_id: str | None = None
    mounting_rule_ref: str | None = None
    workset_id: str | None = None
    phase_id: str | None = None
    circuit_id: str | None = None
    parameters: dict[str, Quantity | str | bool] = Field(default_factory=dict)
    rule_baseline_id: str = Field(min_length=1)
    approval_refs: list[str] = Field(default_factory=list)
    dry_run: bool = True
    correlation_id: str = Field(min_length=1)

    @model_validator(mode="after")
    def _operation_fields(self) -> "BimCommand":
        if self.operation is BimOperation.PLACE_FIXTURE:
            missing = [f for f in ("family_version_id", "type_id", "host_object_id", "position", "level_id")
                       if getattr(self, f) is None]
            if missing:
                raise ValueError(f"PlaceFixture needs {missing}")
        if self.operation is BimOperation.ASSIGN_CIRCUIT and not self.circuit_id:
            raise ValueError("AssignCircuit needs circuit_id")
        if self.operation is BimOperation.DELETE_ELEMENT and not self.approval_refs:
            raise ValueError("DeleteElement needs an approval reference")
        return self


class CircuitInfo(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    circuit_id: str
    voltage: Quantity
    phases: int = Field(ge=1, le=3)

    @model_validator(mode="after")
    def _electrical(self) -> "CircuitInfo":
        require_dimension(self.voltage, Dimension.VOLTAGE, "circuit.voltage")
        return self


class FamilyInfo(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    family_version_id: str
    type_ids: list[str]
    connector_voltage: Quantity | None = None
    connector_phases: int | None = Field(default=None, ge=1, le=3)
    approved: bool = False

    @model_validator(mode="after")
    def _connector(self) -> "FamilyInfo":
        require_dimension(self.connector_voltage, Dimension.VOLTAGE, "family.connector_voltage")
        return self


class ModelContext(BaseModel):
    """What the validator knows about the target model at `model_revision` (read from the host or a snapshot)."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    model_id: str
    model_revision: str
    host_object_ids: set[str] = Field(default_factory=set)
    level_ids: set[str] = Field(default_factory=set)
    circuits: dict[str, CircuitInfo] = Field(default_factory=dict)
    families: dict[str, FamilyInfo] = Field(default_factory=dict)


def _finding(cmd: BimCommand, code: str, outcome: Outcome = Outcome.FAIL) -> Check:
    return Check(check_id=f"{cmd.command_id}:{code}", object_ids=[cmd.object_id], outcome=outcome,
                 verification=Verification.VERIFIED, required_for_issue=True, reason_code=code,
                 input_revision=cmd.expected_model_revision)


def validate_command(cmd: BimCommand, ctx: ModelContext) -> list[Check]:
    """Deterministic pre-flight validation. An empty list means the command may go to the engine (dry run first)."""
    findings: list[Check] = []
    if cmd.model_id != ctx.model_id:
        findings.append(_finding(cmd, "MODEL_MISMATCH", Outcome.BLOCKED))
    if cmd.expected_model_revision != ctx.model_revision:
        findings.append(_finding(cmd, "MODEL_REVISION_CONFLICT", Outcome.BLOCKED))
    if cmd.host_object_id is not None and cmd.host_object_id not in ctx.host_object_ids:
        findings.append(_finding(cmd, "HOST_NOT_FOUND", Outcome.BLOCKED))
    if cmd.level_id is not None and cmd.level_id not in ctx.level_ids:
        findings.append(_finding(cmd, "LEVEL_NOT_FOUND", Outcome.BLOCKED))
    family = ctx.families.get(cmd.family_version_id) if cmd.family_version_id else None
    if cmd.family_version_id is not None:
        if family is None:
            findings.append(_finding(cmd, "FAMILY_NOT_FOUND", Outcome.BLOCKED))
        else:
            if not family.approved:
                findings.append(_finding(cmd, "FAMILY_NOT_APPROVED", Outcome.BLOCKED))
            if cmd.type_id is not None and cmd.type_id not in family.type_ids:
                findings.append(_finding(cmd, "TYPE_NOT_IN_FAMILY", Outcome.BLOCKED))
    if cmd.circuit_id is not None:
        circuit = ctx.circuits.get(cmd.circuit_id)
        if circuit is None:
            findings.append(_finding(cmd, "CIRCUIT_NOT_FOUND", Outcome.BLOCKED))
        elif family is not None:
            if family.connector_voltage is None or family.connector_phases is None:
                findings.append(_finding(cmd, "CONNECTOR_DATA_MISSING", Outcome.BLOCKED))
            else:
                same_basis = family.connector_voltage.basis == circuit.voltage.basis
                same_voltage = same_basis and family.connector_voltage.is_close(circuit.voltage, rel=1e-9)
                if not same_voltage or family.connector_phases != circuit.phases:
                    findings.append(_finding(cmd, "CIRCUIT_INCOMPATIBLE"))
    return findings


class CommandStatus(str, Enum):
    DRY_RUN_OK = "DRY_RUN_OK"
    APPLIED = "APPLIED"
    REJECTED = "REJECTED"
    ROLLED_BACK = "ROLLED_BACK"
    OUTCOME_UNKNOWN = "OUTCOME_UNKNOWN"  # host committed but acknowledgement lost: reconcile before any retry


class BimCommandResult(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    status: CommandStatus
    command_id: str
    before_revision: str
    after_revision: str | None = None
    native_bindings: list[NativeBinding] = Field(default_factory=list)
    validation_findings: list[Check] = Field(default_factory=list)
    changed_object_ids: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    evidence_refs: list[str] = Field(default_factory=list)

    @model_validator(mode="after")
    def _status_rules(self) -> "BimCommandResult":
        if self.status is CommandStatus.DRY_RUN_OK and self.after_revision not in (None, self.before_revision):
            raise ValueError("a dry run must not change the model revision")
        if self.status is CommandStatus.APPLIED:
            if not self.after_revision or self.after_revision == self.before_revision:
                raise ValueError("APPLIED needs a new after_revision (read back from the host)")
            if not self.evidence_refs:
                raise ValueError("APPLIED needs readback evidence")
        if self.status is CommandStatus.REJECTED and not self.validation_findings:
            raise ValueError("REJECTED needs the validation findings")
        return self
