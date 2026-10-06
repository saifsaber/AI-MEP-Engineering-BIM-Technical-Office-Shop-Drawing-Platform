"""HTTP boundary schemas for T-003.

Canonical domain payloads come directly from the T-002 contracts. These wrappers add
HTTP-only metadata (head revision, retryability, file name) without redefining the
engineering/platform models.
"""
from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from mep_contracts.core import Artifact, Job, Project, Revision
from mep_contracts.stages import ProjectStage


class _HttpModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class ApiError(_HttpModel):
    code: str = Field(pattern=r"^[A-Z][A-Z0-9_]+$")
    message: str
    details: list[dict[str, Any]] | None = None


class ProjectCreate(_HttpModel):
    name: str = Field(min_length=1, max_length=200)
    stage: ProjectStage


class ProjectView(_HttpModel):
    project: Project
    head_revision: Revision


class RevisionCreate(_HttpModel):
    expected_parent_revision_id: str = Field(min_length=1)


class JobView(_HttpModel):
    job: Job
    max_attempts: int = Field(ge=1)
    retryable: bool
    last_error: str | None = None


class ImportView(JobView):
    source_name: str
    size_bytes: int = Field(ge=0)
    sha256: str = Field(pattern=r"^sha256:[0-9a-f]{64}$")


class ArtifactView(_HttpModel):
    artifact: Artifact
    file_name: str
    package_id: str
    snapshot_id: str


class HealthResponse(_HttpModel):
    status: Literal["ok"]
    mode: Literal["SPECULATIVE_LOCAL"]
