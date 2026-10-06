"""Local FastAPI boundary for T-003.

The SQLite Store is blocking I/O, so routes that touch it are synchronous and FastAPI
runs them in its thread pool. Durable work is represented only by the persisted Job
ledger; no engineering/native task is launched through BackgroundTasks.
"""
from __future__ import annotations

from hashlib import sha256
from pathlib import Path
from typing import Annotated
from uuid import uuid4

from fastapi import Depends, FastAPI, File, Header, HTTPException, Request, UploadFile, status
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse

from mep_contracts.core import Revision

from services.api.artifacts import ArtifactError, ArtifactIndex
from services.api.config import ApiConfig
from services.api.dependencies import (
    get_artifact_index,
    get_config,
    get_store,
    require_actor_id,
    require_tenant_id,
)
from services.api.persistence import JobRecord, Store
from services.api.schemas import (
    ApiError,
    ArtifactView,
    HealthResponse,
    ImportView,
    JobView,
    ProjectCreate,
    ProjectView,
    RevisionCreate,
)

TenantId = Annotated[str, Depends(require_tenant_id)]
ActorId = Annotated[str, Depends(require_actor_id)]
StoreDep = Annotated[Store, Depends(get_store)]
ConfigDep = Annotated[ApiConfig, Depends(get_config)]
ArtifactDep = Annotated[ArtifactIndex, Depends(get_artifact_index)]


def _error(status_code: int, code: str, message: str) -> HTTPException:
    return HTTPException(status_code=status_code, detail={"code": code, "message": message})


def _job_view(record: JobRecord) -> JobView:
    return JobView(
        job=record.job,
        max_attempts=record.max_attempts,
        retryable=record.retryable,
        last_error=record.last_error,
    )


