"""Speculative local FastAPI surface for T-003.

The routes are intentionally synchronous because the current Store uses sqlite3 blocking I/O.
FastAPI executes sync route handlers in a threadpool, avoiding blocking the event loop.
This is a local architecture slice, not a production deployment configuration.
"""
from __future__ import annotations

from hashlib import sha256
from pathlib import Path
from typing import Annotated
from uuid import uuid4

from fastapi import Depends, FastAPI, File, Header, HTTPException, UploadFile, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse

from services.api.artifacts import ArtifactError, ArtifactIndex
from services.api.config import ApiConfig
from services.api.dependencies import get_artifact_index, get_config, get_store, require_tenant_id
from services.api.persistence import JobRow, Store
from services.api.schemas import (
    ArtifactResponse,
    HealthResponse,
    ImportResponse,
    JobResponse,
    ProjectCreate,
    ProjectResponse,
    RevisionCreate,
    RevisionResponse,
)

TenantId = Annotated[str, Depends(require_tenant_id)]
StoreDep = Annotated[Store, Depends(get_store)]
ConfigDep = Annotated[ApiConfig, Depends(get_config)]
ArtifactDep = Annotated[ArtifactIndex, Depends(get_artifact_index)]


def _job_response(job: JobRow, *, message: str | None = None) -> JobResponse:
    progress = 0 if job.status == "QUEUED" else None
    return JobResponse(
        job_id=job.job_id,
        kind=job.kind,
        status=job.status,
        progress_percent=progress,
        attempt_count=job.attempt_count,
        max_attempts=job.max_attempts,
        last_error=job.last_error,
        message=message,
    )


