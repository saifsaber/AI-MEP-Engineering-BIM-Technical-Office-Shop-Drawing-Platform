"""BIM command contract test (plan p.36): one valid command passes; deleted host, unknown unit and incompatible
circuit fail. Validation fails closed for every operation that sets a circuit. Plus idempotency fields, revision
conflicts and result rules (p.37)."""
import pytest
from pydantic import ValidationError

from mep_contracts.checks import Check, Outcome, Verification
from mep_contracts.commands import (BimCommand, BimCommandResult, CircuitInfo, CommandStatus, ElementInfo, FamilyInfo,
                                    ModelContext, RollbackStatus, validate_command)
from mep_contracts.quantities import Quantity

V230 = Quantity(value=230, unit="V", basis="line_to_neutral")
V400 = Quantity(value=400, unit="V", basis="line_to_line")
W40 = Quantity(value=40, unit="W", basis="rated")


def context(**over):
    base = dict(model_id="model-E", model_revision="r6", host_object_ids={"ceiling-205"}, level_ids={"L2"},
                circuits={"LP-02": CircuitInfo(circuit_id="LP-02", voltage=V230, phases=1),
                          "LP-3P": CircuitInfo(circuit_id="LP-3P", voltage=V230, phases=3),
                          "PP-01": CircuitInfo(circuit_id="PP-01", voltage=V400, phases=3)},
                families={"fam-L1@3": FamilyInfo(family_version_id="fam-L1@3", type_ids=["T-600"],
                                                  connector_voltage=V230, connector_phases=1, approved=True)},
                elements={"obj-L7": ElementInfo(object_id="obj-L7", category="LightingFixture",
                                                connector_voltage=V230, connector_phases=1),
                          "obj-X9": ElementInfo(object_id="obj-X9", category="LightingFixture")})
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


def assign(object_id="obj-L7", circuit_id="LP-02", **over):
    data = dict(command_id="cmd-2", idempotency_key="idem-0002", project_id="project-demo", model_id="model-E",
                expected_model_revision="r6", actor_id="user-demo", operation="AssignCircuit", object_id=object_id,
                circuit_id=circuit_id, rule_baseline_id="baseline-demo", correlation_id="wf-91")
    data.update(over)
    return BimCommand.model_validate(data)


def codes(findings):
    return {f.reason_code for f in findings}


def test_valid_command_passes_validation():
    assert validate_command(place(), context()) == []
    assert validate_command(assign(), context()) == []


def test_deleted_host_is_rejected():
    assert codes(validate_command(place(), context(host_object_ids=set()))) == {"HOST_NOT_FOUND"}


def test_unknown_unit_is_rejected_by_the_schema():
    with pytest.raises(ValidationError):
        place(position={"x": 1, "y": 2, "z": 3, "unit": "millimetre", "coordinate_system_id": "cs-1"})


def test_incompatible_circuit_is_rejected():
    assert codes(validate_command(place(circuit_id="PP-01"), context())) == {"CIRCUIT_INCOMPATIBLE"}


def test_assign_circuit_checks_the_existing_element_and_fails_closed():
    # Review C-01: assigning a 230 V single-phase fixture to a 400 V three-phase circuit is rejected.
    assert codes(validate_command(assign(circuit_id="PP-01"), context())) == {"CIRCUIT_INCOMPATIBLE"}
    # Unknown connector data blocks instead of passing.
    assert codes(validate_command(assign(object_id="obj-X9"), context())) == {"CONNECTOR_DATA_MISSING"}
    # An element that is not in the model blocks, and its connector is unknown too.
    assert codes(validate_command(assign(object_id="obj-gone"), context())) == {"ELEMENT_NOT_FOUND",
                                                                               "CONNECTOR_DATA_MISSING"}
    # SetParameters that sets a circuit is checked the same way.
    set_params = assign(operation="SetParameters", circuit_id="PP-01")
    assert codes(validate_command(set_params, context())) == {"CIRCUIT_INCOMPATIBLE"}


