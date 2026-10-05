"""Draft publishing models for the speculative T-009 slice."""
from __future__ import annotations

from dataclasses import asdict, dataclass
from hashlib import sha256
import json
from pathlib import Path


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


@dataclass(frozen=True)
class DraftSnapshot:
    snapshot_id: str
    project_id: str
    revision_id: str
    objects: tuple[DraftObject, ...]

    def __post_init__(self) -> None:
        if not self.snapshot_id or not self.project_id or not self.revision_id:
            raise PublishingBlocked("snapshot/project/revision identifiers are required")
        ids = [item.object_id for item in self.objects]
        if any(not value for value in ids):
            raise PublishingBlocked("every draft object needs an object_id")
        if len(ids) != len(set(ids)):
            raise PublishingBlocked("duplicate object_id in one snapshot")

    @property
    def object_count(self) -> int:
        return len(self.objects)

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
    artifact_id: str
    file_format: str
    relative_path: str
    sha256: str
    size_bytes: int
    snapshot_id: str
    snapshot_hash: str
    object_count: int
    draft: bool = True
    watermark: str = "DRAFT / NOT FOR ISSUE"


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

    def __post_init__(self) -> None:
        if not self.draft:
            raise PublishingBlocked("T-009 produces draft packages only")
        if not self.artifacts:
            raise PublishingBlocked("draft package requires artifacts")
        for artifact in self.artifacts:
            if not artifact.draft:
                raise PublishingBlocked("non-draft artifact cannot enter a draft package")
            if artifact.snapshot_id != self.snapshot_id:
                raise PublishingBlocked("artifact snapshot_id differs from package snapshot")
            if artifact.snapshot_hash != self.snapshot_hash:
                raise PublishingBlocked("artifact snapshot_hash differs from package snapshot")
            if artifact.object_count != self.object_count:
                raise PublishingBlocked("artifact object_count differs from package snapshot")

    def as_dict(self) -> dict[str, object]:
        return {
            "package_id": self.package_id,
            "project_id": self.project_id,
            "revision_id": self.revision_id,
            "snapshot_id": self.snapshot_id,
            "snapshot_hash": self.snapshot_hash,
            "object_count": self.object_count,
            "draft": self.draft,
            "artifacts": [asdict(item) for item in self.artifacts],
        }

    def write_json(self, path: str | Path) -> None:
        Path(path).write_text(json.dumps(self.as_dict(), indent=2, sort_keys=True) + "\n", encoding="utf-8")


def record_artifact(
    *,
    artifact_id: str,
    file_format: str,
    file_path: str | Path,
    relative_path: str,
    snapshot: DraftSnapshot,
) -> DraftArtifactRecord:
    path = Path(file_path)
    data = path.read_bytes()
    return DraftArtifactRecord(
        artifact_id=artifact_id,
        file_format=file_format,
        relative_path=relative_path,
        sha256="sha256:" + sha256(data).hexdigest(),
        size_bytes=len(data),
        snapshot_id=snapshot.snapshot_id,
        snapshot_hash=snapshot.digest(),
        object_count=snapshot.object_count,
    )
