"""Pinned baseline set (plan pp.25, 48). Approved baselines are immutable; changes create a new set."""
from __future__ import annotations

import re
from datetime import datetime
from enum import Enum

from pydantic import BaseModel, ConfigDict, Field, model_validator

from ._schema import present, rule, rules, when
from ._immutable import freeze

SHA256_PATTERN = r"^sha256:[0-9a-f]{64}$"
COMPONENTS = ("code_snapshot", "authority_profile", "template_set", "bim_standard", "workflow_version")


class BaselineStatus(str, Enum):
    DRAFT = "DRAFT"
    APPROVED = "APPROVED"
    SUPERSEDED = "SUPERSEDED"


class BaselineSet(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid", json_schema_extra=rules(
        rule(when("status", "APPROVED"), {"allOf": [
            present("approved_by", "approved_at"), {"properties": {"approved_by": {"minLength": 1}}},
            {"required": ["hashes"], "properties": {"hashes": {"required": list(COMPONENTS)}}}]})))

    baseline_set_id: str = Field(min_length=1)
    project_id: str = Field(min_length=1)
    code_snapshot_id: str
    authority_profile_id: str
    template_set_id: str
    bim_standard_id: str
    workflow_version: str
    hashes: dict[str, str] = Field(default_factory=dict, json_schema_extra={
        "propertyNames": {"enum": list(COMPONENTS)},
        "additionalProperties": {"type": "string", "pattern": SHA256_PATTERN}})
    status: BaselineStatus = BaselineStatus.DRAFT
    approved_by: str | None = None
    approved_at: datetime | None = None
    supersedes: str | None = None
    non_regulatory_demo: bool = False

    @model_validator(mode="after")
    def _rules(self) -> "BaselineSet":
        for key, value in self.hashes.items():
            if key not in COMPONENTS:
                raise ValueError(f"unknown baseline component '{key}'")
            if not re.match(SHA256_PATTERN, value):
                raise ValueError(f"hash for {key} must look like sha256:<64 hex>")
        if self.status is BaselineStatus.APPROVED:
            if not self.approved_by or self.approved_at is None:
                raise ValueError("an APPROVED baseline needs approved_by and approved_at")
            missing = [c for c in COMPONENTS if c not in self.hashes]
            if missing:
                raise ValueError(f"an APPROVED baseline needs hashes for {missing}")
        return freeze(self)

    @property
    def professional_use_allowed(self) -> bool:
        """Professional runs need an approved, non-demo baseline (plan p.46)."""
        return self.status is BaselineStatus.APPROVED and not self.non_regulatory_demo
