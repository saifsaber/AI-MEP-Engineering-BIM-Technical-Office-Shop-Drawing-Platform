"""FastAPI dependencies for tenant scoping and durable local storage."""
from __future__ import annotations

from functools import lru_cache
from typing import Annotated

from fastapi import Header, HTTPException, status

from services.api.artifacts import ArtifactIndex
from services.api.config import ApiConfig
from services.api.persistence import Store


@lru_cache(maxsize=1)
def get_config() -> ApiConfig:
    return ApiConfig.from_env()


@lru_cache(maxsize=1)
def get_store() -> Store:
    return Store(get_config().database_path)


@lru_cache(maxsize=1)
def get_artifact_index() -> ArtifactIndex:
    return ArtifactIndex(get_config().artifact_root)


def require_tenant_id(
    x_tenant_id: Annotated[str | None, Header(alias="X-Tenant-Id")] = None,
) -> str:
    if x_tenant_id is None or not x_tenant_id.strip():
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={"code": "TENANT_REQUIRED", "message": "X-Tenant-Id is required"},
        )
    return x_tenant_id.strip()
