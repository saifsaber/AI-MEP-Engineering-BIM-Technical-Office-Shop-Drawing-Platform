"""Engine envelopes, change sets, traces, baselines and core entities (plan pp.24–29, 42, 46, 66–68, 111)."""
from datetime import datetime, timezone

import pytest
from pydantic import ValidationError

from mep_contracts.baselines import BaselineSet, BaselineStatus
from mep_contracts.changes import ChangeSet, DomainEvent
from mep_contracts.core import Artifact, Job, Load, Revision, Space
from mep_contracts.engine import EngineRequest, EngineResult
from mep_contracts.quantities import Quantity
from mep_contracts.traces import TraceRecord

T0 = datetime(2026, 10, 5, 12, 0, tzinfo=timezone.utc)
H = "sha256:" + "a" * 64
PROV = {"input_snapshot_hash": H, "engine": {"id": "electrical.radial", "version": "0.1.0"},
        "method": {"id": "vd.radial.demo", "version": "1"},
        "rule_pack": {"id": "DEMO_NON_REGULATORY", "version": "1", "non_regulatory_demo": True},
        "limitations": ["synthetic demo data; not for professional use"]}


def request(**over):
    data = dict(project_id="project-demo", revision_id="rev-0007", input_snapshot_hash=H,
                engine={"id": "electrical.radial", "version": "0.1.0"},
                rule_pack={"id": "DEMO_NON_REGULATORY", "version": "1"}, entities=["circuit-001"],
                options={"respect_locks": True})
    data.update(over)
    return EngineRequest.model_validate(data)


def engine_result(status="completed", **over):
    data = dict(run_id="run-001", status=status, provenance=PROV)
    data.update(over)
    return EngineResult.model_validate(data)


def test_plan_p27_request_example_is_valid_in_draft_mode():
    assert request().mode.value == "draft"


@pytest.mark.parametrize("pack", [{"id": "DEMO_NON_REGULATORY", "version": "1"},
                                  {"id": "demo_non_regulatory", "version": "1"},
                                  {"id": "KSA-DEMO_NON_REGULATORY", "version": "1"},
                                  {"id": "KSA-ELEC", "version": "2026.1", "non_regulatory_demo": True}])
def test_demo_rule_packs_are_never_professional(pack):
    with pytest.raises(ValidationError):
        request(mode="professional", baseline_set_id="baseline-1", rule_pack=pack)


def test_professional_mode_needs_a_baseline_and_a_real_rule_pack():
    with pytest.raises(ValidationError):
        request(mode="professional", rule_pack={"id": "KSA-ELEC", "version": "2026.1"})
    request(mode="professional", baseline_set_id="baseline-1", rule_pack={"id": "KSA-ELEC", "version": "2026.1"},
            catalog={"id": "cables-demo", "version": "3"})


def test_plan_p27_blocked_result_example_and_missing_is_not_zero():
    blocked = engine_result("blocked_missing_input",
                            issues=[{"code": "SUPPLY_FAULT_LEVEL_MISSING", "entity_id": "panel-001",
                                     "severity": "blocker", "required_field": "source.fault_level"}])
    assert blocked.results == []
    with pytest.raises(ValidationError):
        engine_result("blocked_missing_input",
                      results=[{"entity_id": "c1", "name": "voltage_drop",
                                "quantity": {"value": 0.0, "unit": "percent"}}],
                      issues=[{"code": "X_MISSING", "severity": "blocker", "required_field": "x"}])
    with pytest.raises(ValidationError):
        engine_result("blocked_missing_input", issues=[])


def test_results_are_typed_with_units_and_never_bare_numbers():
    ok = engine_result(results=[
        {"entity_id": "circuit-001", "name": "design_current", "quantity": {"value": 16.04, "unit": "A"}},
        {"entity_id": "circuit-001", "name": "selected_cable", "text": "CU-XLPE-3C"}])
    assert ok.results[0].quantity.unit == "A"
    for bad in ({"current": 16.04, "vd_percent": 0.26},
                {"entity_id": "circuit-001", "name": "design_current"},
                {"entity_id": "circuit-001", "name": "design_current", "text": "16.04"},
                {"entity_id": "circuit-001", "name": "Design Current", "quantity": {"value": 1, "unit": "A"}}):
        with pytest.raises(ValidationError):
            engine_result(results=[bad])


