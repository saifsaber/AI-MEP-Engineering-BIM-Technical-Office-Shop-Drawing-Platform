# ADR-0002 — Technology baseline

- **Status:** Proposed. Versions are pinned only after official docs and licences are checked and installs are approved.
- **Plan refs:** p.19, p.111

| Part | Default choice | Reason / switch criterion |
|---|---|---|
| Web | TypeScript + React + Vite; 2D viewer on Canvas/WebGL | Interactive app; no SSR needed initially. Keep geometry separate from React |
| API / domain | Python + FastAPI + Pydantic; SQLAlchemy/Alembic | Typed contracts close to engineering code; no cross imports between domain and UI |
| Storage | PostgreSQL; S3-compatible object storage | Transactions and versioned data separate from files |
| Jobs | PostgreSQL job ledger + outbox + workers | Lease/heartbeat/retry/cancel; never jobs in web-process memory |
| Long workflows | Temporal **only** if waiting/distribution complexity justifies it | ADR decision at M6; no orchestration rewrite without measured benefit |
| Geometry | Python geometry libraries + ezdxf (DXF only); IfcOpenShell; BIM contracts from M0 | ezdxf is not a DWG converter or CAD kernel; IFC is a separate capability |
| Native integration | C# adapters for AutoCAD/Revit; APS or local bridge | Host API boundary separate from domain; version matrix per release |
| Quality | pytest; frontend unit tests; Playwright E2E; schema checks | Independent numeric tests, import/export tests and UX tests |
| Delivery | Containers for services; Windows worker when needed | Local/staging/production separate; one pinned artifact with checksums |

**Rules:** never use `latest` in production images or adapter contracts. Use the smallest sufficient capability: no
Kubernetes, vector database or custom model training before a proven need. Libraries, runtime and licences need
Saif's approval under [PERMISSIONS.md](../../PERMISSIONS.md).
