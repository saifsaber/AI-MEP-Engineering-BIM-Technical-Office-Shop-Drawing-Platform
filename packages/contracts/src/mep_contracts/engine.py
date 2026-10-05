"""Engine request/result envelopes (plan p.27).

Engines take an explicit snapshot and pinned configuration and return a typed result or typed error. They never open
a chat to look for missing values and never write to the production database.
"""
from __future__ import annotations

from enum import Enum
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, model_validator

SNAPSHOT_HASH = r"^sha256:[0-9a-f]{64}$"


class VersionRef(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    id: str = Field(min_length=1)
    version: str = Field(min_length=1)


class RunMode(str, Enum):
    DRAFT = "draft"
    PROFESSIONAL = "professional"


class EngineRequest(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    schema_version: str = "1.0"
    project_id: str = Field(min_length=1)
    revision_id: str = Field(min_length=1)
    input_snapshot_hash: str = Field(pattern=SNAPSHOT_HASH)
    engine: VersionRef
    rule_pack: VersionRef
    baseline_set_id: str | None = None
    mode: RunMode = RunMode.DRAFT
    entities: list[str] = Field(min_length=1)
    options: dict[str, Any] = Field(default_factory=dict)

    @model_validator(mode="after")
    def _professional(self) -> "EngineRequest":
        if self.mode is RunMode.PROFESSIONAL:
            if not self.baseline_set_id:
                raise ValueError("professional runs need a pinned baseline_set_id")
            if self.rule_pack.id.startswith("DEMO_NON_REGULATORY"):
                raise ValueError("the demo rule pack cannot be used in professional mode")
        return self


class Severity(str, Enum):
    BLOCKER = "blocker"
    ERROR = "error"
    WARNING = "warning"
    INFO = "info"


class Issue(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    code: str = Field(pattern=r"^[A-Z][A-Z0-9_]+$")
    entity_id: str | None = None
    severity: Severity
    required_field: str | None = None
    message: str | None = None


class RunStatus(str, Enum):
    COMPLETED = "completed"
    BLOCKED_MISSING_INPUT = "blocked_missing_input"
    FAILED = "failed"
    CANCELLED = "cancelled"


class Provenance(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    input_snapshot_hash: str = Field(pattern=SNAPSHOT_HASH)
    engine: VersionRef
    rule_pack: VersionRef
    baseline_set_id: str | None = None


class EngineResult(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    run_id: str = Field(min_length=1)
    status: RunStatus
    results: list[dict[str, Any]] = Field(default_factory=list)
    issues: list[Issue] = Field(default_factory=list)
    provenance: Provenance

    @model_validator(mode="after")
    def _status(self) -> "EngineResult":
        if self.status is RunStatus.BLOCKED_MISSING_INPUT:
            if self.results:
                raise ValueError("a blocked run returns no results (missing input is not zero)")
            if not any(i.severity is Severity.BLOCKER and i.required_field for i in self.issues):
                raise ValueError("a blocked run must name the missing field in a blocker issue")
        if self.status is RunStatus.FAILED and not self.issues:
            raise ValueError("a failed run must say why")
        return self
