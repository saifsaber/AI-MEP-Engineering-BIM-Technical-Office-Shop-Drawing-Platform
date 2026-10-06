"""One-click synthetic v2 demo used only by T-010 integration evidence.

The script is intentionally DEMO_NON_REGULATORY. It exercises the real local persistence,
geometry/rules/BIM-preflight/calculation/publishing stack and is idempotent at the durable
job boundary. It never claims code compliance, native Revit execution, DWG support or
permission to issue documents.
"""
from __future__ import annotations

import argparse
import json
import math
from datetime import datetime, timezone
from pathlib import Path

from mep_contracts.checks import CODE_VERIFICATION_REQUIRED, Outcome, Verification
from mep_contracts.commands import BimCommand, BimOperation, CircuitInfo
from mep_contracts.core import JobStatus, Load
from mep_contracts.objects import Point3
from mep_contracts.quantities import Quantity

from adapters.dxf.minimal_ascii import read_ascii_dxf
from domain.content.manifest import FamilyContentManifest
from engines.bim.content_validator import ParameterWriteIntent, build_context, validate_bim_intent
from engines.calculations.radial_lv import Radial3PhaseInput, calculate_radial_3ph, recalculate_route
from engines.design.distribution.assignment import DistributionAssignments
from engines.geometry.normalize import resolve_scale
from engines.input.dxf_audit import audit
from engines.rules.evaluator import Rule, engineering_checks
from services.api.artifacts import ArtifactIndex
from services.api.persistence import Store
from services.publishing.draft_package import build_draft_package
from services.publishing.model import DraftObject, DraftSnapshot

ROOT = Path(__file__).resolve().parents[1]
DXF = ROOT / "fixtures" / "dxf" / "demo_office_mm.dxf"
RULES = ROOT / "rules" / "demo" / "DEMO_NON_REGULATORY.json"
ACTOR = "actor-demo"
MODEL_REVISION = "model-rev-1"
BASELINE = "baseline-demo-1"
PACKAGE_ID = "pkg-demo-v2"


def require(condition: bool, code: str) -> None:
    if not condition:
        raise RuntimeError(code)


def result_quantity(result, name: str) -> Quantity:
    for item in result.results:
        if item.name == name and item.quantity is not None:
            return item.quantity
    raise RuntimeError(f"MISSING_RESULT:{name}")


def result_check(result, name: str):
    for item in result.results:
        if item.name == name and item.check is not None:
            return item.check
    raise RuntimeError(f"MISSING_CHECK:{name}")


def load_rules() -> list[Rule]:
    payload = json.loads(RULES.read_text(encoding="utf-8"))
    return [Rule(**row) for row in payload["rules"]]


def reference_route_m() -> float:
    doc = read_ascii_dxf(DXF)
    scale = resolve_scale(doc)
    ref = next(entity for entity in doc.entities if entity.kind == "LINE" and entity.layer == "A-REF")
    start = scale.transform.apply(tuple(ref.data["start"]))
    end = scale.transform.apply(tuple(ref.data["end"]))
    return math.dist(start, end)


