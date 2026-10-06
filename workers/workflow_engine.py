"""Dependency-free versioned workflow skeleton for T-003.

The canonical execution-class enum comes from T-002. This module owns only the
workflow definition/validation/execution policy that T-002 deliberately left partial.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Callable

from mep_contracts.traces import ExecutionClass


class WorkflowError(ValueError):
    pass


@dataclass(frozen=True)
class ToolSpec:
    name: str
    uses_ai: bool
    handler: Callable[[dict[str, object]], dict[str, object]]
    model_ref: str | None = None
    prompt_version: str | None = None

    def __post_init__(self) -> None:
        if self.uses_ai and (not self.model_ref or not self.prompt_version):
            raise WorkflowError("AI_TOOL_NEEDS_MODEL_AND_PROMPT_VERSION")


@dataclass(frozen=True)
class WorkflowStep:
    step_id: str
    execution_class: ExecutionClass
    tool: str
    depends_on: tuple[str, ...] = ()
    on_failure: str | None = None


@dataclass(frozen=True)
class WorkflowDefinition:
    workflow_id: str
    version: str
    steps: tuple[WorkflowStep, ...]


@dataclass(frozen=True)
class ValidatedWorkflow:
    definition: WorkflowDefinition
    topological_order: tuple[str, ...]


@dataclass(frozen=True)
class StepExecution:
    step_id: str
    execution_class: ExecutionClass
    tool: str
    ai_invoked: bool
    model_ref: str | None
    prompt_version: str | None
    fallback_reason: str | None
    result: dict[str, object]


def validate_workflow(definition: WorkflowDefinition, tools: dict[str, ToolSpec]) -> ValidatedWorkflow:
    if not definition.workflow_id or not definition.version:
        raise WorkflowError("workflow_id and version are required")
    if not definition.steps:
        raise WorkflowError("workflow needs at least one step")

    by_id: dict[str, WorkflowStep] = {}
    for step in definition.steps:
        if not step.step_id:
            raise WorkflowError("step_id is required")
        if step.step_id in by_id:
            raise WorkflowError(f"DUPLICATE_STEP:{step.step_id}")
        if step.tool not in tools:
            raise WorkflowError(f"MISSING_TOOL:{step.tool}")
        if step.on_failure is None:
            raise WorkflowError(f"MISSING_FAILURE_PATH:{step.step_id}")

        tool = tools[step.tool]
        if step.execution_class is ExecutionClass.A and tool.uses_ai:
            raise WorkflowError(f"CLASS_A_AI_FORBIDDEN:{step.step_id}")
        if step.execution_class is ExecutionClass.D and tool.uses_ai:
            raise WorkflowError(f"CLASS_D_AI_FORBIDDEN:{step.step_id}")
        by_id[step.step_id] = step

    for step in definition.steps:
        for dependency in step.depends_on:
            if dependency not in by_id:
                raise WorkflowError(f"MISSING_DEPENDENCY:{step.step_id}:{dependency}")
        if step.on_failure != "STOP" and step.on_failure not in by_id:
            raise WorkflowError(f"MISSING_FAILURE_TARGET:{step.step_id}:{step.on_failure}")

    visiting: set[str] = set()
    visited: set[str] = set()
    order: list[str] = []

    def visit(step_id: str) -> None:
        if step_id in visiting:
            raise WorkflowError("WORKFLOW_CYCLE")
        if step_id in visited:
            return
        visiting.add(step_id)
        for dependency in by_id[step_id].depends_on:
            visit(dependency)
        visiting.remove(step_id)
        visited.add(step_id)
        order.append(step_id)

    for step in definition.steps:
        visit(step.step_id)

    return ValidatedWorkflow(definition=definition, topological_order=tuple(order))


class WorkflowRegistry:
    def __init__(self) -> None:
        self._versions: dict[tuple[str, str], ValidatedWorkflow] = {}

    def register(self, workflow: ValidatedWorkflow) -> None:
        key = (workflow.definition.workflow_id, workflow.definition.version)
        existing = self._versions.get(key)
        if existing is not None and existing != workflow:
            raise WorkflowError("WORKFLOW_VERSION_IMMUTABLE")
        self._versions[key] = workflow

    def get(self, workflow_id: str, version: str) -> ValidatedWorkflow:
        try:
            return self._versions[(workflow_id, version)]
        except KeyError as exc:
            raise WorkflowError("WORKFLOW_VERSION_NOT_FOUND") from exc


def execute_step(
    step: WorkflowStep,
    tools: dict[str, ToolSpec],
    payload: dict[str, object],
    *,
    human_approved: bool = False,
    fallback_reason: str | None = None,
) -> StepExecution:
    if step.tool not in tools:
        raise WorkflowError(f"MISSING_TOOL:{step.tool}")
    tool = tools[step.tool]

    if step.execution_class is ExecutionClass.A and tool.uses_ai:
        raise WorkflowError(f"CLASS_A_AI_FORBIDDEN:{step.step_id}")
    if step.execution_class is ExecutionClass.D:
        if tool.uses_ai:
            raise WorkflowError(f"CLASS_D_AI_FORBIDDEN:{step.step_id}")
        if not human_approved:
            raise WorkflowError(f"HUMAN_APPROVAL_REQUIRED:{step.step_id}")
    if step.execution_class is ExecutionClass.B and tool.uses_ai and not fallback_reason:
        raise WorkflowError(f"CLASS_B_AI_FALLBACK_REASON_REQUIRED:{step.step_id}")

    result = tool.handler(dict(payload))
    return StepExecution(
        step_id=step.step_id,
        execution_class=step.execution_class,
        tool=tool.name,
        ai_invoked=tool.uses_ai,
        model_ref=tool.model_ref if tool.uses_ai else None,
        prompt_version=tool.prompt_version if tool.uses_ai else None,
        fallback_reason=fallback_reason if tool.uses_ai else None,
        result=result,
    )
