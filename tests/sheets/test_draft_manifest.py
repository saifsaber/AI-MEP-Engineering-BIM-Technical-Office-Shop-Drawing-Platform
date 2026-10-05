from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from services.publishing.model import (
    DraftArtifactRecord,
    DraftObject,
    DraftPackageManifest,
    DraftSnapshot,
    PublishingBlocked,
)


def snapshot():
    return DraftSnapshot(
        snapshot_id="snap-001",
        project_id="project-demo",
        revision_id="rev-007",
        objects=(
            DraftObject("obj-light-01", "LIGHTING", "L-01", 1, "ea", 1.0, 2.0),
            DraftObject("obj-socket-01", "POWER", "P-01", 1, "ea", 3.0, 2.0),
            DraftObject("circuit-demo-001", "CIRCUIT", "C-01", 10_000, "W"),
        ),
    )


def artifact(snapshot_id="snap-001", snapshot_hash=None, object_count=3, fmt="DXF"):
    s = snapshot()
    return DraftArtifactRecord(
        artifact_id=f"art-{fmt.lower()}",
        file_format=fmt,
        relative_path=f"draft.{fmt.lower()}",
        sha256="sha256:" + "a" * 64,
        size_bytes=100,
        snapshot_id=snapshot_id,
        snapshot_hash=snapshot_hash or s.digest(),
        object_count=object_count,
    )


class DraftManifestTests(unittest.TestCase):
    def test_snapshot_hash_is_order_independent_but_identity_sensitive(self):
        a = snapshot()
        b = DraftSnapshot(a.snapshot_id, a.project_id, a.revision_id, tuple(reversed(a.objects)))
        self.assertEqual(a.digest(), b.digest())
        changed = DraftSnapshot(
            a.snapshot_id, a.project_id, a.revision_id,
            (DraftObject("changed", "LIGHTING", "L-01", 1, "ea"),) + a.objects[1:],
        )
        self.assertNotEqual(a.digest(), changed.digest())

    def test_duplicate_object_id_is_blocked(self):
        with self.assertRaisesRegex(PublishingBlocked, "duplicate object_id"):
            DraftSnapshot(
                "snap", "project", "rev",
                (DraftObject("same", "A", "1", 1, "ea"), DraftObject("same", "B", "2", 1, "ea")),
            )

    def test_manifest_requires_same_snapshot_hash_and_counts(self):
        s = snapshot()
        good = (artifact(fmt="DXF"), artifact(fmt="PDF"), artifact(fmt="XLSX"))
        manifest = DraftPackageManifest(
            "pkg", s.project_id, s.revision_id, s.snapshot_id, s.digest(), s.object_count, good
        )
        self.assertEqual({a.file_format for a in manifest.artifacts}, {"DXF", "PDF", "XLSX"})

        with self.assertRaisesRegex(PublishingBlocked, "object_count"):
            DraftPackageManifest(
                "pkg", s.project_id, s.revision_id, s.snapshot_id, s.digest(), s.object_count,
                (artifact(object_count=99),),
            )
        with self.assertRaisesRegex(PublishingBlocked, "snapshot_id"):
            DraftPackageManifest(
                "pkg", s.project_id, s.revision_id, s.snapshot_id, s.digest(), s.object_count,
                (artifact(snapshot_id="other"),),
            )

    def test_manifest_is_always_draft(self):
        s = snapshot()
        with self.assertRaisesRegex(PublishingBlocked, "draft packages only"):
            DraftPackageManifest(
                "pkg", s.project_id, s.revision_id, s.snapshot_id, s.digest(), s.object_count,
                (artifact(),), draft=False,
            )

    def test_manifest_json_is_reopenable(self):
        s = snapshot()
        manifest = DraftPackageManifest(
            "pkg", s.project_id, s.revision_id, s.snapshot_id, s.digest(), s.object_count,
            (artifact(fmt="DXF"), artifact(fmt="PDF"), artifact(fmt="XLSX")),
        )
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "manifest.json"
            manifest.write_json(path)
            import json
            reopened = json.loads(path.read_text())
            self.assertEqual(reopened["snapshot_id"], s.snapshot_id)
            self.assertEqual(reopened["object_count"], s.object_count)
            self.assertTrue(reopened["draft"])


if __name__ == "__main__":
    unittest.main()
