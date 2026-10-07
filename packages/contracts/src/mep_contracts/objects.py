"""Canonical engineering object with lifecycle facets and lineage (plan pp.25–26, 115; MASTER invariants 2, 14).

One stable `object_id` from creation. Design, BIM, shop and As-Built are facets of the same object, not separate
objects. Changes create a new revision of the same object. Splits create new objects that record `derived_from`.
Deletion is a tombstone. Native IDs (Revit UniqueId, DWG handle, IFC GlobalId) are bindings, never identity.

Revision rules (review C-02, C-04):
- `evolve` keeps identity and category, never undeletes, never moves the stage or lifecycle backwards, and needs a
  new `valid_from`. A semantic change (stage, design, BIM, shop, relations, rule baseline) drops the approvals, which
  belonged to the previous revision, and turns a verified As-Built back into "installed, pending verification" unless
  new As-Built evidence comes with the change.
- `split` and `replace` create new identities with lineage and close the parent with a tombstone. The new objects start
  planned, with no approvals, As-Built data, BIM/shop realization or native bindings, and the caller allocates each
  part's design data (loads are never copied, so they are never double-counted).
"""
from __future__ import annotations

import re
import uuid
from datetime import datetime
from enum import Enum

from pydantic import BaseModel, ConfigDict, Field, TypeAdapter, field_validator, model_validator

from ._schema import non_empty, present, rule, rules, when
from ._immutable import freeze
from .quantities import Dimension, Quantity, UnitSymbol, dimension_field, require_dimension, units_of
from .stages import STAGE_ORDER, ProjectStage

OBJECT_ID_PATTERN = r"^obj_[0-9a-f]{32}$"


def new_object_id() -> str:
    return f"obj_{uuid.uuid4().hex}"


class LifecycleState(str, Enum):
    PLANNED = "planned"
    RELEASED = "released"
    INSTALLED_PENDING_VERIFICATION = "installed_pending_verification"
    VERIFIED_AS_BUILT = "verified_as_built"


LIFECYCLE_ORDER: tuple[LifecycleState, ...] = tuple(LifecycleState)


class NativeHost(str, Enum):
    REVIT = "REVIT"
    AUTOCAD = "AUTOCAD"
    IFC = "IFC"
    NAVISWORKS = "NAVISWORKS"


