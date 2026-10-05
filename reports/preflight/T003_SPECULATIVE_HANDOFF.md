# Speculative T-003 handoff — durable platform core

Status: **speculative implementation only**. T-003 remains `planned` until T-002 is independently verified.

## Implemented
- `services/api/persistence.py`: standard-library SQLite persistence kernel proving the T-003 invariants without choosing production hosting.
- `services/api/app.py`: real local FastAPI candidate with tenant-scoped project/revision/jobs/import endpoints.
- `services/api/config.py`, `schemas.py`, `dependencies.py`: explicit config, HTTP schemas and tenant/store dependencies.
- `services/api/requirements-api.lock`: pinned vetted FastAPI/Uvicorn/python-multipart/HTTPX versions.
- `services/api/REUSE_FIRST.md`: GitHub/library/skill research and architecture decisions.
- `services/api/artifacts.py`: tenant/project-scoped artifact discovery with path containment, SHA-256 and byte-size verification before listing/download.
- `workers/workflow_engine.py` + `services/api/workflow_store.py`: versioned DAG validation, execution-class enforcement and append-only workflow/decision traces.
- `tests/integration/test_platform_core.py`: seven dependency-free persistence tests.
- `tests/integration/test_api_contract.py`: optional API contract tests once pinned dependencies are installed.

## Demonstrated behavior
1. Project persists across Store/process re-open.
2. Exact project IDs are still invisible cross-tenant.
3. Project creation and ProjectCreated.v1 outbox event commit atomically.
4. Job idempotency reuses the existing durable job record.
5. A live lease blocks a second worker; an expired lease can be reconciled/reclaimed.
6. Cancel is idempotent and clears the lease.
7. Revision creation is tenant-scoped and revisions after #1 require a parent.
8. Project creation through the API atomically creates revision 1; stale revision writes return 409.
9. Source uploads require a stable idempotency key, explicit size cap and tenant scope.
10. Cross-tenant exact-ID reads remain 404 rather than leaking resource existence.
11. Draft artifacts are listed/downloaded only inside the scoped tenant/project and are hash-verified before exposure.
12. Workflow definitions reject cycles, missing tools/failure paths and Class-A AI bindings; workflow runs pin a version and decision facts are append-only.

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

## API dependency status
The API manifest is pinned but dependencies were not installed by this speculative authoring branch. The existing GitHub governance/contracts CI is green; API TestClient execution remains an explicit later evidence step.

## Deliberate limitations
- No real authentication/OIDC.
- No production PostgreSQL or object storage.
- No customer files.
- No T-003 task status/lease/checkpoint/delta was advanced.
- These rows are not yet validated directly through the final T-002 contract models; integration waits for T-002 verification.

## Next after T-002 verifies
Create the real T-003 lease, review/adopt this spike, bind persistence inputs/outputs to the verified contracts, install the vetted pinned API dependencies under G-07, run the API contract tests, and then port the storage layer to the approved production DB stack when D-03 allows it. Production hosting remains gated by D-03.
