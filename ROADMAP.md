# ROADMAP — dependency-gated milestones

Source: plan pp.11, 94–98, 105, 107–108. Milestones are **release gates, not dates**. Each capability is labelled
`supported / experimental / blocked / not implemented`. No completion percentages are guessed here; status comes
from [PROJECT_STATE.json](PROJECT_STATE.json) and task evidence.

## Milestones

| Milestone | What the user gets | Dependencies and exit gate |
|---|---|---|
| **M0 · architecture & governance** | Requirements map; 31-role registry; context/state; unified object/stage/port/connector contracts; workflow/code/authority/family schemas; CAD/Revit feasibility spikes | Repo + current tools + source rights. **Exit:** approved ADRs and native feasibility evidence or an explicit blocker |
| **M1 · integrated foundation** | UI/auth/project/files/versions; DB/storage/jobs; lifecycle facets; baseline registry; workflow + trace skeleton | M0 contracts. **Exit:** upload → job → saved snapshot → draft artifact; restart/isolation tests |
| **M2 · first design journey** | DXF/known BIM fixture → confirmed spaces → loads/circuits/panel → review → DXF/PDF/XLSX; family-mapping UI/dry run | M1. **Exit:** user edit changes outputs; identity/units preserved; professional mode blocked without a verified baseline |
| **M3 · electrical engines** | Load/demand/diversity/phase/network/cable/breaker/VD/fault checks within the supported domain | M2 + verified rule/catalog data; independent numerical and negative suite |
| **M4 · lighting + first real BIM/Shop slice** | Photometry/layout + deterministic Revit placement/parameters/connectors/circuit + actual route → recalculation/readback | M2; native/family execution after contracts; the calculation-dependent gate waits for M3; licensed host and golden fixtures |
| **M5 · native CAD + coordinated shop** | DWG read/write/plot; Technical Office routing/clash/opening requests; shop tags/sections/details; BOQ/sheets; impact processing | M3 + M4. **Exit:** a changed route updates engineering + BIM + shop + quantities without identity loss |
| **M6 · first regional professional release** | Verified first Saudi authority/utility scope; code baseline + submission templates; two QA gates; pilot/ops/recovery/entitlements | M5 + rights/engineering review. **Exit:** professional Design-to-Shop package and authorised pilot/release |
| **M7 · BIM/TO depth + construction** | Federated Revit/IFC/structure/MEP; content/templates/worksharing/LOD/LOI; NWC/Navisworks; As-Built evidence | M6 baseline product; relevant M4/M5 capabilities may advance separately; no advanced release before its dependencies |
| **M8A · advanced electrical** | Emergency/standby/UPS/earthing/LPS/fire alarm/ELV/PQ/selectivity per-system slices | M6 + specialist packs/data/review; one gate per system |
| **M8B · regional scale** | UAE, then Egypt by local authority; later Qatar/Kuwait/Bahrain/Oman; later UK/EU local/USA | M6 architecture + per-market source/template verification; no assumed cross-country equivalence |
| **M8C · workflow intelligence** | Pattern discovery → reviewed KB/rule candidates → shadow tests → approved deterministic versions | M1 recorder + enough consented/verified traces + independent evals; no mandatory volume quota |
| **M9 · HVAC / smoke control** | Thermal/ventilation/duct/pipe/equipment sizing workflows; smoke control as a separate capability | M7 coordination foundation + source inputs + qualified specialists; standalone golden projects |
| **M10 · plumbing/water/drainage** | Demand/pumps/storage/hot water/pressure/slopes/vent/riser/shop/submission workflows | M7 data/coordination + method/utility inputs; independent hydraulic/quantity tests |
| **M11 · firefighting / full MEP** | Hydraulic/coverage/pumps/tanks + coordinated final MEP packages and As-Built | M7 + required M9/M10 interfaces + fire strategy/reviewer; multi-discipline final release evidence |

M8 branches do not allow uncontrolled expansion: the portfolio owner decides their funding order, and their
dependencies and acceptance tests remain binding (p.94).

## Critical path and allowed parallelism (plan p.96)

```
M0: requirements + shared contracts + native/source feasibility
  ↓ contract freeze + task ownership
M1 platform/auth/files/jobs ┃ BIM/code/workflow schemas & test harnesses
  ↓ runnable common domain
M2 end-to-end draft journey
  ↓
M3 calculations ┃ M4 lighting + native Revit/content execution
  ↓ M4 calculation acceptance joins M3
M5 native CAD + coordinated shop + revision/BOQ/sheets
  ↓ + independently verified jurisdiction/authority packs
M6 regional professional release
  ↓ parallel scoped streams with their own gates
M7 advanced BIM/As-Built ┃ M8A electrical ┃ M8B regions ┃ M8C promotion
  ↓ required coordination/domain contracts
M9 HVAC/smoke ┃ M10 water/drainage → M11 integrated fire/MEP
```

