"""Canonical object identity, facets, lineage and As-Built rule (plan pp.25–26, 28, 44, 115)."""
from datetime import datetime, timedelta, timezone

import pytest
from pydantic import ValidationError

from mep_contracts.connectors import Connector, ConnectorDomain, FlowDirection
from mep_contracts.objects import (AsBuiltFacet, BimFacet, DesignFacet, EngineeringObject, LifecycleState, LineageKind,
                                   NativeBinding, NativeHost, Point3, ShopFacet, new_object_id)
from mep_contracts.quantities import Quantity
from mep_contracts.stages import FileFormat, ProjectStage

T0 = datetime(2026, 10, 5, 12, 0, tzinfo=timezone.utc)
T1, T2, T3 = (T0 + timedelta(hours=h) for h in (1, 2, 3))
BINDING = NativeBinding(host=NativeHost.REVIT, native_document_id="doc-A", native_unique_id="uid-1",
                        model_revision="r6")
VERIFIED = AsBuiltFacet(evidence_ids=["photo-1", "test-3"], accepted_by="eng-1", verified_at=T0)


def watts(value):
    return Quantity(value=value, unit="W", basis="rated")


def fixture_light(stage=ProjectStage.DETAILED_DESIGN, **kw):
    return EngineeringObject(
        object_id=new_object_id(), project_id="project-demo", revision=1, category="LightingFixture", stage=stage,
        design=DesignFacet(type_code="L1", load=watts(40), color_temperature=Quantity(value=4000, unit="K")),
        provenance={"created_by": "user-demo", "created_at": T0}, valid_from=T0, **kw)


def as_built_light(stage=ProjectStage.AS_BUILT):
    return fixture_light(stage=stage, lifecycle_state=LifecycleState.VERIFIED_AS_BUILT, as_built=VERIFIED,
                         approval_refs=["appr-77"], native_bindings=[BINDING])


def test_identity_survives_design_to_bim_to_shop():
    design = fixture_light()
    bim = design.evolve(valid_from=T1, stage=ProjectStage.TECHNICAL_OFFICE,
                        bim=BimFacet(family_version_id="fam-1@3", type_id="T-600", host_object_id="ceiling-12",
                                     circuit_id="LP-02", emergency=False))
    shop = bim.evolve(valid_from=T2, stage=ProjectStage.SHOP_DRAWING,
                      shop=ShopFacet(position=Point3(x=1200, y=3400, z=2800, unit="mm", coordinate_system_id="cs-1"),
                                     elevation=Quantity(value=2.8, unit="m", basis="modeled"), tag_ref="tag-7"))
    assert design.object_id == bim.object_id == shop.object_id
    assert (design.revision, bim.revision, shop.revision) == (1, 2, 3)
    assert shop.supersedes_revision == 2 and shop.valid_from == T2
    assert shop.design.type_code == "L1"  # design intent preserved


def test_identity_fields_cannot_be_changed_by_evolve():
    obj = fixture_light()
    split_lineage = {"kind": "SPLIT", "derived_from": [obj.object_id]}
    # Well-formed values, so only the evolve guard (not field validation) can reject them.
    for field, value in (("object_id", new_object_id()), ("project_id", "project-other"), ("revision", 7),
                         ("lineage", split_lineage), ("category", "Panel"), ("supersedes_revision", 1),
                         ("tombstone", None), ("provenance", obj.provenance)):
        with pytest.raises(ValueError, match="cannot change in evolve"):
            obj.evolve(valid_from=T1, **{field: value})


def test_evolve_needs_a_valid_from_that_does_not_go_back_in_time():
    obj = fixture_light()
    with pytest.raises(TypeError):
        obj.evolve(design=DesignFacet(type_code="L2"))  # type: ignore[call-arg]
    with pytest.raises(ValueError, match="valid_from"):
        obj.evolve(valid_from=T0 - timedelta(days=1), design=DesignFacet(type_code="L2"))


