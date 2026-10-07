"""Validated native commands (plan pp.36–37; MASTER invariant 8).

AI produces intent; a translator produces a `BimCommand`; this module validates the command against the schema and
against model context before any deterministic engine touches a native model. Unknown fields, ambiguous units and
missing approvals are structured errors, never guesses. Validation fails closed: a command that sets a circuit passes
only when the target's connector voltage and phases are known and match the circuit (review C-01).
"""
from __future__ import annotations

from enum import Enum
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, Strict, model_validator

from ._schema import absent_or_null, non_empty, present, rule, rules, when, when_in
from .checks import Check, Outcome, Verification
from .connectors import Phases, same_nominal_supply
from .objects import NativeBinding, Point3
from .quantities import Dimension, NonNumericText, Quantity, dimension_field, require_dimension


class BimOperation(str, Enum):
    PLACE_FIXTURE = "PlaceFixture"
    SET_PARAMETERS = "SetParameters"
    ASSIGN_CIRCUIT = "AssignCircuit"
    DELETE_ELEMENT = "DeleteElement"
    # Route creation comes with a typed route payload in a later task (T-007/T-009); it is not in v1.


# Parameter values: a Quantity, non-numeric text (e.g. a catalogue code) or a strict boolean (review C-06).
ParamValue = Quantity | NonNumericText | Annotated[bool, Strict()]

_COMMAND_RULES = rules(
    rule(when("operation", "PlaceFixture"),
         present("family_version_id", "type_id", "host_object_id", "position", "level_id")),
    rule({"not": when("operation", "PlaceFixture")},
         {"allOf": [absent_or_null("family_version_id"), absent_or_null("type_id")]}),
    rule(when("operation", "AssignCircuit"), non_empty("circuit_id")),
    rule(when("operation", "DeleteElement"), non_empty("approval_refs")),
)


