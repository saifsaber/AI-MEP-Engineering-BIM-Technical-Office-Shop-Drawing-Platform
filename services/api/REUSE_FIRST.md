# T-003 API reuse-first research

Research date: 2026-10-05. This note records why the speculative local API uses the selected patterns; it does not claim
that dependencies were installed or production hosting was decided.

## Upstream libraries

| Package | Version reviewed | Licence | Role |
|---|---:|---|---|
| FastAPI | 0.142.2 | MIT | typed local HTTP boundary |
| Uvicorn | 0.54.0 | BSD-3-Clause | local ASGI server |
| python-multipart | 0.0.32 | Apache-2.0 | multipart source upload parsing |
| HTTPX | 0.28.1 | BSD-3-Clause | API contract tests only |

Versions are pinned in `services/api/requirements-api.lock`. They are not installed by this speculative branch.

## GitHub skill sweep

`ankurparanjpe/backend-architect` (MIT) was reviewed as a high-quality architecture/reference skill set.
Relevant rules adopted:
- blocking sqlite3 work stays in sync FastAPI routes rather than blocking `async def`;
- durable/retryable engineering jobs are not implemented as FastAPI `BackgroundTasks`;
- request/response schemas are explicit;
- tenant/project access is checked before reads/writes and a cross-tenant resource is returned as not-found;
- CORS uses an explicit configurable allow-list rather than wildcard + credentials;
- upload boundary has an explicit size limit;
- non-idempotent/retryable POST work requires a caller-stable idempotency key.

The skill was **not vendored into `.claude/skills` here** because that path belongs to the security/skills governance task.
A later T-011-style security review may vendor it separately after full provenance/frontmatter/script vetting.

## Production deferrals

The SQLite Store proves semantics only. ADR-0002 still points toward SQLAlchemy/PostgreSQL for the approved production stack.
No cloud provider, DB region, auth provider, rate-limiting gateway or production secret mechanism is selected while D-03 remains open.
