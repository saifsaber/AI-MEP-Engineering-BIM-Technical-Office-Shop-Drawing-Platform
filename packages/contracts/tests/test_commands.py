"""BIM command contract test (plan p.36): one valid command passes; deleted host, unknown unit and incompatible
circuit fail. Plus idempotency fields, revision conflicts and result rules (p.37)."""
import pytest
from pydantic import ValidationError

from mep_contracts.commands import (BimCommand, BimCommandResult, CircuitInfo, CommandStatus, FamilyInfo, ModelContext,
                                    validate_command)
from mep_contracts.quantities import Quantity

V230 = Quantity(value=230, unit="V", basis="line_to_neutral")
V400 = Quantity(value=400, unit="V", basis="line_to_line")


def context(**over):
    base = dict(model_id="model-E", model_revision="r6", host_object_ids={"ceiling-205"}, level_ids={"L2"},
                circuits={"LP-02": CircuitInfo(circuit_id="LP-02", voltage=V230, phases=1),
                          "PP-01": CircuitInfo(circuit_id="PP-01", voltage=V400, phases=3)},
                families={"fam-L1@3": FamilyInfo(family_version_id="fam-L1@3", type_ids=["T-600"],
                                                  connector_voltage=V230, connector_phases=1, approved=True)})
    base.update(over)
    return ModelContext(**base)


def place(**over):
    data = dict(command_id="cmd-1", idempotency_key="idem-0001", project_id="project-demo", model_id="model-E",
                expected_model_revision="r6", actor_id="user-demo", operation="PlaceFixture", object_id="obj-L1",
                family_version_id="fam-L1@3", type_id="T-600", host_object_id="ceiling-205",
                position={"x": 1200, "y": 3400, "z": 2800, "unit": "mm", "coordinate_system_id": "cs-1"},
                level_id="L2", workset_id="ws-elec", circuit_id="LP-02", rule_baseline_id="baseline-demo",
                correlation_id="wf-90")
    data.update(over)
    return BimCommand.model_validate(data)


def codes(findings):
    return {f.reason_code for f in findings}


def test_valid_command_passes_validation():
    assert validate_command(place(), context()) == []


def test_deleted_host_is_rejected():
    assert codes(validate_command(place(), context(host_object_ids=set()))) == {"HOST_NOT_FOUND"}


def test_unknown_unit_is_rejected_by_the_schema():
    with pytest.raises(ValidationError):
        place(position={"x": 1, "y": 2, "z": 3, "unit": "millimetre", "coordinate_system_id": "cs-1"})


def test_incompatible_circuit_is_rejected():
    assert codes(validate_command(place(circuit_id="PP-01"), context())) == {"CIRCUIT_INCOMPATIBLE"}


def test_circuit_voltage_must_match_exactly_without_an_invented_tolerance():
    near = CircuitInfo(circuit_id="LP-03", voltage=Quantity(value=231, unit="V", basis="line_to_neutral"), phases=1)
    ctx = context(circuits={"LP-03": near})
    assert codes(validate_command(place(circuit_id="LP-03"), ctx)) == {"CIRCUIT_INCOMPATIBLE"}


def test_missing_connector_data_blocks_instead_of_guessing():
    fam = FamilyInfo(family_version_id="fam-L1@3", type_ids=["T-600"], approved=True)
    assert codes(validate_command(place(), context(families={"fam-L1@3": fam}))) == {"CONNECTOR_DATA_MISSING"}


def test_stale_model_revision_is_a_conflict_not_an_overwrite():
    assert "MODEL_REVISION_CONFLICT" in codes(validate_command(place(expected_model_revision="r5"), context()))


def test_unapproved_family_and_wrong_type_are_rejected():
    fam = FamilyInfo(family_version_id="fam-L1@3", type_ids=["T-900"], connector_voltage=V230, connector_phases=1)
    assert codes(validate_command(place(), context(families={"fam-L1@3": fam}))) == {"FAMILY_NOT_APPROVED",
                                                                                     "TYPE_NOT_IN_FAMILY"}


def test_unknown_fields_and_missing_required_fields_are_rejected():
    with pytest.raises(ValidationError):
        place(run_shell="rm -rf /")  # no free-form fields can be smuggled into a command
    with pytest.raises(ValidationError):
        place(host_object_id=None)
    with pytest.raises(ValidationError):
        place(expected_model_revision="")


def test_delete_needs_approval():
    with pytest.raises(ValidationError):
        place(operation="DeleteElement")


def test_dry_run_is_the_default():
    assert place().dry_run is True


def test_result_rules_dry_run_applied_rejected():
    BimCommandResult(status=CommandStatus.DRY_RUN_OK, command_id="cmd-1", before_revision="r6")
    with pytest.raises(ValidationError):
        BimCommandResult(status=CommandStatus.DRY_RUN_OK, command_id="cmd-1", before_revision="r6", after_revision="r7")
    with pytest.raises(ValidationError):
        BimCommandResult(status=CommandStatus.APPLIED, command_id="cmd-1", before_revision="r6", after_revision="r7")
    BimCommandResult(status=CommandStatus.APPLIED, command_id="cmd-1", before_revision="r6", after_revision="r7",
                     evidence_refs=["readback:cmd-1"])
    with pytest.raises(ValidationError):
        BimCommandResult(status=CommandStatus.REJECTED, command_id="cmd-1", before_revision="r6")


def test_model_context_rejects_malformed_electrical_facts():
    with pytest.raises(ValidationError):
        CircuitInfo(circuit_id="bad-v", voltage=Quantity(value=10, unit="kW", basis="connected"), phases=1)
    with pytest.raises(ValidationError):
        CircuitInfo(circuit_id="bad-ph", voltage=V230, phases=9)
    with pytest.raises(ValidationError):
        FamilyInfo(family_version_id="fam", type_ids=["T"], connector_voltage=Quantity(value=10, unit="kW", basis="rated"),
                   connector_phases=1, approved=True)
    with pytest.raises(ValidationError):
        FamilyInfo(family_version_id="fam", type_ids=["T"], connector_voltage=V230,
                   connector_phases=0, approved=True)
