"""Core platform entities for the first electrical journey (E-002, plan pp.24, 98)."""
from __future__ import annotations

import math
from datetime import datetime
from enum import Enum

from pydantic import BaseModel, ConfigDict, Field, model_validator

from ._schema import non_empty, present, rule, rules, when, when_in
from .baselines import SHA256_PATTERN
from .connectors import Phases
from .quantities import Dimension, Quantity, dimension_field, require_dimension
from .stages import FileFormat, ProjectStage


class _Frozen(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")


class Project(_Frozen):
    project_id: str = Field(min_length=1)
    tenant_id: str = Field(min_length=1)
    name: str = Field(min_length=1)
    stage: ProjectStage
    jurisdiction_profile_id: str | None = None  # None: exploration only, no professional runs
    baseline_set_id: str | None = None
    created_at: datetime


class RevisionStatus(str, Enum):
    DRAFT = "DRAFT"
    APPROVED = "APPROVED"
    ISSUED = "ISSUED"
    SUPERSEDED = "SUPERSEDED"


class Revision(_Frozen):
    """Approved and issued revisions are bound to a snapshot and to their approvals (MASTER invariant 11)."""
    model_config = ConfigDict(frozen=True, extra="forbid", json_schema_extra=rules(
        rule(when_in("status", ["APPROVED", "ISSUED"]), {"allOf": [present("snapshot_hash"),
                                                                 non_empty("approval_refs")]}),
        rule({"properties": {"number": {"minimum": 2}}, "required": ["number"]},
             non_empty("parent_revision_id"))))

    revision_id: str = Field(min_length=1)
    project_id: str = Field(min_length=1)
    number: int = Field(ge=1)
    parent_revision_id: str | None = None
    status: RevisionStatus = RevisionStatus.DRAFT
    snapshot_hash: str | None = Field(default=None, pattern=SHA256_PATTERN)
    approval_refs: list[str] = Field(default_factory=list)
    created_at: datetime

    @model_validator(mode="after")
    def _rules(self) -> "Revision":
        if self.number > 1 and not self.parent_revision_id:
            raise ValueError("revisions after the first need parent_revision_id")
        if self.status in (RevisionStatus.APPROVED, RevisionStatus.ISSUED):
            if not self.snapshot_hash:
                raise ValueError("approved/issued revisions are bound to an immutable snapshot hash")
            if not self.approval_refs:
                raise ValueError("approved/issued revisions need their approval references")
        return self


class Space(_Frozen):
    space_id: str = Field(min_length=1)
    project_id: str
    revision_id: str
    level_id: str
    name: str | None = None
    use: str | None = None
    area: Quantity | None = dimension_field(Dimension.AREA)
    boundary_ref: str | None = None
    confirmed: bool = False  # unconfirmed rooms are shown as such and never treated as certain
    source_refs: list[str] = Field(default_factory=list)

    @model_validator(mode="after")
    def _dims(self) -> "Space":
        require_dimension(self.area, Dimension.AREA, "area")
        return self


class Load(_Frozen):
    """P, power factor and S: give P with PF or S. If all three are given they must agree (P = PF x S); the power
    factor is never assumed. Only floating-point noise (1e-9 relative) is tolerated; no engineering tolerance."""
    model_config = ConfigDict(frozen=True, extra="forbid", json_schema_extra=rules(
        {"anyOf": [present("power_factor"), present("apparent_power")]}))

    load_id: str = Field(min_length=1)
    object_id: str = Field(min_length=1)
    active_power: Quantity = dimension_field(Dimension.ACTIVE_POWER, required=True)
    power_factor: float | None = Field(default=None, gt=0.0, le=1.0, strict=True)
    apparent_power: Quantity | None = dimension_field(Dimension.APPARENT_POWER)
    phases: Phases
    voltage: Quantity = dimension_field(Dimension.VOLTAGE, required=True)
    circuit_id: str | None = None

    @model_validator(mode="after")
    def _rules(self) -> "Load":
        require_dimension(self.active_power, Dimension.ACTIVE_POWER, "active_power")
        require_dimension(self.apparent_power, Dimension.APPARENT_POWER, "apparent_power")
        require_dimension(self.voltage, Dimension.VOLTAGE, "voltage")
        if self.power_factor is None and self.apparent_power is None:
            raise ValueError("give power_factor or apparent_power; it is never assumed")
        p = self.active_power.si_value()
        if self.apparent_power is not None:
            s = self.apparent_power.si_value()
            if p > s * (1 + 1e-9):
                raise ValueError("active power cannot exceed apparent power")
            if self.power_factor is not None and not math.isclose(p, self.power_factor * s, rel_tol=1e-9):
                raise ValueError("active power, power factor and apparent power disagree (P must equal PF x S)")
        return self


class JobStatus(str, Enum):
    QUEUED = "QUEUED"
    RUNNING = "RUNNING"
    SUCCEEDED = "SUCCEEDED"
    FAILED = "FAILED"
    CANCELLED = "CANCELLED"
    OUTCOME_UNKNOWN = "OUTCOME_UNKNOWN"


class Job(_Frozen):
    model_config = ConfigDict(frozen=True, extra="forbid", json_schema_extra=rules(
        rule(when("status", "RUNNING"), present("lease_owner", "lease_expires_at"))))

    job_id: str = Field(min_length=1)
    project_id: str
    tenant_id: str
    kind: str = Field(min_length=1)
    status: JobStatus = JobStatus.QUEUED
    idempotency_key: str = Field(min_length=8)
    input_hash: str = Field(pattern=SHA256_PATTERN)
    engine_version: str
    attempt: int = Field(default=1, ge=1)
    actor_id: str
    lease_owner: str | None = None
    lease_expires_at: datetime | None = None
    artifact_ids: list[str] = Field(default_factory=list)

    @model_validator(mode="after")
    def _lease(self) -> "Job":
        if self.status is JobStatus.RUNNING and (not self.lease_owner or self.lease_expires_at is None):
            raise ValueError("a running job needs a lease owner and expiry")
        return self


class Artifact(_Frozen):
    """Drafts are watermarked. An issued artifact (draft=False) belongs to an issue manifest and carries its
    approvals (MASTER invariant 11, review C-12)."""
    model_config = ConfigDict(frozen=True, extra="forbid", json_schema_extra=rules(
        rule(when("draft", False), {"allOf": [non_empty("manifest_id"), non_empty("approval_refs")]})))

    artifact_id: str = Field(min_length=1)
    project_id: str
    revision_id: str
    kind: str = Field(min_length=1)
    file_format: FileFormat
    sha256: str = Field(pattern=SHA256_PATTERN)
    size_bytes: int = Field(ge=0)
    draft: bool = Field(default=True, strict=True)
    manifest_id: str | None = None
    approval_refs: list[str] = Field(default_factory=list)
    source_object_ids: list[str] = Field(default_factory=list)

    @model_validator(mode="after")
    def _issued(self) -> "Artifact":
        if not self.draft and (not self.manifest_id or not self.approval_refs):
            raise ValueError("an issued (non-draft) artifact needs its issue manifest and approval references")
        return self