**Allowed in parallel** once the frontend shell and shared contracts exist: Codes/Authority data specs, CAD/native
spikes and backend persistence, each with different file ownership. M3 solvers and M4 UI/content work do not write
the same schemas; schema changes go through the Architect/integrator and update consumers.

**Always blocked until the gate opens:** native apply before command validation/host gate; production calculation
before a code baseline; shop release before route → calc reconciliation; final submission before mandatory package
validation; rule promotion before tests/review/authorization; future-milestone implementation before its
dependencies are ready. Isolated planning and spikes may run earlier if authorised, without claiming the feature is done.

## First build cycle (plan pp.97–98)

Task files are in [tasks/](tasks/). Order: **T-001 → T-002**; then T-003, T-006 and the T-007 feasibility spike run
independently; T-004 integrates with T-003; T-005, then T-008, then T-009; **T-010** is the integration gate.
E-series tasks detail the first electrical journey under T-005/T-008/T-009/T-010.

**What Saif sees in the first demo:** open the app, create a demo project, upload a fixture, confirm a room, add a
device and change its load, watch the panel total change, download three consistent files, reopen the project and
find the data still there.

## Planning estimates (plan p.105, not promises)

Assuming a technical lead, 2–4 engineers (or equivalent supervised agents), an accountable electrical engineer and
part-time CAD/BIM expertise: M0–M2 ≈ 6–10 weeks; M3–M5 ≈ +20–32 weeks; M6 ≈ +10–16 weeks; M7–M8 ≈ +4–8 months;
M9–M11 ≈ +9–18 months or more. A bounded Electrical Design-to-Shop release ≈ 9–15 months; broader MEP ≈ 24–36
months or more. Re-estimating after M0 and after the first pilot is mandatory.

## Release gate: Electrical Design-to-Shop baseline (plan p.107)

1. Core journey screens work on persisted data without the user touching a terminal.
2. Capability matrix lists supported buildings, systems, codes, files and versions; everything unsupported is visible.
3. Rule packs and catalogs in use are approved and legally usable, with known owners.
4. Numerical/geometry/CAD/export/E2E/security/recovery suites pass on the release commit.
5. Five pilots covering both branches had documented engineering review; every critical/high finding resolved or blocking.
6. Editable DWG, correct plots, schedules consistent with the model; outputs reproducible for the same snapshot.
7. Draft/Approved/Issued transitions and permissions prevent issuing blocked or stale designs.
8. Deployment/rollback/backup runbooks rehearsed; monitoring, cost tracking and support available.
9. Saif approved the deployment or release within clear permissions; a software release is separate from approving any project.

The full integrated-product gate (plan p.108) adds: source → intent → Revit/CAD realization → shop annotations →
BOQ → calculation traceability with no orphan IDs; pinned baselines; native family/connector commands with readback;
route/model revisions propagating; template engine semantics; separate compliance/completeness/approval states;
recorder/ledger/cost attribution; a proven multi-agent handoff; capability-matrix tests. M7–M11 add discipline gates.

## Final-delivery checklists (REQ-C33)

Requirements REQ-001..014 are a **seed, not an upper limit** (p.99): before a milestone closes, agents break them down
per engine, screen, adapter and export, each with pinned tests.

**From the coding agent at the Electrical Design-to-Shop release (p.107):**
- [ ] Organised repository and a runnable application, with documented setup
- [ ] Fixture project and a repeatable demo workflow
- [ ] Tests and their evidence
- [ ] Contracts and ADRs
- [ ] Known limitations
- [ ] Operating guide
- [ ] Release manifest
- [ ] User guide
- [ ] Authority, trace and decision reports
- [ ] Up-to-date handoff and state
- [ ] List of required credentials, by name only (no values)

**For the full integrated product (p.108):**
- [ ] Application, repository, runbooks, sample and golden projects, evals and ADRs
- [ ] Traceability, schemas, and workflow, jurisdiction and authority packs (as rights allow)
- [ ] Dependency and version manifest; licensing and access setup
- [ ] Limitations, test evidence, and the actual next tasks if milestones remain
- The owner approves what needs his approval; agents do the technical work.

**Final delivery per the Master Build Prompt (p.114):**
- [ ] Working repository and application
- [ ] Setup and run guide
- [ ] Sample project and a repeatable demo
- [ ] Requirements traceability
- [ ] Test and eval evidence
- [ ] Engineering method specifications
- [ ] Architecture and ADRs
- [ ] Supported format and version matrix
- [ ] Operating, backup and rollback guides
- [ ] Known limitations
- [ ] Clean and accurate PROJECT_STATE and handoff
- [ ] A concise account of what is verified, what is blocked and what is untested
- If the roadmap is not finished, progress is preserved and work continues from the persisted next task.
