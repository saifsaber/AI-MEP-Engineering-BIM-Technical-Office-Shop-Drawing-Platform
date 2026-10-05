"""Explicit host capability gate. A fake/no-host environment never satisfies native evidence."""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class HostCapability:
    available: bool
    licensed: bool
    version: str | None
    reason: str | None = None


def require_native_host(cap: HostCapability) -> None:
    if not cap.available:
        raise RuntimeError("BLOCKED_HOST_UNAVAILABLE")
    if not cap.licensed:
        raise RuntimeError("BLOCKED_HOST_UNLICENSED")
    if not cap.version:
        raise RuntimeError("BLOCKED_HOST_VERSION_UNKNOWN")
