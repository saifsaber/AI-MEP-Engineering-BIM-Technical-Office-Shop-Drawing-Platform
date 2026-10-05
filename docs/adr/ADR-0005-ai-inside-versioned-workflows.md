# ADR-0005 — AI as a bounded tool inside versioned workflows (A/B/C/D)

- **Status:** Proposed
- **Plan refs:** pp.12, 62–72, 111, 117

## Decision
Product runtime = versioned, executable workflows (state machines/DAGs) that call a connected model API only at
bounded steps through a provider-neutral **AI Gateway**: versioned prompts, structured output schema, per-project
budgets and caps, timeouts, bounded retries, circuit breaker, redaction, tenant-aware retrieval, usage tracking.

Each atomic step has a primary execution class:
- **A** fully deterministic (voltage drop, ampacity, DB writes, known naming/schedules/sheets). No AI.
- **B** rules first, bounded AI fallback with a recorded reason (layer/room/family mapping).
- **C** AI proposes; deterministic schema/rule/domain/permission validation (device/DB placement, routes, clash alternatives).
- **D** human/engineering approval (unverified code interpretation, major deviation, unresolved safety issue).

Apply path: LLM output → schema validation → authorization → engineering checks → diff preview → apply per policy →
new revision. No SQL, formula or shell generated directly into tool arguments. Execution class never confers
publishing authority.

Build-time agents (Codex, Claude and others) write code; the finished product runs without a coding chat staying open.
If the AI provider is down, reading projects, editing confirmed inputs, deterministic calculations and authorised
exports keep working; only AI-dependent steps pause, with Resume or manual input. Missing results are never filled
with invented values. Model names are never hard-coded into calculation logic.

## Consequences
Recorder traces store structured facts and references, not hidden chain-of-thought. AI-to-rule promotion is never
automatic (plan p.70). The cost KPIs use disjoint denominators (plan p.72).