class BimCommand(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid", json_schema_extra=_COMMAND_RULES)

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
    parameters: dict[str, ParamValue] = Field(default_factory=dict)
    rule_baseline_id: str = Field(min_length=1)
    approval_refs: list[str] = Field(default_factory=list)
    dry_run: bool = Field(default=True, strict=True)
    correlation_id: str = Field(min_length=1)

    @model_validator(mode="after")
    def _operation_fields(self) -> "BimCommand":
        if self.operation is BimOperation.PLACE_FIXTURE:
            missing = [f for f in ("family_version_id", "type_id", "host_object_id", "position", "level_id")
                       if getattr(self, f) is None]
            if missing:
                raise ValueError(f"PlaceFixture needs {missing}")
        elif self.family_version_id is not None or self.type_id is not None:
            raise ValueError("family_version_id and type_id are only valid for PlaceFixture")
        if self.operation is BimOperation.ASSIGN_CIRCUIT and not self.circuit_id:
            raise ValueError("AssignCircuit needs circuit_id")
        if self.operation is BimOperation.DELETE_ELEMENT and not self.approval_refs:
            raise ValueError("DeleteElement needs an approval reference")
        return self


class _Info(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")


class CircuitInfo(_Info):
    circuit_id: str = Field(min_length=1)
    voltage: Quantity = dimension_field(Dimension.VOLTAGE, required=True)
    phases: Phases

    @model_validator(mode="after")
    def _dims(self) -> "CircuitInfo":
        require_dimension(self.voltage, Dimension.VOLTAGE, "voltage")
        return self


class _ConnectorData(_Info):
    """Connector voltage and phases of a family type or an existing element; None means unknown (never assumed)."""
    connector_voltage: Quantity | None = dimension_field(Dimension.VOLTAGE)
    connector_phases: Phases | None = None

    @model_validator(mode="after")
    def _dims(self) -> "_ConnectorData":
        require_dimension(self.connector_voltage, Dimension.VOLTAGE, "connector_voltage")
        return self

    @property
    def connector_known(self) -> bool:
        return self.connector_voltage is not None and self.connector_phases is not None


class FamilyInfo(_ConnectorData):
    family_version_id: str = Field(min_length=1)
    type_ids: list[str]
    approved: bool = False


class ElementInfo(_ConnectorData):
    """An element that already exists in the model (read back from the host at `model_revision`)."""
    object_id: str = Field(min_length=1)
    category: str | None = None


class ModelContext(_Info):
    """What the validator knows about the target model at `model_revision` (read from the host or a snapshot)."""

    model_id: str = Field(min_length=1)
    model_revision: str = Field(min_length=1)
    host_object_ids: set[str] = Field(default_factory=set)
    level_ids: set[str] = Field(default_factory=set)
    circuits: dict[str, CircuitInfo] = Field(default_factory=dict)
    families: dict[str, FamilyInfo] = Field(default_factory=dict)
    elements: dict[str, ElementInfo] = Field(default_factory=dict)


# Operations on an element that must already exist in the model.
_EXISTING_ELEMENT_OPS = (BimOperation.SET_PARAMETERS, BimOperation.ASSIGN_CIRCUIT, BimOperation.DELETE_ELEMENT)


def _finding(cmd: BimCommand, code: str, outcome: Outcome = Outcome.FAIL) -> Check:
    """A pre-flight finding: it blocks the command, not an issue gate (so it is not required_for_issue)."""
    return Check(check_id=f"{cmd.command_id}:{code}", object_ids=[cmd.object_id], outcome=outcome,
                 verification=Verification.VERIFIED, required_for_issue=False, reason_code=code,
                 input_revision=cmd.expected_model_revision)


def validate_command(cmd: BimCommand, ctx: ModelContext) -> list[Check]:
    """Deterministic pre-flight validation. An empty list means the command may go to the engine (dry run first)."""
    findings: list[Check] = []
    if cmd.model_id != ctx.model_id:
        findings.append(_finding(cmd, "MODEL_MISMATCH", Outcome.BLOCKED))
    if cmd.expected_model_revision != ctx.model_revision:
        findings.append(_finding(cmd, "MODEL_REVISION_CONFLICT", Outcome.BLOCKED))
    element = ctx.elements.get(cmd.object_id)
    if cmd.operation in _EXISTING_ELEMENT_OPS and element is None:
        findings.append(_finding(cmd, "ELEMENT_NOT_FOUND", Outcome.BLOCKED))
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
        # Existing-element operations cannot substitute an unrelated family connector.
        target = family if cmd.operation is BimOperation.PLACE_FIXTURE else element
        if target is None or not target.connector_known:
            findings.append(_finding(cmd, "CONNECTOR_DATA_MISSING", Outcome.BLOCKED))
        elif circuit is not None and not same_nominal_supply(target.connector_voltage, target.connector_phases,
                                                             circuit.voltage, circuit.phases):
            findings.append(_finding(cmd, "CIRCUIT_INCOMPATIBLE"))
    return findings


class CommandStatus(str, Enum):
    DRY_RUN_OK = "DRY_RUN_OK"
    APPLIED = "APPLIED"
    REJECTED = "REJECTED"
    ROLLED_BACK = "ROLLED_BACK"
    OUTCOME_UNKNOWN = "OUTCOME_UNKNOWN"  # host committed but acknowledgement lost: reconcile before any retry


class RollbackStatus(str, Enum):
    """p.36 `rollbackStatus`: whether a failed transaction group was undone (never publish half a circuit, p.37)."""
    NOT_NEEDED = "NOT_NEEDED"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"
    UNKNOWN = "UNKNOWN"


_BLOCKING = ("FAIL", "BLOCKED")
_NO_BLOCKING_FINDINGS = {"properties": {"validation_findings": {
    "items": {"not": when_in("outcome", list(_BLOCKING))}}}}
_RESULT_RULES = rules(
    rule(when("status", "APPLIED"), {"allOf": [
        present("after_revision"), non_empty("evidence_refs"), non_empty("changed_object_ids"),
        _NO_BLOCKING_FINDINGS, {"properties": {"rollback_status": {"const": "NOT_NEEDED"}}}]}),
    rule(when("status", "DRY_RUN_OK"), {"allOf": [
        _NO_BLOCKING_FINDINGS, {"properties": {"rollback_status": {"const": "NOT_NEEDED"}}}]}),
    rule(when("status", "REJECTED"), {"allOf": [
        non_empty("validation_findings"), absent_or_null("after_revision"),
        {"properties": {"rollback_status": {"const": "NOT_NEEDED"}}}]}),
    rule(when("status", "ROLLED_BACK"), {"allOf": [
        non_empty("evidence_refs"), {"required": ["rollback_status"],
                                     "properties": {"rollback_status": {"const": "COMPLETED"}}}]}),
    rule(when("status", "OUTCOME_UNKNOWN"), {"required": ["rollback_status"], "properties": {
        "rollback_status": {"enum": ["FAILED", "UNKNOWN"]}}}),
)


class BimCommandResult(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid", json_schema_extra=_RESULT_RULES)

    status: CommandStatus
    command_id: str = Field(min_length=1)
    before_revision: str = Field(min_length=1)
    after_revision: str | None = None
    native_bindings: list[NativeBinding] = Field(default_factory=list)
    validation_findings: list[Check] = Field(default_factory=list)
    changed_object_ids: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    evidence_refs: list[str] = Field(default_factory=list)
    rollback_status: RollbackStatus = RollbackStatus.NOT_NEEDED

    @model_validator(mode="after")
    def _status_rules(self) -> "BimCommandResult":
        blocking = [f.check_id for f in self.validation_findings if f.outcome.value in _BLOCKING]
        unchanged = self.after_revision in (None, self.before_revision)
        s, rb = self.status, self.rollback_status
        if s in (CommandStatus.DRY_RUN_OK, CommandStatus.APPLIED, CommandStatus.REJECTED) and \
                rb is not RollbackStatus.NOT_NEEDED:
            raise ValueError(f"{s.value} has rollback_status NOT_NEEDED")
        if s in (CommandStatus.DRY_RUN_OK, CommandStatus.APPLIED) and blocking:
            raise ValueError(f"{s.value} cannot carry failing or blocking findings: {blocking}")
        if s is CommandStatus.DRY_RUN_OK and not unchanged:
            raise ValueError("a dry run must not change the model revision")
        if s is CommandStatus.APPLIED:
            if unchanged:
                raise ValueError("APPLIED needs a new after_revision (read back from the host)")
            if not self.evidence_refs:
                raise ValueError("APPLIED needs readback evidence")
            if not self.changed_object_ids:
                raise ValueError("APPLIED names the changed objects so readback can map them")
        if s is CommandStatus.REJECTED:
            if not self.validation_findings:
                raise ValueError("REJECTED needs the validation findings")
            if self.after_revision is not None:
                raise ValueError("a rejected command did not run, so it has no after_revision")
        if s is CommandStatus.ROLLED_BACK:
            if rb is not RollbackStatus.COMPLETED or not unchanged or not self.evidence_refs:
                raise ValueError("ROLLED_BACK needs rollback_status COMPLETED, no new revision, and evidence")
        if s is CommandStatus.OUTCOME_UNKNOWN and rb not in (RollbackStatus.FAILED, RollbackStatus.UNKNOWN):
            raise ValueError("OUTCOME_UNKNOWN reports rollback_status FAILED or UNKNOWN; reconcile before any retry")
        return self