def create_app(config: ApiConfig | None = None) -> FastAPI:
    resolved = config or get_config()
    app = FastAPI(
        title="AI MEP Engineering Platform API",
        version="0.0.0-spec",
        docs_url="/docs",
        redoc_url=None,
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=list(resolved.cors_allowed_origins),
        allow_credentials=False,
        allow_methods=["GET", "POST", "OPTIONS"],
        allow_headers=["Content-Type", "Idempotency-Key", "X-Tenant-Id"],
    )

    @app.get("/health", response_model=HealthResponse)
    def health() -> HealthResponse:
        return HealthResponse(status="ok", mode="SPECULATIVE_LOCAL")

    @app.post("/projects", response_model=ProjectResponse, status_code=status.HTTP_201_CREATED)
    def create_project(payload: ProjectCreate, tenant_id: TenantId, store: StoreDep) -> ProjectResponse:
        project_id = f"project_{uuid4().hex}"
        revision_id = f"rev_{uuid4().hex}"
        try:
            project, revision = store.create_project_with_revision(
                tenant_id,
                project_id,
                payload.name,
                payload.stage,
                revision_id,
            )
        except ValueError as exc:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail={"code": "PROJECT_INVALID", "message": str(exc)},
            ) from exc
        return ProjectResponse(
            project_id=project.project_id,
            name=project.name,
            stage=project.stage,
            revision_id=revision.revision_id,
        )

    @app.get("/projects/{project_id}", response_model=ProjectResponse)
    def get_project(project_id: str, tenant_id: TenantId, store: StoreDep) -> ProjectResponse:
        project = store.get_project(tenant_id, project_id)
        if project is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail={"code": "PROJECT_NOT_FOUND", "message": "project not found"},
            )
        revision = store.latest_revision(tenant_id, project_id)
        if revision is None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail={"code": "REVISION_MISSING", "message": "project has no persisted revision"},
            )
        return ProjectResponse(
            project_id=project.project_id,
            name=project.name,
            stage=project.stage,
            revision_id=revision.revision_id,
        )

    @app.post(
        "/projects/{project_id}/revisions",
        response_model=RevisionResponse,
        status_code=status.HTTP_201_CREATED,
    )
    def create_revision(
        project_id: str,
        payload: RevisionCreate,
        tenant_id: TenantId,
        store: StoreDep,
    ) -> RevisionResponse:
        latest = store.latest_revision(tenant_id, project_id)
        if latest is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail={"code": "PROJECT_NOT_FOUND", "message": "project not found"},
            )
        if latest.revision_id != payload.expected_parent_revision_id:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail={
                    "code": "REVISION_CONFLICT",
                    "message": "expected parent revision is stale",
                },
            )
        revision_id = f"rev_{uuid4().hex}"
        store.create_revision(
            tenant_id,
            project_id,
            revision_id,
            latest.number + 1,
            parent_revision_id=latest.revision_id,
        )
        return RevisionResponse(
            revision_id=revision_id,
            project_id=project_id,
            number=latest.number + 1,
            parent_revision_id=latest.revision_id,
        )

    @app.get("/projects/{project_id}/jobs", response_model=list[JobResponse])
    def list_jobs(project_id: str, tenant_id: TenantId, store: StoreDep) -> list[JobResponse]:
        try:
            jobs = store.list_jobs(tenant_id, project_id)
        except LookupError as exc:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail={"code": "PROJECT_NOT_FOUND", "message": "project not found"},
            ) from exc
        return [_job_response(job) for job in jobs]

    @app.post(
        "/projects/{project_id}/jobs/{job_id}/retry",
        response_model=JobResponse,
    )
    def retry_job(project_id: str, job_id: str, tenant_id: TenantId, store: StoreDep) -> JobResponse:
        try:
            job = store.retry_job(tenant_id, project_id, job_id)
        except LookupError as exc:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail={"code": "JOB_NOT_FOUND", "message": "job not found"},
            ) from exc
        except RuntimeError as exc:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail={"code": str(exc), "message": "job is not retryable"},
            ) from exc
        return _job_response(job, message="retry queued" if job.status == "QUEUED" else "retry budget exhausted")

    @app.post(
        "/projects/{project_id}/jobs/{job_id}/cancel",
        response_model=JobResponse,
    )
    def cancel_job(project_id: str, job_id: str, tenant_id: TenantId, store: StoreDep) -> JobResponse:
        try:
            job = store.cancel_job(tenant_id, project_id, job_id)
        except LookupError as exc:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail={"code": "JOB_NOT_FOUND", "message": "job not found"},
            ) from exc
        return _job_response(job, message="cancelled")

    @app.get("/projects/{project_id}/artifacts", response_model=list[ArtifactResponse])
    def list_artifacts(
        project_id: str,
        tenant_id: TenantId,
        store: StoreDep,
        artifacts: ArtifactDep,
    ) -> list[ArtifactResponse]:
        if store.get_project(tenant_id, project_id) is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail={"code": "PROJECT_NOT_FOUND", "message": "project not found"},
            )
        try:
            items = artifacts.list(tenant_id, project_id)
        except ArtifactError as exc:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail={"code": "ARTIFACT_INDEX_INVALID", "message": str(exc)},
            ) from exc
        return [ArtifactResponse(**item.__dict__) for item in items]

    @app.get("/projects/{project_id}/artifacts/{artifact_id}/download")
    def download_artifact(
        project_id: str,
        artifact_id: str,
        tenant_id: TenantId,
        store: StoreDep,
        artifacts: ArtifactDep,
    ) -> FileResponse:
        if store.get_project(tenant_id, project_id) is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail={"code": "PROJECT_NOT_FOUND", "message": "project not found"},
            )
        try:
            item, path = artifacts.resolve(tenant_id, project_id, artifact_id)
        except ArtifactError as exc:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail={"code": "ARTIFACT_INDEX_INVALID", "message": str(exc)},
            ) from exc
        except LookupError as exc:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail={"code": "ARTIFACT_NOT_FOUND", "message": "artifact not found"},
            ) from exc
        return FileResponse(path, filename=item.file_name, media_type="application/octet-stream")

    @app.post(
        "/projects/{project_id}/imports",
        response_model=ImportResponse,
        status_code=status.HTTP_202_ACCEPTED,
    )
    def create_import(
        project_id: str,
        tenant_id: TenantId,
        store: StoreDep,
        config: ConfigDep,
        file: Annotated[UploadFile, File(description="Source project file")],
        idempotency_key: Annotated[str | None, Header(alias="Idempotency-Key")] = None,
    ) -> ImportResponse:
        if not idempotency_key or len(idempotency_key) < 8:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail={
                    "code": "IDEMPOTENCY_KEY_REQUIRED",
                    "message": "Idempotency-Key of at least 8 characters is required",
                },
            )

        hasher = sha256()
        size = 0
        while True:
            chunk = file.file.read(1024 * 1024)
            if not chunk:
                break
            size += len(chunk)
            if size > config.max_upload_bytes:
                raise HTTPException(
                    status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                    detail={
                        "code": "UPLOAD_TOO_LARGE",
                        "message": f"upload exceeds {config.max_upload_bytes} bytes",
                    },
                )
            hasher.update(chunk)

        try:
            job = store.enqueue_job(tenant_id, project_id, "input-audit", idempotency_key)
        except LookupError as exc:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail={"code": "PROJECT_NOT_FOUND", "message": "project not found"},
            ) from exc

        source_name = Path(file.filename or "source.bin").name
        return ImportResponse(
            job_id=job.job_id,
            kind=job.kind,
            status=job.status,
            progress_percent=0,
            attempt_count=job.attempt_count,
            max_attempts=job.max_attempts,
            last_error=job.last_error,
            message="source accepted for durable input-audit job",
            source_name=source_name,
            size_bytes=size,
            sha256="sha256:" + hasher.hexdigest(),
        )

    return app


app = create_app()
