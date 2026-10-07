from __future__ import annotations

import importlib.util
import tempfile
import unittest
from pathlib import Path
from zipfile import ZipFile

from mep_contracts.stages import FileFormat

from services.publishing.draft_package import build_draft_package
from services.publishing.model import DraftObject, DraftSnapshot

HAVE_WRITERS = all(importlib.util.find_spec(name) for name in ("ezdxf", "xlsxwriter", "reportlab", "pypdf"))


@unittest.skipUnless(HAVE_WRITERS, "pinned draft writer dependencies are not installed")
class DraftWriterIntegrationTests(unittest.TestCase):
    def test_three_files_are_generated_from_one_snapshot_and_reopen(self):
        import ezdxf

        snap = DraftSnapshot(
            "snap-001",
            "project-demo",
            "rev-007",
            (
                DraftObject("obj-1", "LIGHTING", "L-01", 1, "ea", 1.0, 2.0),
                DraftObject("obj-2", "POWER", "P-01", 1, "ea", 3.0, 4.0),
            ),
        )
        with tempfile.TemporaryDirectory() as tmp:
            manifest = build_draft_package(snap, tmp, "pkg-001")
            root = Path(tmp)

            # DXF genuinely reopens; watermark/snapshot text and canonical object IDs are embedded.
            dxf = ezdxf.readfile(root / "draft-plan.dxf")
            texts = [entity.dxf.text for entity in dxf.modelspace().query("TEXT")]
            self.assertTrue(any("DRAFT / NOT FOR ISSUE" in text for text in texts))
            self.assertTrue(any(snap.snapshot_id in text for text in texts))
            point_ids: set[str] = set()
            for point in dxf.modelspace().query("POINT"):
                xdata = point.get_xdata("MEP_PLATFORM")
                point_ids.add(str(xdata[0].value))
                self.assertEqual(str(xdata[1].value), snap.snapshot_id)
                self.assertEqual(str(xdata[2].value), snap.revision_id)
            self.assertEqual(point_ids, set(snap.object_ids))

            # PDF is a valid PDF payload and carries package metadata/watermark text.
            pdf_bytes = (root / "draft-summary.pdf").read_bytes()
            self.assertTrue(pdf_bytes.startswith(b"%PDF-"))
            self.assertIn(snap.snapshot_id.encode("utf-8"), pdf_bytes)
            self.assertIn(b"DRAFT / NOT FOR ISSUE", pdf_bytes)

            # XLSX is a valid OOXML zip; shared strings carry watermark, snapshot and object IDs.
            with ZipFile(root / "draft-schedule.xlsx") as archive:
                self.assertIn("xl/workbook.xml", archive.namelist())
                shared = archive.read("xl/sharedStrings.xml").decode("utf-8")
                self.assertIn("DRAFT / NOT FOR ISSUE", shared)
                self.assertIn(snap.snapshot_id, shared)
                for object_id in snap.object_ids:
                    self.assertIn(object_id, shared)

            self.assertEqual(
                {record.artifact.file_format for record in manifest.artifacts},
                {FileFormat.DXF, FileFormat.PDF, FileFormat.XLSX},
            )
            self.assertEqual(
                {record.snapshot_id for record in manifest.artifacts},
                {snap.snapshot_id},
            )
            self.assertEqual(
                {record.object_count for record in manifest.artifacts},
                {snap.object_count},
            )
            for record in manifest.artifacts:
                self.assertTrue(record.artifact.draft)
                self.assertEqual(set(record.artifact.source_object_ids), set(snap.object_ids))
                self.assertEqual(record.artifact.project_id, snap.project_id)
                self.assertEqual(record.artifact.revision_id, snap.revision_id)

            # The persisted manifest is exactly one snapshot/package identity.
            import json
            raw_manifest = json.loads((root / "manifest.json").read_text())
            self.assertEqual(raw_manifest["snapshot_id"], snap.snapshot_id)
            self.assertEqual(raw_manifest["snapshot_hash"], snap.digest())
            self.assertEqual(raw_manifest["object_count"], snap.object_count)
            self.assertEqual(
                {entry["file_format"] for entry in raw_manifest["artifacts"]},
                {"DXF", "PDF", "XLSX"},
            )

    def test_every_pdf_page_is_draft_and_preserves_full_object_ids(self):
        from pypdf import PdfReader

        prefix = "obj-" + "x" * 31
        objects = tuple(DraftObject(f"{prefix}{index:04d}", "LIGHTING", "L", 1, "ea")
                        for index in range(90))
        snap = DraftSnapshot("snap-many", "project", "revision", objects)
        with tempfile.TemporaryDirectory() as tmp:
            build_draft_package(snap, tmp, "pkg-many")
            pages = [page.extract_text() for page in PdfReader(Path(tmp) / "draft-summary.pdf").pages]
        self.assertGreater(len(pages), 1)
        for page in pages:
            self.assertIn("DRAFT / NOT FOR ISSUE", page)
            self.assertIn(snap.snapshot_id, page)
            self.assertIn(snap.digest(), page)
        text = "\n".join(pages)
        for object_id in snap.object_ids:
            self.assertIn(object_id, text)

    def test_spreadsheet_treats_untrusted_labels_as_text(self):
        snap = DraftSnapshot("snap-formula", "project", "revision", (
            DraftObject("object", "=1+1", "+SUM(1,1)", 1, "ea"),
        ))
        with tempfile.TemporaryDirectory() as tmp:
            build_draft_package(snap, tmp, "pkg-formula")
            with ZipFile(Path(tmp) / "draft-schedule.xlsx") as archive:
                xml = archive.read("xl/worksheets/sheet1.xml").decode("utf-8")
                strings = archive.read("xl/sharedStrings.xml").decode("utf-8")
        self.assertNotIn("<f>", xml)
        self.assertIn("=1+1", strings)
        self.assertIn("+SUM(1,1)", strings)


if __name__ == "__main__":
    unittest.main()
