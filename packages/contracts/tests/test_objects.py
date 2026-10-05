"""Canonical object identity, facets, lineage and As-Built rule (plan pp.25–26, 44, 115)."""
from datetime import datetime, timezone

import pytest
from pydantic import ValidationError

from mep_contracts.connectors import Connector, ConnectorDomain, FlowDirection
from mep_contracts.objects import (AsBuiltFacet, BimFacet, DesignFacet, EngineeringObject, LifecycleState, LineageKind,
                                   NativeBinding, NativeHost, Point3, ShopFacet, new_object_id)
from mep_contracts.quantities import Quantity
from mep_contracts.stages import FileFormat, ProjectStage

T0 = datetime(2026, 10, 5, 12, 0, tzinfo=timezone.utc)


def fixture_light(stage=ProjectStage.DETAILED_DESIGN, **kw):
    return EngineeringObject(
        object_id=new_object_id(), project_id="project-demo", revision=1, category="LightingFixture", stage=stage,
        design=DesignFacet(type_code="L1", load=Quantity(value=40, unit="W", basis="rated"),
                           color_temperature=Quantity(value=4000, unit="K")),
        provenance={"created_by": "user-demo", "created_at": T0}, valid_from=T0, **kw)


def test_identity_survives_design_to_bim_to_shop():
    design = fixture_light()
    bim = design.evolve(stage=ProjectStage.TECHNICAL_OFFICE,
                        bim=BimFacet(family_version_id="fam-1@3", type_id="T-600", host_object_id="ceiling-12",
                                     circuit_id="LP-02", emergency=False))
    shop = bim.evolve(stage=ProjectStage.SHOP_DRAWING,
                      shop=ShopFacet(position=Point3(x=1200, y=3400, z=2800, unit="mm", coordinate_system_id="cs-1"),
                                     elevation=Quantity(value=2.8, unit="m", basis="modeled"), tag_ref="tag-7"))
    assert design.object_id == bim.object_id == shop.object_id
    assert (design.revision, bim.revision, shop.revision) == (1, 2, 3)
    assert shop.supersedes_revision == 2
    assert shop.design.type_code == "L1"  # design intent preserved


def test_identity_fields_cannot_be_changed_by_evolve():
    obj = fixture_light()
    split_lineage = {"kind": "SPLIT", "derived_from": [obj.object_id]}
    # Well-formed values, so only the identity guard (not field validation) can reject them.
    for field, value in (("object_id", new_object_id()), ("project_id", "project-other"), ("revision", 7),
                         ("lineage", split_lineage)):
        with pytest.raises(ValueError, match="cannot change in evolve"):
            obj.evolve(**{field: value})


def test_json_round_trip_keeps_identity_and_values():
    obj = fixture_light()
    again = EngineeringObject.model_validate_json(obj.model_dump_json())
    assert again == obj and again.object_id == obj.object_id


def test_split_creates_new_identities_with_lineage():
    obj = fixture_light()
    parts = obj.split(2, created_by="user-demo", at=T0)
    assert len({p.object_id for p in parts}) == 2 and obj.object_id not in {p.object_id for p in parts}
    for p in parts:
        assert p.lineage.kind is LineageKind.SPLIT and p.lineage.derived_from == [obj.object_id]


def test_delete_is_a_tombstone_not_an_erasure():
    obj = fixture_light()
    gone = obj.tombstoned("replaced by design change", "user-demo", T0)
    assert gone.tombstone.reason and gone.object_id == obj.object_id and gone.revision == 2


def test_shop_model_is_not_as_built_without_evidence():
    with pytest.raises(ValidationError):
        fixture_light(stage=ProjectStage.AS_BUILT)
    with pytest.raises(ValidationError):
        fixture_light(lifecycle_state=LifecycleState.VERIFIED_AS_BUILT,
                      as_built=AsBuiltFacet(evidence_ids=[], accepted_by="eng-1", verified_at=T0))
    ok = fixture_light(stage=ProjectStage.AS_BUILT, lifecycle_state=LifecycleState.VERIFIED_AS_BUILT,
                       as_built=AsBuiltFacet(evidence_ids=["photo-1", "test-3"], accepted_by="eng-1", verified_at=T0))
    assert ok.as_built.evidence_ids


def test_native_ids_are_bindings_and_cannot_be_duplicated():
    b = NativeBinding(host=NativeHost.REVIT, native_document_id="doc-A", native_unique_id="uid-1", model_revision="r6")
    obj = fixture_light(native_bindings=[b])
    assert obj.object_id.startswith("obj_") and obj.native_bindings[0].native_unique_id == "uid-1"
    with pytest.raises(ValidationError):
        fixture_light(native_bindings=[b, b])


def test_bad_object_id_and_wrong_dimension_are_rejected():
    with pytest.raises(ValidationError):
        EngineeringObject(object_id="123", project_id="p", revision=1, category="x", stage=ProjectStage.CONCEPT,
                          provenance={"created_by": "u", "created_at": T0}, valid_from=T0)
    with pytest.raises(ValidationError):
        DesignFacet(load=Quantity(value=40, unit="VA", basis="rated"))  # design load is active power here


def test_position_must_use_a_length_unit():
    with pytest.raises(ValidationError):
        Point3(x=1, y=2, z=3, unit="W", coordinate_system_id="cs")


def test_ifc_design_stage_is_not_the_ifc_file_format():
    assert ProjectStage.IFC_DESIGN.value != FileFormat.IFC.value
    assert "IFC" not in [s.value for s in ProjectStage]


def test_electrical_connector_needs_voltage_and_phases():
    with pytest.raises(ValidationError):
        Connector(connector_id="c1", object_id="o", domain=ConnectorDomain.ELECTRICAL, system_type="power",
                  direction=FlowDirection.IN)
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
