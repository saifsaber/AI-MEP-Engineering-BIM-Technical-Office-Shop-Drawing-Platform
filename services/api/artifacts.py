"""Tenant-scoped local artifact index for the speculative T-003 platform.

Artifacts are immutable files produced elsewhere (for example T-009). This module
only discovers validated package manifests and exposes files inside their package root.
"""
from __future__ import annotations

from dataclasses import dataclass
from hashlib import sha256
import json
from pathlib import Path


class ArtifactError(ValueError):
    pass


@dataclass(frozen=True)
class ArtifactItem:
    artifact_id: str
    file_format: str
    file_name: str
    sha256: str
    size_bytes: int
    package_id: str
    snapshot_id: str
    draft: bool


class ArtifactIndex:
    def __init__(self, root: str | Path) -> None:
        self.root = Path(root).resolve()

    def project_root(self, tenant_id: str, project_id: str) -> Path:
        if not tenant_id or not project_id or "/" in tenant_id or "/" in project_id or ".." in tenant_id or ".." in project_id:
            raise ArtifactError("invalid tenant/project artifact scope")
        return self.root / tenant_id / project_id

    def list(self, tenant_id: str, project_id: str) -> list[ArtifactItem]:
        project_root = self.project_root(tenant_id, project_id)
        if not project_root.exists():
            return []
        items: list[ArtifactItem] = []
        for manifest_path in sorted(project_root.glob("*/manifest.json")):
            package_root = manifest_path.parent.resolve()
            if project_root not in package_root.parents:
                continue
            payload = json.loads(manifest_path.read_text(encoding="utf-8"))
            if payload.get("project_id") != project_id:
                raise ArtifactError("manifest project_id differs from scoped project")
            package_id = str(payload.get("package_id") or "")
            snapshot_id = str(payload.get("snapshot_id") or "")
            for raw in payload.get("artifacts", []):
                relative = str(raw.get("relative_path") or "")
                candidate = (package_root / relative).resolve()
                if package_root not in candidate.parents:
                    raise ArtifactError("artifact path escapes package root")
                if not candidate.is_file():
                    raise ArtifactError(f"artifact file missing: {relative}")
                digest = "sha256:" + sha256(candidate.read_bytes()).hexdigest()
                if digest != raw.get("sha256"):
                    raise ArtifactError(f"artifact hash mismatch: {relative}")
                size = candidate.stat().st_size
                if size != int(raw.get("size_bytes", -1)):
                    raise ArtifactError(f"artifact size mismatch: {relative}")
                items.append(
                    ArtifactItem(
                        artifact_id=str(raw["artifact_id"]),
                        file_format=str(raw["file_format"]),
                        file_name=candidate.name,
                        sha256=digest,
                        size_bytes=size,
                        package_id=package_id,
                        snapshot_id=snapshot_id,
                        draft=bool(raw.get("draft", True)),
                    )
                )
        return items

    def resolve(self, tenant_id: str, project_id: str, artifact_id: str) -> tuple[ArtifactItem, Path]:
        for item in self.list(tenant_id, project_id):
            if item.artifact_id != artifact_id:
                continue
            project_root = self.project_root(tenant_id, project_id)
            for manifest_path in sorted(project_root.glob("*/manifest.json")):
                payload = json.loads(manifest_path.read_text(encoding="utf-8"))
                if payload.get("package_id") != item.package_id:
                    continue
                for raw in payload.get("artifacts", []):
                    if raw.get("artifact_id") == artifact_id:
                        path = (manifest_path.parent / str(raw["relative_path"])).resolve()
                        return item, path
        raise LookupError("artifact not found")
