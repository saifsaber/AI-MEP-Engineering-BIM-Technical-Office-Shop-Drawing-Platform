# CONTEXT_INDEX — what each role loads (plan p.90)

Load on demand; never give every agent a copy of the whole repository. Each entry lists the entry point, spec,
schemas/contracts, implementation paths, tests and ADRs. **Always** add [MASTER.md](MASTER.md) (summary sections 1–3),
your task's slice of [PROJECT_STATE.json](PROJECT_STATE.json), [CURRENT_FOCUS.md](CURRENT_FOCUS.md) and
[security/task-summary.md](security/task-summary.md). Record why if you need more.

Paths in `code` do not exist yet and are created by the owning task. Linked files exist now.
Plan pages refer to [the source PDF](docs/source-plan/AI-MEP-Platform-Master-Plan-AR-v2.pdf).

**Default exclusions:** do not load `docs/source-plan/*.pdf` (orchestrator only), unrelated discipline specs, or
DevOps/plumbing/whole-BIM sources unless the task needs them.

| Role | Entry / spec | Schemas & contracts | Implementation & tests | ADRs / plan pages |
|---|---|---|---|---|
| Project Orchestrator | [ROADMAP.md](ROADMAP.md), [TASK_PROTOCOL.md](TASK_PROTOCOL.md), [requirements/COVERAGE.md](requirements/COVERAGE.md) | [task schema](schemas/core/task.schema.json), [state schema](schemas/core/project_state.schema.json) | [tasks/](tasks/), [scripts/repo_check.py](scripts/repo_check.py) | [ADR-0001](docs/adr/ADR-0001-source-plan-and-repository-governance.md); pp.73–98 |
| Software Architect | [OVERVIEW.md](docs/architecture/OVERVIEW.md), [MODULES.md](docs/architecture/MODULES.md) | [schemas/core/](schemas/core/project_state.schema.json), [schemas/contracts/v1](schemas/contracts/v1/EngineeringObject.schema.json) | [packages/contracts](packages/contracts/pyproject.toml) (models, tests, `tools/mutation_check.py`) | ADR-0002..0005, [ADR-0007](docs/adr/ADR-0007-contracts-and-units.md); pp.18–29 |
| Product / UX | [MASTER.md](MASTER.md) §1, `docs/product` | API contracts (T-002) | `docs/ux`, `design` | pp.13–17 |
| Backend Platform | [OVERVIEW.md](docs/architecture/OVERVIEW.md) (API) | `schemas/core`, job/storage contracts | `services/api`, `db/migrations`, `workers` | [ADR-0003](docs/adr/ADR-0003-modular-monolith-with-isolated-workers.md); pp.24–28, 67 |
| Frontend | screen spec (p.15–16) | generated contract types | `apps/web`, `tests/ui` | pp.14–16 |
| CAD / DWG Engine | p.31 strategy | CAD command schema | `engines/cad`, `adapters/dwg`, `tests/cad` | D-04; pp.30–31, 33 |
| Geometry / Building | p.30 pipeline | `schemas/building` | `engines/geometry`, `domain/building` | pp.24, 30 |
| BIM / Revit Engine | pp.35–37 | [BimCommand](schemas/contracts/v1/BimCommand.schema.json), [BimCommandResult](schemas/contracts/v1/BimCommandResult.schema.json) | `engines/bim`, `adapters/revit`, `tests/revit` | pp.32–37 |
| Revit Family / Content | p.38 | `schemas/families` | `domain/content`, `content/manifests` | p.38 |
| Electrical Design Lead | pp.56–59 | electrical schemas | `specs/electrical/integration` | pp.39, 56–59 |
| Lighting | p.56 | `schemas/building`, `schemas/lighting` | `engines/design/lighting`, `tests/lighting` | p.56 |
| Power | p.56 | equipment contracts | `engines/design/power`, `tests/power` | p.56 |
| Distribution | p.57 | network schema | `engines/design/distribution` | p.57 |
| Calculation Engine | p.57–58 (CALC-DEMO-001) | [Quantity](schemas/contracts/v1/Quantity.schema.json), [EngineRequest](schemas/contracts/v1/EngineRequest.schema.json)/[EngineResult](schemas/contracts/v1/EngineResult.schema.json) | `engines/calculations`, `tests/calculations` | [ADR-0004](docs/adr/ADR-0004-unified-check-envelope.md); pp.57–58 |
| Earthing / LPS | p.57 | — | `engines/design/earthing-lps` | p.57, 59 |
| Fire Alarm | p.59 | — | `engines/design/fire-alarm` | p.59 |
| ELV | p.59 | — | `engines/design/elv`, `tests/elv` | p.59 |
| Technical Office Lead | p.40 | ShopPackage contract | `specs/technical-office`, `workflows/technical-office` | pp.39–41 |
| Routing | p.40, 57 | routing schema | `engines/routing`, `tests/routing` | pp.39–40 |
| Coordination / Clash | p.41 | CoordinationIssue contract | `engines/coordination` | p.41 |
| Shop Drawing | p.40 | view schema | `engines/shop` | pp.40, 61 |
| Sheet / Documentation | p.61 | sheet schema | `engines/sheets`, `engines/annotation`, `tests/sheets` | p.61 |
| BOQ / Schedule | p.25, 61 | quantity basis | `engines/quantities`, `tests/quantities` | pp.25, 61 |
| Codes / Jurisdiction | pp.45–51 | RuleDefinition, CodeBaseline | `rules`, `jurisdictions`, `engines/rules` | [ADR-0004](docs/adr/ADR-0004-unified-check-envelope.md); D-01 |
| Authority Submission | pp.52–55 | AuthorityProfile, TemplateManifest | `authorities`, `templates/submissions`, `engines/templates` | pp.52–55 |
| QA/QC | p.29, 54 | [Check envelope](schemas/contracts/v1/Check.schema.json) | `engines/qa`, `reports/qaqc` | [ADR-0004](docs/adr/ADR-0004-unified-check-envelope.md) |
| Independent Review | the task handoff + diff | contracts touched | `reports/reviews` | pp.87, 93 |
| Test / Eval | [requirements/COVERAGE.md](requirements/COVERAGE.md), pp.99–102 | golden provenance | `tests/integration`, `golden`, `evals` | pp.99–102 |
| DevOps / Release | p.104 | release manifest | `infra`, `.github/workflows`, `scripts/release` | pp.104, 107 |
| Security | [security/task-summary.md](security/task-summary.md), p.103 | permission contracts | `security`, `tests/security` | p.103 |
| Documentation / Knowledge | this file, [CHANGELOG.md](CHANGELOG.md) | KnowledgeEntry schema (p.71) | `knowledge`, `docs/knowledge` | pp.71, 74 |

Role cards: [docs/roles/ROLE_REGISTRY.md](docs/roles/ROLE_REGISTRY.md). Agent skills: [.claude/skills/README.md](.claude/skills/README.md)
(active), [docs/skills/SKILLS_CATALOG.md](docs/skills/SKILLS_CATALOG.md) (all vetted sources). Every role follows the
reuse-first method in [AGENTS.md](AGENTS.md#reuse-first-working-method-owners-standing-rule). Build-efficiency metrics to watch: context
size per task, file re-reads, and tasks redone because context was missing. Saving tokens never justifies dropping an
engineering reference or a required test.
