# T-003 AI cost/token governance reuse-first research

Research date: 2026-10-05.

## GitHub references checked

- `BerriAI/litellm` — core outside `enterprise/` is MIT; useful gateway/budget reference.
- `openlit/openlit` — Apache-2.0; useful observability/reference implementation.
- `Helicone/helicone` — Apache-2.0; useful gateway/usage-observability reference.

## Decision

Do not add one of these runtimes yet. D-05 (provider, region and monthly budget) is still pending, and this project's
hard cap must be enforceable **before** an external model call regardless of the selected gateway.

The platform therefore owns a small provider-neutral transactional ledger:
1. immutable project budget policy;
2. caller-stable invocation ID;
3. worst-case reservation before a call;
4. finalized actual provider-reported input/output tokens and cost;
5. release when no call occurs;
6. open reservations count against the cap to prevent concurrent overspend;
7. cost-under-hard-cap cannot be finalized as unknown;
8. KPI ratios carry explicit denominator names so different denominators are never silently mixed.

A later AI Gateway may use LiteLLM/OpenLIT/Helicone or another provider-neutral component, but it must integrate through these budget/usage semantics.
No provider/model name or price table belongs in deterministic engineering calculation code.
