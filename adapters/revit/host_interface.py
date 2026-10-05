"""Native Revit host boundary for T-007.

The in-memory adapter in this file exists only to test orchestration semantics.
It can never satisfy native Revit acceptance evidence.
"""
from __future__ import annotations

from dataclasses import dataclass
from hashlib import sha256
import json
from typing import Protocol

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
class HostReceipt:
    command_id: str
    status: str
    before_revision: str
    after_revision: str | None
    before_hash: str
    after_hash: str
    evidence_refs: tuple[str, ...]
    evidence_class: str


class RevitHostAdapter(Protocol):
    capability: HostCapability
    evidence_class: str

    def snapshot(self) -> HostSnapshot: ...
    def dry_run(self, command_id: str, payload: dict[str, object]) -> HostReceipt: ...
    def apply(self, command_id: str, payload: dict[str, object]) -> HostReceipt: ...
    def readback(self, command_id: str) -> HostReceipt: ...
    def rollback(self, command_id: str) -> HostReceipt: ...


def require_native_acceptance(adapter: RevitHostAdapter) -> None:
    require_native_host(adapter.capability)
    if adapter.evidence_class != "NATIVE_REVIT":
        raise NativeEvidenceBlocked("BLOCKED_NON_NATIVE_EVIDENCE")


class InMemoryFakeRevitAdapter:
    """Deterministic fake host for tests; NEVER native acceptance evidence."""

    evidence_class = "SIMULATION_ONLY"

    def __init__(self, model_id: str = "model-demo", revision: str = "rev-1") -> None:
        self.capability = HostCapability(
            available=False,
            licensed=False,
            version=None,
            reason="in-memory fake adapter; not a Revit host",
        )
        self.model_id = model_id
        self.revision = revision
        self._objects: dict[str, dict[str, object]] = {}
        self._history: dict[str, tuple[str, dict[str, dict[str, object]], HostReceipt]] = {}
        self._receipts: dict[str, HostReceipt] = {}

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

    def dry_run(self, command_id: str, payload: dict[str, object]) -> HostReceipt:
        before = self.snapshot()
        receipt = HostReceipt(
            command_id=command_id,
            status="DRY_RUN_OK",
            before_revision=before.revision,
            after_revision=before.revision,
            before_hash=before.state_hash,
            after_hash=before.state_hash,
            evidence_refs=(f"simulation:{command_id}:dry-run",),
            evidence_class=self.evidence_class,
        )
        self._receipts[command_id] = receipt
        return receipt

    def apply(self, command_id: str, payload: dict[str, object]) -> HostReceipt:
        if command_id in self._history:
            return self._receipts[command_id]
        before = self.snapshot()
        self._history[command_id] = (
            before.revision,
            json.loads(json.dumps(self._objects)),
            HostReceipt(
                command_id=command_id,
                status="PENDING",
                before_revision=before.revision,
                after_revision=None,
                before_hash=before.state_hash,
                after_hash=before.state_hash,
                evidence_refs=(),
                evidence_class=self.evidence_class,
            ),
        )
        object_id = str(payload.get("object_id") or "")
        if not object_id:
            raise ValueError("fake apply needs object_id")
        self._objects[object_id] = dict(payload)
        revision_number = int(self.revision.split("-")[-1]) if self.revision.split("-")[-1].isdigit() else 1
        self.revision = f"rev-{revision_number + 1}"
        after = self.snapshot()
        receipt = HostReceipt(
            command_id=command_id,
            status="APPLIED",
            before_revision=before.revision,
            after_revision=after.revision,
            before_hash=before.state_hash,
            after_hash=after.state_hash,
            evidence_refs=(f"simulation:{command_id}:readback",),
            evidence_class=self.evidence_class,
        )
        self._receipts[command_id] = receipt
        return receipt

    def readback(self, command_id: str) -> HostReceipt:
        if command_id not in self._receipts:
            raise LookupError("command receipt not found")
        return self._receipts[command_id]

    def rollback(self, command_id: str) -> HostReceipt:
        if command_id not in self._history:
            raise LookupError("command history not found")
        before_revision, previous_objects, applied = self._history[command_id]
        current_hash = self._hash()
        self._objects = previous_objects
        self.revision = before_revision
        restored = self.snapshot()
        receipt = HostReceipt(
            command_id=command_id,
            status="ROLLED_BACK",
            before_revision=applied.after_revision or before_revision,
            after_revision=restored.revision,
            before_hash=current_hash,
            after_hash=restored.state_hash,
            evidence_refs=(f"simulation:{command_id}:rollback",),
            evidence_class=self.evidence_class,
        )
        self._receipts[command_id] = receipt
        return receipt
