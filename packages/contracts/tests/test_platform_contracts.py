"""Engine envelopes, change sets, traces, baselines and core entities (plan pp.24–29, 42, 46, 66–68)."""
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


def request(**over):
    data = dict(project_id="project-demo", revision_id="rev-0007", input_snapshot_hash=H,
                engine={"id": "electrical.radial", "version": "0.1.0"},
                rule_pack={"id": "DEMO_NON_REGULATORY", "version": "1"}, entities=["circuit-001"],
                options={"respect_locks": True})
    data.update(over)
    return EngineRequest.model_validate(data)


def test_plan_p27_request_example_is_valid_in_draft_mode():
    assert request().mode.value == "draft"


def test_professional_mode_needs_a_baseline_and_a_real_rule_pack():
    with pytest.raises(ValidationError):
        request(mode="professional")
    with pytest.raises(ValidationError):
        request(mode="professional", baseline_set_id="baseline-1")  # demo pack is never professional
    request(mode="professional", baseline_set_id="baseline-1", rule_pack={"id": "KSA-ELEC", "version": "2026.1"})


def test_plan_p27_blocked_result_example_and_missing_is_not_zero():
    prov = {"input_snapshot_hash": H, "engine": {"id": "electrical.radial", "version": "0.1.0"},
            "rule_pack": {"id": "DEMO_NON_REGULATORY", "version": "1"}}
    blocked = EngineResult(run_id="run-001", status="blocked_missing_input", provenance=prov,
                           issues=[{"code": "SUPPLY_FAULT_LEVEL_MISSING", "entity_id": "panel-001",
                                    "severity": "blocker", "required_field": "source.fault_level"}])
    assert blocked.results == []
    with pytest.raises(ValidationError):
        EngineResult(run_id="run-002", status="blocked_missing_input", provenance=prov,
                     results=[{"voltage_drop": 0.0}],
                     issues=[{"code": "X_MISSING", "severity": "blocker", "required_field": "x"}])
    with pytest.raises(ValidationError):
        EngineResult(run_id="run-003", status="blocked_missing_input", provenance=prov, issues=[])


def test_impact_counts_are_unique_ids_and_unknown_when_comparison_failed():
    cs = ChangeSet(change_id="ch-07", project_id="p", from_baseline="b6", to_baseline="b7",
                   impacted_object_ids=["a", "b", "a", "c"], invalidated_calculation_ids=["r1", "r1"],
                   affected_sheet_ids=["E-101"])
    assert cs.counts == {"objects": 3, "calculations": 1, "schedules": 0, "sheets": 1}
    failed = ChangeSet(change_id="ch-08", project_id="p", from_baseline="b6", to_baseline="b7",
                       comparison_failed=True)
    assert set(failed.counts.values()) == {None}  # never shown as "0 affected = safe"


def test_domain_event_names_are_versioned():
    DomainEvent(event_type="RouteGeometryChanged.v1", event_id="evt-007", project_id="demo", object_id="route-12",
                base_revision="r6", new_revision="r7", stage="SHOP_DRAWING",
                measures={"length": Quantity(value=78.0, unit="m", basis="modeled")},
                caused_by="command-211", actor_id="user-demo", correlation_id="workflow-90", occurred_at=T0)
    with pytest.raises(ValidationError):
        DomainEvent(event_type="route changed", event_id="e", project_id="p", caused_by="c", actor_id="a",
                    correlation_id="w", occurred_at=T0)


def test_trace_rules_class_a_never_calls_ai_and_ai_calls_are_recorded():
    TraceRecord(trace_id="t1", workflow_run="wr-9", step_id="vd", attempt=1, execution_class="A", outcome="ok")
    with pytest.raises(ValidationError):
        TraceRecord(trace_id="t2", workflow_run="wr-9", step_id="vd", attempt=1, execution_class="A",
                    ai_invoked=True, model_ref="provider/model", prompt_version="3", outcome="ok")
    with pytest.raises(ValidationError):
        TraceRecord(trace_id="t3", workflow_run="wr-9", step_id="room", attempt=1, execution_class="B",
                    ai_invoked=True, outcome="ok")
    with pytest.raises(ValidationError):
        TraceRecord(trace_id="t4", workflow_run="wr-9", step_id="room", attempt=1, execution_class="B",
                    ai_invoked=True, model_ref="m", prompt_version="3", reported_confidence=0.97, outcome="ok")