def test_a_semantic_change_drops_approvals_of_the_previous_revision():
    approved = fixture_light(approval_refs=["appr-1"])
    changed = approved.evolve(valid_from=T1, design=DesignFacet(type_code="L1", load=watts(60)))
    assert changed.approval_refs == []
    same = approved.evolve(valid_from=T1, design={"type_code": "L1", "load": watts(40),
                                                  "color_temperature": {"value": 4000, "unit": "K"}})
    assert same.approval_refs == ["appr-1"]  # identical data in another shape is not a change
    with pytest.raises(ValueError, match="separate evolve"):
        approved.evolve(valid_from=T1, design=DesignFacet(type_code="L3"), approval_refs=["appr-2"])
    assert changed.evolve(valid_from=T2, approval_refs=["appr-2"]).approval_refs == ["appr-2"]


def test_a_change_to_a_verified_as_built_object_needs_re_verification():
    installed = fixture_light(stage=ProjectStage.CONSTRUCTION, lifecycle_state=LifecycleState.VERIFIED_AS_BUILT,
                              as_built=VERIFIED)
    moved = installed.evolve(valid_from=T1, shop=ShopFacet(tag_ref="tag-9"))
    assert moved.lifecycle_state is LifecycleState.INSTALLED_PENDING_VERIFICATION
    assert moved.as_built.evidence_ids == ["photo-1", "test-3"] and moved.as_built.accepted_by is None
    reverified = AsBuiltFacet(evidence_ids=["photo-2"], accepted_by="eng-2", verified_at=T1)
    kept = installed.evolve(valid_from=T1, shop=ShopFacet(tag_ref="tag-9"), as_built=reverified)
    assert kept.lifecycle_state is LifecycleState.VERIFIED_AS_BUILT
    with pytest.raises(ValidationError):  # an AS_BUILT-stage object cannot lose its verification
        as_built_light().evolve(valid_from=T1, shop=ShopFacet(tag_ref="tag-9"))


def test_as_built_evidence_changes_invalidate_approvals_and_old_verification():
    installed = as_built_light(stage=ProjectStage.CONSTRUCTION)
    old_evidence = installed.as_built
    with pytest.raises(TypeError):
        old_evidence.evidence_ids.append("unreviewed")
    with pytest.raises(TypeError):
        installed.approval_refs.clear()
    new_evidence = AsBuiltFacet(evidence_ids=["photo-new"], accepted_by="eng-2", verified_at=T1)
    changed = installed.evolve(valid_from=T1, as_built=new_evidence)
    assert changed.approval_refs == []
    stale = installed.evolve(valid_from=T1, shop=ShopFacet(tag_ref="changed"), as_built=old_evidence)
    assert stale.lifecycle_state is LifecycleState.INSTALLED_PENDING_VERIFICATION
    assert stale.as_built.accepted_by is None and stale.approval_refs == []


def test_as_built_evolve_normalizes_json_dates_and_handles_null_evidence():
    installed = as_built_light(stage=ProjectStage.CONSTRUCTION)
    verified = installed.evolve(valid_from=T2, as_built={
        "evidence_ids": ["photo-new"], "accepted_by": "eng-2", "verified_at": T1.isoformat(),
    })
    assert verified.lifecycle_state is LifecycleState.VERIFIED_AS_BUILT
    pending = installed.evolve(valid_from=T1, as_built=None)
    assert pending.lifecycle_state is LifecycleState.INSTALLED_PENDING_VERIFICATION
    assert pending.as_built.evidence_ids == VERIFIED.evidence_ids
    assert pending.as_built.verified_at is None
    with pytest.raises(ValueError, match="comparable timezone"):
        installed.evolve(valid_from=T2, as_built={
            "evidence_ids": ["photo-new"], "accepted_by": "eng-2",
            "verified_at": T1.replace(tzinfo=None).isoformat(),
        })


def test_frozen_contract_collections_allow_independent_deep_copies():
    original = as_built_light()
    copied = original.model_copy(deep=True)
    assert copied == original and copied is not original
    assert copied.as_built is not original.as_built
    with pytest.raises(TypeError):
        copied.as_built.evidence_ids.append("unreviewed")


