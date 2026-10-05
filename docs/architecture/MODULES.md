# Core module registry — 36 modules (plan pp.20–23)

Paths are **proposed ownership boundaries** to be fixed in ADRs and [CONTEXT_INDEX.md](../../CONTEXT_INDEX.md), not
necessarily separate services. Start as a modular monolith with isolated workers ([ADR-0003](../adr/ADR-0003-modular-monolith-with-isolated-workers.md)).
Every output carries `project / tenant / revision / baseline`. No module applies an approval or writes a native model
outside the command pipeline. Tests and shared contracts are owned by the integrator or an explicitly delegated task owner.

None of these modules is implemented yet. Status lives in [PROJECT_STATE.json](../../PROJECT_STATE.json).

| # | Module | Proposed path | Contract / output |
|---|---|---|---|
| 01 | Product Platform | `apps/web` + platform | Workspace shell, settings, accessibility, feature entitlements |
| 02 | Project Management | `domain/projects` | Project context, stages, members, baselines |
| 03 | User / Permissions / Security | `services/auth` | Identity, RBAC, tenant boundary, secret policy |
| 04 | File & Version Management | `domain/files` | Immutable sources, manifests, refs, checksums |
| 05 | Input Intelligence | `engines/input` | Typed extracted facts, evidence, ambiguity |
| 06 | CAD Engine | `engines/cad` + `adapters/dwg` | Validated CAD commands, readback, loss reports |
| 07 | BIM / Revit Engine | `engines/bim` + `adapters/revit` | Intent → command → native execution → reconciliation |
| 08 | Building Understanding / Digital Building Model | `domain/building` | Spaces, geometry, transforms, connectors, object lifecycle |
| 09 | Engineering Design Engine | `engines/design` | Constraints, alternatives, design intent, change sets |
| 10 | Deterministic Calculation Engine | `engines/calculations` | Typed methods, results, limits, provenance |
| 11 | Technical Office Engine | `engines/technical-office` | Constructability, work packages, installation approvals |
| 12 | Shop Drawing Engine | `engines/shop` | Stage-specific detailing, annotations, view requirements |
| 13 | Routing Engine | `engines/routing` | Route geometry, length, elevations, clearances |
| 14 | Coordination / Clash Engine | `engines/coordination` | Federation, clash groups, resolutions, opening requests |
| 15 | Revit Family & Content Management | `domain/content` | Family/type/host/connectors/parameters, library approval |
| 16 | Engineering Rules / Codes Engine | `engines/rules` | Verified requirements, applicability, checks, traceability |
| 17 | Jurisdiction Management | `jurisdictions` + `domain/context` | Country/local authority context, approved baseline |
| 18 | Authority / Utility Requirements Engine | `authorities` | Submission requirement profile, evidence, status |
| 19 | Submission Template Engine | `engines/templates` | Semantic mappings, versioned XLSX/PDF/DWF outputs |
| 20 | AI Agent System | `services/ai` | Scoped reasoning, proposals, validated tool requests |
| 21 | Workflow Engine | `workflows` + `services/workflow` | State, DAG, version, conditions, retry, approval |
| 22 | Workflow Recorder / Process Intelligence | `services/traces` | Structured action/outcome/correction/evidence traces |
| 23 | Engineering Decision Ledger | `domain/decisions` | Decision rationale, alternatives, authority, object links |
| 24 | Assumption / RFI / Confidence System | `domain/assurance` | Unknowns, owners, impact, verification flags |
| 25 | CAD/BIM Drawing & Annotation Engine | `engines/annotation` | Tags, dimensions, sections, detail references |
| 26 | QA/QC Engine | `engines/qa` | Separate engineering/model/shop/package check sets |
| 27 | Schedules / BOQ / Quantity Engine | `engines/quantities` | Versioned quantity bases, schedules, unit rules |
| 28 | Sheet Production Engine | `engines/sheets` | Viewports, templates, layout, print validation |
| 29 | Revision / Change Management | `domain/revisions` | Diff, impact, dependency invalidation, controlled apply |
| 30 | Deliverables / Publishing Engine | `services/publishing` | Manifest, package, readiness, transmittal, receipt |
| 31 | Testing / Engineering Evals | `tests` + `evals` | Independent benchmarks, holdout, release evidence |
| 32 | Observability / Monitoring | `services/telemetry` | Metrics, traces, alerts, health, cost visibility |
| 33 | Deployment / Infrastructure | `infra` | Environments, backup, native worker operations |
| 34 | Release Management | `releases` + `scripts` | Version matrix, migrations, go/no-go, rollback |
| 35 | Workflow Knowledge Base | `knowledge/workflows` | Reviewed scoped patterns, procedures, rule candidates |
| 36 | AI Cost / Token Governance | `services/usage` | Budgets, attribution, fallback rates, automation KPIs |
