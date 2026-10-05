"""Versioned submission-template semantics for speculative T-009."""
from __future__ import annotations

from dataclasses import dataclass
from hashlib import sha256
import json
from typing import Any


class TemplateError(ValueError):
    pass


def _hash(value: dict[str, Any]) -> str:
    raw = json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode("utf-8")
    return "sha256:" + sha256(raw).hexdigest()


@dataclass(frozen=True)
class TemplateSpec:
    template_id: str
    version: str
    semantic: dict[str, Any]
    visual: dict[str, Any]

    def __post_init__(self) -> None:
        if not self.template_id or not self.version:
            raise TemplateError("template_id and version are required")

    @property
    def semantic_hash(self) -> str:
        return _hash(self.semantic)

    @property
    def visual_hash(self) -> str:
        return _hash(self.visual)


@dataclass(frozen=True)
class TemplateChange:
    kind: str
    semantic_changed: bool
    visual_changed: bool
    requires_new_calculation_run: bool


def compare_templates(previous: TemplateSpec, current: TemplateSpec) -> TemplateChange:
    if previous.template_id != current.template_id:
        raise TemplateError("cannot compare different template identities")
    semantic_changed = previous.semantic_hash != current.semantic_hash
    visual_changed = previous.visual_hash != current.visual_hash
    if semantic_changed:
        return TemplateChange("SEMANTIC", True, visual_changed, True)
    if visual_changed:
        return TemplateChange("VISUAL_ONLY", False, True, False)
    return TemplateChange("NO_CHANGE", False, False, False)


def calculation_run_for_change(
    change: TemplateChange,
    current_run_id: str,
    *,
    new_run_id: str | None = None,
) -> str:
    if not current_run_id:
        raise TemplateError("current_run_id is required")
    if not change.requires_new_calculation_run:
        return current_run_id
    if not new_run_id:
        raise TemplateError("semantic template change requires a new calculation run")
    if new_run_id == current_run_id:
        raise TemplateError("semantic template change cannot reuse the old calculation run")
    return new_run_id
