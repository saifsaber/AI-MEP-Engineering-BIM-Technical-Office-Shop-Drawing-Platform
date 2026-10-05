"""Change sets, impact counts and domain events (plan pp.28, 42).

Impact counts are always computed from unique IDs, never typed in ("34 elements" in the plan is a display example).
Events are typed facts, not permission for automatic edits.
"""
from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, computed_field

from .quantities import Quantity
from .stages import ProjectStage


class ChangeSet(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    change_id: str = Field(min_length=1)
    project_id: str = Field(min_length=1)
    from_baseline: str
    to_baseline: str
    added: list[str] = Field(default_factory=list)
    modified: list[str] = Field(default_factory=list)
    removed: list[str] = Field(default_factory=list)
    unresolved_matches: list[str] = Field(default_factory=list)
    impacted_object_ids: list[str] = Field(default_factory=list)
    invalidated_calculation_ids: list[str] = Field(default_factory=list)
    affected_schedule_ids: list[str] = Field(default_factory=list)
    affected_sheet_ids: list[str] = Field(default_factory=list)
    coordination_issue_ids: list[str] = Field(default_factory=list)
    proposed_command_ids: list[str] = Field(default_factory=list)
    approval_refs: list[str] = Field(default_factory=list)
    comparison_failed: bool = False

    @computed_field  # type: ignore[prop-decorator]
    @property
    def counts(self) -> dict[str, int | None]:
        """Unique counts. If the comparison failed, counts are unknown (None), never shown as zero."""
        if self.comparison_failed:
            return {k: None for k in ("objects", "calculations", "schedules", "sheets")}
        return {
            "objects": len(set(self.impacted_object_ids)),
            "calculations": len(set(self.invalidated_calculation_ids)),
            "schedules": len(set(self.affected_schedule_ids)),
            "sheets": len(set(self.affected_sheet_ids)),
        }


class DomainEvent(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    event_type: str = Field(pattern=r"^[A-Z][A-Za-z]+\.v[0-9]+$")
    event_id: str = Field(min_length=1)
    project_id: str = Field(min_length=1)
    object_id: str | None = None
    base_revision: str | None = None
    new_revision: str | None = None
    stage: ProjectStage | None = None
    artifact_ref: str | None = None
    measures: dict[str, Quantity] = Field(default_factory=dict)
    baseline_set_id: str | None = None
    workflow_version: str | None = None
    caused_by: str
    actor_id: str
    correlation_id: str
    occurred_at: datetime
