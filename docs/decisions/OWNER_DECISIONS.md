# Owner decisions and risk register (plan pp.2, 106, 110)

Agents never invent these answers, and time passing is not approval. While a decision is pending, work continues on
independent tasks with synthetic `DEMO_NON_REGULATORY` data, contracts and adapters. A missing decision blocks only
the affected **production** capability.

## Decisions to fix in M0

| ID | Decision | Recommended option | Alternative | Impact / limits | Cost impact | Trial evidence | Status |
|---|---|---|---|---|---|---|---|
| D-01 | Country, local authority and code editions for the first project | Saudi Arabia (one named authority + utility + Civil Defence scope), editions chosen with an accountable engineer | UAE (one emirate/authority) | Blocks release, not development. Never inferred from the user's language | Engineer review time; no licence cost known yet | None yet | **Pending** |
| D-02 | Demo building type and first electrical system | Low-voltage office, simple radial network, lighting + small power | Small retail unit | Defines the golden fixtures for M2–M4 | None | Synthetic office DXF fixture planned in T-005 | **Pending** |
| D-03 | Cloud vs local hosting and customer data handling | Cloud, single data region chosen by Saif; customer files never sent to an external AI without consent | On-premises / local-only | Affects AI provider, APS use and backups | Monthly hosting/storage: unknown until a concrete proposal | None yet | **Pending** |
| D-04 | DWG path, licences and versions | Early spike: Autodesk APS Automation (if data policy allows); local AutoCAD bridge as a fallback | ODA Drawings SDK after a licence (SaaS/redistribution) review; for **reading** RVT/DWG without Autodesk: DDC converters (ODA-based, paid commercial licence) | Spend needs approval; until then DXF only, and DWG stays BLOCKED | Licence or cloud credits: unknown, quotes needed (Autodesk APS, ODA, DDC) | E-009 spike planned; dynblock/cad-edit and dwg-views skills vetted | **Pending** |
| D-05 | AI provider, region and budget | Provider-neutral gateway; one provider for M1–M2 with a monthly cap set by Saif | Local/on-prem model if a client requires it and it passes the same evals | Without it, AI steps are disabled and deterministic paths still work | Monthly AI usage cap set by Saif | None yet | **Pending** |
| D-06 | Office templates, catalogs and their rights | Start with Saif's own title block and a small licensed catalog | Synthetic templates only until rights are clear | Unlicensed content never enters the repository | Possible catalog/template licences: unknown | None yet | **Pending** |
| D-07 | Accountable approval engineer(s) | A qualified electrical reviewer now; mechanical and fire reviewers before those domains | External consultant per project | No professional issue without one | Reviewer fees: unknown | None yet | **Pending** |
| D-08 | Scope of the first BIM/Shop slice, then advanced/MEP priority | Lighting fixtures + one circuit + one tray route in Revit (M4) | CAD-only shop slice first, with BIM from contracts | BIM stays in the architecture from day one either way | Revit licence for the host worker: unknown | None yet | **Pending** |

Saif's own asks from plan p.2, with no manual build work: (1) repository link and permissions, plus sample files he
has the right to use; (2) approve the first project scope, local authority and source editions with a responsible
engineer; (3) approve service, licence and deployment spending when a concrete reviewable proposal is presented;
(4) appoint a qualified electrical reviewer, then mechanical and fire reviewers before those domains are enabled.
Item (1) is satisfied for the repository; sample files are still needed.

## Risk register (plan p.106)

| Risk / priority | Mitigation and evidence | Owner |
|---|---|---|
| Wrong calculation that looks convincing / critical | Deterministic engines; independent fixtures; never accept missing data; qualified review | Engineering lead |
| Units/transform error / critical | Known-dimension check; source overlay; block ambiguous scale | CAD lead |
| No licensed code pack / high | Demo only; approved sources and clauses; no compliance launch | Owner + engineer |
| DWG/proxy loss / high | Early spike; capability matrix; native round-trip; loss report | CAD lead |
| Project data leak / critical | Tenant/auth/storage/AI isolation; security tests; data policy | Security/ops |
| Lots of engineering, useless UI / high | Milestone demos and vertical slices; usability with a real engineer | Product/lead |
| Uncontrolled MEP expansion / high | Capability gates; separate budgets and disciplines | Owner |
| Provider cost or outage / medium | Budgets + degraded mode + provider adapter + reconciliation | Platform |
| Agent conflicts / high | Owned paths; single integrator; contracts; state leases | Build lead |
| Architectural change invalidates design / high | Dependency graph; stale markers; revoke approvals | Domain lead |
| v2: intent lost between design and shop | Identity and lineage | Architect |
| v2: wrong authority template | Version pin and validation | Authority agent |
| v2: wrong rule promotion | Holdout, independent review, rollback | Codes + Test/Eval |
| v2: trace leakage | Rights, retention, redaction | Security |
