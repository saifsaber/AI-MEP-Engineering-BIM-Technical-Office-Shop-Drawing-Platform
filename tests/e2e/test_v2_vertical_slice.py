from __future__ import annotations

import json
import math
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

from mep_contracts.checks import CODE_VERIFICATION_REQUIRED, Outcome, Verification
from mep_contracts.commands import BimCommand, BimOperation, CircuitInfo
from mep_contracts.core import JobStatus, Load
from mep_contracts.engine import RunStatus
from mep_contracts.objects import Point3
from mep_contracts.quantities import Quantity

from adapters.dxf.minimal_ascii import read_ascii_dxf
from domain.content.manifest import FamilyContentManifest
from engines.bim.content_validator import ParameterWriteIntent, build_context, validate_bim_intent
from engines.calculations.radial_lv import Radial3PhaseInput, calculate_radial_3ph, recalculate_route
from engines.design.distribution.assignment import DistributionAssignments
from engines.geometry.normalize import GeometryBlocked, resolve_scale, space_candidates
from engines.input.dxf_audit import audit
from engines.rules.evaluator import Rule, engineering_checks
from services.api.artifacts import ArtifactIndex
from services.api.persistence import Store
from services.publishing.draft_package import build_draft_package
from services.publishing.model import DraftObject, DraftSnapshot

ROOT = Path(__file__).resolve().parents[2]
DXF = ROOT / "fixtures" / "dxf" / "demo_office_mm.dxf"
AMBIGUOUS_DXF = ROOT / "fixtures" / "dxf" / "ambiguous_scale.dxf"
RULES = ROOT / "rules" / "demo" / "DEMO_NON_REGULATORY.json"
T0 = datetime(2026, 10, 6, 8, 30, tzinfo=timezone.utc)


def load_demo_rules() -> list[Rule]:
    payload = json.loads(RULES.read_text(encoding="utf-8"))
    return [Rule(**row) for row in payload["rules"]]


def result_quantity(result, name: str) -> Quantity:
    for item in result.results:
        if item.name == name and item.quantity is not None:
            return item.quantity
    raise AssertionError(f"missing calculation result {name}")


def result_check(result, name: str):
    for item in result.results:
        if item.name == name and item.check is not None:
            return item.check
    raise AssertionError(f"missing calculation check {name}")


def reference_route_m() -> float:
    doc = read_ascii_dxf(DXF)
    scale = resolve_scale(doc)
    ref = next(entity for entity in doc.entities if entity.kind == "LINE" and entity.layer == "A-REF")
    start = scale.transform.apply(tuple(ref.data["start"]))
    end = scale.transform.apply(tuple(ref.data["end"]))
    return math.dist(start, end)


