"""Draft publishing models for T-009.

Generated files are registered through the canonical T-002 Artifact contract. The
package adds snapshot metadata, but each serialized artifact entry stays compatible
with the T-003 ArtifactIndex: canonical Artifact fields plus relative_path only.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass
from hashlib import sha256
import json
from math import isfinite
from pathlib import Path

from mep_contracts.core import Artifact
from mep_contracts.stages import FileFormat


class PublishingBlocked(ValueError):
    pass


class DependencyUnavailable(RuntimeError):
    pass


@dataclass(frozen=True)
class DraftObject:
    object_id: str
    category: str
    tag: str
    quantity: float
    unit: str
    x_m: float | None = None
    y_m: float | None = None

    def __post_init__(self) -> None:
        for name in ("object_id", "category", "tag", "unit"):
            if not isinstance(getattr(self, name), str):
                raise PublishingBlocked(f"draft object {name} must be text")
        for name in ("quantity", "x_m", "y_m"):
            value = getattr(self, name)
            if value is None and name != "quantity":
                continue
            if isinstance(value, bool) or not isinstance(value, (int, float)) or not isfinite(value):
                raise PublishingBlocked(f"draft object {name} must be a finite number")
            object.__setattr__(self, name, float(value))


@dataclass(frozen=True)
class DraftSnapshot:
    snapshot_id: str
    project_id: str
    revision_id: str
    objects: tuple[DraftObject, ...]

    def __post_init__(self) -> None:
        # Dataclass annotations do not coerce runtime inputs. Detach from a caller's
        # list before calculating any identity or artifact hashes.
        for name in ("snapshot_id", "project_id", "revision_id"):
            value = getattr(self, name)
            if not isinstance(value, str) or not value.strip():
                raise PublishingBlocked("snapshot/project/revision identifiers must be nonempty text")
        try:
            objects = tuple(self.objects)
        except TypeError as exc:
            raise PublishingBlocked("snapshot objects must be a sequence") from exc
        if any(not isinstance(item, DraftObject) for item in objects):
            raise PublishingBlocked("snapshot objects must be DraftObject values")
        object.__setattr__(self, "objects", objects)
        ids = [item.object_id for item in self.objects]
        if any(not value for value in ids):
            raise PublishingBlocked("every draft object needs an object_id")
        if len(ids) != len(set(ids)):
            raise PublishingBlocked("duplicate object_id in one snapshot")

    @property
    def object_count(self) -> int:
        return len(self.objects)

    @property
    def object_ids(self) -> tuple[str, ...]:
        return tuple(sorted(item.object_id for item in self.objects))

    def digest(self) -> str:
        payload = {
            "snapshot_id": self.snapshot_id,
            "project_id": self.project_id,
            "revision_id": self.revision_id,
            "objects": [asdict(item) for item in sorted(self.objects, key=lambda x: x.object_id)],
        }
        raw = json.dumps(payload, sort_keys=True, separators=(",", ":"), allow_nan=False).encode("utf-8")
        return "sha256:" + sha256(raw).hexdigest()


@dataclass(frozen=True)
class DraftArtifactRecord:
    artifact: Artifact
    relative_path: str
    snapshot_id: str
    snapshot_hash: str
    object_count: int
    watermark: str = "DRAFT / NOT FOR ISSUE"

    def __post_init__(self) -> None:
        if not self.artifact.draft:
            raise PublishingBlocked("T-009 artifact must remain draft")
        if not self.relative_path or Path(self.relative_path).is_absolute() or ".." in Path(self.relative_path).parts:
            raise PublishingBlocked("artifact relative_path must stay inside the package")
        if self.object_count != len(set(self.artifact.source_object_ids)):
            raise PublishingBlocked("artifact source_object_ids must match object_count")

    @property
    def artifact_id(self) -> str:
        return self.artifact.artifact_id

    @property
    def file_format(self) -> str:
        return self.artifact.file_format.value

    def manifest_entry(self) -> dict[str, object]:
        """T-003-compatible flattened entry: canonical Artifact + relative_path."""
        payload = self.artifact.model_dump(mode="json")
        payload["relative_path"] = self.relative_path
        return payload


@dataclass(frozen=True)
class DraftPackageManifest:
    package_id: str
    project_id: str
    revision_id: str
    snapshot_id: str
    snapshot_hash: str
    object_count: int
    artifacts: tuple[DraftArtifactRecord, ...]
    draft: bool = True
    watermark: str = "DRAFT / NOT FOR ISSUE"

    def __post_init__(self) -> None:
        if not self.draft:
            raise PublishingBlocked("T-009 produces draft packages only")
        if not self.artifacts:
            raise PublishingBlocked("draft package requires artifacts")

        expected_source_ids: tuple[str, ...] | None = None
        for record in self.artifacts:
            artifact = record.artifact
            if not artifact.draft:
                raise PublishingBlocked("non-draft artifact cannot enter a draft package")
            if artifact.project_id != self.project_id:
                raise PublishingBlocked("artifact project_id differs from package")
            if artifact.revision_id != self.revision_id:
                raise PublishingBlocked("artifact revision_id differs from package")
            if record.snapshot_id != self.snapshot_id:
                raise PublishingBlocked("artifact snapshot_id differs from package snapshot")
            if record.snapshot_hash != self.snapshot_hash:
                raise PublishingBlocked("artifact snapshot_hash differs from package snapshot")
            if record.object_count != self.object_count:
                raise PublishingBlocked("artifact object_count differs from package snapshot")

            ids = tuple(sorted(artifact.source_object_ids))
            if expected_source_ids is None:
                expected_source_ids = ids
            elif ids != expected_source_ids:
                raise PublishingBlocked("artifact source object IDs differ across package files")

    def as_dict(self) -> dict[str, object]:
        return {
            "package_id": self.package_id,
            "project_id": self.project_id,
            "revision_id": self.revision_id,
            "snapshot_id": self.snapshot_id,
            "snapshot_hash": self.snapshot_hash,
            "object_count": self.object_count,
            "draft": self.draft,
            "watermark": self.watermark,
            "artifacts": [record.manifest_entry() for record in self.artifacts],
        }

    def write_json(self, path: str | Path) -> None:
        Path(path).write_text(
            json.dumps(self.as_dict(), indent=2, sort_keys=True) + "\n",
            encoding="utf-8",
        )


def record_artifact(
    *,
    artifact_id: str,
    kind: str,
    file_format: FileFormat,
    file_path: str | Path,
    relative_path: str,
    snapshot: DraftSnapshot,
) -> DraftArtifactRecord:
    path = Path(file_path)
    data = path.read_bytes()
    artifact = Artifact(
        artifact_id=artifact_id,
        project_id=snapshot.project_id,
        revision_id=snapshot.revision_id,
        kind=kind,
        file_format=file_format,
        sha256="sha256:" + sha256(data).hexdigest(),
        size_bytes=len(data),
        draft=True,
        source_object_ids=list(snapshot.object_ids),
    )
    return DraftArtifactRecord(
        artifact=artifact,
        relative_path=relative_path,
        snapshot_id=snapshot.snapshot_id,
        snapshot_hash=snapshot.digest(),
        object_count=snapshot.object_count,
    )