class _Frozen(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    @model_validator(mode="after")
    def _immutable_collections(self):
        return freeze(self)


class DesignFacet(_Frozen):
    type_code: str | None = None
    load: Quantity | None = dimension_field(Dimension.ACTIVE_POWER)
    color_temperature: Quantity | None = dimension_field(Dimension.COLOR_TEMPERATURE)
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
    x: float = Field(strict=True)
    y: float = Field(strict=True)
    z: float = Field(strict=True)
    unit: UnitSymbol = Field(json_schema_extra={"enum": units_of(Dimension.LENGTH)})
    coordinate_system_id: str = Field(min_length=1)

    @field_validator("unit")
    @classmethod
    def _length_unit(cls, v: str) -> str:
        require_dimension(Quantity(value=0.0, unit=v, basis="geometric"), Dimension.LENGTH, "position.unit")
        return v


class ShopFacet(_Frozen):
    position: Point3 | None = None
    elevation: Quantity | None = dimension_field(Dimension.LENGTH)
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
    actor_id: str = Field(min_length=1)


class Restoration(_Frozen):
    """An explicit undelete: who, when, why, and the tombstone it lifted."""
    reason: str = Field(min_length=1)
    at: datetime
    actor_id: str = Field(min_length=1)
    lifted: Tombstone


class Provenance(_Frozen):
    source_refs: list[str] = Field(default_factory=list)
    created_by: str
    created_at: datetime


_AS_BUILT_RULE = {"allOf": [present("as_built"), {"properties": {"as_built": {
    "allOf": [present("verified_at", "accepted_by"), non_empty("evidence_ids"), non_empty("accepted_by")]}}}]}
_OBJECT_RULES = rules(rule(when("stage", "AS_BUILT"), _AS_BUILT_RULE),
                      rule(when("lifecycle_state", "verified_as_built"), _AS_BUILT_RULE))

# Fields a caller may not set through evolve(): identity, history, and the explicit delete/restore/split paths.
_EVOLVE_FORBIDDEN = ("object_id", "project_id", "revision", "lineage", "supersedes_revision", "tombstone",
                     "restoration", "category", "provenance", "valid_from")
# A change to any of these is a semantic change: approvals of the previous revision no longer apply.
_SEMANTIC = ("stage", "design", "bim", "shop", "as_built", "relations", "rule_baseline_id")


class EngineeringObject(_Frozen):
    model_config = ConfigDict(frozen=True, extra="forbid", json_schema_extra=_OBJECT_RULES)

    object_id: str = Field(pattern=OBJECT_ID_PATTERN)
    project_id: str = Field(min_length=1)
    revision: int = Field(ge=1, strict=True)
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
    restoration: Restoration | None = None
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

    # ---- revisions of the same object -------------------------------------------------------------------------
    def _next(self, data: dict, valid_from: datetime) -> "EngineeringObject":
        if valid_from < self.valid_from:
            raise ValueError("valid_from of a new revision cannot be earlier than the current one")
        data["revision"] = self.revision + 1
        data["supersedes_revision"] = self.revision
        data["valid_from"] = valid_from
        return EngineeringObject.model_validate(data)

    def evolve(self, *, valid_from: datetime, **changes: object) -> "EngineeringObject":
        """New revision of the same object (same identity and category). See the module docstring for the rules."""
        for forbidden in _EVOLVE_FORBIDDEN:
            if forbidden in changes:
                raise ValueError(f"'{forbidden}' cannot change in evolve(); use split(), replace(), tombstoned() "
                                 "or restore() instead")
        if self.tombstone is not None:
            raise ValueError("a tombstoned object does not evolve; restore() it explicitly first")
        data = self.model_dump()
        new = {k: (v.model_dump() if isinstance(v, BaseModel) else v) for k, v in changes.items()}
        semantic = [k for k in _SEMANTIC if k in new and _norm(k, new[k]) != _norm(k, data[k])]
        data.update(new)
        old_stage, new_stage = self.stage, ProjectStage(data["stage"])
        if STAGE_ORDER.index(new_stage) < STAGE_ORDER.index(old_stage):
            raise ValueError(f"stage cannot move back from {old_stage.value} to {new_stage.value}")
        old_life, new_life = self.lifecycle_state, LifecycleState(data["lifecycle_state"])
        downgrade = (old_life, new_life) == (LifecycleState.VERIFIED_AS_BUILT,
                                             LifecycleState.INSTALLED_PENDING_VERIFICATION)
        if LIFECYCLE_ORDER.index(new_life) < LIFECYCLE_ORDER.index(old_life) and not downgrade:
            raise ValueError(f"lifecycle cannot move back from {old_life.value} to {new_life.value}")
        if semantic:
            if "approval_refs" in new:
                raise ValueError("approvals belong to a revision: record them in a separate evolve() after the change")
            data["approval_refs"] = []
            if old_life is LifecycleState.VERIFIED_AS_BUILT:
                candidate = (AsBuiltFacet.model_validate(data["as_built"])
                             if data["as_built"] is not None else None)
                if candidate is not None and candidate.verified_at is not None and self.as_built.verified_at is not None:
                    if ((candidate.verified_at.utcoffset() is None)
                            != (self.as_built.verified_at.utcoffset() is None)):
                        raise ValueError("As-Built verification timestamps need comparable timezone information")
                newly_verified = ("as_built" in new and candidate is not None
                                  and candidate.verified_at is not None
                                  and candidate.verified_at > self.as_built.verified_at)
                if not newly_verified:
                    data["lifecycle_state"] = LifecycleState.INSTALLED_PENDING_VERIFICATION
                    evidence = candidate or self.as_built
                    data["as_built"] = {**evidence.model_dump(), "accepted_by": None, "verified_at": None}
        return self._next(data, valid_from)

    def tombstoned(self, reason: str, actor_id: str, at: datetime) -> "EngineeringObject":
        """Delete by tombstone: history and calculations stay, the object is marked removed."""
        if self.tombstone is not None:
            raise ValueError("already tombstoned")
        data = self.model_dump()
        data.update(tombstone={"reason": reason, "at": at, "actor_id": actor_id}, approval_refs=[])
        return self._next(data, at)

    def restore(self, reason: str, actor_id: str, at: datetime) -> "EngineeringObject":
        """Explicit undelete, recorded with the tombstone it lifts. Approvals do not come back."""
        if self.tombstone is None:
            raise ValueError("only a tombstoned object can be restored")
        data = self.model_dump()
        data.update(tombstone=None, approval_refs=[],
                    restoration={"reason": reason, "at": at, "actor_id": actor_id, "lifted": data["tombstone"]})
        return self._next(data, at)

    # ---- new identities derived from this one -----------------------------------------------------------------
    def _derive(self, kind: LineageKind, designs: list[DesignFacet], category: str, created_by: str, at: datetime,
                stage: ProjectStage | None) -> tuple["EngineeringObject", list["EngineeringObject"]]:
        if self.tombstone is not None:
            raise ValueError("a tombstoned object cannot be split or replaced")
        new_objects = [EngineeringObject(
            object_id=new_object_id(), project_id=self.project_id, revision=1, category=category,
            stage=stage or self.stage, design=d, rule_baseline_id=self.rule_baseline_id,
            lineage=Lineage(kind=kind, derived_from=[self.object_id]),
            provenance=Provenance(source_refs=[f"{kind.value.lower()}:{self.object_id}@{self.revision}"],
                                  created_by=created_by, created_at=at),
            valid_from=at) for d in designs]
        ids = ", ".join(o.object_id for o in new_objects)
        closed = self.tombstoned(f"{kind.value.lower()} into {ids}", created_by, at)
        return closed, new_objects

    def split(self, designs: list[DesignFacet], created_by: str, at: datetime,
              stage: ProjectStage | None = None) -> tuple["EngineeringObject", list["EngineeringObject"]]:
        """Split one object into parts. `designs` gives each part's design data (the caller allocates loads).
        Returns the parent closed by a tombstone, and the new parts."""
        if len(designs) < 2:
            raise ValueError("a split needs at least 2 parts")
        return self._derive(LineageKind.SPLIT, designs, self.category, created_by, at, stage)

    def replace(self, category: str, design: DesignFacet, created_by: str, at: datetime,
                stage: ProjectStage | None = None) -> tuple["EngineeringObject", "EngineeringObject"]:
        """A different function (e.g. a category change) is a new identity with REPLACEMENT lineage (p.26)."""
        closed, (new,) = self._derive(LineageKind.REPLACEMENT, [design], category, created_by, at, stage)
        return closed, new


def _norm(field: str, value: object) -> object:
    """Canonical JSON form of a field value, so equal data given in different shapes compares equal."""
    adapter = TypeAdapter(EngineeringObject.model_fields[field].annotation)
    return adapter.dump_python(adapter.validate_python(value), mode="json")
