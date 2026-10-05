from __future__ import annotations

import importlib.util
import tempfile
import unittest
from pathlib import Path
from zipfile import ZipFile

from services.publishing.draft_package import build_draft_package
from services.publishing.model import DraftObject, DraftSnapshot

HAVE_WRITERS = all(importlib.util.find_spec(name) for name in ("ezdxf", "xlsxwriter", "reportlab"))


@unittest.skipUnless(HAVE_WRITERS, "pinned draft writer dependencies are not installed")
class DraftWriterIntegrationTests(unittest.TestCase):
    def test_three_files_are_generated_from_one_snapshot_and_reopen(self):
        import ezdxf

        snap = DraftSnapshot(
            "snap-001", "project-demo", "rev-007",
            (
                DraftObject("obj-1", "LIGHTING", "L-01", 1, "ea", 1.0, 2.0),
                DraftObject("obj-2", "POWER", "P-01", 1, "ea", 3.0, 4.0),
            ),
        )
        with tempfile.TemporaryDirectory() as tmp:
            manifest = build_draft_package(snap, tmp, "pkg-001")
            root = Path(tmp)

            dxf = ezdxf.readfile(root / "draft-plan.dxf")
            texts = [entity.dxf.text for entity in dxf.modelspace().query("TEXT")]
            self.assertTrue(any("DRAFT / NOT FOR ISSUE" in text for text in texts))
            self.assertEqual(dxf.header.get("$CUSTOMPROPERTY"), snap.snapshot_id)

            self.assertTrue((root / "draft-summary.pdf").read_bytes().startswith(b"%PDF-"))
            with ZipFile(root / "draft-schedule.xlsx") as archive:
                self.assertIn("xl/workbook.xml", archive.namelist())

            self.assertEqual({a.snapshot_id for a in manifest.artifacts}, {snap.snapshot_id})
            self.assertEqual({a.object_count for a in manifest.artifacts}, {snap.object_count})


if __name__ == "__main__":
    unittest.main()
