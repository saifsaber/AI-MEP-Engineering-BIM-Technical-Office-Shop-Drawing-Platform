# T-003 preflight packet — Platform foundation

Status: **preflight only; do not mark T-003 started until T-002 is verified.**

## Goal
Deliver the smallest persistent local platform slice that proves tenant isolation, project/revision persistence, durable jobs,
idempotency and restart safety using the published T-002 contracts.

## Context to load
- MASTER §1–3
- AGENTS / PERMISSIONS / security/task-summary
- ADR-0002, ADR-0003, ADR-0007
- schemas/contracts/v1: Project, Revision, Job, TraceRecord, DomainEvent, Artifact
- packages/contracts source for the same models
- T-003 task + this packet

## Proposed internal modules
```
services/api/
  app.py
  config.py
  db.py
  errors.py
  modules/
    projects/
    revisions/
    jobs/
    traces/
  repositories/
  uow.py
db/migrations/
workers/
tests/integration/
```

The exact filenames may change during implementation; the module boundaries may not.

## Persistence invariants
1. Every persisted project-scoped row carries `tenant_id` and `project_id` where applicable.
2. Repository methods require tenant context; no "get by id" method may omit it.
3. Project/revision identity uses contract IDs as business IDs; database surrogate IDs, if used, are not exposed as identity.
4. Revision write uses expected/current revision semantics; conflict returns a typed conflict, never last-write-wins.
5. Jobs are durable records. A web process restart cannot lose a queued/running job record.
6. Idempotency key is unique within a defined tenant/project/job-kind scope.
7. Worker claim is a lease with owner + expiry; expired lease permits reconciliation/reclaim, not blind duplicate execution.
8. Domain event/outbox write is in the same DB transaction as the state change that caused it.
9. Trace records are structured facts/evidence references only; never hidden reasoning or raw prompts containing secrets/files.

## First API surface
Keep the first slice narrow:
- `POST /projects`
- `GET /projects/{project_id}`
- `POST /projects/{project_id}/revisions`
- `GET /projects/{project_id}/revisions/{revision_id}`
- `POST /jobs` (internal/test-facing initially is acceptable)
- `GET /jobs/{job_id}`
- `POST /jobs/{job_id}/cancel`

Do not add uploads, auth provider integration or production deployment in the first commit.

## Error semantics
- 403: authenticated actor lacks tenant/project access
- 404: resource not visible in the scoped tenant/project (do not leak cross-tenant existence)
- 409: expected revision / idempotency conflict
- 422: schema/contract validation
- 503 or typed job failure: infrastructure/runtime failure, distinct from engineering rejection

## Suggested commit sequence
1. **T003-A domain persistence shell** — DB session/UoW + Project/Revision tables/repositories + restart integration test.
2. **T003-B tenant isolation** — scoped repositories + guessed-ID negative tests.
3. **T003-C job ledger** — Job persistence, unique idempotency, leases, cancel state.
4. **T003-D worker claim/retry** — deterministic claim/reconcile behavior and duplicate prevention tests.
5. **T003-E outbox/trace skeleton** — atomic outbox + structured trace/event persistence.
6. Handoff + independent security review.

## Required tests
- create project, restart app/process, read same project;
- tenant B cannot read/update tenant A project even with exact IDs;
- second identical idempotency request returns/reuses the same job rather than creating a second execution;
- two workers cannot hold the same live lease;
- expired lease can be reclaimed only through the reconciliation path;
- cancel is idempotent;
- state change + outbox commit together; forced transaction rollback leaves neither;
- malformed contract input fails before persistence.

## Explicitly deferred
- real login/OIDC provider;
- cloud region, production object storage, secrets, deployment (D-03);
- Temporal;
- customer files;
- engineering calculations.
