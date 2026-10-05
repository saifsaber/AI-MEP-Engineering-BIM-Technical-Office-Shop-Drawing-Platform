# Speculative T-003 handoff — durable platform core

Status: **speculative implementation only**. T-003 remains `planned` until T-002 is independently verified.

## Implemented
- `services/api/persistence.py`: standard-library SQLite persistence kernel proving the T-003 invariants without choosing production hosting.
- `tests/integration/test_platform_core.py`: seven dependency-free integration tests.

## Demonstrated behavior
1. Project persists across Store/process re-open.
2. Exact project IDs are still invisible cross-tenant.
3. Project creation and ProjectCreated.v1 outbox event commit atomically.
4. Job idempotency reuses the existing durable job record.
5. A live lease blocks a second worker; an expired lease can be reconciled/reclaimed.
6. Cancel is idempotent and clears the lease.
7. Revision creation is tenant-scoped and revisions after #1 require a parent.

## Test evidence
Local scratch run:

```
PYTHONPATH=. python3 -m unittest tests.integration.test_platform_core -v
```

Result: **7 tests passed**.

## Why SQLite here
This is a semantic spike only. It avoids prematurely selecting production hosting while D-03 is pending.
ADR-0002 still proposes PostgreSQL + SQLAlchemy/Alembic for the real platform. A future T-003 worker may port this
storage kernel while preserving the proven isolation/idempotency/lease/outbox semantics.

## Deliberate limitations
- No HTTP/FastAPI endpoints yet.
- No real authentication/OIDC.
- No production PostgreSQL or object storage.
- No customer files.
- No T-003 task status/lease/checkpoint/delta was advanced.
- These rows are not yet validated directly through the final T-002 contract models; integration waits for T-002 verification.

## Next after T-002 verifies
Create the real T-003 lease, review/adopt this spike, bind persistence inputs/outputs to the verified contracts, then add the narrow API surface
and security tests from `reports/preflight/T003_PLATFORM_PACKET.md`. Production hosting remains gated by D-03.
