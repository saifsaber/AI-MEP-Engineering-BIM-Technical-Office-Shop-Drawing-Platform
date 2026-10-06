"""Versioned Revit family/content manifest for T-007."""
from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from mep_contracts.commands import FamilyInfo
from mep_contracts.connectors import Phases
from mep_contracts.quantities import Dimension, Quantity, dimension_field, require_dimension


class FamilyContentManifest(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    content_id: str = Field(min_length=1)
    family_guid: str = Field(min_length=1)
    version: str = Field(min_length=1)
    approved: bool = False
    supported_hosts: frozenset[str] = Field(min_length=1)
    type_ids: frozenset[str] = Field(min_length=1)
    parameter_bindings: dict[str, Literal["type", "instance"]] = Field(default_factory=dict)
    connector_voltage: Quantity | None = dimension_field(Dimension.VOLTAGE)
    connector_phases: Phases | None = None
    content_hash: str = Field(pattern=r"^sha256:[0-9a-f]{64}$")

    @model_validator(mode="after")
    def _connector_pair(self) -> "FamilyContentManifest":
        require_dimension(self.connector_voltage, Dimension.VOLTAGE, "connector_voltage")
        if (self.connector_voltage is None) != (self.connector_phases is None):
            raise ValueError("connector voltage and phases are either both known or both unknown")
        return self

    @property
    def family_version_id(self) -> str:
        return f"{self.content_id}@{self.version}"

    def to_family_info(self) -> FamilyInfo:
        return FamilyInfo(
            family_version_id=self.family_version_id,
            type_ids=sorted(self.type_ids),
            connector_voltage=self.connector_voltage,
            connector_phases=self.connector_phases,
            approved=self.approved,
        )
