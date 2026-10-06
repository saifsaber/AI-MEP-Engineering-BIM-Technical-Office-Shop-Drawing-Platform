"""FastAPI dependencies for local T-003 API scope and actor identity."""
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


def _required_header(value: str | None, *, code: str, name: str) -> str:
    if value is None or not value.strip():
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={"code": code, "message": f"{name} is required"},
        )
    return value.strip()


def require_tenant_id(
    x_tenant_id: Annotated[str | None, Header(alias="X-Tenant-Id")] = None,
) -> str:
    return _required_header(x_tenant_id, code="TENANT_REQUIRED", name="X-Tenant-Id")


def require_actor_id(
    x_actor_id: Annotated[str | None, Header(alias="X-Actor-Id")] = None,
) -> str:
    return _required_header(x_actor_id, code="ACTOR_REQUIRED", name="X-Actor-Id")