def test_existing_element_cannot_use_unrelated_family_connector():
    family = FamilyInfo(family_version_id="fam-high", type_ids=["T-high"],
                        connector_voltage=V400, connector_phases=3, approved=True)
    with pytest.raises(ValidationError):
        assign(circuit_id="PP-01", family_version_id="fam-high")
    assert codes(validate_command(assign(circuit_id="PP-01"),
                                  context(families={"fam-high": family}))) == {"CIRCUIT_INCOMPATIBLE"}


def test_phases_alone_make_a_circuit_incompatible():
    assert codes(validate_command(assign(circuit_id="LP-3P"), context())) == {"CIRCUIT_INCOMPATIBLE"}
    assert codes(validate_command(place(circuit_id="LP-3P"), context())) == {"CIRCUIT_INCOMPATIBLE"}


def test_circuit_voltage_must_match_exactly_without_an_invented_tolerance():
    near = CircuitInfo(circuit_id="LP-03", voltage=Quantity(value=231, unit="V", basis="line_to_neutral"), phases=1)
    ctx = context(circuits={"LP-03": near})
    assert codes(validate_command(place(circuit_id="LP-03"), ctx)) == {"CIRCUIT_INCOMPATIBLE"}
    assert codes(validate_command(assign(circuit_id="LP-03"), ctx)) == {"CIRCUIT_INCOMPATIBLE"}


def test_missing_connector_data_blocks_instead_of_guessing():
    fam = FamilyInfo(family_version_id="fam-L1@3", type_ids=["T-600"], approved=True)
    assert codes(validate_command(place(), context(families={"fam-L1@3": fam}))) == {"CONNECTOR_DATA_MISSING"}


@pytest.mark.parametrize("change, code", [
    (dict(model_id="model-M"), "MODEL_MISMATCH"),
    (dict(level_id="L9"), "LEVEL_NOT_FOUND"),
    (dict(circuit_id="LP-99"), "CIRCUIT_NOT_FOUND"),
])
def test_each_context_rule_reports_its_own_code(change, code):
    assert codes(validate_command(place(**change), context())) == {code}


def test_unknown_family_is_rejected_and_its_connector_is_unknown():
    assert codes(validate_command(place(family_version_id="fam-ZZ@1"), context())) == {"FAMILY_NOT_FOUND",
                                                                                      "CONNECTOR_DATA_MISSING"}


def test_stale_model_revision_is_a_conflict_not_an_overwrite():
    assert codes(validate_command(place(expected_model_revision="r5"), context())) == {"MODEL_REVISION_CONFLICT"}


def test_unapproved_family_and_wrong_type_are_rejected():
    fam = FamilyInfo(family_version_id="fam-L1@3", type_ids=["T-900"], connector_voltage=V230, connector_phases=1)
    assert codes(validate_command(place(), context(families={"fam-L1@3": fam}))) == {"FAMILY_NOT_APPROVED",
                                                                                     "TYPE_NOT_IN_FAMILY"}


def test_findings_are_command_preflight_checks_not_issue_gate_checks():
    (finding,) = validate_command(place(host_object_id="ceiling-999"), context())
    assert finding.required_for_issue is False and finding.outcome is Outcome.BLOCKED


def test_unknown_fields_and_missing_required_fields_are_rejected():
    with pytest.raises(ValidationError):
        place(run_shell="rm -rf /")  # no free-form fields can be smuggled into a command
    with pytest.raises(ValidationError):
        place(host_object_id=None)
    with pytest.raises(ValidationError):
        place(expected_model_revision="")
    with pytest.raises(ValidationError):
        assign(circuit_id=None)


@pytest.mark.parametrize("value", [1, 0, 40, "40", " 2.5e3 ", 40.0])
def test_parameters_reject_unitless_numbers_and_numeric_text(value):
    with pytest.raises(ValidationError):
        place(parameters={"Wattage": value})


def test_parameters_accept_quantities_text_and_real_booleans():
    cmd = place(parameters={"Wattage": W40, "Model": "LED-600x600", "Emergency": True})
    assert cmd.parameters["Wattage"] == W40 and cmd.parameters["Emergency"] is True


