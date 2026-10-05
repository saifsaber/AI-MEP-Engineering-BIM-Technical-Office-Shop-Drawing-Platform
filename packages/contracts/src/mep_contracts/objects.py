"""Canonical engineering object with lifecycle facets and lineage (plan pp.25–26, 115; MASTER invariants 2, 14).

One stable `object_id` from creation. Design, BIM, shop and As-Built are facets of the same object, not separate
objects. Changes create a new revision of the same object. Splits create new objects that record `derived_from`.
Deletion is a tombstone. Native IDs (Revit UniqueId, DWG handle, IFC GlobalId) are bindings, never identity.
"""
from __future__ import annotations

import re
import uuid
from datetime import datetime
from enum import Enum

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from .quantities import Dimension, Quantity, require_dimension
from .stages import ProjectStage

OBJECT_ID_PATTERN = r"^obj_[0-9a-f]{32}$"


def new_object_id() -> str:
    return f"obj_{uuid.uuid4().hex}"


class LifecycleState(str, Enum):
    PLANNED = "planned"
    RELEASED = "released"
    INSTALLED_PENDING_VERIFICATION = "installed_pending_verification"
    VERIFIED_AS_BUILT = "verified_as_built"


class NativeHost(str, Enum):
    REVIT = "REVIT"
    AUTOCAD = "AUTOCAD"
    IFC = "IFC"
    NAVISWORKS = "NAVISWORKS"


