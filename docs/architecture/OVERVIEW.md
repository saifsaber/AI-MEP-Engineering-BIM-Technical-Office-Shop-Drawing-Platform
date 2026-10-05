# Architecture overview (plan pp.18–29)

Status: **proposed** baseline for M0. Contracts become binding through T-002 and the ADRs in [docs/adr](../adr/README.md).

**Typed contracts (T-002):** the Pydantic models in `packages/contracts/src/mep_contracts/` are the authoring source;
the published, versioned contract is [schemas/contracts/v1](../../schemas/contracts/v1/Check.schema.json) (21 JSON
Schemas with their cross-field rules, checked for drift and breaking changes in CI). Decisions and the unit policy:
[ADR-0007](../adr/ADR-0007-contracts-and-units.md).

## Layers

```
Product UI: Design · BIM/Technical Office · Shop · Authority · As-Built
  ↓ authorized commands / stage context / immutable baseline
Platform API · Identity/Entitlements · Project/Revision Services
  ↓ executable DAG / conditions / approvals / retries
Versioned Workflow Engine + Recorder + Decision Ledger
  ↓ A deterministic · B rules/fallback · C propose/validate · D approve
Engineering / Rules   ·   CAD / Revit / Coordination   ·   AI Gateway
  ↕ same object identity / design intent / geometry / calculation dependencies
Digital Building Model · Code Baseline · Authority/Template Baseline
  ↓ validated snapshot → schedules / shop / sheets / two QA gates
Issue Manifest · Deliverables · Revision / Construction / As-Built
```

- Modular monolith with clear service contracts, plus isolated workers for native/geometry/simulation work.
- PostgreSQL for relationships and versions; object storage for files and large geometry; append-only audit/trace.
- Engines never write directly to a source model. Authority Template Engine reads semantic engineering data; Code
  Engine decides verified checks; Revit Engine executes authorised commands; AI only proposes intent; Coordination
  never changes intent or penetrations except through an approved change set in the same dependency graph.
- Production execution never depends on a coding agent or raw chat memory. Extra physical service isolation is
  decided by measured load and trust boundaries, not by the number of module names.

## Canonical data model (plan pp.24–26)

| Group | Core entities | Invariants |
|---|---|---|
| Identity | Tenant, User, Membership, Project | Every query carries tenant/project; never trust a client-supplied ID |
| Input | SourceFile(hash, format, version), ImportRun, SourceRef | Originals immutable; element/page/entity reference and transform stored |
| Building | Building, Level, Space, Boundary, Opening, Zone | SI internally; source units and transform per source; geometry version |
| Electrical | Device, Load, Circuit, Panel, Feeder, Source, Route | Stable IDs; connectivity graph; no circuit without a panel or explicit cancellation |
| Rules | ProjectProfile, RulePack, Rule, CatalogItem | Version, source, approval, effective dates, hash; no retroactive edits |
| Decisions | Assumption, RFI, Constraint, Override, Approval | Owner/reason/evidence/scope/status; expiry when input changes |
| Calculation | CalculationRun, Result, Check, DependencyEdge | Inputs+method+units+versions+status; missing ≠ zero |
| Delivery | Revision, Sheet, ExportRun, Artifact, IssuePackage | All outputs of an issue point to one revision and one manifest |
| Operations | Job, Attempt, Event, Usage, AuditEntry | Idempotency key; actor/time/correlation ID; redacted logs |

Extended (p.25): `EngineeringObject` with DesignIntent/BIMRealization/ShopInstallation/AsBuiltObservation facets
and split/merge lineage; `ProjectContext`; `BaselineSet` (CodeSnapshot + AuthorityProfile + TemplateSet + BIMStandard
+ WorkflowVersion); `BIMBinding` (model ID is not a master business ID); `ChangeSet/ImpactGraph`; `Trace/Decision`
(append-only, evidence ≠ hidden reasoning); `Submission/Issue` (ready ≠ submitted ≠ authority-approved);
`RuleCandidate/KB` (never auto-promoted).

Quantities use `Quantity(value, unit, basis)`: distinguish W/VA/var, phase-to-neutral vs line-to-line voltage, and
cable route length vs conductor loop length. Units convert at input/output boundaries; ambiguous values are rejected.
Native identifiers (DWG handles, Revit ElementId/UniqueId) live in mapping tables with file identity and revision.
Writes use `expected_revision` with optimistic concurrency: a changed base returns a merge/conflict, never an overwrite.

```text
EngineeringObject {
  objectId, projectId, revision, category, lifecycleState,
  design: {typeCode, loadW, cctK, ugrRequirementRef},
  bim:    {familyVersionId, typeId, hostObjectId, connectorRefs, emergency, circuitId, controlGroupId},
  shop:   {positionXYZ, coordinateSystemId, elevation, routeRefs, tagRef, dimensionRefs, installationData},
  relations, provenance, ruleBaselineId, approvalRefs, nativeBindings[], supersedes[], validFrom
}
```

Special cases: a family swap for the same function keeps identity and triggers a new revision with connector/host/
dimension checks; splitting a device creates two new identities with `derivedFrom`; deletion is a tombstone with a
reason; an uncertain post-import match goes to a reconciliation list and is never merged on similarity alone.

## API contracts (plan pp.27–28)

Engines take an explicit snapshot and pinned configuration and return a typed result or typed error. They never open
a chat to look for missing units and never write to the production database.

```json
{"schema_version": "1.0", "project_id": "project-demo", "revision_id": "rev-0007",
 "input_snapshot_hash": "sha256:...", "engine": {"id": "electrical.radial", "version": "0.1.0"},
 "rule_pack": {"id": "DEMO_NON_REGULATORY", "version": "1"}, "mode": "draft",
 "entities": ["circuit-001"], "options": {"respect_locks": true}}
```

Minimum endpoints: `POST /projects`, `POST /projects/{id}/imports`, `POST /revisions/{id}/design-runs`,
`GET /jobs/{id}`, `POST /jobs/{id}/cancel`, `POST /revisions/{id}/change-sets`, `POST /revisions/{id}/approvals`,
`POST /revisions/{id}/exports`. Extended: baseline sets, BIM command-set validate/apply, revision compare, impacts,
coordination issues, submission-package validation, workflow traces, rule-candidate review; plus jurisdiction
resolve, code baselines (create/approve), compliance evaluate, submissions prepare/authorize/dispatch (p.55).

Long operations return `202 + job_id` with SSE or polling. Writes use `Idempotency-Key`. `409` for an
expected-revision conflict, `422` for invalid input, `403` for permissions; an engineering rejection is distinct from
a technical crash. A shared contracts package generates frontend types. Evolution is additive first; breaking changes
need a new version, a migration and consumer contract tests.

Events are typed (e.g. `RouteGeometryChanged.v1` with base/new revision, stage, geometry ref, length Quantity,
baseline set, workflow version, cause, actor and correlation ID). Consumers are idempotent; projections can be rebuilt.
An event is not permission for automatic edits.

## Unified Check envelope (plan p.29)

See [ADR-0004](../adr/ADR-0004-unified-check-envelope.md).

## Technology baseline (plan p.19, proposed)

See [ADR-0002](../adr/ADR-0002-technology-baseline.md). These are proposed technology names, **not** install
instructions. M0 checks existing tools, official docs, versions and licences, and pins exact versions in lockfiles.
