"""Engine request/result envelopes (plan pp.27, 111).

Engines take an explicit snapshot and pinned configuration and return a typed result or typed error. They never open
a chat to look for missing values and never write to the production database. Every run records its input snapshot,
engine, method, rule pack, catalog, outputs (with units) and limitations (p.111, review C-07).
"""
from __future__ import annotations

from enum import Enum
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, model_validator

from ._schema import non_empty, present, rule, rules, when
from .checks import Check
from .quantities import NonNumericText, Quantity

SNAPSHOT_HASH = r"^sha256:[0-9a-f]{64}$"
DEMO_PACK_MARK = "DEMO_NON_REGULATORY"


class VersionRef(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    id: str = Field(min_length=1)
    version: str = Field(min_length=1)


class RulePackRef(VersionRef):
    """A rule pack. Demo packs are flagged explicitly; a demo-like name is treated as a demo pack too."""
    non_regulatory_demo: bool = False

    @property
    def is_demo(self) -> bool:
        return self.non_regulatory_demo or DEMO_PACK_MARK in self.id.upper()


class RunMode(str, Enum):
    DRAFT = "draft"
    PROFESSIONAL = "professional"


_DEMO_NAME = {"pattern": "[Dd][Ee][Mm][Oo]_[Nn][Oo][Nn]_[Rr][Ee][Gg][Uu][Ll][Aa][Tt][Oo][Rr][Yy]"}
_REQUEST_RULES = rules(rule(when("mode", "professional"), {"allOf": [
    non_empty("baseline_set_id"),
    {"properties": {"rule_pack": {"properties": {"non_regulatory_demo": {"const": False},
                                                 "id": {"not": _DEMO_NAME}}}}}]}))


class EngineRequest(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid", json_schema_extra=_REQUEST_RULES)

    schema_version: str = "1.0"
    project_id: str = Field(min_length=1)
    revision_id: str = Field(min_length=1)
    input_snapshot_hash: str = Field(pattern=SNAPSHOT_HASH)
    engine: VersionRef
    rule_pack: RulePackRef
    catalog: VersionRef | None = None
    baseline_set_id: str | None = None
    mode: RunMode = RunMode.DRAFT
    entities: list[str] = Field(min_length=1)
    options: dict[str, Any] = Field(default_factory=dict)

    @model_validator(mode="after")
    def _professional(self) -> "EngineRequest":
        if self.mode is RunMode.PROFESSIONAL:
            if not self.baseline_set_id:
                raise ValueError("professional runs need a pinned baseline_set_id")
            if self.rule_pack.is_demo:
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
    """What produced the outputs (p.111). `limitations` is required, even when empty, so it is never forgotten."""
    model_config = ConfigDict(frozen=True, extra="forbid")

    input_snapshot_hash: str = Field(pattern=SNAPSHOT_HASH)
    engine: VersionRef
    method: VersionRef
    rule_pack: RulePackRef
    catalog: VersionRef | None = None
    baseline_set_id: str | None = None
    limitations: list[str]


class ResultItem(BaseModel):
    """One typed output: a quantity with unit and basis, a text value (e.g. a selected catalogue item), or a check."""
    model_config = ConfigDict(frozen=True, extra="forbid", json_schema_extra=rules(
        {"anyOf": [present("quantity"), present("text"), present("check")]}))

    entity_id: str = Field(min_length=1)
    name: str = Field(pattern=r"^[a-z][a-z0-9_]*$")
    quantity: Quantity | None = None
    text: NonNumericText | None = None
    check: Check | None = None

    @model_validator(mode="after")
    def _one_value(self) -> "ResultItem":
        if self.quantity is None and self.text is None and self.check is None:
            raise ValueError("a result item carries a quantity, a text value or a check")
        return self


_BLOCKER_ISSUE = {"properties": {"severity": {"const": "blocker"}}, "required": ["severity"]}
_RESULT_RULES = rules(
    rule(when("status", "blocked_missing_input"), {"allOf": [
        {"properties": {"results": {"maxItems": 0}}},
        {"required": ["issues"], "properties": {"issues": {"contains": {
            "allOf": [_BLOCKER_ISSUE, non_empty("required_field")]}}}}]}),
    rule(when("status", "completed"), {"properties": {"issues": {"not": {"contains": _BLOCKER_ISSUE}}}}),
    rule(when("status", "failed"), non_empty("issues")),
)


class EngineResult(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid", json_schema_extra=_RESULT_RULES)

    run_id: str = Field(min_length=1)
    status: RunStatus
    results: list[ResultItem] = Field(default_factory=list)
    issues: list[Issue] = Field(default_factory=list)
    provenance: Provenance

    @model_validator(mode="after")
    def _status(self) -> "EngineResult":
        blockers = [i for i in self.issues if i.severity is Severity.BLOCKER]
        if self.status is RunStatus.BLOCKED_MISSING_INPUT:
            if self.results:
                raise ValueError("a blocked run returns no results (missing input is not zero)")
            if not any(i.required_field for i in blockers):
                raise ValueError("a blocked run must name the missing field in a blocker issue")
        if self.status is RunStatus.COMPLETED and blockers:
            raise ValueError("a completed run cannot carry blocker issues")
        if self.status is RunStatus.FAILED and not self.issues:
            raise ValueError("a failed run must say why")
        return self
