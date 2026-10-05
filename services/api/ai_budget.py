"""Provider-neutral AI budget reservation and usage ledger.

No provider SDK is imported here. A caller must reserve worst-case usage before
an AI invocation, then finalize actual provider-reported usage or release the
reservation on a no-call/failure path.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from typing import NamedTuple
from uuid import uuid4

from services.api.persistence import Store


class BudgetError(ValueError):
    pass


class BudgetExceeded(BudgetError):
    pass


@dataclass(frozen=True)
class BudgetPolicy:
    budget_id: str
    tenant_id: str
    project_id: str
    max_invocations: int
    max_input_tokens: int
    max_output_tokens: int
    max_cost_microusd: int | None


@dataclass(frozen=True)
class Reservation:
    reservation_id: str
    invocation_id: str
    budget_id: str
    tenant_id: str
    project_id: str
    reserved_input_tokens: int
    reserved_output_tokens: int
    reserved_cost_microusd: int | None
    status: str


@dataclass(frozen=True)
class UsageRecord:
    usage_id: str
    invocation_id: str
    reservation_id: str
    budget_id: str
    tenant_id: str
    project_id: str
    provider_ref: str
    model_ref: str
    input_tokens: int
    output_tokens: int
    cost_microusd: int | None
    outcome: str


class Totals(NamedTuple):
    invocations: int
    input_tokens: int
    output_tokens: int
    cost_microusd: int | None


@dataclass(frozen=True)
class RatioMetric:
    name: str
    numerator: int
    denominator: int
    denominator_name: str
    value: float | None


@dataclass(frozen=True)
class UsageKpis:
    invocation_rate_among_ai_eligible_steps: RatioMetric
    ai_share_of_all_workflow_steps: RatioMetric
    success_rate_among_ai_invocations: RatioMetric


def _ratio(name: str, numerator: int, denominator: int, denominator_name: str) -> RatioMetric:
    return RatioMetric(
        name=name,
        numerator=numerator,
        denominator=denominator,
        denominator_name=denominator_name,
        value=None if denominator == 0 else numerator / denominator,
    )


def compute_usage_kpis(
    *,
    total_workflow_steps: int,
    ai_eligible_steps: int,
    ai_invocations: int,
    successful_ai_invocations: int,
) -> UsageKpis:
    values = (total_workflow_steps, ai_eligible_steps, ai_invocations, successful_ai_invocations)
    if any(value < 0 for value in values):
        raise BudgetError("KPI counts cannot be negative")
    if ai_eligible_steps > total_workflow_steps:
        raise BudgetError("ai_eligible_steps cannot exceed total_workflow_steps")
    if ai_invocations > ai_eligible_steps:
        raise BudgetError("ai_invocations cannot exceed ai_eligible_steps")
    if successful_ai_invocations > ai_invocations:
        raise BudgetError("successful_ai_invocations cannot exceed ai_invocations")
    return UsageKpis(
        invocation_rate_among_ai_eligible_steps=_ratio(
            "invocation_rate_among_ai_eligible_steps",
            ai_invocations,
            ai_eligible_steps,
            "ai_eligible_steps",
        ),
        ai_share_of_all_workflow_steps=_ratio(
            "ai_share_of_all_workflow_steps",
            ai_invocations,
            total_workflow_steps,
            "total_workflow_steps",
        ),
        success_rate_among_ai_invocations=_ratio(
            "success_rate_among_ai_invocations",
            successful_ai_invocations,
            ai_invocations,
            "ai_invocations",
        ),
    )


class AiBudgetLedger:
    def __init__(self, store: Store) -> None:
        self.store = store

    def create_policy(
        self,
        tenant_id: str,
        project_id: str,
        *,
        budget_id: str,
        max_invocations: int,
        max_input_tokens: int,
        max_output_tokens: int,
        max_cost_microusd: int | None,
    ) -> BudgetPolicy:
        if self.store.get_project(tenant_id, project_id) is None:
            raise LookupError("project not visible in tenant scope")
        if not budget_id:
            raise BudgetError("budget_id is required")
        if min(max_invocations, max_input_tokens, max_output_tokens) < 0:
            raise BudgetError("budget caps cannot be negative")
        if max_cost_microusd is not None and max_cost_microusd < 0:
            raise BudgetError("cost cap cannot be negative")
        policy = BudgetPolicy(
            budget_id,
            tenant_id,
            project_id,
            max_invocations,
            max_input_tokens,
            max_output_tokens,
            max_cost_microusd,
        )
        with self.store.transaction() as c:
            row = c.execute(
                "SELECT * FROM ai_budget_policies WHERE budget_id=?",
                (budget_id,),
            ).fetchone()
            if row:
                existing = _policy(row)
                if existing == policy:
                    return existing
                raise BudgetError("BUDGET_ID_IMMUTABLE")
            c.execute(
                "INSERT INTO ai_budget_policies("
                "budget_id,tenant_id,project_id,max_invocations,max_input_tokens,max_output_tokens,max_cost_microusd,created_at"
                ") VALUES (?,?,?,?,?,?,?,?)",
                (
                    budget_id,
                    tenant_id,
                    project_id,
                    max_invocations,
                    max_input_tokens,
                    max_output_tokens,
                    max_cost_microusd,
                    datetime.now(timezone.utc).isoformat(),
                ),
            )
        return policy

    def _policy_scoped(self, c, tenant_id: str, project_id: str, budget_id: str) -> BudgetPolicy:
        row = c.execute(
            "SELECT * FROM ai_budget_policies WHERE tenant_id=? AND project_id=? AND budget_id=?",
            (tenant_id, project_id, budget_id),
        ).fetchone()
        if not row:
            raise LookupError("budget not visible in tenant/project scope")
        return _policy(row)

    def totals(self, tenant_id: str, project_id: str, budget_id: str) -> Totals:
        with self.store._connect() as c:
            self._policy_scoped(c, tenant_id, project_id, budget_id)
            row = c.execute(
                "SELECT COUNT(*) AS invocations,"
                "COALESCE(SUM(input_tokens),0) AS input_tokens,"
                "COALESCE(SUM(output_tokens),0) AS output_tokens,"
                "SUM(cost_microusd) AS cost_microusd "
                "FROM ai_usage WHERE tenant_id=? AND project_id=? AND budget_id=?",
                (tenant_id, project_id, budget_id),
            ).fetchone()
        return Totals(
            int(row["invocations"]),
            int(row["input_tokens"]),
            int(row["output_tokens"]),
            None if row["cost_microusd"] is None else int(row["cost_microusd"]),
        )

    def reserve(
        self,
        tenant_id: str,
        project_id: str,
        budget_id: str,
        *,
        invocation_id: str,
        max_input_tokens: int,
        max_output_tokens: int,
        max_cost_microusd: int | None,
    ) -> Reservation:
        if not invocation_id:
            raise BudgetError("invocation_id is required")
        if min(max_input_tokens, max_output_tokens) < 0:
            raise BudgetError("reservation tokens cannot be negative")
        if max_cost_microusd is not None and max_cost_microusd < 0:
            raise BudgetError("reservation cost cannot be negative")

        reservation_id = f"aires_{uuid4().hex}"
        with self.store.transaction() as c:
            policy = self._policy_scoped(c, tenant_id, project_id, budget_id)
            existing = c.execute(
                "SELECT * FROM ai_reservations WHERE invocation_id=?",
                (invocation_id,),
            ).fetchone()
            if existing:
                reservation = _reservation(existing)
                if (
                    reservation.tenant_id == tenant_id
                    and reservation.project_id == project_id
                    and reservation.budget_id == budget_id
                    and reservation.reserved_input_tokens == max_input_tokens
                    and reservation.reserved_output_tokens == max_output_tokens
                    and reservation.reserved_cost_microusd == max_cost_microusd
                ):
                    return reservation
                raise BudgetError("INVOCATION_RESERVATION_CONFLICT")

            usage = c.execute(
                "SELECT COUNT(*) AS invocations,"
                "COALESCE(SUM(input_tokens),0) AS input_tokens,"
                "COALESCE(SUM(output_tokens),0) AS output_tokens,"
                "COALESCE(SUM(cost_microusd),0) AS cost_microusd "
                "FROM ai_usage WHERE tenant_id=? AND project_id=? AND budget_id=?",
                (tenant_id, project_id, budget_id),
            ).fetchone()
            open_res = c.execute(
                "SELECT COUNT(*) AS invocations,"
                "COALESCE(SUM(reserved_input_tokens),0) AS input_tokens,"
                "COALESCE(SUM(reserved_output_tokens),0) AS output_tokens,"
                "COALESCE(SUM(reserved_cost_microusd),0) AS cost_microusd "
                "FROM ai_reservations WHERE tenant_id=? AND project_id=? AND budget_id=? AND status='OPEN'",
                (tenant_id, project_id, budget_id),
            ).fetchone()

            next_invocations = int(usage["invocations"]) + int(open_res["invocations"]) + 1
            next_input = int(usage["input_tokens"]) + int(open_res["input_tokens"]) + max_input_tokens
            next_output = int(usage["output_tokens"]) + int(open_res["output_tokens"]) + max_output_tokens
            if next_invocations > policy.max_invocations:
                raise BudgetExceeded("AI_INVOCATION_CAP_EXCEEDED")
            if next_input > policy.max_input_tokens:
                raise BudgetExceeded("AI_INPUT_TOKEN_CAP_EXCEEDED")
            if next_output > policy.max_output_tokens:
                raise BudgetExceeded("AI_OUTPUT_TOKEN_CAP_EXCEEDED")
            if policy.max_cost_microusd is not None:
                if max_cost_microusd is None:
                    raise BudgetExceeded("AI_COST_RESERVATION_REQUIRED")
                next_cost = int(usage["cost_microusd"]) + int(open_res["cost_microusd"]) + max_cost_microusd
                if next_cost > policy.max_cost_microusd:
                    raise BudgetExceeded("AI_COST_CAP_EXCEEDED")

            c.execute(
                "INSERT INTO ai_reservations("
                "reservation_id,invocation_id,budget_id,tenant_id,project_id,reserved_input_tokens,"
                "reserved_output_tokens,reserved_cost_microusd,status,created_at"
                ") VALUES (?,?,?,?,?,?,?,?, 'OPEN', ?)",
                (
                    reservation_id,
                    invocation_id,
                    budget_id,
                    tenant_id,
                    project_id,
                    max_input_tokens,
                    max_output_tokens,
                    max_cost_microusd,
                    datetime.now(timezone.utc).isoformat(),
                ),
            )
            row = c.execute(
                "SELECT * FROM ai_reservations WHERE reservation_id=?",
                (reservation_id,),
            ).fetchone()
        return _reservation(row)

    def finalize(
        self,
        tenant_id: str,
        project_id: str,
        reservation_id: str,
        *,
        provider_ref: str,
        model_ref: str,
        input_tokens: int,
        output_tokens: int,
        cost_microusd: int | None,
        outcome: str,
    ) -> UsageRecord:
        if not provider_ref or not model_ref or not outcome:
            raise BudgetError("provider_ref/model_ref/outcome are required")
        if min(input_tokens, output_tokens) < 0:
            raise BudgetError("actual token counts cannot be negative")
        with self.store.transaction() as c:
            row = c.execute(
                "SELECT * FROM ai_reservations WHERE tenant_id=? AND project_id=? AND reservation_id=?",
                (tenant_id, project_id, reservation_id),
            ).fetchone()
            if not row:
                raise LookupError("reservation not visible in tenant/project scope")
            reservation = _reservation(row)
            existing_usage = c.execute(
                "SELECT * FROM ai_usage WHERE reservation_id=?",
                (reservation_id,),
            ).fetchone()
            if existing_usage:
                return _usage(existing_usage)
            if reservation.status != "OPEN":
                raise BudgetError("RESERVATION_NOT_OPEN")
            if input_tokens > reservation.reserved_input_tokens:
                raise BudgetError("ACTUAL_INPUT_EXCEEDS_RESERVATION")
            if output_tokens > reservation.reserved_output_tokens:
                raise BudgetError("ACTUAL_OUTPUT_EXCEEDS_RESERVATION")
            policy = self._policy_scoped(c, tenant_id, project_id, reservation.budget_id)
            if policy.max_cost_microusd is not None and cost_microusd is None:
                raise BudgetError("COST_UNKNOWN_UNDER_HARD_CAP")
            if reservation.reserved_cost_microusd is not None:
                if cost_microusd is None or cost_microusd > reservation.reserved_cost_microusd:
                    raise BudgetError("ACTUAL_COST_EXCEEDS_RESERVATION")
            usage_id = f"aiuse_{uuid4().hex}"
            c.execute(
                "INSERT INTO ai_usage("
                "usage_id,invocation_id,reservation_id,budget_id,tenant_id,project_id,provider_ref,model_ref,"
                "input_tokens,output_tokens,cost_microusd,outcome,created_at"
                ") VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (
                    usage_id,
                    reservation.invocation_id,
                    reservation.reservation_id,
                    reservation.budget_id,
                    tenant_id,
                    project_id,
                    provider_ref,
                    model_ref,
                    input_tokens,
                    output_tokens,
                    cost_microusd,
                    outcome,
                    datetime.now(timezone.utc).isoformat(),
                ),
            )
            c.execute(
                "UPDATE ai_reservations SET status='FINALIZED' WHERE reservation_id=?",
                (reservation_id,),
            )
            result = c.execute("SELECT * FROM ai_usage WHERE usage_id=?", (usage_id,)).fetchone()
        return _usage(result)

    def release(self, tenant_id: str, project_id: str, reservation_id: str) -> Reservation:
        with self.store.transaction() as c:
            row = c.execute(
                "SELECT * FROM ai_reservations WHERE tenant_id=? AND project_id=? AND reservation_id=?",
                (tenant_id, project_id, reservation_id),
            ).fetchone()
            if not row:
                raise LookupError("reservation not visible in tenant/project scope")
            reservation = _reservation(row)
            if reservation.status == "FINALIZED":
                raise BudgetError("FINALIZED_RESERVATION_CANNOT_RELEASE")
            if reservation.status == "RELEASED":
                return reservation
            c.execute(
                "UPDATE ai_reservations SET status='RELEASED' WHERE reservation_id=?",
                (reservation_id,),
            )
            row = c.execute(
                "SELECT * FROM ai_reservations WHERE reservation_id=?",
                (reservation_id,),
            ).fetchone()
        return _reservation(row)


def _policy(row) -> BudgetPolicy:
    return BudgetPolicy(
        budget_id=row["budget_id"],
        tenant_id=row["tenant_id"],
        project_id=row["project_id"],
        max_invocations=int(row["max_invocations"]),
        max_input_tokens=int(row["max_input_tokens"]),
        max_output_tokens=int(row["max_output_tokens"]),
        max_cost_microusd=None if row["max_cost_microusd"] is None else int(row["max_cost_microusd"]),
    )


def _reservation(row) -> Reservation:
    return Reservation(
        reservation_id=row["reservation_id"],
        invocation_id=row["invocation_id"],
        budget_id=row["budget_id"],
        tenant_id=row["tenant_id"],
        project_id=row["project_id"],
        reserved_input_tokens=int(row["reserved_input_tokens"]),
        reserved_output_tokens=int(row["reserved_output_tokens"]),
        reserved_cost_microusd=None if row["reserved_cost_microusd"] is None else int(row["reserved_cost_microusd"]),
        status=row["status"],
    )


def _usage(row) -> UsageRecord:
    return UsageRecord(
        usage_id=row["usage_id"],
        invocation_id=row["invocation_id"],
        reservation_id=row["reservation_id"],
        budget_id=row["budget_id"],
        tenant_id=row["tenant_id"],
        project_id=row["project_id"],
        provider_ref=row["provider_ref"],
        model_ref=row["model_ref"],
        input_tokens=int(row["input_tokens"]),
        output_tokens=int(row["output_tokens"]),
        cost_microusd=None if row["cost_microusd"] is None else int(row["cost_microusd"]),
        outcome=row["outcome"],
    )