def test_provenance_records_method_catalog_and_limitations():
    with pytest.raises(ValidationError):
        engine_result(provenance={k: v for k, v in PROV.items() if k != "method"})
    with pytest.raises(ValidationError):
        engine_result(provenance={k: v for k, v in PROV.items() if k != "limitations"})
    assert engine_result(provenance={**PROV, "catalog": {"id": "cables-demo", "version": "3"}}).provenance.catalog


def test_status_rules_completed_failed():
    with pytest.raises(ValidationError):  # completed cannot hide a blocker
        engine_result(issues=[{"code": "SOURCE_MISSING", "severity": "blocker", "required_field": "source"}])
    engine_result(issues=[{"code": "LONG_RUN", "severity": "warning"}])
    with pytest.raises(ValidationError):  # a failed run must say why
        engine_result("failed")
    engine_result("failed", issues=[{"code": "SOLVER_DIVERGED", "severity": "error"}])


def change_set(**over):
    data = dict(change_id="ch-07", project_id="p", base_revision_id="r6")
    data.update(over)
    return ChangeSet(**data)


def test_impact_counts_are_unique_ids_and_unknown_when_comparison_failed():
    cs = change_set(impacted_object_ids=["a", "b", "a", "c"], invalidated_calculation_ids=["r1", "r1"],
                    affected_sheet_ids=["E-101"])
    assert cs.counts == {"objects": 3, "calculations": 1, "schedules": 0, "sheets": 1}
    failed = change_set(comparison_failed=True)
    assert set(failed.counts.values()) == {None}  # never shown as "0 affected = safe"


def test_change_set_serialized_contract_round_trips_without_computed_counts():
    original = change_set()
    payload = original.model_dump_json()
    assert '"counts"' not in payload
    assert ChangeSet.model_validate_json(payload) == original


def test_change_set_is_bound_to_its_base_revision_and_records_rejections():
    cs = change_set(target_revision_id="r7", rejected=[{"ref": "cmd-12", "reason_code": "HOST_NOT_FOUND"}])
    assert cs.rejected[0].reason_code == "HOST_NOT_FOUND"
    with pytest.raises(ValidationError):
        change_set(target_revision_id="r6")  # the target is a new revision
    with pytest.raises(ValidationError):
        ChangeSet(change_id="ch-08", project_id="p")  # base revision is required
    with pytest.raises(ValidationError):
        change_set(from_baseline="b6")  # the old, ambiguous field names are gone


def test_domain_event_names_are_versioned():
    DomainEvent(event_type="RouteGeometryChanged.v1", event_id="evt-007", project_id="demo", object_id="route-12",
                base_revision="r6", new_revision="r7", stage="SHOP_DRAWING",
                measures={"length": Quantity(value=78.0, unit="m", basis="modeled")},
                caused_by="command-211", actor_id="user-demo", correlation_id="workflow-90", occurred_at=T0)
    with pytest.raises(ValidationError):
        DomainEvent(event_type="route changed", event_id="e", project_id="p", caused_by="c", actor_id="a",
                    correlation_id="w", occurred_at=T0)


def trace(**over):
    data = dict(trace_id="t1", workflow_run="wr-9", step_id="vd", attempt=1, execution_class="B", outcome="ok")
    data.update(over)
    return TraceRecord(**data)


def test_trace_rules_class_a_never_calls_ai_and_ai_calls_are_recorded():
    trace(execution_class="A")
    with pytest.raises(ValidationError):
        trace(execution_class="A", ai_invoked=True, model_ref="provider/model", prompt_version="3")
    with pytest.raises(ValidationError):
        trace(ai_invoked=True)
    with pytest.raises(ValidationError):
        trace(ai_invoked=True, model_ref="m", prompt_version="3", reported_confidence=0.97)
    trace(ai_invoked=True, model_ref="m", prompt_version="3", reported_confidence=0.97,
          confidence_basis="eval set E-12 calibration")


def test_trace_approval_needs_an_approval_reference():
    with pytest.raises(ValidationError):
        trace(execution_class="D", human_decision="approved")
    trace(execution_class="D", human_decision="approved", approval_ref="appr-5")


HASHES = {k: H for k in ("code_snapshot", "authority_profile", "template_set", "bim_standard", "workflow_version")}
BASE = dict(baseline_set_id="b1", project_id="p", code_snapshot_id="c", authority_profile_id="a",
            template_set_id="t", bim_standard_id="s", workflow_version="w")