def test_stage_and_lifecycle_never_move_backwards():
    with pytest.raises(ValueError, match="stage cannot move back"):
        fixture_light(stage=ProjectStage.SHOP_DRAWING).evolve(valid_from=T1, stage=ProjectStage.CONCEPT)
    with pytest.raises(ValueError, match="lifecycle cannot move back"):
        fixture_light(lifecycle_state=LifecycleState.RELEASED).evolve(valid_from=T1,
                                                                     lifecycle_state=LifecycleState.PLANNED)
    with pytest.raises(ValueError, match="lifecycle cannot move back"):
        as_built_light().evolve(valid_from=T1, lifecycle_state=LifecycleState.PLANNED)


def test_json_round_trip_keeps_identity_and_values():
    obj = fixture_light()
    again = EngineeringObject.model_validate_json(obj.model_dump_json())
    assert again == obj and again.object_id == obj.object_id


def test_split_allocates_loads_and_never_copies_approvals_or_as_built():
    parent = as_built_light(stage=ProjectStage.CONSTRUCTION)
    closed, parts = parent.split([DesignFacet(type_code="L1", load=watts(60)),
                                  DesignFacet(type_code="L1", load=watts(40))], created_by="user-demo", at=T1)
    assert len({p.object_id for p in parts}) == 2 and parent.object_id not in {p.object_id for p in parts}
    for p in parts:
        assert p.lineage.kind is LineageKind.SPLIT and p.lineage.derived_from == [parent.object_id]
        assert p.lifecycle_state is LifecycleState.PLANNED and p.as_built is None
        assert p.approval_refs == [] and p.native_bindings == [] and p.tombstone is None
        assert p.bim is None and p.shop is None and p.revision == 1
    assert sum(p.design.load.value for p in parts) == 100  # allocated by the caller, never copied twice
    assert closed.object_id == parent.object_id and closed.tombstone is not None
    assert "split into" in closed.tombstone.reason and closed.revision == parent.revision + 1


def test_split_needs_two_parts_and_a_live_parent():
    obj = fixture_light()
    with pytest.raises(ValueError, match="at least 2"):
        obj.split([DesignFacet()], created_by="u", at=T1)
    gone = obj.tombstoned("removed", "u", T1)
    with pytest.raises(ValueError, match="tombstoned"):
        gone.split([DesignFacet(), DesignFacet()], created_by="u", at=T2)


def test_a_category_change_is_a_replacement_with_a_new_identity():
    obj = fixture_light()
    closed, new = obj.replace("Panel", DesignFacet(type_code="DB-1"), created_by="u", at=T1)
    assert new.object_id != obj.object_id and new.category == "Panel"
    assert new.lineage.kind is LineageKind.REPLACEMENT and new.lineage.derived_from == [obj.object_id]
    assert closed.tombstone is not None


def test_delete_is_a_tombstone_and_only_an_explicit_restore_undeletes():
    obj = fixture_light(approval_refs=["appr-1"])
    gone = obj.tombstoned("replaced by design change", "user-demo", T1)
    assert gone.tombstone.reason and gone.object_id == obj.object_id and gone.revision == 2
    with pytest.raises(ValueError, match="restore"):
        gone.evolve(valid_from=T2, design=DesignFacet(type_code="L2"))
    with pytest.raises(ValueError, match="already tombstoned"):
        gone.tombstoned("again", "user-demo", T2)
    back = gone.restore("deleted by mistake", "user-demo", T2)
    assert back.tombstone is None and back.restoration.lifted == gone.tombstone and back.approval_refs == []
    with pytest.raises(ValueError, match="only a tombstoned"):
        back.restore("again", "user-demo", T3)


