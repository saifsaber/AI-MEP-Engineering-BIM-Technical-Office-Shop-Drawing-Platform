"""Local/speculative API configuration for T-003."""
from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class ApiConfig:
    database_path: Path
    artifact_root: Path
    cors_allowed_origins: tuple[str, ...]
    max_upload_bytes: int = 25 * 1024 * 1024

    @classmethod
    def from_env(cls) -> "ApiConfig":
        db = Path(os.getenv("MEP_API_DB_PATH", "/tmp/mep-platform-spec.sqlite"))
        artifact_root = Path(os.getenv("MEP_ARTIFACT_ROOT", "/tmp/mep-platform-artifacts"))
        raw_origins = os.getenv("MEP_API_CORS_ORIGINS", "http://127.0.0.1:5173,http://localhost:5173")
        origins = tuple(item.strip() for item in raw_origins.split(",") if item.strip())
        max_upload = int(os.getenv("MEP_API_MAX_UPLOAD_BYTES", str(25 * 1024 * 1024)))
        if not origins:
            raise ValueError("MEP_API_CORS_ORIGINS must contain at least one explicit origin")
        if max_upload <= 0:
            raise ValueError("MEP_API_MAX_UPLOAD_BYTES must be positive")
        return cls(database_path=db, artifact_root=artifact_root, cors_allowed_origins=origins, max_upload_bytes=max_upload)