def test_baseline_approval_needs_all_hashes_and_demo_is_never_professional():
    hashes = {k: H for k in ("code_snapshot", "authority_profile", "template_set", "bim_standard", "workflow_version")}
    base = dict(baseline_set_id="b1", project_id="p", code_snapshot_id="c", authority_profile_id="a",
                template_set_id="t", bim_standard_id="s", workflow_version="w")
    with pytest.raises(ValidationError):
        BaselineSet(**base, status=BaselineStatus.APPROVED, approved_by="eng", approved_at=T0)
    ok = BaselineSet(**base, hashes=hashes, status=BaselineStatus.APPROVED, approved_by="eng", approved_at=T0)
    assert ok.professional_use_allowed
    demo = BaselineSet(**base, hashes=hashes, status=BaselineStatus.APPROVED, approved_by="eng", approved_at=T0,
                       non_regulatory_demo=True)
    assert not demo.professional_use_allowed
    with pytest.raises(ValidationError):
        BaselineSet(**{**base, "code_snapshot_id": ""}, hashes=hashes,
                    status=BaselineStatus.APPROVED, approved_by="eng", approved_at=T0)
    with pytest.raises(ValidationError):
        ok.status = BaselineStatus.DRAFT  # approved baselines are immutable


def test_load_never_assumes_a_power_factor():
    common = dict(load_id="ld1", object_id="obj", active_power=Quantity(value=10, unit="kW", basis="connected"),
                  phases=3, voltage=Quantity(value=400, unit="V", basis="line_to_line"))
    with pytest.raises(ValidationError):
        Load(**common)
    Load(**common, power_factor=0.9)
    Load(**common, power_factor=0.5, apparent_power=Quantity(value=20, unit="kVA", basis="connected"))
    with pytest.raises(ValidationError):
        Load(**common, apparent_power=Quantity(value=9, unit="kVA", basis="connected"))  # P > S is impossible
    with pytest.raises(ValidationError):
        Load(**common, apparent_power=Quantity(value=20, unit="kVA", basis="demand"))  # basis conflict
    with pytest.raises(ValidationError):
        Load(**common, power_factor=0.9,
             apparent_power=Quantity(value=20, unit="kVA", basis="connected"))  # 10/20 != 0.9
    with pytest.raises(ValidationError):
        Load(**{**common, "active_power": Quantity(value=10, unit="kVA", basis="connected")}, power_factor=0.9)


def test_revision_space_job_artifact_rules():
    with pytest.raises(ValidationError):
        Revision(revision_id="r2", project_id="p", number=2, created_at=T0)  # needs parent
    with pytest.raises(ValidationError):
        Revision(revision_id="r1", project_id="p", number=1, status="ISSUED", created_at=T0)  # needs snapshot
    with pytest.raises(ValidationError):
        Space(space_id="s", project_id="p", revision_id="r", level_id="L1",
              area=Quantity(value=4, unit="mm2"))  # a conductor size is not a room area
    with pytest.raises(ValidationError):
        Job(job_id="j", project_id="p", tenant_id="t", kind="import", status="RUNNING", idempotency_key="idem-0001",
            input_hash=H, engine_version="0.1.0", actor_id="u")  # running without a lease
    a = Artifact(artifact_id="art", project_id="p", revision_id="r1", kind="panel_schedule", file_format="XLSX",
                 sha256=H, size_bytes=1024)
    assert a.draft is True
    with pytest.raises(ValidationError):
        Artifact(artifact_id="issued-bad", project_id="p", revision_id="r1", kind="panel_schedule",
                 file_format="XLSX", sha256=H, size_bytes=1024, draft=False)
    issued = Artifact(artifact_id="issued-ok", project_id="p", revision_id="r1", kind="panel_schedule",
                      file_format="XLSX", sha256=H, size_bytes=1024, draft=False, manifest_id="manifest-r1",
                      qa_check_ids=["qa-current-1"], approval_refs=["approval-1"])
    assert not issued.draft and issued.manifest_id == "manifest-r1"