def test_baseline_approval_needs_all_hashes_an_approver_and_a_date():
    with pytest.raises(ValidationError):
        BaselineSet(**BASE, status=BaselineStatus.APPROVED, approved_by="eng", approved_at=T0)
    with pytest.raises(ValidationError):
        BaselineSet(**BASE, hashes=HASHES, status=BaselineStatus.APPROVED, approved_at=T0)
    with pytest.raises(ValidationError):
        BaselineSet(**BASE, hashes=HASHES, status=BaselineStatus.APPROVED, approved_by="eng")
    ok = BaselineSet(**BASE, hashes=HASHES, status=BaselineStatus.APPROVED, approved_by="eng", approved_at=T0)
    assert ok.professional_use_allowed
    with pytest.raises(TypeError):
        ok.hashes.clear()
    assert ok.professional_use_allowed and len(ok.hashes) == len(HASHES)
    with pytest.raises(ValidationError):
        ok.status = BaselineStatus.DRAFT  # approved baselines are immutable


def test_baseline_hashes_are_sha256_of_known_components():
    with pytest.raises(ValidationError):
        BaselineSet(**BASE, hashes={"code_snapshot": "md5:1234"})
    with pytest.raises(ValidationError):
        BaselineSet(**BASE, hashes={"fonts": H})


def test_demo_baseline_is_never_professional():
    demo = BaselineSet(**BASE, hashes=HASHES, status=BaselineStatus.APPROVED, approved_by="eng", approved_at=T0,
                       non_regulatory_demo=True)
    assert not demo.professional_use_allowed


LOAD = dict(load_id="ld1", object_id="obj", active_power=Quantity(value=900, unit="W", basis="connected"),
            phases=3, voltage=Quantity(value=400, unit="V", basis="line_to_line"))


def test_load_never_assumes_a_power_factor():
    with pytest.raises(ValidationError):
        Load(**LOAD)
    Load(**LOAD, power_factor=0.9)
    with pytest.raises(ValidationError):  # P > S is impossible
        Load(**LOAD, apparent_power=Quantity(value=800, unit="VA", basis="connected"))
    with pytest.raises(ValidationError):  # P must be active power
        Load(**{**LOAD, "active_power": Quantity(value=900, unit="VA", basis="connected")}, power_factor=0.9)


def test_load_p_pf_and_s_must_agree_when_all_three_are_given():
    Load(**LOAD, power_factor=0.9, apparent_power=Quantity(value=1, unit="kVA", basis="connected"))
    with pytest.raises(ValidationError):
        Load(**LOAD, power_factor=0.9, apparent_power=Quantity(value=5, unit="kVA", basis="connected"))
    with pytest.raises(ValidationError):
        Load(**LOAD, power_factor="0.9")


@pytest.mark.parametrize("phases", [0, 4, True])
def test_load_phases_are_1_to_3(phases):
    with pytest.raises(ValidationError):
        Load(**{**LOAD, "phases": phases}, power_factor=0.9)


def test_revision_rules():
    with pytest.raises(ValidationError):
        Revision(revision_id="r2", project_id="p", number=2, created_at=T0)  # needs parent
    with pytest.raises(ValidationError):
        Revision(revision_id="r1", project_id="p", number=1, status="ISSUED", created_at=T0)  # needs snapshot
    with pytest.raises(ValidationError):
        Revision(revision_id="r1", project_id="p", number=1, status="ISSUED", snapshot_hash=H, created_at=T0)
    Revision(revision_id="r1", project_id="p", number=1, status="ISSUED", snapshot_hash=H, approval_refs=["a1"],
             created_at=T0)


def test_space_job_artifact_rules():
    with pytest.raises(ValidationError):
        Space(space_id="s", project_id="p", revision_id="r", level_id="L1",
              area=Quantity(value=4, unit="mm2"))  # a conductor size is not a room area
    with pytest.raises(ValidationError):
        Job(job_id="j", project_id="p", tenant_id="t", kind="import", status="RUNNING", idempotency_key="idem-0001",
            input_hash=H, engine_version="0.1.0", actor_id="u")  # running without a lease
    a = Artifact(artifact_id="art", project_id="p", revision_id="r1", kind="panel_schedule", file_format="XLSX",
                 sha256=H, size_bytes=1024)
    assert a.draft is True
    with pytest.raises(ValidationError):  # issued without manifest or approval
        Artifact(**{**a.model_dump(), "draft": False})
    with pytest.raises(ValidationError):
        Artifact(**{**a.model_dump(), "draft": False, "manifest_id": "man-1"})
    Artifact(**{**a.model_dump(), "draft": False, "manifest_id": "man-1", "approval_refs": ["appr-1"]})