def run_engine_slice(project_id: str, revision_id: str):
    # T-005 input capability/loss audit and explicit geometry scale.
    doc = read_ascii_dxf(DXF)
    source_audit = audit(doc)
    require(source_audit.rejected == {"CIRCLE": 1}, "DXF_AUDIT_DRIFT")
    route_m = reference_route_m()
    require(abs(route_m - 12.0) < 1e-12, "REFERENCE_ROUTE_DRIFT")

    load_object_id = "obj-load-demo-001"
    circuit_object_id = "obj-circuit-demo-001"

    # T-006 deterministic demo rules.
    checks = engineering_checks(
        load_rules()[:2],
        {"demo.target_a": 350, "demo.target_b": 8},
        object_id=circuit_object_id,
        revision_id=revision_id,
        baseline_set_id=BASELINE,
    )
    require(len(checks) == 1 and checks[0].outcome is Outcome.PASS, "DEMO_RULE_CHECK_FAILED")
    require(checks[0].verification is Verification.VERIFIED, "DEMO_RULE_NOT_VERIFIED")

    # T-007 canonical BIM/content preflight only. No native-host result is produced.
    manifest = FamilyContentManifest(
        content_id="fam-light-demo",
        family_guid="guid-demo-1",
        version="3",
        approved=True,
        supported_hosts=frozenset({"2026"}),
        type_ids=frozenset({"T-600"}),
        parameter_bindings={"MountingHeight": "instance"},
        connector_voltage=Quantity(value=230.0, unit="V", basis="line_to_neutral"),
        connector_phases=1,
        content_hash="sha256:" + "b" * 64,
    )
    command = BimCommand(
        command_id="cmd-demo-v2",
        idempotency_key="command-demo-v2",
        project_id=project_id,
        model_id="model-demo",
        expected_model_revision=MODEL_REVISION,
        actor_id=ACTOR,
        operation=BimOperation.PLACE_FIXTURE,
        object_id="obj-light-demo",
        family_version_id=manifest.family_version_id,
        type_id="T-600",
        host_object_id="host-1",
        position=Point3(x=1.0, y=2.0, z=2.8, unit="m", coordinate_system_id="shared-1"),
        level_id="level-1",
        circuit_id="circuit-1",
        rule_baseline_id=BASELINE,
        correlation_id="corr-demo-v2",
        dry_run=True,
    )
    context = build_context(
        model_id="model-demo",
        model_revision=MODEL_REVISION,
        manifest=manifest,
        host_object_ids={"host-1"},
        level_ids={"level-1"},
        circuits={
            "circuit-1": CircuitInfo(
                circuit_id="circuit-1",
                voltage=Quantity(value=230.0, unit="V", basis="line_to_neutral"),
                phases=1,
            )
        },
    )
    findings = validate_bim_intent(
        command,
        context,
        manifest,
        host_version="2026",
        parameter_writes=(ParameterWriteIntent("MountingHeight", "instance"),),
    )
    require(not findings, "BIM_PREFLIGHT_FAILED")

    # T-008 deterministic calculation. Numeric result can complete while compliance stays blocked.
    calc_case = Radial3PhaseInput(
        circuit_id="circuit-demo-001",
        active_power=Quantity(value=10_000.0, unit="W", basis="connected"),
        line_voltage=Quantity(value=400.0, unit="V", basis="line_to_line"),
        power_factor=0.9,
        route_length=Quantity(value=50.0, unit="m", basis="route"),
        resistance_per_length=Quantity(value=0.8, unit="ohm/km"),
        reactance_per_length=Quantity(value=0.08, unit="ohm/km"),
    )
    golden = calculate_radial_3ph(calc_case, revision_id=revision_id)
    require(abs(result_quantity(golden, "current").value - 16.037507477) <= 1e-6, "CURRENT_GOLDEN_DRIFT")
    require(abs(result_quantity(golden, "voltage_drop").value - 1.048432210) <= 1e-6, "DROP_GOLDEN_DRIFT")
    compliance = result_check(golden, "compliance")
    require(compliance.outcome is Outcome.BLOCKED, "UNVERIFIED_COMPLIANCE_MUST_BLOCK")
    require(compliance.verification is Verification.UNVERIFIED, "UNVERIFIED_COMPLIANCE_MUST_STAY_UNVERIFIED")
    require(compliance.reason_code == CODE_VERIFICATION_REQUIRED, "COMPLIANCE_REASON_DRIFT")

    impact = recalculate_route(
        calc_case,
        Quantity(value=route_m, unit="m", basis="route"),
        run_id="calc-route-demo-v2",
    )
    require("issue_gate" in impact.stale_dependents, "ROUTE_CHANGE_MUST_STALE_ISSUE_GATE")

    assignments = DistributionAssignments()
    canonical_load = Load(
        load_id="load-demo-001",
        object_id=load_object_id,
        active_power=Quantity(value=10_000.0, unit="W", basis="connected"),
        power_factor=1.0,
        apparent_power=Quantity(value=10_000.0, unit="VA", basis="connected"),
        phases=3,
        voltage=Quantity(value=400.0, unit="V", basis="line_to_line"),
    )
    assignments.assign(canonical_load, calc_case.circuit_id)
    require(assignments.panel_total_w({calc_case.circuit_id}) == 10_000.0, "PANEL_TOTAL_DRIFT")

    return impact, load_object_id, circuit_object_id


def ensure_project(store: Store, tenant: str, project_id: str):
    project = store.get_project(tenant, project_id)
    if project is None:
        project, revision = store.create_project_with_revision(
            tenant_id=tenant,
            project_id=project_id,
            name="V2 Browser Demo Office",
            stage="DETAILED_DESIGN",
            revision_id="rev-demo-001",
            actor_id=ACTOR,
            created_at=datetime(2026, 10, 6, 9, 0, tzinfo=timezone.utc),
        )
        return project, revision
    revision = store.latest_revision(tenant, project_id)
    if revision is None:
        raise RuntimeError("PROJECT_WITHOUT_REVISION")
    return project, revision