class V2VerticalSliceTests(unittest.TestCase):
    def test_one_revision_flows_across_platform_geometry_rules_bim_calc_publish_and_retry(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            store = Store(root / "platform.sqlite")
            project, revision = store.create_project_with_revision(
                tenant_id="tenant-demo",
                project_id="project-demo",
                name="Demo Integration Office",
                stage="DETAILED_DESIGN",
                revision_id="rev-001",
                actor_id="actor-demo",
                created_at=T0,
            )

            # T-005: source audit + conservative geometry.
            doc = read_ascii_dxf(DXF)
            input_audit = audit(doc)
            self.assertEqual(input_audit.rejected, {"CIRCLE": 1})
            self.assertEqual(input_audit.converted, {})
            scale = resolve_scale(doc)
            candidates = space_candidates(doc, scale)
            self.assertEqual(len(candidates), 5)
            self.assertTrue(all(not candidate.confirmed for candidate in candidates))
            route_m = reference_route_m()
            self.assertAlmostEqual(route_m, 12.0, delta=1e-12)

            load_object_id = "obj-load-demo-001"
            circuit_object_id = "obj-circuit-demo-001"

            # T-006: verified demo rules can pass numerically but remain DEMO_NON_REGULATORY context.
            demo_rules = load_demo_rules()
            checks = engineering_checks(
                demo_rules[:2],
                {"demo.target_a": 350, "demo.target_b": 8},
                object_id=circuit_object_id,
                revision_id=revision.revision_id,
                baseline_set_id="baseline-demo-1",
            )
            self.assertEqual(len(checks), 1)
            self.assertEqual(checks[0].outcome, Outcome.PASS)
            self.assertEqual(checks[0].verification, Verification.VERIFIED)

            # T-007: canonical BIM command + content preflight. No native Revit acceptance is claimed.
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
                command_id="cmd-demo-1",
                idempotency_key="command-demo-0001",
                project_id=project.project_id,
                model_id="model-demo",
                expected_model_revision="model-rev-1",
                actor_id="actor-demo",
                operation=BimOperation.PLACE_FIXTURE,
                object_id="obj-light-demo",
                family_version_id=manifest.family_version_id,
                type_id="T-600",
                host_object_id="host-1",
                position=Point3(
                    x=1.0,
                    y=2.0,
                    z=2.8,
                    unit="m",
                    coordinate_system_id="shared-1",
                ),
                level_id="level-1",
                circuit_id="circuit-1",
                rule_baseline_id="baseline-demo-1",
                correlation_id="corr-demo-1",
                dry_run=True,
            )
            context = build_context(
                model_id="model-demo",
                model_revision="model-rev-1",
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
            self.assertEqual(
                validate_bim_intent(
                    command,
                    context,
                    manifest,
                    host_version="2026",
                    parameter_writes=(ParameterWriteIntent("MountingHeight", "instance"),),
                ),
                [],
            )

            # T-008: golden case then a geometry-derived route change.
            calc_case = Radial3PhaseInput(
                circuit_id="circuit-demo-001",
                active_power=Quantity(value=10_000.0, unit="W", basis="connected"),
                line_voltage=Quantity(value=400.0, unit="V", basis="line_to_line"),
                power_factor=0.9,
                route_length=Quantity(value=50.0, unit="m", basis="route"),
                resistance_per_length=Quantity(value=0.8, unit="ohm/km"),
                reactance_per_length=Quantity(value=0.08, unit="ohm/km"),
            )
            golden = calculate_radial_3ph(calc_case, revision_id=revision.revision_id)
            self.assertEqual(golden.status, RunStatus.COMPLETED)
            self.assertAlmostEqual(result_quantity(golden, "current").value, 16.037507477, delta=1e-6)
            self.assertAlmostEqual(result_quantity(golden, "voltage_drop").value, 1.048432210, delta=1e-6)
            compliance = result_check(golden, "compliance")
            self.assertEqual(compliance.outcome, Outcome.BLOCKED)
            self.assertEqual(compliance.verification, Verification.UNVERIFIED)
            self.assertEqual(compliance.reason_code, CODE_VERIFICATION_REQUIRED)

            impact = recalculate_route(
                calc_case,
                Quantity(value=route_m, unit="m", basis="route"),
                run_id="calc-route-demo-1",
            )
            self.assertEqual(impact.circuit_id, calc_case.circuit_id)
            self.assertNotEqual(impact.previous_input_hash, impact.new_input_hash)
            self.assertIn("issue_gate", impact.stale_dependents)

            distribution = DistributionAssignments()
            canonical_load = Load(
                load_id="load-demo-001",
                object_id=load_object_id,
                active_power=Quantity(value=10_000.0, unit="W", basis="connected"),
                power_factor=1.0,
                apparent_power=Quantity(value=10_000.0, unit="VA", basis="connected"),
                phases=3,
                voltage=Quantity(value=400.0, unit="V", basis="line_to_line"),
            )
            distribution.assign(canonical_load, calc_case.circuit_id)
            self.assertEqual(distribution.panel_total_w({calc_case.circuit_id}), 10_000.0)

            # T-009: actual draft files share the same project/revision/snapshot/source identities.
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
            package_root = root / "artifacts" / "tenant-demo" / project.project_id / "pkg-demo-001"
            package = build_draft_package(snapshot, package_root, "pkg-demo-001")
            self.assertEqual({record.snapshot_id for record in package.artifacts}, {snapshot.snapshot_id})
            self.assertEqual(
                {record.artifact.revision_id for record in package.artifacts},
                {revision.revision_id},
            )
            for record in package.artifacts:
                self.assertEqual(set(record.artifact.source_object_ids), set(snapshot.object_ids))
                self.assertTrue((package_root / record.relative_path).is_file())

            # T-003 artifact reader consumes the exact T-009 manifest/files without a translation layer.
            artifact_index = ArtifactIndex(root / "artifacts")
            indexed = artifact_index.list("tenant-demo", project.project_id)
            self.assertEqual(len(indexed), 3)
            self.assertEqual(
                {item.artifact.artifact_id for item in indexed},
                {record.artifact.artifact_id for record in package.artifacts},
            )
            self.assertEqual(
                {tuple(sorted(item.artifact.source_object_ids)) for item in indexed},
                {tuple(sorted(snapshot.object_ids))},
            )

            # T-003: one durable job identity survives explicit failure/retry and service restart.
            job_a = store.enqueue_job(
                tenant_id="tenant-demo",
                project_id=project.project_id,
                kind="draft-package",
                idempotency_key="idem-demo-0001",
                input_hash=impact.new_input_hash,
                engine_version="draft-package/0.1.0-spec",
                actor_id="actor-demo",
            )
            job_b = store.enqueue_job(
                tenant_id="tenant-demo",
                project_id=project.project_id,
                kind="draft-package",
                idempotency_key="idem-demo-0001",
                input_hash=impact.new_input_hash,
                engine_version="draft-package/0.1.0-spec",
                actor_id="actor-demo",
            )
            self.assertEqual(job_a.job.job_id, job_b.job.job_id)

            claimed = store.claim_job(job_a.job.job_id, "worker-demo", T0)
            self.assertEqual(claimed.job.status, JobStatus.RUNNING)
            store.fail_job(claimed.job.job_id, "worker-demo", "TRANSIENT_IO")
            retried = store.retry_job("tenant-demo", project.project_id, claimed.job.job_id)
            self.assertEqual(retried.job.attempt, 2)
            claimed_again = store.claim_job(retried.job.job_id, "worker-demo-2", T0 + timedelta(minutes=1))
            completed = store.complete_job(
                claimed_again.job.job_id,
                "worker-demo-2",
                artifact_ids=tuple(record.artifact.artifact_id for record in package.artifacts),
            )
            self.assertEqual(completed.job.status, JobStatus.SUCCEEDED)

            restarted = Store(root / "platform.sqlite")
            persisted = restarted.get_job("tenant-demo", project.project_id, completed.job.job_id)
            self.assertIsNotNone(persisted)
            assert persisted is not None
            self.assertEqual(persisted.job.status, JobStatus.SUCCEEDED)
            self.assertEqual(set(persisted.job.artifact_ids), {
                record.artifact.artifact_id for record in package.artifacts
            })

    def test_unverified_rule_unknown_scale_and_crashed_write_fail_closed(self):
        fake_rule = engineering_checks(
            [load_demo_rules()[-1]],
            {"demo.fake": "X"},
            object_id="object-1",
            revision_id="rev-1",
            baseline_set_id="baseline-demo-1",
        )[0]
        self.assertEqual(fake_rule.outcome, Outcome.BLOCKED)
        self.assertEqual(fake_rule.verification, Verification.UNVERIFIED)
        self.assertEqual(fake_rule.reason_code, CODE_VERIFICATION_REQUIRED)

        with self.assertRaises(GeometryBlocked):
            resolve_scale(read_ascii_dxf(AMBIGUOUS_DXF))

        with tempfile.TemporaryDirectory() as tmp:
            store = Store(Path(tmp) / "crash.sqlite")
            project, _ = store.create_project_with_revision(
                tenant_id="tenant-demo",
                project_id="project-crash",
                name="Crash Demo",
                stage="DETAILED_DESIGN",
                revision_id="rev-crash-1",
                actor_id="actor-demo",
                created_at=T0,
            )
            job = store.enqueue_job(
                tenant_id="tenant-demo",
                project_id=project.project_id,
                kind="native-write",
                idempotency_key="idem-crash-0001",
                input_hash="sha256:" + "c" * 64,
                engine_version="native-write/0.1.0-spec",
                actor_id="actor-demo",
            )
            store.claim_job(job.job.job_id, "worker-crash", T0, lease_seconds=1)
            reconciled = store.reconcile_expired_leases(T0 + timedelta(seconds=2))
            self.assertEqual(reconciled[0].job.status, JobStatus.OUTCOME_UNKNOWN)
            with self.assertRaisesRegex(RuntimeError, "JOB_RECONCILIATION_REQUIRED"):
                store.claim_job(job.job.job_id, "worker-retry", T0 + timedelta(seconds=3))


if __name__ == "__main__":
    unittest.main()
