"""Immutable demo rule-pack snapshots for T-006 software evidence."""
from __future__ import annotations

from dataclasses import dataclass
from hashlib import sha256
import json
from typing import Any


class BaselineError(ValueError):
    pass


def _canonical(payload: dict[str, Any]) -> str:
    return json.dumps(payload, sort_keys=True, separators=(",", ":"), allow_nan=False)


@dataclass(frozen=True)
class RulePackSnapshot:
    pack_id: str
    version: str
    status: str
    professional_use_allowed: bool
    content_hash: str
    payload_json: str


def snapshot_rule_pack(payload: dict[str, Any]) -> RulePackSnapshot:
    if payload.get("status") not in {"DRAFT", "APPROVED", "SUPERSEDED"}:
        raise BaselineError("rule pack status is invalid")
    pack_id = str(payload.get("pack_id") or "")
    version = str(payload.get("version") or "")
    if not pack_id or not version:
        raise BaselineError("pack_id and version are required")
    canonical = _canonical(payload)
    return RulePackSnapshot(
        pack_id=pack_id,
        version=version,
        status=str(payload["status"]),
        professional_use_allowed=bool(payload.get("professional_use_allowed", False)),
        content_hash="sha256:" + sha256(canonical.encode("utf-8")).hexdigest(),
        payload_json=canonical,
    )


class RulePackRegistry:
    def __init__(self) -> None:
        self._items: dict[tuple[str, str], RulePackSnapshot] = {}

    def register(self, snapshot: RulePackSnapshot) -> RulePackSnapshot:
        key = (snapshot.pack_id, snapshot.version)
        existing = self._items.get(key)
        if existing is None:
            self._items[key] = snapshot
            return snapshot
        if existing.content_hash == snapshot.content_hash:
            return existing
        if existing.status == "APPROVED":
            raise BaselineError("APPROVED_BASELINE_IMMUTABLE")
        raise BaselineError("BASELINE_VERSION_COLLISION")

    def replay(self, pack_id: str, version: str, expected_hash: str) -> RulePackSnapshot:
        snapshot = self._items.get((pack_id, version))
        if snapshot is None:
            raise BaselineError("BASELINE_NOT_FOUND")
        if snapshot.content_hash != expected_hash:
            raise BaselineError("BASELINE_HASH_MISMATCH")
        return snapshot