def ensure_failed_retry_job(store: Store, tenant: str, project_id: str, input_hash: str) -> str:
    record = store.enqueue_job(
        tenant_id=tenant,
        project_id=project_id,
        kind="retry-demo",
        idempotency_key="idem-retry-demo-v2",
        input_hash=input_hash,
        engine_version="retry-demo/0.1.0-spec",
        actor_id=ACTOR,
    )
    if record.job.status is JobStatus.QUEUED:
        claimed = store.claim_job(record.job.job_id, "worker-retry-seed", datetime.now(timezone.utc))
        record = store.fail_job(claimed.job.job_id, "worker-retry-seed", "DEMO_TRANSIENT_IO")
    if record.job.status not in {JobStatus.FAILED, JobStatus.QUEUED}:
        raise RuntimeError(f"RETRY_DEMO_UNEXPECTED_STATUS:{record.job.status.value}")
    return record.job.job_id


def run(args: argparse.Namespace) -> dict[str, object]:
    db = Path(args.db)
    artifact_root = Path(args.artifact_root)
    db.parent.mkdir(parents=True, exist_ok=True)
    artifact_root.mkdir(parents=True, exist_ok=True)

    store = Store(db)
    project, revision = ensure_project(store, args.tenant, args.project)
    impact, load_object_id, circuit_object_id = run_engine_slice(project.project_id, revision.revision_id)

    package_job = store.enqueue_job(
        tenant_id=args.tenant,
        project_id=project.project_id,
        kind="draft-package",
        idempotency_key="idem-draft-package-v2",
        input_hash=impact.new_input_hash,
        engine_version="draft-package/0.1.0-spec",
        actor_id=ACTOR,
    )

    index = ArtifactIndex(artifact_root)
    if package_job.job.status is JobStatus.SUCCEEDED:
        artifacts = index.list(args.tenant, project.project_id)
        require(len(artifacts) == 3, "REUSED_PACKAGE_ARTIFACT_COUNT_DRIFT")
        require(
            {item.artifact.artifact_id for item in artifacts} == set(package_job.job.artifact_ids),
            "REUSED_PACKAGE_ARTIFACT_ID_DRIFT",
        )
        retry_job_id = ensure_failed_retry_job(
            store,
            args.tenant,
            project.project_id,
            "sha256:" + "d" * 64,
        )
        return {
            "status": "REUSED",
            "project_id": project.project_id,
            "revision_id": revision.revision_id,
            "job_id": package_job.job.job_id,
            "retry_job_id": retry_job_id,
            "issue_ready": False,
            "artifacts": [
                {
                    "artifact_id": item.artifact.artifact_id,
                    "file_name": item.file_name,
                    "sha256": item.artifact.sha256,
                }
                for item in artifacts
            ],
        }

    if package_job.job.status is not JobStatus.QUEUED:
        raise RuntimeError(f"DRAFT_JOB_NOT_SAFE_TO_AUTO_RUN:{package_job.job.status.value}")

    claimed = store.claim_job(
        package_job.job.job_id,
        "worker-draft-demo",
        datetime.now(timezone.utc),
        lease_seconds=300,
    )

    snapshot = DraftSnapshot(
        snapshot_id=impact.new_input_hash,
        project_id=project.project_id,
        revision_id=revision.revision_id,
        objects=(
            DraftObject(load_object_id, "LOAD", "LD-01", 10_000.0, "W"),
            DraftObject(
                circuit_object_id,
                "CIRCUIT",
                "C-01",
                result_quantity(impact.result, "voltage_drop").value,
                "V",
            ),
        ),
    )
    package_root = artifact_root / args.tenant / project.project_id / PACKAGE_ID
    package = build_draft_package(snapshot, package_root, PACKAGE_ID)
    artifact_ids = tuple(record.artifact.artifact_id for record in package.artifacts)

    completed = store.complete_job(
        claimed.job.job_id,
        "worker-draft-demo",
        artifact_ids=artifact_ids,
    )
    require(completed.job.status is JobStatus.SUCCEEDED, "DRAFT_JOB_NOT_SUCCEEDED")

    artifacts = index.list(args.tenant, project.project_id)
    require(len(artifacts) == 3, "PUBLISHED_ARTIFACT_COUNT_DRIFT")
    retry_job_id = ensure_failed_retry_job(
        store,
        args.tenant,
        project.project_id,
        "sha256:" + "d" * 64,
    )
    return {
        "status": "SUCCEEDED",
        "project_id": project.project_id,
        "revision_id": revision.revision_id,
        "job_id": completed.job.job_id,
        "retry_job_id": retry_job_id,
        "issue_ready": False,
        "artifacts": [
            {
                "artifact_id": item.artifact.artifact_id,
                "file_name": item.file_name,
                "sha256": item.artifact.sha256,
            }
            for item in artifacts
        ],
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--db", required=True)
    parser.add_argument("--artifact-root", required=True)
    parser.add_argument("--tenant", default="tenant-demo")
    parser.add_argument("--project", default="project-demo-e2e")
    args = parser.parse_args()
    print(json.dumps(run(args), sort_keys=True))


if __name__ == "__main__":
    main()