class _Frozen(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")


class DesignFacet(_Frozen):
    type_code: str | None = None
    load: Quantity | None = None
    color_temperature: Quantity | None = None
    requirement_refs: list[str] = Field(default_factory=list)

    @model_validator(mode="after")
    def _dims(self) -> "DesignFacet":
        require_dimension(self.load, Dimension.ACTIVE_POWER, "design.load")
        require_dimension(self.color_temperature, Dimension.COLOR_TEMPERATURE, "design.color_temperature")
        return self


class BimFacet(_Frozen):
    family_version_id: str | None = None
    type_id: str | None = None
    host_object_id: str | None = None
    connector_ids: list[str] = Field(default_factory=list)
    emergency: bool | None = None
    circuit_id: str | None = None
    control_group_id: str | None = None


class Point3(_Frozen):
    x: float
    y: float
    z: float
    unit: str
    coordinate_system_id: str

    @field_validator("unit")
    @classmethod
    def _length_unit(cls, v: str) -> str:
        require_dimension(Quantity(value=0.0, unit=v, basis="geometric"), Dimension.LENGTH, "position.unit")
        return v


class ShopFacet(_Frozen):
    position: Point3 | None = None
    elevation: Quantity | None = None
    route_ids: list[str] = Field(default_factory=list)
    tag_ref: str | None = None
    dimension_refs: list[str] = Field(default_factory=list)
    installation_data: dict[str, str] = Field(default_factory=dict)

    @model_validator(mode="after")
    def _dims(self) -> "ShopFacet":
        require_dimension(self.elevation, Dimension.LENGTH, "shop.elevation")
        return self


class AsBuiltFacet(_Frozen):
    evidence_ids: list[str] = Field(default_factory=list)
    deviation_ids: list[str] = Field(default_factory=list)
    verified_at: datetime | None = None
    accepted_by: str | None = None


class NativeBinding(_Frozen):
    host: NativeHost
    native_document_id: str
    native_element_id: str | None = None
    native_unique_id: str
    model_revision: str


class LineageKind(str, Enum):
    SPLIT = "SPLIT"
    MERGE = "MERGE"
    REALIZATION = "REALIZATION"
    REPLACEMENT = "REPLACEMENT"


class Lineage(_Frozen):
    kind: LineageKind
    derived_from: list[str] = Field(min_length=1)

    @field_validator("derived_from")
    @classmethod
    def _ids(cls, v: list[str]) -> list[str]:
        for i in v:
            if not re.match(OBJECT_ID_PATTERN, i):
                raise ValueError(f"invalid object id in derived_from: {i}")
        return v


class Relation(_Frozen):
    kind: str = Field(min_length=1)  # e.g. fed_by, hosted_by, on_route, in_space
    target_id: str = Field(min_length=1)


class Tombstone(_Frozen):
    reason: str = Field(min_length=1)
    at: datetime
    actor_id: str


class Provenance(_Frozen):
    source_refs: list[str] = Field(default_factory=list)
    created_by: str
    created_at: datetime


class EngineeringObject(_Frozen):
    object_id: str = Field(pattern=OBJECT_ID_PATTERN)
    project_id: str = Field(min_length=1)
    revision: int = Field(ge=1)
    category: str = Field(min_length=1)
    stage: ProjectStage
    lifecycle_state: LifecycleState = LifecycleState.PLANNED
    design: DesignFacet = Field(default_factory=DesignFacet)
    bim: BimFacet | None = None
    shop: ShopFacet | None = None
    as_built: AsBuiltFacet | None = None
    relations: list[Relation] = Field(default_factory=list)
    provenance: Provenance
    rule_baseline_id: str | None = None
    approval_refs: list[str] = Field(default_factory=list)
    native_bindings: list[NativeBinding] = Field(default_factory=list)
    lineage: Lineage | None = None
    supersedes_revision: int | None = None
    tombstone: Tombstone | None = None
    valid_from: datetime

    @model_validator(mode="after")
    def _rules(self) -> "EngineeringObject":
        keys = [(b.host, b.native_document_id, b.native_unique_id) for b in self.native_bindings]
        if len(keys) != len(set(keys)):
            raise ValueError("duplicate native binding (host, document, unique id)")
        verified = self.lifecycle_state is LifecycleState.VERIFIED_AS_BUILT
        if verified or self.stage is ProjectStage.AS_BUILT:
            ab = self.as_built
            if ab is None or not ab.evidence_ids or not ab.accepted_by or ab.verified_at is None:
                raise ValueError("As-Built needs field/installation evidence, a verifier and a date (a shop model is not As-Built)")
        if self.supersedes_revision is not None and self.supersedes_revision >= self.revision:
            raise ValueError("supersedes_revision must be an earlier revision")
        return self

    def evolve(self, **changes: object) -> "EngineeringObject":
        """New revision of the same object (same identity). Identity fields cannot be changed."""
        for forbidden in ("object_id", "project_id", "revision", "lineage"):
            if forbidden in changes:
                raise ValueError(f"'{forbidden}' cannot change in evolve(); split or replace instead")
        data = self.model_dump()
        data.update({k: (v.model_dump() if isinstance(v, BaseModel) else v) for k, v in changes.items()})
        data["revision"] = self.revision + 1
        data["supersedes_revision"] = self.revision
        return EngineeringObject.model_validate(data)

    def split(self, parts: int, created_by: str, at: datetime) -> list["EngineeringObject"]:
        """Split one device into several: new identities that record where they came from."""
        if parts < 2:
            raise ValueError("a split needs at least 2 parts")
        base = self.model_dump(exclude={"object_id", "revision", "lineage", "native_bindings",
                                        "supersedes_revision", "provenance", "valid_from"})
        out = []
        for _ in range(parts):
            out.append(EngineeringObject.model_validate({
                **base, "object_id": new_object_id(), "revision": 1,
                "lineage": {"kind": LineageKind.SPLIT, "derived_from": [self.object_id]},
                "provenance": {"source_refs": [f"split:{self.object_id}@{self.revision}"], "created_by": created_by,
                               "created_at": at},
                "valid_from": at}))
        return out

    def tombstoned(self, reason: str, actor_id: str, at: datetime) -> "EngineeringObject":
        """Delete by tombstone: history and calculations stay, the object is marked removed."""
        return self.evolve(tombstone=Tombstone(reason=reason, at=at, actor_id=actor_id))
