"""HTTP boundary schemas for the speculative T-003 API."""
from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field


Stage = Literal["CONCEPT", "DESIGN", "BIM", "SHOP", "AUTHORITY", "AS_BUILT"]
JobStatus = Literal["QUEUED", "RUNNING", "SUCCEEDED", "FAILED", "CANCELLED", "BLOCKED"]


class ErrorBody(BaseModel):
    code: str
    message: str


class ProjectCreate(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    stage: Stage


class ProjectResponse(BaseModel):
    project_id: str
    name: str
    stage: Stage
    revision_id: str


class RevisionCreate(BaseModel):
    expected_parent_revision_id: str = Field(min_length=1)


class RevisionResponse(BaseModel):
    revision_id: str
    project_id: str
    number: int
    parent_revision_id: str | None


class JobResponse(BaseModel):
    job_id: str
    kind: str
    status: JobStatus
    progress_percent: int | None = Field(default=None, ge=0, le=100)
    attempt_count: int = Field(ge=0)
    max_attempts: int = Field(ge=1)
    last_error: str | None = None
    message: str | None = None


class ImportResponse(JobResponse):
    source_name: str
    size_bytes: int
    sha256: str


class HealthResponse(BaseModel):
    status: Literal["ok"]
    mode: Literal["SPECULATIVE_LOCAL"]


class ArtifactResponse(BaseModel):
    artifact_id: str
    file_format: str
    file_name: str
    sha256: str
    size_bytes: int = Field(ge=0)
    package_id: str
    snapshot_id: str
    draft: bool
