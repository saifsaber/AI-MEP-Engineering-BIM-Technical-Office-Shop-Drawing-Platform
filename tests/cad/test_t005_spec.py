from __future__ import annotations

import json
import unittest
from pathlib import Path

from mep_contracts.core import Space

from adapters.dxf.minimal_ascii import read_ascii_dxf
from engines.geometry.normalize import (
    GeometryBlocked,
    Transform2D,
    confirm_space,
    resolve_scale,
    space_candidates,
)
from engines.input.dxf_audit import audit
from engines.input.import_report import inspect_import

ROOT = Path(__file__).resolve().parents[2]
FIX = ROOT / "fixtures" / "dxf"


class T005SpecTests(unittest.TestCase):
    def test_manifest_counts_and_loss_report(self):
        manifest = json.loads((FIX / "demo_office_mm.manifest.json").read_text())
        doc = read_ascii_dxf(FIX / manifest["file"])
        result = audit(doc)
        self.assertEqual(result.counts, manifest["expected_entity_counts"])
        self.assertEqual(result.supported, {"LINE": 1, "LWPOLYLINE": 5, "TEXT": 2})
        self.assertEqual(result.converted, {})
        self.assertEqual(result.rejected, {"CIRCLE": 1})
        self.assertEqual(result.status, "WARN")
        self.assertEqual(result.issues[0].code, "UNSUPPORTED_ENTITY")

    def test_mm_scale_and_space_candidates(self):
        doc = read_ascii_dxf(FIX / "demo_office_mm.dxf")
        scale = resolve_scale(doc)
        self.assertEqual(scale.metres_per_drawing_unit, 0.001)
        self.assertEqual(scale.transform.rotation_degrees, 0.0)
        self.assertEqual(scale.transform.translation_m, (0.0, 0.0))

        spaces = space_candidates(doc, scale)
        self.assertEqual(len(spaces), 5)
        closed = [s for s in spaces if s.closed]
        opened = [s for s in spaces if not s.closed]
        self.assertEqual(len(closed), 4)
        self.assertEqual(len(opened), 1)
        self.assertEqual(len({s.candidate_id for s in spaces}), 5)

        for candidate in closed:
            self.assertTrue(candidate.candidate_id.startswith("space-candidate:"))
            self.assertAlmostEqual(candidate.area_m2 or 0, 24.0)
            self.assertIsNotNone(candidate.centroid_m)
            self.assertFalse(candidate.confirmed)
            self.assertEqual(candidate.reason, "AWAITING_HUMAN_CONFIRMATION")

        self.assertEqual(opened[0].reason, "OPEN_BOUNDARY")
        self.assertIsNone(opened[0].area_m2)

        with self.assertRaises(GeometryBlocked):
            confirm_space(
                opened[0],
                space_id="space-open",
                project_id="project-1",
                revision_id="rev-1",
                level_id="level-1",
            )

        confirmed = confirm_space(
            closed[0],
            space_id="space-demo-001",
            project_id="project-1",
            revision_id="rev-1",
            level_id="level-1",
            name="Demo room",
            use="office",
        )
        self.assertIsInstance(confirmed, Space)
        self.assertEqual(confirmed.space_id, "space-demo-001")
        self.assertTrue(confirmed.confirmed)
        self.assertEqual(confirmed.project_id, "project-1")
        self.assertEqual(confirmed.revision_id, "rev-1")
        self.assertEqual(confirmed.level_id, "level-1")
        self.assertEqual(confirmed.area.unit, "m2")
        self.assertAlmostEqual(confirmed.area.value, 24.0)
        self.assertEqual(confirmed.boundary_ref, closed[0].candidate_id)
        self.assertIn(closed[0].candidate_id, confirmed.source_refs)
        self.assertIn(f"dxf-handle:{closed[0].source_handle}", confirmed.source_refs)

    def test_transform_rotation_and_translation_are_explicit(self):
        transform = Transform2D(
            metres_per_drawing_unit=0.001,
            rotation_degrees=90.0,
            translation_m=(10.0, -2.0),
        )
        x, y = transform.apply((1000.0, 0.0))
        self.assertAlmostEqual(x, 10.0, delta=1e-12)
        self.assertAlmostEqual(y, -1.0, delta=1e-12)

    def test_unknown_scale_blocks_without_explicit_evidence(self):
        doc = read_ascii_dxf(FIX / "ambiguous_scale.dxf")
        report = inspect_import(doc)
        self.assertEqual(report.status, "BLOCKED")
        self.assertFalse(report.calculation_ready)
        self.assertEqual(report.issues[-1].code, "SCALE_UNRESOLVED")

        with self.assertRaises(GeometryBlocked):
            resolve_scale(doc)

        resolved = resolve_scale(doc, known_dimension=(10.0, 10.0))
        self.assertEqual(resolved.metres_per_drawing_unit, 1.0)
        self.assertEqual(resolved.source, "KNOWN_DIMENSION")
        ready = inspect_import(doc, known_dimension=(10.0, 10.0))
        self.assertTrue(ready.calculation_ready)

    def test_known_dimension_and_transform_values_must_be_valid(self):
        doc = read_ascii_dxf(FIX / "ambiguous_scale.dxf")
        with self.assertRaises(GeometryBlocked):
            resolve_scale(doc, known_dimension=(0.0, 10.0))
        with self.assertRaises(GeometryBlocked):
            Transform2D(0.0)
        with self.assertRaises(GeometryBlocked):
            Transform2D(1.0, rotation_degrees=float("nan"))


if __name__ == "__main__":
    unittest.main()
