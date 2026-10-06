"""Native Revit host boundary for T-007.

Simulation is intentionally a different result type from canonical BimCommandResult.
Only a licensed adapter declaring NATIVE_REVIT evidence can execute the native path.
"""
from __future__ import annotations

from dataclasses import dataclass
from hashlib import sha256
import json
from typing import Protocol

from mep_contracts.commands import (
    BimCommand,
    BimCommandResult,
    CommandStatus,
    ModelContext,
    RollbackStatus,
    validate_command,
)

from adapters.revit.capability import HostCapability, require_native_host


class NativeEvidenceBlocked(RuntimeError):
    pass


@dataclass(frozen=True)
class HostSnapshot:
    model_id: str
    revision: str
    state_hash: str
    object_ids: frozenset[str]


@dataclass(frozen=True)
class SimulationReceipt:
    command_id: str
    status: str
    before_revision: str
    after_revision: str
    before_hash: str
    after_hash: str
    evidence_refs: tuple[str, ...]
    evidence_class: str = "SIMULATION_ONLY"


class NativeRevitHostAdapter(Protocol):
    capability: HostCapability
    evidence_class: str

    def dry_run(self, command: BimCommand) -> BimCommandResult: ...
    def apply(self, command: BimCommand) -> BimCommandResult: ...
    def rollback(self, command_id: str) -> BimCommandResult: ...


def require_native_acceptance(adapter: NativeRevitHostAdapter) -> None:
    require_native_host(adapter.capability)
    if adapter.evidence_class != "NATIVE_REVIT":
        raise NativeEvidenceBlocked("BLOCKED_NON_NATIVE_EVIDENCE")


def execute_native(
    adapter: NativeRevitHostAdapter,
    command: BimCommand,
    context: ModelContext,
) -> BimCommandResult:
    """Fail closed before host execution, then require licensed native evidence."""
    findings = validate_command(command, context)
    if findings:
        return BimCommandResult(
            status=CommandStatus.REJECTED,
            command_id=command.command_id,
            before_revision=context.model_revision,
            validation_findings=findings,
        )

    require_native_acceptance(adapter)
    result = adapter.dry_run(command) if command.dry_run else adapter.apply(command)

    if result.command_id != command.command_id:
        raise RuntimeError("HOST_RESULT_COMMAND_MISMATCH")
    if result.before_revision != context.model_revision:
        raise RuntimeError("HOST_RESULT_REVISION_MISMATCH")
    return result


class InMemoryFakeRevitAdapter:
    """Deterministic orchestration simulator; never a NativeRevitHostAdapter acceptance witness."""

    evidence_class = "SIMULATION_ONLY"

    def __init__(self, model_id: str = "model-demo", revision: str = "rev-1") -> None:
        self.capability = HostCapability(
            available=False,
            licensed=False,
            version=None,
            reason="in-memory simulation; no Revit process",
        )
        self.model_id = model_id
        self.revision = revision
        self._objects: dict[str, dict[str, object]] = {}
        self._history: dict[str, tuple[str, dict[str, dict[str, object]]]] = {}
        self._receipts: dict[str, SimulationReceipt] = {}

    def _hash(self) -> str:
        raw = json.dumps(self._objects, sort_keys=True, separators=(",", ":")).encode("utf-8")
        return "sha256:" + sha256(raw).hexdigest()

    def snapshot(self) -> HostSnapshot:
        return HostSnapshot(
            model_id=self.model_id,
            revision=self.revision,
            state_hash=self._hash(),
            object_ids=frozenset(self._objects),
        )

    def simulate_dry_run(self, command: BimCommand) -> SimulationReceipt:
        before = self.snapshot()
        receipt = SimulationReceipt(
            command_id=command.command_id,
            status="SIM_DRY_RUN_OK",
            before_revision=before.revision,
            after_revision=before.revision,
            before_hash=before.state_hash,
            after_hash=before.state_hash,
            evidence_refs=(f"simulation:{command.command_id}:dry-run",),
        )
        self._receipts[command.command_id] = receipt
        return receipt

    def simulate_apply(self, command: BimCommand) -> SimulationReceipt:
        if command.command_id in self._history:
            return self._receipts[command.command_id]

        before = self.snapshot()
        self._history[command.command_id] = (
            before.revision,
            json.loads(json.dumps(self._objects)),
        )
        payload = command.model_dump(mode="json")
        self._objects[command.object_id] = payload

        suffix = self.revision.split("-")[-1]
        revision_number = int(suffix) if suffix.isdigit() else 1
        self.revision = f"rev-{revision_number + 1}"
        after = self.snapshot()

        receipt = SimulationReceipt(
            command_id=command.command_id,
            status="SIM_APPLIED",
            before_revision=before.revision,
            after_revision=after.revision,
            before_hash=before.state_hash,
            after_hash=after.state_hash,
            evidence_refs=(f"simulation:{command.command_id}:readback",),
        )
        self._receipts[command.command_id] = receipt
        return receipt

    def readback(self, command_id: str) -> SimulationReceipt:
        try:
            return self._receipts[command_id]
        except KeyError as exc:
            raise LookupError("simulation receipt not found") from exc

    def simulate_rollback(self, command_id: str) -> SimulationReceipt:
        try:
            before_revision, previous_objects = self._history[command_id]
        except KeyError as exc:
            raise LookupError("simulation history not found") from exc

        current = self.snapshot()
        self._objects = previous_objects
        self.revision = before_revision
        restored = self.snapshot()
        receipt = SimulationReceipt(
            command_id=command_id,
            status="SIM_ROLLED_BACK",
            before_revision=current.revision,
            after_revision=restored.revision,
            before_hash=current.state_hash,
            after_hash=restored.state_hash,
            evidence_refs=(f"simulation:{command_id}:rollback",),
        )
        self._receipts[command_id] = receipt
        return receipt
