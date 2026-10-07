from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from mep_contracts.core import Artifact
from mep_contracts.stages import FileFormat

from services.publishing.model import (
    DraftArtifactRecord,
    DraftObject,
    DraftPackageManifest,
    DraftSnapshot,
    PublishingBlocked,
)


def snapshot() -> DraftSnapshot:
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


def artifact(
    *,
    snapshot_id: str = "snap-001",
    snapshot_hash: str | None = None,
    object_ids: tuple[str, ...] | None = None,
    fmt: FileFormat = FileFormat.DXF,
) -> DraftArtifactRecord:
    snap = snapshot()
    source_ids = object_ids or snap.object_ids
    canonical = Artifact(
        artifact_id=f"art-{fmt.value.lower()}",
        project_id=snap.project_id,
        revision_id=snap.revision_id,
        kind=f"draft-{fmt.value.lower()}",
        file_format=fmt,
        sha256="sha256:" + "a" * 64,
        size_bytes=100,
        draft=True,
        source_object_ids=list(source_ids),
    )
    return DraftArtifactRecord(
        artifact=canonical,
        relative_path=f"draft.{fmt.value.lower()}",
        snapshot_id=snapshot_id,
        snapshot_hash=snapshot_hash or snap.digest(),
        object_count=len(source_ids),
    )


class DraftManifestTests(unittest.TestCase):
    def test_snapshot_rejects_mutable_fields_and_nonfinite_numbers(self):
        with self.assertRaisesRegex(PublishingBlocked, "category must be text"):
            DraftObject("one", ["A"], "1", 1, "ea")
        for quantity in (float("nan"), float("inf"), True):
            with self.assertRaisesRegex(PublishingBlocked, "finite number"):
                DraftObject("one", "A", "1", quantity, "ea")
        with self.assertRaisesRegex(PublishingBlocked, "nonempty text"):
            DraftSnapshot(["snap"], "project", "rev", ())

    def test_snapshot_detaches_mutable_input_and_keeps_hash(self):
        values = [DraftObject("one", "A", "1", 1, "ea")]
        snap = DraftSnapshot("snap", "project", "rev", values)
        before = snap.digest()
        values.append(DraftObject("one", "B", "2", 2, "ea"))
        self.assertEqual(snap.object_ids, ("one",))
        self.assertEqual(snap.digest(), before)

    def test_snapshot_hash_is_order_independent_but_identity_sensitive(self):
        a = snapshot()
        b = DraftSnapshot(a.snapshot_id, a.project_id, a.revision_id, tuple(reversed(a.objects)))
        self.assertEqual(a.digest(), b.digest())

        changed = DraftSnapshot(
            a.snapshot_id,
            a.project_id,
            a.revision_id,
            (DraftObject("changed", "LIGHTING", "L-01", 1, "ea"),) + a.objects[1:],
        )
        self.assertNotEqual(a.digest(), changed.digest())

    def test_duplicate_object_id_is_blocked(self):
        with self.assertRaisesRegex(PublishingBlocked, "duplicate object_id"):
            DraftSnapshot(
                "snap",
                "project",
                "rev",
                (
                    DraftObject("same", "A", "1", 1, "ea"),
                    DraftObject("same", "B", "2", 1, "ea"),
                ),
            )

    def test_manifest_requires_same_snapshot_hash_counts_and_source_ids(self):
        snap = snapshot()
        good = (
            artifact(fmt=FileFormat.DXF),
            artifact(fmt=FileFormat.PDF),
            artifact(fmt=FileFormat.XLSX),
        )
        manifest = DraftPackageManifest(
            "pkg",
            snap.project_id,
            snap.revision_id,
            snap.snapshot_id,
            snap.digest(),
            snap.object_count,
            good,
        )
        self.assertEqual(
            {record.artifact.file_format for record in manifest.artifacts},
            {FileFormat.DXF, FileFormat.PDF, FileFormat.XLSX},
        )

        bad_count = DraftArtifactRecord(
            artifact=Artifact(
                artifact_id="bad-count",
                project_id=snap.project_id,
                revision_id=snap.revision_id,
                kind="draft-test",
                file_format=FileFormat.DXF,
                sha256="sha256:" + "b" * 64,
                size_bytes=10,
                draft=True,
                source_object_ids=list(snap.object_ids[:2]),
            ),
            relative_path="bad-count.dxf",
            snapshot_id=snap.snapshot_id,
            snapshot_hash=snap.digest(),
            object_count=2,
        )
        with self.assertRaisesRegex(PublishingBlocked, "object_count"):
            DraftPackageManifest(
                "pkg",
                snap.project_id,
                snap.revision_id,
                snap.snapshot_id,
                snap.digest(),
                snap.object_count,
                (bad_count,),
            )

        wrong_snapshot = artifact(snapshot_id="other")
        with self.assertRaisesRegex(PublishingBlocked, "snapshot_id"):
            DraftPackageManifest(
                "pkg",
                snap.project_id,
                snap.revision_id,
                snap.snapshot_id,
                snap.digest(),
                snap.object_count,
                (wrong_snapshot,),
            )

        different_ids = artifact(object_ids=("obj-light-01", "obj-socket-01", "different"))
        with self.assertRaisesRegex(PublishingBlocked, "source object IDs"):
            DraftPackageManifest(
                "pkg",
                snap.project_id,
                snap.revision_id,
                snap.snapshot_id,
                snap.digest(),
                snap.object_count,
                (artifact(fmt=FileFormat.DXF), different_ids),
            )

    def test_manifest_is_always_draft_and_canonical_artifacts_stay_draft(self):
        snap = snapshot()
        with self.assertRaisesRegex(PublishingBlocked, "draft packages only"):
            DraftPackageManifest(
                "pkg",
                snap.project_id,
                snap.revision_id,
                snap.snapshot_id,
                snap.digest(),
                snap.object_count,
                (artifact(),),
                draft=False,
            )

        with self.assertRaises(Exception):
            Artifact(
                artifact_id="issued-without-approval",
                project_id=snap.project_id,
                revision_id=snap.revision_id,
                kind="issue",
                file_format=FileFormat.PDF,
                sha256="sha256:" + "c" * 64,
                size_bytes=10,
                draft=False,
            )

    def test_manifest_json_reopens_and_each_entry_is_t003_compatible_canonical_artifact(self):
        snap = snapshot()
        manifest = DraftPackageManifest(
            "pkg",
            snap.project_id,
            snap.revision_id,
            snap.snapshot_id,
            snap.digest(),
            snap.object_count,
            (
                artifact(fmt=FileFormat.DXF),
                artifact(fmt=FileFormat.PDF),
                artifact(fmt=FileFormat.XLSX),
            ),
        )

        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "manifest.json"
            manifest.write_json(path)
            reopened = json.loads(path.read_text())
            self.assertEqual(reopened["snapshot_id"], snap.snapshot_id)
            self.assertEqual(reopened["snapshot_hash"], snap.digest())
            self.assertEqual(reopened["object_count"], snap.object_count)
            self.assertEqual(reopened["watermark"], "DRAFT / NOT FOR ISSUE")
            self.assertTrue(reopened["draft"])

            for raw in reopened["artifacts"]:
                raw = dict(raw)
                relative_path = raw.pop("relative_path")
                self.assertTrue(relative_path)
                canonical = Artifact.model_validate(raw)
                self.assertTrue(canonical.draft)
                self.assertEqual(set(canonical.source_object_ids), set(snap.object_ids))


if __name__ == "__main__":
    unittest.main()
