"""Durable workflow-run, trace and engineering-decision persistence."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
import json
from uuid import uuid4

from services.api.persistence import Store


@dataclass(frozen=True)
class WorkflowRunRow:
    run_id: str
    tenant_id: str
    project_id: str
    workflow_id: str
    workflow_version: str
    status: str


@dataclass(frozen=True)
class TraceFact:
    trace_id: str
    run_id: str
    step_id: str
    attempt: int
    execution_class: str
    ai_invoked: bool
    input_refs: tuple[str, ...]
    evidence_refs: tuple[str, ...]
    outcome: str
    correction_of: str | None = None


@dataclass(frozen=True)
class DecisionFact:
    decision_id: str
    run_id: str
    step_id: str
    object_id: str
    decision: str
    intent_ref: str | None = None
    rule_ref: str | None = None
    calculation_run_ref: str | None = None
    evidence_refs: tuple[str, ...] = ()


class WorkflowStore:
    def __init__(self, store: Store) -> None:
        self.store = store

    def start_run(
        self,
        tenant_id: str,
        project_id: str,
        workflow_id: str,
        workflow_version: str,
        run_id: str | None = None,
    ) -> WorkflowRunRow:
        if self.store.get_project(tenant_id, project_id) is None:
            raise LookupError("project not visible in tenant scope")
        run_id = run_id or f"wfr_{uuid4().hex}"
        now = datetime.now(timezone.utc).isoformat()
        with self.store.transaction() as c:
            c.execute(
                "INSERT INTO workflow_runs(run_id,tenant_id,project_id,workflow_id,workflow_version,status,started_at) "
                "VALUES (?,?,?,?,?,'RUNNING',?)",
                (run_id, tenant_id, project_id, workflow_id, workflow_version, now),
            )
        return WorkflowRunRow(run_id, tenant_id, project_id, workflow_id, workflow_version, "RUNNING")

    def get_run(self, tenant_id: str, project_id: str, run_id: str) -> WorkflowRunRow | None:
        with self.store._connect() as c:
            row = c.execute(
                "SELECT run_id,tenant_id,project_id,workflow_id,workflow_version,status "
                "FROM workflow_runs WHERE tenant_id=? AND project_id=? AND run_id=?",
                (tenant_id, project_id, run_id),
            ).fetchone()
        return WorkflowRunRow(**dict(row)) if row else None

    def append_trace(self, tenant_id: str, project_id: str, fact: TraceFact) -> None:
        if fact.attempt < 1:
            raise ValueError("trace attempt must be >= 1")
        if fact.execution_class == "A" and fact.ai_invoked:
            raise ValueError("class A trace cannot record AI invocation")
        run = self.get_run(tenant_id, project_id, fact.run_id)
        if run is None:
            raise LookupError("workflow run not visible")
        with self.store.transaction() as c:
            c.execute(
                "INSERT INTO trace_records("
                "trace_id,tenant_id,project_id,run_id,step_id,attempt,execution_class,ai_invoked,"
                "input_refs_json,evidence_refs_json,outcome,correction_of,created_at"
                ") VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (
                    fact.trace_id,
                    tenant_id,
                    project_id,
                    fact.run_id,
                    fact.step_id,
                    fact.attempt,
                    fact.execution_class,
                    int(fact.ai_invoked),
                    json.dumps(fact.input_refs),
                    json.dumps(fact.evidence_refs),
                    fact.outcome,
                    fact.correction_of,
                    datetime.now(timezone.utc).isoformat(),
                ),
            )

    def append_decision(self, tenant_id: str, project_id: str, fact: DecisionFact) -> None:
        if self.get_run(tenant_id, project_id, fact.run_id) is None:
            raise LookupError("workflow run not visible")
        with self.store.transaction() as c:
            c.execute(
                "INSERT INTO decision_ledger("
                "decision_id,tenant_id,project_id,run_id,step_id,object_id,intent_ref,rule_ref,"
                "calculation_run_ref,decision,evidence_refs_json,created_at"
                ") VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
                (
                    fact.decision_id,
                    tenant_id,
                    project_id,
                    fact.run_id,
                    fact.step_id,
                    fact.object_id,
                    fact.intent_ref,
                    fact.rule_ref,
                    fact.calculation_run_ref,
                    fact.decision,
                    json.dumps(fact.evidence_refs),
                    datetime.now(timezone.utc).isoformat(),
                ),
            )

    def decisions_for_object(self, tenant_id: str, project_id: str, object_id: str) -> list[DecisionFact]:
        with self.store._connect() as c:
            rows = c.execute(
                "SELECT decision_id,run_id,step_id,object_id,decision,intent_ref,rule_ref,"
                "calculation_run_ref,evidence_refs_json FROM decision_ledger "
                "WHERE tenant_id=? AND project_id=? AND object_id=? ORDER BY decision_seq",
                (tenant_id, project_id, object_id),
            ).fetchall()
        return [
            DecisionFact(
                decision_id=row["decision_id"],
                run_id=row["run_id"],
                step_id=row["step_id"],
                object_id=row["object_id"],
                decision=row["decision"],
                intent_ref=row["intent_ref"],
                rule_ref=row["rule_ref"],
                calculation_run_ref=row["calculation_run_ref"],
                evidence_refs=tuple(json.loads(row["evidence_refs_json"])),
            )
            for row in rows
        ]
