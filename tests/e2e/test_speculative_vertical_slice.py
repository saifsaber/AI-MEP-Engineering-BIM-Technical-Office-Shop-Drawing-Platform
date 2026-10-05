from __future__ import annotations

import json
import math
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path

from adapters.dxf.minimal_ascii import read_ascii_dxf
from domain.content.manifest import ConnectorSpec, FamilyContentManifest
from engines.bim.content_validator import CircuitSnapshot, validate_content_request
from engines.calculations.radial_lv import Radial3PhaseInput, calculate_radial_3ph, recalculate_route
from engines.design.distribution.assignment import DistributionAssignments, Load
from engines.geometry.normalize import resolve_scale, space_candidates
from engines.input.dxf_audit import audit
from engines.rules.evaluator import CODE_VERIFICATION_REQUIRED, Rule, evaluate
from services.api.persistence import Store
from services.publishing.model import DraftArtifactRecord, DraftObject, DraftPackageManifest, DraftSnapshot

ROOT = Path(__file__).resolve().parents[2]
DXF = ROOT / "fixtures" / "dxf" / "demo_office_mm.dxf"
RULES = ROOT / "rules" / "demo" / "DEMO_NON_REGULATORY.json"
HASH = "sha256:" + "a" * 64


def _load_demo_rules() -> list[Rule]:
    payload = json.loads(RULES.read_text(encoding="utf-8"))
    return [Rule(**row) for row in payload["rules"]]


def _reference_route_m() -> float:
    doc = read_ascii_dxf(DXF)
    scale = resolve_scale(doc)
    ref = next(entity for entity in doc.entities if entity.kind == "LINE" and entity.layer == "A-REF")
    x1, y1 = ref.data["start"]
    x2, y2 = ref.data["end"]
    return math.hypot(x2 - x1, y2 - y1) * scale.metres_per_drawing_unit