def test_delete_needs_approval():
    with pytest.raises(ValidationError):
        place(operation="DeleteElement")


def test_route_creation_is_not_in_v1():
    with pytest.raises(ValidationError):
        place(operation="CreateRoute")


def test_dry_run_is_the_default_and_strict():
    assert place().dry_run is True
    with pytest.raises(ValidationError):
        place(dry_run="false")


def blocking_finding():
    return Check(check_id="cmd-1:HOST_NOT_FOUND", object_ids=["obj-L1"], outcome=Outcome.BLOCKED,
                 verification=Verification.VERIFIED, required_for_issue=False, reason_code="HOST_NOT_FOUND")


def result(**over):
    data = dict(status=CommandStatus.APPLIED, command_id="cmd-1", before_revision="r6", after_revision="r7",
                evidence_refs=["readback:cmd-1"], changed_object_ids=["obj-L1"])
    data.update(over)
    return BimCommandResult(**data)


def test_result_rules_dry_run_applied_rejected():
    BimCommandResult(status=CommandStatus.DRY_RUN_OK, command_id="cmd-1", before_revision="r6")
    with pytest.raises(ValidationError):
        BimCommandResult(status=CommandStatus.DRY_RUN_OK, command_id="cmd-1", before_revision="r6", after_revision="r7")
    result()
    for missing in ("after_revision", "evidence_refs", "changed_object_ids"):
        with pytest.raises(ValidationError):
            result(**{missing: None if missing == "after_revision" else []})
    with pytest.raises(ValidationError):
        result(after_revision="r6")
    with pytest.raises(ValidationError):
        BimCommandResult(status=CommandStatus.REJECTED, command_id="cmd-1", before_revision="r6")
    BimCommandResult(status=CommandStatus.REJECTED, command_id="cmd-1", before_revision="r6",
                     validation_findings=[blocking_finding()])
    with pytest.raises(ValidationError):
        BimCommandResult(status=CommandStatus.REJECTED, command_id="cmd-1", before_revision="r6", after_revision="r7",
                         validation_findings=[blocking_finding()])


def test_applied_and_dry_run_cannot_carry_blocking_findings():
    with pytest.raises(ValidationError):
        result(validation_findings=[blocking_finding()])
    with pytest.raises(ValidationError):
        BimCommandResult(status=CommandStatus.DRY_RUN_OK, command_id="cmd-1", before_revision="r6",
                         validation_findings=[blocking_finding()])


def test_rollback_status_rules():
    BimCommandResult(status=CommandStatus.ROLLED_BACK, command_id="cmd-1", before_revision="r6",
                     rollback_status=RollbackStatus.COMPLETED, evidence_refs=["readback:r6"])
    with pytest.raises(ValidationError):  # a rollback cannot report a new revision
        BimCommandResult(status=CommandStatus.ROLLED_BACK, command_id="cmd-1", before_revision="r6",
                         after_revision="r7", rollback_status=RollbackStatus.COMPLETED, evidence_refs=["x"])
    with pytest.raises(ValidationError):  # nor skip the proof
        BimCommandResult(status=CommandStatus.ROLLED_BACK, command_id="cmd-1", before_revision="r6",
                         rollback_status=RollbackStatus.COMPLETED)
    with pytest.raises(ValidationError):
        BimCommandResult(status=CommandStatus.ROLLED_BACK, command_id="cmd-1", before_revision="r6",
                         evidence_refs=["x"])  # rollback_status left NOT_NEEDED
    BimCommandResult(status=CommandStatus.OUTCOME_UNKNOWN, command_id="cmd-1", before_revision="r6",
                     rollback_status=RollbackStatus.UNKNOWN)
    with pytest.raises(ValidationError):
        BimCommandResult(status=CommandStatus.OUTCOME_UNKNOWN, command_id="cmd-1", before_revision="r6")
    with pytest.raises(ValidationError):
        result(rollback_status=RollbackStatus.COMPLETED)
