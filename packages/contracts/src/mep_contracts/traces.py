"""Workflow trace record (plan pp.66, 68). Structured facts and references; never hidden chain-of-thought."""
from __future__ import annotations

from enum import Enum

from pydantic import BaseModel, ConfigDict, Field, model_validator

from ._schema import non_empty, present, rule, rules, when


class ExecutionClass(str, Enum):
    A = "A"  # fully deterministic
    B = "B"  # rules first, bounded AI fallback
    C = "C"  # AI proposal + deterministic validation
    D = "D"  # human / engineering approval


class HumanDecision(str, Enum):
    NONE = "none"
    APPROVED = "approved"
    REJECTED = "rejected"


_TRACE_RULES = rules(
    rule(when("ai_invoked", True), {"allOf": [non_empty("model_ref"), non_empty("prompt_version")]}),
    rule(when("execution_class", "A"), {"properties": {"ai_invoked": {"const": False}}}),
    rule(present("reported_confidence"), non_empty("confidence_basis")),
    rule(when("human_decision", "approved"), non_empty("approval_ref")),
)


class TraceRecord(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid", json_schema_extra=_TRACE_RULES)

    trace_id: str = Field(min_length=1)
    workflow_run: str = Field(min_length=1)
    step_id: str = Field(min_length=1)
    attempt: int = Field(ge=1)
    execution_class: ExecutionClass
    input_refs: list[str] = Field(default_factory=list)
    rules_outcome: str | None = None
    ai_invoked: bool = False
    model_ref: str | None = None
    prompt_version: str | None = None
    decision_requested: str | None = None
    proposal: str | None = None
    evidence_refs: list[str] = Field(default_factory=list)
    reported_confidence: float | None = Field(default=None, ge=0.0, le=1.0)
    confidence_basis: str | None = None
    validation: str | None = None
    human_decision: HumanDecision = HumanDecision.NONE
    approval_ref: str | None = None
    action: str | None = None
    result: str | None = None
    correction_of: str | None = None
    retries: int = Field(default=0, ge=0)
    outcome: str
    cost_record_ref: str | None = None

    @model_validator(mode="after")
    def _rules(self) -> "TraceRecord":
        if self.ai_invoked and (not self.model_ref or not self.prompt_version):
            raise ValueError("an AI call must record model_ref and prompt_version")
        if self.execution_class is ExecutionClass.A and self.ai_invoked:
            raise ValueError("class A steps are fully deterministic and never call AI")
        if self.reported_confidence is not None and not self.confidence_basis:
            raise ValueError("a confidence score needs its basis (it is not a calibrated probability by default)")
        if self.human_decision is HumanDecision.APPROVED and not self.approval_ref:
            raise ValueError("an approval needs approval_ref")
        return self