class SpeculativeVerticalSliceTests(unittest.TestCase):
    def test_one_snapshot_flows_across_platform_geometry_rules_bim_calc_and_draft_manifest(self):
        with tempfile.TemporaryDirectory() as tmp:
            # Platform persistence: business identity is tenant/project scoped and durable.
            db = Path(tmp) / "platform.sqlite"
            store = Store(db)
            project = store.create_project("tenant-demo", "project-demo", "Demo Office", "DESIGN")
            store.create_revision("tenant-demo", project.project_id, "rev-001", 1)

            # Input/geometry: audit the synthetic source and derive one explicit route dimension.
            doc = read_ascii_dxf(DXF)
            input_audit = audit(doc)
            self.assertEqual(input_audit.rejected, {"CIRCLE": 1})
            scale = resolve_scale(doc)
            candidates = space_candidates(doc, scale)
            self.assertEqual(len(candidates), 5)
            self.assertTrue(all(not candidate.confirmed for candidate in candidates))
            route_m = _reference_route_m()
            self.assertAlmostEqual(route_m, 12.0, delta=1e-12)

            # Rules: only verified compatible DEMO rules participate in the happy software path.
            demo_rules = _load_demo_rules()
            rule_result = evaluate(demo_rules[:2], {"demo.target_a": 350, "demo.target_b": 8})
            self.assertTrue(rule_result.passed)

            # BIM/content preflight: deterministic checks succeed without claiming a native Revit run.
            manifest = FamilyContentManifest(
                content_id="fam-light-demo",
                family_guid="guid-demo-1",
                version="3",
                approved=True,
                supported_hosts=frozenset({"2026"}),
                type_ids=frozenset({"T-600"}),
                parameter_bindings={"MountingHeight": "instance"},
                connector=ConnectorSpec(230, "V", "line_to_neutral", 1),
                content_hash=HASH,
            )
            bim_findings = validate_content_request(
                {
                    "family_version_id": "fam-light-demo@3",
                    "type_id": "T-600",
                    "parameter_writes": [{"name": "MountingHeight", "binding": "instance"}],
                },
                manifest,
                "2026",
                CircuitSnapshot(230, "V", "line_to_neutral", 1),
            )
            self.assertEqual(bim_findings, ())

            # Calculation: prove the golden software case, then feed the geometry-derived route as a change.
            calc_case = Radial3PhaseInput(
                circuit_id="circuit-demo-001",
                active_power_w=10_000.0,
                line_voltage_v=400.0,
                power_factor=0.9,
                route_length_m=50.0,
                resistance_ohm_per_km=0.8,
                reactance_ohm_per_km=0.08,
            )
            golden = calculate_radial_3ph(calc_case)
            self.assertAlmostEqual(golden.current_a or 0.0, 16.037507477, delta=1e-6)
            self.assertAlmostEqual(golden.voltage_drop_v or 0.0, 1.048432210, delta=1e-6)

            impact = recalculate_route(calc_case, route_m)
            self.assertEqual(impact.circuit_id, calc_case.circuit_id)
            self.assertNotEqual(impact.previous_input_hash, impact.new_input_hash)
            self.assertIn("issue_gate", impact.stale_dependents)

            distribution = DistributionAssignments()
            distribution.assign(Load("load-demo-001", 10_000.0), calc_case.circuit_id)
            self.assertEqual(distribution.panel_total_w({calc_case.circuit_id}), 10_000.0)

            # Publishing: the same revision/snapshot identity is carried into every draft artifact record.
            snapshot = DraftSnapshot(
                snapshot_id=impact.new_input_hash,
                project_id=project.project_id,
                revision_id="rev-001",
                objects=(
                    DraftObject("load-demo-001", "LOAD", "LD-01", 10_000.0, "W"),
                    DraftObject(calc_case.circuit_id, "CIRCUIT", "C-01", impact.result.voltage_drop_v or 0.0, "V"),
                ),
            )
            artifacts = tuple(
                DraftArtifactRecord(
                    artifact_id=f"art-{fmt.lower()}",
                    file_format=fmt,
                    relative_path=f"draft.{fmt.lower()}",
                    sha256=HASH,
                    size_bytes=100,
                    snapshot_id=snapshot.snapshot_id,
                    snapshot_hash=snapshot.digest(),
                    object_count=snapshot.object_count,
                )
                for fmt in ("DXF", "PDF", "XLSX")
            )
            package = DraftPackageManifest(
                "pkg-demo-001",
                project.project_id,
                "rev-001",
                snapshot.snapshot_id,
                snapshot.digest(),
                snapshot.object_count,
                artifacts,
            )
            self.assertTrue(package.draft)
            self.assertEqual({a.snapshot_id for a in package.artifacts}, {snapshot.snapshot_id})
            self.assertEqual({a.object_count for a in package.artifacts}, {snapshot.object_count})

            # Durable job semantics remain part of the same project boundary.
            job_a = store.enqueue_job("tenant-demo", project.project_id, "draft-package", "idem-demo-0001")
            job_b = store.enqueue_job("tenant-demo", project.project_id, "draft-package", "idem-demo-0001")
            self.assertEqual(job_a.job_id, job_b.job_id)
            claimed = store.claim_job(job_a.job_id, "worker-demo", datetime.now(timezone.utc))
            self.assertEqual(claimed.status, "RUNNING")

    def test_unverified_rule_and_missing_geometry_are_blocking_not_fake_passes(self):
        demo_rules = _load_demo_rules()
        fake = evaluate([demo_rules[-1]], {"demo.fake": "X"})
        self.assertFalse(fake.passed)
        self.assertEqual(fake.findings[0].code, CODE_VERIFICATION_REQUIRED)

        ambiguous = read_ascii_dxf(ROOT / "fixtures" / "dxf" / "ambiguous_scale.dxf")
        from engines.geometry.normalize import GeometryBlocked
        with self.assertRaises(GeometryBlocked):
            resolve_scale(ambiguous)


if __name__ == "__main__":
    unittest.main()
