"""One-command synthetic MEP vertical demo for E-008/T-010.

This script is DEMO_NON_REGULATORY only. It uses the speculative downstream lanes
and writes draft outputs into the tenant-scoped local artifact root.
"""
from __future__ import annotations

import argparse
import json
import math
from datetime import datetime, timezone
from pathlib import Path

from adapters.dxf.minimal_ascii import read_ascii_dxf
from engines.calculations.radial_lv import Radial3PhaseInput, calculate_radial_3ph
from engines.design.distribution.assignment import DistributionAssignments, Load
from engines.geometry.normalize import confirm_space, space_candidates
from engines.input.import_report import inspect_import
from engines.rules.evaluator import Rule, evaluate
from services.api.artifacts import ArtifactIndex
from services.api.persistence import Store
from services.publishing.draft_package import build_draft_package
from services.publishing.model import DraftObject, DraftSnapshot

ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ROOT / "fixtures" / "dxf" / "demo_office_mm.dxf"
RULE_PACK = ROOT / "rules" / "demo" / "DEMO_NON_REGULATORY.json"


def _route_length_m(doc, metres_per_unit: float) -> float:
    ref = next(entity for entity in doc.entities if entity.kind == "LINE" and entity.layer == "A-REF")
    x1, y1 = ref.data["start"]
    x2, y2 = ref.data["end"]
    return math.hypot(x2 - x1, y2 - y1) * metres_per_unit


def run_demo(db_path: Path, artifact_root: Path, tenant_id: str, project_id: str) -> dict[str, object]:
    store = Store(db_path)
    project = store.get_project(tenant_id, project_id)
    if project is None:
        project, revision = store.create_project_with_revision(
            tenant_id,
            project_id,
            "One Click Demo Office",
            "DESIGN",
            "rev-demo-001",
        )
    else:
        revision = store.latest_revision(tenant_id, project_id)
        if revision is None:
            raise RuntimeError("demo project exists without a revision")

    job = store.enqueue_job(tenant_id, project_id, "one-click-demo", "demo-one-click-v1")
    index = ArtifactIndex(artifact_root)
    if job.status == "SUCCEEDED":
        existing = index.list(tenant_id, project_id)
        if len(existing) != 3:
            raise RuntimeError("idempotent demo job is SUCCEEDED but expected artifacts are missing")
        return {
            "status": "REUSED",
            "project_id": project_id,
            "revision_id": revision.revision_id,
            "job_id": job.job_id,
            "artifacts": [item.__dict__ for item in existing],
        }
    if job.status == "FAILED":
        job = store.retry_job(tenant_id, project_id, job.job_id)
    if job.status == "BLOCKED":
        raise RuntimeError("demo job retry budget exhausted")

    owner = "speculative-one-click-demo"
    claimed = store.claim_job(job.job_id, owner, datetime.now(timezone.utc), lease_seconds=300)

    try:
        doc = read_ascii_dxf(FIXTURE)
        report = inspect_import(doc)
        if not report.calculation_ready or report.scale is None:
            raise RuntimeError("synthetic DXF is not calculation-ready")

        candidates = space_candidates(doc, report.scale)
        confirmed = [
            confirm_space(candidate, f"space-demo-{index_no:03d}")
            for index_no, candidate in enumerate((c for c in candidates if c.closed), start=1)
        ]

        rule_payload = json.loads(RULE_PACK.read_text(encoding="utf-8"))
        rules = [Rule(**raw) for raw in rule_payload["rules"][:2]]
        rule_result = evaluate(rules, {"demo.target_a": 350, "demo.target_b": 8})
        if not rule_result.passed:
            raise RuntimeError("synthetic verified demo rules did not pass")

        route_m = _route_length_m(doc, report.scale.metres_per_drawing_unit)
        calc = calculate_radial_3ph(
            Radial3PhaseInput(
                circuit_id="circuit-demo-001",
                active_power_w=10_000.0,
                line_voltage_v=400.0,
                power_factor=0.9,
                route_length_m=route_m,
                resistance_ohm_per_km=0.8,
                reactance_ohm_per_km=0.08,
            )
        )
        if calc.status != "SUCCEEDED":
            raise RuntimeError("demo calculation did not succeed")

        distribution = DistributionAssignments()
        distribution.assign(Load("load-demo-001", 10_000.0), "circuit-demo-001")

        objects = [
            DraftObject(
                object_id=space.object_id,
                category="SPACE",
                tag=space.object_id.upper(),
                quantity=space.area_m2,
                unit="m2",
                x_m=space.centroid_m[0],
                y_m=space.centroid_m[1],
            )
            for space in confirmed
        ]
        objects.extend(
            [
                DraftObject("load-demo-001", "LOAD", "LD-01", 10_000.0, "W"),
                DraftObject(
                    "circuit-demo-001",
                    "CIRCUIT",
                    "C-01",
                    calc.voltage_drop_v or 0.0,
                    "V",
                ),
            ]
        )

        snapshot = DraftSnapshot(
            snapshot_id=calc.input_hash,
            project_id=project_id,
            revision_id=revision.revision_id,
            objects=tuple(objects),
        )
        package_root = artifact_root / tenant_id / project_id / "pkg-demo-001"
        manifest = build_draft_package(snapshot, package_root, "pkg-demo-001")
        completed = store.complete_job(claimed.job_id, owner)
        artifacts = index.list(tenant_id, project_id)
        if len(artifacts) != 3:
            raise RuntimeError("one-click demo must expose exactly three draft artifacts")

        return {
            "status": "SUCCEEDED",
            "project_id": project_id,
            "revision_id": revision.revision_id,
            "job_id": completed.job_id,
            "job_attempts": completed.attempt_count,
            "route_m": route_m,
            "space_count": len(confirmed),
            "calculation": {
                "current_a": calc.current_a,
                "voltage_drop_v": calc.voltage_drop_v,
                "input_hash": calc.input_hash,
            },
            "package_id": manifest.package_id,
            "artifacts": [item.__dict__ for item in artifacts],
        }
    except Exception as exc:
        store.fail_job(claimed.job_id, owner, type(exc).__name__)
        raise


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--db", type=Path, default=Path("/tmp/mep-one-click-demo.sqlite"))
    parser.add_argument("--artifact-root", type=Path, default=Path("/tmp/mep-one-click-artifacts"))
    parser.add_argument("--tenant", default="tenant-demo")
    parser.add_argument("--project", default="project-demo-e2e")
    args = parser.parse_args()
    result = run_demo(args.db, args.artifact_root, args.tenant, args.project)
    print(json.dumps(result, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
