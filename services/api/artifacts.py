"""Tenant-scoped immutable artifact discovery for T-003 local development.

T-009 (or another producer) writes package manifests and files. This module never
trusts a manifest blindly: every artifact is validated through the canonical T-002
Artifact contract, path-contained, size-checked and SHA-256 verified before exposure.
"""
from __future__ import annotations

from dataclasses import dataclass
from hashlib import sha256
import json
from pathlib import Path

from mep_contracts.core import Artifact


class ArtifactError(ValueError):
    pass


@dataclass(frozen=True)
class StoredArtifact:
    artifact: Artifact
    relative_path: str
    package_id: str
    snapshot_id: str
    file_name: str


class ArtifactIndex:
    def __init__(self, root: str | Path) -> None:
        self.root = Path(root).resolve()

    def project_root(self, tenant_id: str, project_id: str) -> Path:
        if (
            not tenant_id
            or not project_id
            or "/" in tenant_id
            or "/" in project_id
            or ".." in tenant_id
            or ".." in project_id
        ):
            raise ArtifactError("invalid tenant/project artifact scope")
        return self.root / tenant_id / project_id

    def list(self, tenant_id: str, project_id: str) -> list[StoredArtifact]:
        project_root = self.project_root(tenant_id, project_id)
        if not project_root.exists():
            return []

        items: list[StoredArtifact] = []
        for manifest_path in sorted(project_root.glob("*/manifest.json")):
            package_root = manifest_path.parent.resolve()
            if project_root not in package_root.parents:
                raise ArtifactError("package path escapes project root")
            try:
                payload = json.loads(manifest_path.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError) as exc:
                raise ArtifactError(f"invalid manifest: {manifest_path.name}") from exc

            if payload.get("project_id") != project_id:
                raise ArtifactError("manifest project_id differs from scoped project")
            package_id = str(payload.get("package_id") or "")
            snapshot_id = str(payload.get("snapshot_id") or "")
            revision_id = str(payload.get("revision_id") or "")
            if not package_id or not snapshot_id or not revision_id:
                raise ArtifactError("manifest needs package_id, snapshot_id and revision_id")

            for raw in payload.get("artifacts", []):
                raw = dict(raw)
                relative = str(raw.pop("relative_path", "") or "")
                if not relative:
                    raise ArtifactError("artifact relative_path is required")
                candidate = (package_root / relative).resolve()
                if package_root not in candidate.parents:
                    raise ArtifactError("artifact path escapes package root")
                if not candidate.is_file():
                    raise ArtifactError(f"artifact file missing: {relative}")

                raw.setdefault("project_id", project_id)
                raw.setdefault("revision_id", revision_id)
                try:
                    artifact = Artifact.model_validate(raw)
                except Exception as exc:
                    raise ArtifactError(f"artifact contract invalid: {relative}") from exc

                if artifact.project_id != project_id or artifact.revision_id != revision_id:
                    raise ArtifactError("artifact scope differs from package scope")

                data = candidate.read_bytes()
                digest = "sha256:" + sha256(data).hexdigest()
                if digest != artifact.sha256:
                    raise ArtifactError(f"artifact hash mismatch: {relative}")
                if len(data) != artifact.size_bytes:
                    raise ArtifactError(f"artifact size mismatch: {relative}")

                items.append(
                    StoredArtifact(
                        artifact=artifact,
                        relative_path=relative,
                        package_id=package_id,
                        snapshot_id=snapshot_id,
                        file_name=candidate.name,
                    )
                )
        return items

    def resolve(
        self,
        tenant_id: str,
        project_id: str,
        artifact_id: str,
    ) -> tuple[StoredArtifact, Path]:
        for item in self.list(tenant_id, project_id):
            if item.artifact.artifact_id != artifact_id:
                continue
            package_root = self.project_root(tenant_id, project_id) / item.package_id
            path = (package_root / item.relative_path).resolve()
            if package_root.resolve() not in path.parents:
                raise ArtifactError("artifact path escapes package root")
            return item, path
        raise LookupError("ARTIFACT_NOT_FOUND")
