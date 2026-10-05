"""Core platform entities for the first electrical journey (E-002, plan pp.24, 98)."""
from __future__ import annotations

from datetime import datetime
from enum import Enum
import math

from pydantic import BaseModel, ConfigDict, Field, model_validator

from .baselines import SHA256_PATTERN
from .quantities import Dimension, Quantity, require_dimension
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
    revision_id: str = Field(min_length=1)
    project_id: str = Field(min_length=1)
    number: int = Field(ge=1)
    parent_revision_id: str | None = None
    status: RevisionStatus = RevisionStatus.DRAFT
    snapshot_hash: str | None = Field(default=None, pattern=SHA256_PATTERN)
    created_at: datetime

    @model_validator(mode="after")
    def _rules(self) -> "Revision":
        if self.number > 1 and not self.parent_revision_id:
            raise ValueError("revisions after the first need parent_revision_id")
        if self.status in (RevisionStatus.APPROVED, RevisionStatus.ISSUED) and not self.snapshot_hash:
            raise ValueError("approved/issued revisions are bound to an immutable snapshot hash")
        return self


class Space(_Frozen):
    space_id: str = Field(min_length=1)
    project_id: str
    revision_id: str
    level_id: str
    name: str | None = None
    use: str | None = None
    area: Quantity | None = None
    boundary_ref: str | None = None
    confirmed: bool = False  # unconfirmed rooms are shown as such and never treated as certain
    source_refs: list[str] = Field(default_factory=list)

    @model_validator(mode="after")
    def _dims(self) -> "Space":
        require_dimension(self.area, Dimension.AREA, "area")
        return self


class Load(_Frozen):
    load_id: str = Field(min_length=1)
    object_id: str = Field(min_length=1)
    active_power: Quantity
    power_factor: float | None = Field(default=None, gt=0.0, le=1.0)
    apparent_power: Quantity | None = None
    phases: int
    voltage: Quantity
    circuit_id: str | None = None

    @model_validator(mode="after")
    def _rules(self) -> "Load":
        require_dimension(self.active_power, Dimension.ACTIVE_POWER, "active_power")
        require_dimension(self.apparent_power, Dimension.APPARENT_POWER, "apparent_power")
        require_dimension(self.voltage, Dimension.VOLTAGE, "voltage")
        if self.phases not in (1, 2, 3):
            raise ValueError("phases must be 1, 2 or 3")
        if self.power_factor is None and self.apparent_power is None:
            raise ValueError("give power_factor or apparent_power; it is never assumed")
        if self.apparent_power is not None:
            if self.active_power.basis != self.apparent_power.basis:
                raise ValueError("active_power and apparent_power must use the same power basis")
            p = self.active_power.si_value()
            s = self.apparent_power.si_value()
            if p > s * (1 + 1e-9):
                raise ValueError("active power cannot exceed apparent power")
            if self.power_factor is not None:
                if s == 0:
                    raise ValueError("power_factor is undefined when apparent_power is zero")
                if not math.isclose(p / s, self.power_factor, rel_tol=1e-9, abs_tol=1e-12):
                    raise ValueError("power_factor contradicts active_power/apparent_power")
        return self


class JobStatus(str, Enum):
    QUEUED = "QUEUED"
    RUNNING = "RUNNING"
    SUCCEEDED = "SUCCEEDED"
    FAILED = "FAILED"
    CANCELLED = "CANCELLED"
    OUTCOME_UNKNOWN = "OUTCOME_UNKNOWN"


class Job(_Frozen):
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
    artifact_id: str = Field(min_length=1)
    project_id: str
    revision_id: str
    kind: str = Field(min_length=1)
    file_format: FileFormat
    sha256: str = Field(pattern=SHA256_PATTERN)
    size_bytes: int = Field(ge=0)
    draft: bool = True  # drafts are watermarked; issued artifacts need QA + approval (MASTER invariant 11)
    manifest_id: str | None = Field(default=None, min_length=1)
    qa_check_ids: list[str] = Field(default_factory=list)
    approval_refs: list[str] = Field(default_factory=list)
    source_object_ids: list[str] = Field(default_factory=list)

    @model_validator(mode="after")
    def _issue_evidence(self) -> "Artifact":
        if not self.draft:
            if not self.manifest_id:
                raise ValueError("a non-draft artifact needs an immutable issue manifest")
            if not self.qa_check_ids:
                raise ValueError("a non-draft artifact needs current QA check references")
            if not self.approval_refs:
                raise ValueError("a non-draft artifact needs authorised approval references")
        return self
