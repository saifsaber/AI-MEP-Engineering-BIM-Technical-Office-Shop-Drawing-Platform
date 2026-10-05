# MASTER — AI MEP Engineering, BIM, Technical Office & Shop Drawing Platform

Owner: **Saif** · Plan version: **2.0 (5 Oct 2026)** · Source: [Master Plan PDF](docs/source-plan/AI-MEP-Platform-Master-Plan-AR-v2.pdf) ([record](docs/source-plan/SOURCE_PLAN.md))

This file is the entry point for every human or agent working on the repository. Read it first, then
[AGENTS.md](AGENTS.md) and [PERMISSIONS.md](PERMISSIONS.md), then [PROJECT_STATE.json](PROJECT_STATE.json) and
[CURRENT_FOCUS.md](CURRENT_FOCUS.md). Once the plan is in the repository, the linked requirements, ADRs and state
are the working authority; the PDF stays the immutable starting point (plan p.2).

## 1. What we are building (plan pp.9–10)

One professional software product covering the whole MEP work cycle: architectural input → interpretation →
design → calculations → BIM modeling → Technical Office → coordination → shop drawings → QA/QC → authority
submissions → schedules/BOQ → sheets → revisions → publishing → construction → As-Built.

- A **browser application** is the main workspace; **backend services** and **deterministic engines** run on
  one **canonical engineering model**.
- AutoCAD, Revit and Navisworks are **integrations** behind licensed capabilities, not the product itself.
  A local bridge is an optional runtime extension.
- **Two branches on one foundation**: *Design Engineering* and *Technical Office / BIM / Shop*. They share
  the same engineering objects and IDs. There are never separate design and shop truth stores, and BIM is never
  disconnected from calculations.
- Users: Designer, BIM Modeler, Technical Office Engineer, Coordinator, Quantity Surveyor, Reviewer, Approver,
  Submission Manager, Project Admin, Operator. Buying or unlocking a module never grants design approval rights.

The product is complete only when a user can perform a connected professional journey inside the declared
scope. Engines without an application, a UI with fake results, BIM separated from calculations, or design and
shop objects with duplicated identities are **not accepted**.

## 2. How to read requirements (plan p.2)

| Kind | Meaning |
|---|---|
| **Requirement** | Behaviour or output that must be implemented and tested. Tracked in [requirements/](requirements/COVERAGE.md). |
| **Default decision** | Recommended path the agent uses until a documented reason changes it (ADR). |
| **Gate** | A condition that prevents declaring a milestone complete. See [ROADMAP.md](ROADMAP.md). |
| **Owner decision** | Commercial choice, engineering approval or financial authorisation that agents never invent. See [OWNER_DECISIONS](docs/decisions/OWNER_DECISIONS.md). |

Numbers for performance, duration and budget in the plan are **planning targets, not measurements**. Vendor
documentation confirms integration capabilities exist, not that they work for every project or version.

## 3. Non-negotiable invariants (Master Build Prompt pp.109–118)

1. **No engines without a product.** A finished feature = usable screen + typed API + persistence + real engine
   logic + explicit failure states + automated tests + inspectable output. Mocks only in labelled test/demo contexts.
2. **Canonical object lifecycle.** Stable `objectId` from creation; design/BIM/shop/As-Built are *facets* of the
   same object with explicit split/merge/realization lineage. Native IDs (DWG handle, Revit UniqueId) are
   bindings, never global identity.
3. **SI quantities with explicit basis.** `Quantity(value, unit, basis)`; missing is never zero.
4. **One Check envelope** for every engine: `outcome` PASS/FAIL/NOT_EVALUATED/BLOCKED/NOT_APPLICABLE,
   `verification` VERIFIED/UNVERIFIED/REQUIRES_REVIEW, `freshness` CURRENT/STALE, `conflict`
   NONE/RESOLVED/UNRESOLVED. Unsupported checks are NOT_EVALUATED, never PASS. ([ADR-0004](docs/adr/ADR-0004-unified-check-envelope.md))
5. **Never invent engineering facts.** No invented code clauses, limits, clearances, mounting heights, cable rules,
   voltage-drop limits, utility data, manufacturer curves or field measurements. Unverified → `CODE_VERIFICATION_REQUIRED`.
6. **Jurisdiction context is mandatory** for professional work: pinned, immutable code/authority/template/BIM/workflow
   baselines. New code editions never silently update existing projects.
7. **AI proposes, deterministic code decides.** AI output passes schema validation → authorization → engineering
   checks → diff preview → apply. AI never approves its own result, alters rules or runs arbitrary shell/SQL.
   Steps are classified A/B/C/D. ([ADR-0005](docs/adr/ADR-0005-ai-inside-versioned-workflows.md))
8. **Native writes only through validated commands**: intent → typed command → dry run → transaction → readback →
   reconciliation. Viewer success is not authoring success.
