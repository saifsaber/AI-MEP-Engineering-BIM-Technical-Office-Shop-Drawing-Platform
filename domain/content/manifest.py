"""Synthetic family/content manifest for the T-007 speculative slice."""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class ConnectorSpec:
    voltage: float
    unit: str
    basis: str
    phases: int


@dataclass(frozen=True)
class FamilyContentManifest:
    content_id: str
    family_guid: str
    version: str
    approved: bool
    supported_hosts: frozenset[str]
    type_ids: frozenset[str]
    parameter_bindings: dict[str, str]
    connector: ConnectorSpec | None
    content_hash: str
