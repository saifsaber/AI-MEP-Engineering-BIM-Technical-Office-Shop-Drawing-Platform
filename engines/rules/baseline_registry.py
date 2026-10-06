"""Immutable demo rule-pack snapshots for T-006 software evidence."""
from __future__ import annotations

from dataclasses import dataclass
from hashlib import sha256
import json
from typing import Any
from datetime import datetime

from mep_contracts.baselines import BaselineSet, BaselineStatus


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


def _hash_text(value: str) -> str:
    return "sha256:" + sha256(value.encode("utf-8")).hexdigest()


def build_demo_baseline(
    *,
    project_id: str,
    baseline_set_id: str,
    rule_pack: RulePackSnapshot,
    authority_profile_id: str,
    template_set_id: str,
    bim_standard_id: str,
    workflow_version: str,
    approved_by: str,
    approved_at: datetime,
) -> BaselineSet:
    """Build one canonical approved-but-non-regulatory BaselineSet for software tests."""
    return BaselineSet(
        baseline_set_id=baseline_set_id,
        project_id=project_id,
        code_snapshot_id=f"{rule_pack.pack_id}@{rule_pack.version}",
        authority_profile_id=authority_profile_id,
        template_set_id=template_set_id,
        bim_standard_id=bim_standard_id,
        workflow_version=workflow_version,
        hashes={
            "code_snapshot": rule_pack.content_hash,
            "authority_profile": _hash_text(authority_profile_id),
            "template_set": _hash_text(template_set_id),
            "bim_standard": _hash_text(bim_standard_id),
            "workflow_version": _hash_text(workflow_version),
        },
        status=BaselineStatus.APPROVED,
        approved_by=approved_by,
        approved_at=approved_at,
        non_regulatory_demo=True,
    )


class BaselineSetRegistry:
    """Reject same-ID mutation of an approved canonical baseline."""

    def __init__(self) -> None:
        self._items: dict[str, BaselineSet] = {}

    def register(self, baseline: BaselineSet) -> BaselineSet:
        existing = self._items.get(baseline.baseline_set_id)
        if existing is None:
            self._items[baseline.baseline_set_id] = baseline
            return baseline
        if existing == baseline:
            return existing
        if existing.status is BaselineStatus.APPROVED:
            raise BaselineError("APPROVED_BASELINE_IMMUTABLE")
        raise BaselineError("BASELINE_ID_COLLISION")

    def get(self, baseline_set_id: str) -> BaselineSet:
        try:
            return self._items[baseline_set_id]
        except KeyError as exc:
            raise BaselineError("BASELINE_NOT_FOUND") from exc
