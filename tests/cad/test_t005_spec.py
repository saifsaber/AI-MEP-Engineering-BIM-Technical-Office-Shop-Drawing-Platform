from __future__ import annotations

import json
import unittest
from pathlib import Path

from adapters.dxf.minimal_ascii import read_ascii_dxf
from engines.geometry.normalize import GeometryBlocked, confirm_space, resolve_scale, space_candidates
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
        self.assertEqual(result.rejected, {"CIRCLE": 1})
        self.assertEqual(result.status, "WARN")
        self.assertEqual(result.issues[0].code, "UNSUPPORTED_ENTITY")

    def test_mm_scale_and_space_candidates(self):
        doc = read_ascii_dxf(FIX / "demo_office_mm.dxf")
        scale = resolve_scale(doc)
        self.assertEqual(scale.metres_per_drawing_unit, 0.001)
        spaces = space_candidates(doc, scale)
        self.assertEqual(len(spaces), 5)
        closed = [s for s in spaces if s.closed]
        opened = [s for s in spaces if not s.closed]
        self.assertEqual(len(closed), 4)
        self.assertEqual(len(opened), 1)
        self.assertEqual(len({s.candidate_id for s in spaces}), 5)
        for s in closed:
            self.assertTrue(s.candidate_id.startswith("space-candidate:"))
            self.assertAlmostEqual(s.area_m2 or 0, 24.0)
            self.assertIsNotNone(s.centroid_m)
            self.assertFalse(s.confirmed)
            self.assertEqual(s.reason, "AWAITING_HUMAN_CONFIRMATION")
        self.assertEqual(opened[0].reason, "OPEN_BOUNDARY")
        self.assertIsNone(opened[0].area_m2)
        with self.assertRaises(GeometryBlocked):
            confirm_space(opened[0], "space-open")
        confirmed = confirm_space(closed[0], "space-demo-001")
        self.assertEqual(confirmed.object_id, "space-demo-001")
        self.assertEqual(confirmed.candidate_id, closed[0].candidate_id)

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

    def test_known_dimension_must_be_positive(self):
        doc = read_ascii_dxf(FIX / "ambiguous_scale.dxf")
        with self.assertRaises(GeometryBlocked):
            resolve_scale(doc, known_dimension=(0.0, 10.0))


if __name__ == "__main__":
    unittest.main()