9. **Changes propagate.** Geometry/route/input changes mark dependent calculations, schedules, sheets and approvals
   STALE until revalidated. Impact counts are computed from unique affected IDs.
10. **Two separate issue gates**: Engineering Compliance and Authority Package Completeness. "96 %" is not READY.
    Prepared ≠ submitted ≠ received ≠ authority-approved; external submission needs authorization and a receipt.
11. **Issue packages** come from one immutable revision snapshot + pinned baseline set. Drafts are watermarked.
    Issued packages are never silently overwritten. **Issued export needs current QA and authorised human approval**;
    each issued design package needs snapshot-bound QA and human approval (pp.111, 114).
12. **Honest status.** A blocked test stays BLOCKED, never PASS. Never fabricate commits, test results, licences,
    credentials, evidence or human approval. Never claim "complete MEP" when only Electrical v1 exists.
13. **Preserve manual locks.** Regeneration respects user-locked elements and positions (pp.15, 111).
14. **A shop model is not As-Built.** As-Built status needs field/installation evidence and a qualified sign-off (p.115).
15. **Examples are not rules.** The illustrative 4 mm² case (2.1 % → 3.4 %, then a 6 mm² candidate) is not a sizing
    rule or a limit: compare with the verified project rule, recheck protection/capacity/clearance, and apply only
    through the authorised change process (p.115). CALC-DEMO-001 is a software fixture only (p.112).
16. **Lighting placement is not photometric verification.** Never claim uniformity, glare or emergency compliance
    from fixture counts or a rendered heatmap; validate the point-by-point solver with trusted photometry (p.112).
17. **Codes come only from the central Jurisdiction/Codes engine.** Individual agents never recall codes themselves.
    Never invent ratings, authority requirements or mandatory calculations. Internal approval cannot silently override
    mandatory law or authority obligations; relaxing a mandatory limit needs a waiver from an authorised body (pp.47, 116).
18. **Calculation defects are incidents.** A newly found defect is traced to the affected runs and packages and handled
    through a documented incident process; issued files are never fixed silently (pp.104, 114).

## 4. Scope and phasing (plan p.11, [ROADMAP.md](ROADMAP.md))

- Full electrical scope retained: lighting/emergency, small/dedicated/mechanical power, DB/SMDB/MDB + transformer
  relationships, demand/diversity/phase balance/circuiting, cables/breakers, voltage drop, fault, protection/
  selectivity, earthing/LPS, fire alarm, data/CCTV/access control/PA and other ELV.
- Later real disciplines: HVAC/smoke control (M9), plumbing/water/drainage (M10), firefighting/full MEP (M11),
  each with its own physics, rule packs, catalogs, benchmarks, UI and deliverables.
- Formats (phased, each a separately tested capability): DWG, DXF, RVT, RFA, IFC, NWC/NWD, PDF, XLSX, CSV, DWF.
- Regional priority: verified **Saudi Arabia** first, then **UAE**, then **Egypt**; then Qatar/Kuwait/Bahrain/Oman;
  later UK, specific EU jurisdictions, USA. Jurisdiction is never inferred from the user's language.
- First suggested envelope: low-voltage offices, simple radial network, confirmable architectural/equipment data.

## 5. Where things live

| Topic | File |
|---|---|
| Working rules, roles, handoff format | [AGENTS.md](AGENTS.md), [docs/roles/ROLE_REGISTRY.md](docs/roles/ROLE_REGISTRY.md) |
| Permissions and approvals | [PERMISSIONS.md](PERMISSIONS.md) |
| Task statuses, leases, state deltas | [TASK_PROTOCOL.md](TASK_PROTOCOL.md) |
| What to load per role | [CONTEXT_INDEX.md](CONTEXT_INDEX.md) |
| Milestones and gates | [ROADMAP.md](ROADMAP.md) |
| Requirements coverage | [requirements/COVERAGE.md](requirements/COVERAGE.md) |
| 36 core modules | [docs/architecture/MODULES.md](docs/architecture/MODULES.md) |
| Architecture overview | [docs/architecture/OVERVIEW.md](docs/architecture/OVERVIEW.md) |
| Decisions (ADRs) | [docs/adr/](docs/adr/README.md) |
| Owner decisions D-01..D-08 and risks | [docs/decisions/OWNER_DECISIONS.md](docs/decisions/OWNER_DECISIONS.md) |
| Security summary (in every task packet) | [security/task-summary.md](security/task-summary.md) |
| Source plan record and references | [docs/source-plan/SOURCE_PLAN.md](docs/source-plan/SOURCE_PLAN.md) |

## 6. Governing principle (plan p.125)

AI helps with ambiguous cases; workflows and deterministic engines execute and verify. The engineering object keeps
its identity, intent and sources through design, BIM, shop, submission and As-Built. Repeated knowledge becomes a
rule only through evidence, tests, review and approval.
