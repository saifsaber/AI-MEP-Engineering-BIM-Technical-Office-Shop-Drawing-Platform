from __future__ import annotations

import sqlite3
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path

from pydantic import ValidationError

from mep_contracts.traces import ExecutionClass, HumanDecision, TraceRecord
from services.api.persistence import Store
from services.api.workflow_store import DecisionFact, WorkflowStore
from workers.workflow_engine import (
    ToolSpec,
    WorkflowDefinition,
    WorkflowError,
    WorkflowRegistry,
    WorkflowStep,
    execute_step,
    validate_workflow,
)

T0 = datetime(2026, 10, 6, 7, 0, tzinfo=timezone.utc)


def echo(payload: dict[str, object]) -> dict[str, object]:
    return dict(payload)


TOOLS = {
    "deterministic": ToolSpec("deterministic", False, echo),
    "ai-proposal": ToolSpec(
        "ai-proposal",
        True,
        echo,
        model_ref="provider:model:test",
        prompt_version="prompt-demo-v1",
    ),
}


def valid_workflow(version: str = "1") -> WorkflowDefinition:
    return WorkflowDefinition(
        workflow_id="demo-electrical",
        version=version,
        steps=(
            WorkflowStep("audit", ExecutionClass.A, "deterministic", (), "STOP"),
            WorkflowStep("calculate", ExecutionClass.A, "deterministic", ("audit",), "STOP"),
            WorkflowStep("proposal", ExecutionClass.C, "ai-proposal", ("calculate",), "STOP"),
        ),
    )


class WorkflowEngineTests(unittest.TestCase):
    def test_valid_workflow_has_dependency_order(self):
        validated = validate_workflow(valid_workflow(), TOOLS)
        self.assertEqual(validated.topological_order, ("audit", "calculate", "proposal"))

    def test_cycle_missing_tool_and_missing_failure_path_are_rejected(self):
        cycle = WorkflowDefinition(
            "cycle",
            "1",
            (
                WorkflowStep("a", ExecutionClass.A, "deterministic", ("b",), "STOP"),
                WorkflowStep("b", ExecutionClass.A, "deterministic", ("a",), "STOP"),
            ),
        )
        with self.assertRaisesRegex(WorkflowError, "WORKFLOW_CYCLE"):
            validate_workflow(cycle, TOOLS)

        missing_tool = WorkflowDefinition(
            "missing-tool",
            "1",
            (WorkflowStep("a", ExecutionClass.A, "does-not-exist", (), "STOP"),),
        )
        with self.assertRaisesRegex(WorkflowError, "MISSING_TOOL"):
            validate_workflow(missing_tool, TOOLS)

        missing_failure = WorkflowDefinition(
            "missing-failure",
            "1",
            (WorkflowStep("a", ExecutionClass.A, "deterministic", (), None),),
        )
        with self.assertRaisesRegex(WorkflowError, "MISSING_FAILURE_PATH"):
            validate_workflow(missing_failure, TOOLS)

    def test_class_a_and_d_can_never_bind_ai_tools(self):
        bad_a = WorkflowDefinition(
            "bad-a",
            "1",
            (WorkflowStep("a", ExecutionClass.A, "ai-proposal", (), "STOP"),),
        )
        with self.assertRaisesRegex(WorkflowError, "CLASS_A_AI_FORBIDDEN"):
            validate_workflow(bad_a, TOOLS)

        bad_d = WorkflowDefinition(
            "bad-d",
            "1",
            (WorkflowStep("d", ExecutionClass.D, "ai-proposal", (), "STOP"),),
        )
        with self.assertRaisesRegex(WorkflowError, "CLASS_D_AI_FORBIDDEN"):
            validate_workflow(bad_d, TOOLS)

    def test_class_b_ai_fallback_needs_reason_and_records_model_prompt(self):
        step = WorkflowStep("map-room", ExecutionClass.B, "ai-proposal", (), "STOP")
        with self.assertRaisesRegex(WorkflowError, "CLASS_B_AI_FALLBACK_REASON_REQUIRED"):
            execute_step(step, TOOLS, {"room": "A-101"})

        result = execute_step(
            step,
            TOOLS,
            {"room": "A-101"},
            fallback_reason="RULES_AMBIGUOUS",
        )
        self.assertTrue(result.ai_invoked)
        self.assertEqual(result.model_ref, "provider:model:test")
        self.assertEqual(result.prompt_version, "prompt-demo-v1")
        self.assertEqual(result.fallback_reason, "RULES_AMBIGUOUS")

    def test_known_schedule_and_voltage_drop_steps_never_invoke_ai(self):
        local_tools = {
            "schedule": ToolSpec("schedule", False, echo),
            "voltage-drop": ToolSpec("voltage-drop", False, echo),
        }
        schedule = WorkflowStep("schedule", ExecutionClass.A, "schedule", (), "STOP")
        voltage_drop = WorkflowStep("vd", ExecutionClass.A, "voltage-drop", (), "STOP")
        self.assertFalse(execute_step(schedule, local_tools, {"rows": 4}).ai_invoked)
        self.assertFalse(execute_step(voltage_drop, local_tools, {"route_m": 12.0}).ai_invoked)

    def test_human_class_requires_explicit_approval(self):
        local_tools = {"approval-action": ToolSpec("approval-action", False, echo)}
        step = WorkflowStep("issue", ExecutionClass.D, "approval-action", (), "STOP")
        with self.assertRaisesRegex(WorkflowError, "HUMAN_APPROVAL_REQUIRED"):
            execute_step(step, local_tools, {"package": "draft"})
        approved = execute_step(step, local_tools, {"package": "draft"}, human_approved=True)
        self.assertFalse(approved.ai_invoked)

    def test_workflow_version_is_immutable(self):
        registry = WorkflowRegistry()
        one = validate_workflow(valid_workflow("1"), TOOLS)
        registry.register(one)
        registry.register(one)

        changed_same_version = WorkflowDefinition(
            "demo-electrical",
            "1",
            (WorkflowStep("different", ExecutionClass.A, "deterministic", (), "STOP"),),
        )
        with self.assertRaisesRegex(WorkflowError, "WORKFLOW_VERSION_IMMUTABLE"):
            registry.register(validate_workflow(changed_same_version, TOOLS))

        registry.register(validate_workflow(valid_workflow("2"), TOOLS))
        self.assertEqual(registry.get("demo-electrical", "1").definition.version, "1")
        self.assertEqual(registry.get("demo-electrical", "2").definition.version, "2")


class WorkflowPersistenceTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.db = Path(self.tmp.name) / "workflow.sqlite"
        self.store = Store(self.db)
        self.store.create_project_with_revision(
            tenant_id="tenant-a",
            project_id="project-1",
            name="Demo",
            stage="DETAILED_DESIGN",
            revision_id="rev-1",
            actor_id="actor-a",
            created_at=T0,
        )
        self.workflows = WorkflowStore(self.store)

    def tearDown(self):
        self.tmp.cleanup()

    def test_running_run_keeps_pinned_version_and_survives_restart(self):
        run = self.workflows.start_run(
            "tenant-a", "project-1", "demo-electrical", "1", run_id="run-1"
        )
        self.assertEqual(run.workflow_version, "1")

        restarted = WorkflowStore(Store(self.db))
        loaded = restarted.get_run("tenant-a", "project-1", "run-1")
        self.assertIsNotNone(loaded)
        self.assertEqual(loaded.workflow_version, "1")

    def test_canonical_trace_is_append_only_and_round_trips_losslessly(self):
        self.workflows.start_run("tenant-a", "project-1", "demo-electrical", "1", run_id="run-1")
        trace = TraceRecord(
            trace_id="trace-1",
            workflow_run="run-1",
            step_id="proposal",
            attempt=1,
            execution_class=ExecutionClass.C,
            input_refs=["input:rev-1"],
            rules_outcome="AMBIGUOUS",
            ai_invoked=True,
            model_ref="provider:model:test",
            prompt_version="prompt-demo-v1",
            decision_requested="PROPOSE_DEVICE_LOCATION",
            proposal="candidate:obj-1",
            evidence_refs=["evidence:room-boundary"],
            reported_confidence=0.6,
            confidence_basis="heuristic score; not calibrated probability",
            validation="SCHEMA_AND_RULES_PASS",
            human_decision=HumanDecision.NONE,
            action="PROPOSE_ONLY",
            result="candidate stored",
            outcome="SUCCEEDED",
        )
        self.workflows.append_trace("tenant-a", "project-1", trace)
        rows = self.workflows.list_traces("tenant-a", "project-1", "run-1")
        self.assertEqual(rows, [trace])

        with self.assertRaises(sqlite3.IntegrityError):
            self.workflows.append_trace("tenant-a", "project-1", trace)

    def test_contract_itself_rejects_class_a_ai_trace(self):
        with self.assertRaises(ValidationError):
            TraceRecord(
                trace_id="trace-ai",
                workflow_run="run-1",
                step_id="calculate",
                attempt=1,
                execution_class=ExecutionClass.A,
                ai_invoked=True,
                model_ref="provider:model:test",
                prompt_version="prompt-demo-v1",
                outcome="INVALID",
            )

    def test_decision_ledger_reaches_intent_rule_run_and_evidence_from_object(self):
        self.workflows.start_run("tenant-a", "project-1", "demo-electrical", "1", run_id="run-1")
        self.workflows.append_decision(
            "tenant-a",
            "project-1",
            DecisionFact(
                decision_id="decision-1",
                run_id="run-1",
                step_id="calculate",
                object_id="circuit-001",
                intent_ref="intent:place-db-1",
                rule_ref="baseline:demo:v1",
                calculation_run_ref="calc:run-42",
                decision="ACCEPTED_FOR_DEMO",
                evidence_refs=("evidence:golden-case",),
            ),
        )
        rows = self.workflows.decisions_for_object("tenant-a", "project-1", "circuit-001")
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0].intent_ref, "intent:place-db-1")
        self.assertEqual(rows[0].rule_ref, "baseline:demo:v1")
        self.assertEqual(rows[0].calculation_run_ref, "calc:run-42")
        self.assertEqual(rows[0].evidence_refs, ("evidence:golden-case",))


if __name__ == "__main__":
    unittest.main()