def test_shop_model_is_not_as_built_without_evidence_verifier_and_date():
    with pytest.raises(ValidationError):
        fixture_light(stage=ProjectStage.AS_BUILT)
    with pytest.raises(ValidationError):
        fixture_light(lifecycle_state=LifecycleState.VERIFIED_AS_BUILT,
                      as_built=AsBuiltFacet(evidence_ids=[], accepted_by="eng-1", verified_at=T0))
    with pytest.raises(ValidationError):  # no verifier
        fixture_light(stage=ProjectStage.AS_BUILT, as_built=AsBuiltFacet(evidence_ids=["photo-1"], verified_at=T0))
    with pytest.raises(ValidationError):  # no date
        fixture_light(stage=ProjectStage.AS_BUILT, as_built=AsBuiltFacet(evidence_ids=["photo-1"], accepted_by="e"))
    assert as_built_light().as_built.evidence_ids


def test_supersedes_revision_must_be_earlier():
    obj = fixture_light()
    data = obj.model_dump()
    with pytest.raises(ValidationError):
        EngineeringObject.model_validate({**data, "revision": 2, "supersedes_revision": 2})
    EngineeringObject.model_validate({**data, "revision": 2, "supersedes_revision": 1})


def test_native_ids_are_bindings_and_cannot_be_duplicated():
    obj = fixture_light(native_bindings=[BINDING])
    assert obj.object_id.startswith("obj_") and obj.native_bindings[0].native_unique_id == "uid-1"
    with pytest.raises(ValidationError):
        fixture_light(native_bindings=[BINDING, BINDING])


def test_bad_object_id_and_wrong_dimension_are_rejected():
    with pytest.raises(ValidationError):
        EngineeringObject(object_id="123", project_id="p", revision=1, category="x", stage=ProjectStage.CONCEPT,
                          provenance={"created_by": "u", "created_at": T0}, valid_from=T0)
    with pytest.raises(ValidationError):
        DesignFacet(load=Quantity(value=40, unit="VA", basis="rated"))  # design load is active power here


def test_position_must_use_a_length_unit_and_real_numbers():
    with pytest.raises(ValidationError):
        Point3(x=1, y=2, z=3, unit="W", coordinate_system_id="cs")
    with pytest.raises(ValidationError):
        Point3(x="1", y=2, z=3, unit="mm", coordinate_system_id="cs")


def test_ifc_design_stage_is_not_the_ifc_file_format():
    assert ProjectStage.IFC_DESIGN.value != FileFormat.IFC.value
    assert "IFC" not in [s.value for s in ProjectStage]


def test_electrical_connector_needs_voltage_and_phases_in_range():
    with pytest.raises(ValidationError):
        Connector(connector_id="c1", object_id="o", domain=ConnectorDomain.ELECTRICAL, system_type="power",
                  direction=FlowDirection.IN)
    for bad in (0, 4, True):
        with pytest.raises(ValidationError):
            Connector(connector_id="c1", object_id="o", domain=ConnectorDomain.ELECTRICAL, system_type="power",
                      direction=FlowDirection.IN, voltage=Quantity(value=230, unit="V", basis="line_to_neutral"),
                      phases=bad)
    c = Connector(connector_id="c1", object_id="o", domain=ConnectorDomain.ELECTRICAL, system_type="power",
                  direction=FlowDirection.IN, voltage=Quantity(value=230, unit="V", basis="line_to_neutral"), phases=1)
    assert c.electrically_compatible(Quantity(value=0.23, unit="kV", basis="line_to_neutral"), 1)
    assert not c.electrically_compatible(Quantity(value=400, unit="V", basis="line_to_line"), 3)


def test_connector_compatibility_has_no_invented_voltage_tolerance():
    # Nominal voltages must match exactly; any tolerance belongs to a pinned rule pack, not to the contract.
    c = Connector(connector_id="c1", object_id="o", domain=ConnectorDomain.ELECTRICAL, system_type="power",
                  direction=FlowDirection.IN, voltage=Quantity(value=230, unit="V", basis="line_to_neutral"), phases=1)
    assert not c.electrically_compatible(Quantity(value=231, unit="V", basis="line_to_neutral"), 1)
    assert not c.electrically_compatible(Quantity(value=230, unit="V", basis="line_to_line"), 1)
    assert not c.electrically_compatible(Quantity(value=230, unit="V", basis="line_to_neutral"), 3)