def create_app(config: ApiConfig | None = None) -> FastAPI:
    resolved = config or get_config()
    app = FastAPI(
        title="AI MEP Engineering Platform API",
        version="0.1.0-spec",
        docs_url="/docs",
        redoc_url=None,
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=list(resolved.cors_allowed_origins),
        allow_credentials=False,
        allow_methods=["GET", "POST", "OPTIONS"],
        allow_headers=["Content-Type", "Idempotency-Key", "X-Tenant-Id", "X-Actor-Id"],
    )

    @app.exception_handler(HTTPException)
    async def http_error(_: Request, exc: HTTPException) -> JSONResponse:
        detail = exc.detail if isinstance(exc.detail, dict) else {}
        body = ApiError(
            code=str(detail.get("code") or "HTTP_ERROR"),
            message=str(detail.get("message") or "request failed"),
        )
        return JSONResponse(status_code=exc.status_code, content=body.model_dump(mode="json"))

    @app.exception_handler(RequestValidationError)
    async def validation_error(_: Request, exc: RequestValidationError) -> JSONResponse:
        details = [
            {"loc": list(item["loc"]), "msg": item["msg"], "type": item["type"]}
            for item in exc.errors()
        ]
        body = ApiError(
            code="VALIDATION_ERROR",
            message="request validation failed",
            details=details,
        )
        return JSONResponse(status_code=422, content=body.model_dump(mode="json"))

    @app.middleware("http")
    async def security_headers(request: Request, call_next):
        response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        response.headers["Content-Security-Policy"] = "default-src 'none'; frame-ancestors 'none'"
        return response

    @app.get("/health", response_model=HealthResponse)
    def health() -> HealthResponse:
        return HealthResponse(status="ok", mode="SPECULATIVE_LOCAL")

    @app.post("/projects", response_model=ProjectView, status_code=status.HTTP_201_CREATED)
    def create_project(
        payload: ProjectCreate,
        tenant_id: TenantId,
        actor_id: ActorId,
        store: StoreDep,
    ) -> ProjectView:
        try:
            project, revision = store.create_project_with_revision(
                tenant_id=tenant_id,
                project_id=f"project_{uuid4().hex}",
                name=payload.name,
                stage=payload.stage.value,
                revision_id=f"rev_{uuid4().hex}",
                actor_id=actor_id,
            )
        except ValueError as exc:
            raise _error(422, "PROJECT_INVALID", str(exc)) from exc
        return ProjectView(project=project, head_revision=revision)

    @app.get("/projects/{project_id}", response_model=ProjectView)
    def get_project(project_id: str, tenant_id: TenantId, store: StoreDep) -> ProjectView:
        project = store.get_project(tenant_id, project_id)
        if project is None:
            raise _error(404, "PROJECT_NOT_FOUND", "project not found")
        revision = store.latest_revision(tenant_id, project_id)
        if revision is None:
            raise _error(409, "REVISION_MISSING", "project has no persisted revision")
        return ProjectView(project=project, head_revision=revision)

    @app.post(
        "/projects/{project_id}/revisions",
        response_model=Revision,
        status_code=status.HTTP_201_CREATED,
    )
    def create_revision(
        project_id: str,
        payload: RevisionCreate,
        tenant_id: TenantId,
        actor_id: ActorId,
        store: StoreDep,
    ) -> Revision:
        try:
            return store.create_revision(
                tenant_id=tenant_id,
                project_id=project_id,
                revision_id=f"rev_{uuid4().hex}",
                expected_parent_revision_id=payload.expected_parent_revision_id,
                actor_id=actor_id,
            )
        except LookupError as exc:
            raise _error(404, "PROJECT_NOT_FOUND", "project not found") from exc
        except RuntimeError as exc:
            if str(exc) == "REVISION_CONFLICT":
                raise _error(409, "REVISION_CONFLICT", "expected parent revision is stale") from exc
            raise

    @app.get("/projects/{project_id}/jobs", response_model=list[JobView])
    def list_jobs(project_id: str, tenant_id: TenantId, store: StoreDep) -> list[JobView]:
        try:
            return [_job_view(record) for record in store.list_jobs(tenant_id, project_id)]
        except LookupError as exc:
            raise _error(404, "PROJECT_NOT_FOUND", "project not found") from exc

    @app.post("/projects/{project_id}/jobs/{job_id}/retry", response_model=JobView)
    def retry_job(
        project_id: str,
        job_id: str,
        tenant_id: TenantId,
        _actor_id: ActorId,
        store: StoreDep,
    ) -> JobView:
        try:
            return _job_view(store.retry_job(tenant_id, project_id, job_id))
        except LookupError as exc:
            raise _error(404, "JOB_NOT_FOUND", "job not found") from exc
        except RuntimeError as exc:
            raise _error(409, str(exc), "job is not retryable") from exc

    @app.post("/projects/{project_id}/jobs/{job_id}/cancel", response_model=JobView)
    def cancel_job(
        project_id: str,
        job_id: str,
        tenant_id: TenantId,
        _actor_id: ActorId,
        store: StoreDep,
    ) -> JobView:
        try:
            return _job_view(store.cancel_job(tenant_id, project_id, job_id))
        except LookupError as exc:
            raise _error(404, "JOB_NOT_FOUND", "job not found") from exc
        except RuntimeError as exc:
            raise _error(409, str(exc), "job cannot be cancelled") from exc

    @app.get("/projects/{project_id}/artifacts", response_model=list[ArtifactView])
    def list_artifacts(
        project_id: str,
        tenant_id: TenantId,
        store: StoreDep,
        artifacts: ArtifactDep,
    ) -> list[ArtifactView]:
        if store.get_project(tenant_id, project_id) is None:
            raise _error(404, "PROJECT_NOT_FOUND", "project not found")
        try:
            return [
                ArtifactView(
                    artifact=item.artifact,
                    file_name=item.file_name,
                    package_id=item.package_id,
                    snapshot_id=item.snapshot_id,
                )
                for item in artifacts.list(tenant_id, project_id)
            ]
        except ArtifactError as exc:
            raise _error(409, "ARTIFACT_INDEX_INVALID", str(exc)) from exc

    @app.get("/projects/{project_id}/artifacts/{artifact_id}/download")
    def download_artifact(
        project_id: str,
        artifact_id: str,
        tenant_id: TenantId,
        store: StoreDep,
        artifacts: ArtifactDep,
    ) -> FileResponse:
        if store.get_project(tenant_id, project_id) is None:
            raise _error(404, "PROJECT_NOT_FOUND", "project not found")
        try:
            item, path = artifacts.resolve(tenant_id, project_id, artifact_id)
        except ArtifactError as exc:
            raise _error(409, "ARTIFACT_INDEX_INVALID", str(exc)) from exc
        except LookupError as exc:
            raise _error(404, "ARTIFACT_NOT_FOUND", "artifact not found") from exc
        return FileResponse(path, filename=item.file_name, media_type="application/octet-stream")

    @app.post(
        "/projects/{project_id}/imports",
        response_model=ImportView,
        status_code=status.HTTP_202_ACCEPTED,
    )
    def create_import(
        project_id: str,
        tenant_id: TenantId,
        actor_id: ActorId,
        store: StoreDep,
        config: ConfigDep,
        file: Annotated[UploadFile, File(description="Source project file")],
        idempotency_key: Annotated[str | None, Header(alias="Idempotency-Key")] = None,
    ) -> ImportView:
        if not idempotency_key or len(idempotency_key) < 8:
            raise _error(400, "IDEMPOTENCY_KEY_REQUIRED", "Idempotency-Key of at least 8 characters is required")

        hasher = sha256()
        size = 0
        while True:
            chunk = file.file.read(1024 * 1024)
            if not chunk:
                break
            size += len(chunk)
            if size > config.max_upload_bytes:
                raise _error(413, "UPLOAD_TOO_LARGE", f"upload exceeds {config.max_upload_bytes} bytes")
            hasher.update(chunk)

        digest = "sha256:" + hasher.hexdigest()
        try:
            record = store.enqueue_job(
                tenant_id=tenant_id,
                project_id=project_id,
                kind="input-audit",
                idempotency_key=idempotency_key,
                input_hash=digest,
                engine_version="input-audit/0.1.0-spec",
                actor_id=actor_id,
            )
        except LookupError as exc:
            raise _error(404, "PROJECT_NOT_FOUND", "project not found") from exc
        except RuntimeError as exc:
            if str(exc) == "IDEMPOTENCY_CONFLICT":
                raise _error(
                    409,
                    "IDEMPOTENCY_CONFLICT",
                    "the same idempotency key was already used for different job inputs",
                ) from exc
            raise

        return ImportView(
            **_job_view(record).model_dump(),
            source_name=Path(file.filename or "source.bin").name,
            size_bytes=size,
            sha256=digest,
        )

    return app


app = create_app()
