"""Dependency-free versioned workflow skeleton for T-003.

This validates executable workflow structure and execution-class policy. It is not
a distributed workflow runtime and intentionally does not add Temporal/transitions yet.
"""
from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import Callable


class WorkflowError(ValueError):
    pass


class ExecutionClass(str, Enum):
    A = "A"
    B = "B"
    C = "C"
    D = "D"


@dataclass(frozen=True)
class ToolSpec:
    name: str
    uses_ai: bool
    handler: Callable[[dict[str, object]], dict[str, object]]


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
            raise WorkflowError(f"duplicate step_id {step.step_id}")
        if step.tool not in tools:
            raise WorkflowError(f"MISSING_TOOL:{step.tool}")
        if step.on_failure is None:
            raise WorkflowError(f"MISSING_FAILURE_PATH:{step.step_id}")
        if step.execution_class is ExecutionClass.A and tools[step.tool].uses_ai:
            raise WorkflowError(f"CLASS_A_AI_FORBIDDEN:{step.step_id}")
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

    return ValidatedWorkflow(definition, tuple(order))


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


@dataclass(frozen=True)
class StepExecution:
    step_id: str
    execution_class: ExecutionClass
    tool: str
    ai_invoked: bool
    result: dict[str, object]


def execute_step(
    step: WorkflowStep,
    tools: dict[str, ToolSpec],
    payload: dict[str, object],
    *,
    human_approved: bool = False,
) -> StepExecution:
    if step.tool not in tools:
        raise WorkflowError(f"MISSING_TOOL:{step.tool}")
    tool = tools[step.tool]
    if step.execution_class is ExecutionClass.A and tool.uses_ai:
        raise WorkflowError(f"CLASS_A_AI_FORBIDDEN:{step.step_id}")
    if step.execution_class is ExecutionClass.D and not human_approved:
        raise WorkflowError(f"HUMAN_APPROVAL_REQUIRED:{step.step_id}")
    result = tool.handler(dict(payload))
    return StepExecution(
        step_id=step.step_id,
        execution_class=step.execution_class,
        tool=tool.name,
        ai_invoked=tool.uses_ai,
        result=result,
    )
