# Source plan record

| Field | Value |
|---|---|
| Title | AI MEP Engineering BIM Technical Office Shop Drawing Platform — Master Plan v2.0 |
| File | [AI-MEP-Platform-Master-Plan-AR-v2.pdf](AI-MEP-Platform-Master-Plan-AR-v2.pdf) |
| SHA-256 | `f8b768c83a9ba6510096b9710a12ec1db65c265e3228ab75cda067c2f39b2e2e` ([record](AI-MEP-Platform-Master-Plan-AR-v2.pdf.sha256)) |
| Size / pages | 2,133,921 bytes · 125 pages · A4 · Arabic with English technical terms |
| Plan version / date | 2.0 · 5 October 2026 · owner: Saif |
| Obtained | 2026-10-05 from the owner's Google Drive (file ID `1dk92Ts5WSjdT1WMjQs2TicazS769kFDP`) |
| Supersedes | v1.0 (historical only; not in the repository) |

The PDF is kept **unmodified**. `scripts/repo_check.py` verifies its hash. The plan says the Master Build Prompt is
"also attached as text"; only the PDF was received, so its English text (pp.109–118) is the reference.

## Page map used by the requirements

| Pages | Section |
|---|---|
| 1–8 | Cover, how to use the document, v2.0 changes, clickable contents |
| 9–17 | Product definition, two branches, release scope, AI vs workflows, user journeys, screens, stages |
| 18–29 | Architecture, technology, 36 modules, data model, object lifecycle, API/event contracts, Check envelope |
| 30–44 | Ingestion, DWG/AutoCAD, BIM from day one, formats, Navisworks, IFC/Revit, BIM commands, Revit transactions, families, Design-to-Shop continuity, Technical Office, coordination, revisions, native acceptance, As-Built |
| 45–55 | Rules, jurisdiction/codes engine, requirement types, code baselines, anti-hallucination, rule contract, regional, authorities, templates, two gates, contracts |
| 56–62 | Electrical engines A/B, numerical fixture CALC-DEMO-001, advanced electrical, mechanical/plumbing, sheets, AI strategy |
| 63–72 | Workflow engine and registry, A/B/C/D, durable states, recorder, decision ledger, promotion, knowledge base, cost governance |
| 73–93 | Repository bootstrap, agent governance, multi-agent system, inherited contract, ownership, 31 role cards, context index, state and handoff |
| 94–108 | Milestones, parallelism, first cycle T-001..T-010, E-series, traceability REQ-001..014, testing, evals, security, ops, cost, risks, release gates |
| 109–118 | Master Build Prompt (English, 10 parts) |
| 119–121 | Tracking of the 33 consolidated requirements (REQ-C01..C33) |
| 122–125 | Sources S1–S14, evidence policy, handoff instructions |

## Sources register (plan pp.122–124, checked by the plan author on 5 Oct 2026)

These links confirm vendor capabilities and concepts only. They are not code texts, and they do not prove anything
works in this project. Store full texts only if rights allow; a locator, version, hash and notes are enough.

| ID | Source | Used for |
|---|---|---|
| S1 | Autodesk Platform Services — Automation API (aps.autodesk.com) | DWG automation path; check engine/API versions, limits, prices and data policy at implementation |
| S2 | ezdxf — Introduction (ezdxf.readthedocs.io) | DXF scope only; not a DWG converter or CAD kernel |
| S3 | Open Design Alliance — Drawings SDK / Pricing (opendesign.com) | DWG capabilities and licence options; distribution agreement needs review before purchase |
| S4 | Autodesk Revit API — Transactions | Supported transaction context; check the target release docs |
| S5 | IfcOpenShell — Geometry processing | IFC geometry, transforms, units |
| S6 | Temporal — Platform documentation | Durable execution option; still need idempotency for side effects |
| S7 | buildingSMART — IFC / Standards | IFC and BCF roles; no guarantee any exported file is complete |
| S8 | IEC 60364-1:2005 catalogue entry (webstore.iec.ch) | Electrical standard family reference only; edition is not auto-adopted |
| S9 | Radiance — About | Lighting simulation candidate; integration needs a benchmark |
| S10 | Schneider Electric — Electrical Installation Guide | Relationship between sizing, protection, voltage drop and fault; not a substitute for the adopted code |
| S11 | OWASP — LLM Prompt Injection Prevention Cheat Sheet | Layered defence; prompts alone are not protection |
| S12 | Autodesk Revit API 2026 — Navisworks exporter availability | Check `NavisworksExporter.IsAvailable` before NWC export |
| S13 | Autodesk Platform Services — Navisworks API | NWCreate / automation paths; execution, licence and host versions are part of the gate |
| S14 | Autodesk Navisworks — Native File Formats | Definitions of NWC/NWD/NWF only |

**Not verified by the plan:** no software was built, and no Autodesk, IFC or photometry integration was run on
Saif's files. No electrical rule was approved for any project. Time and operating figures are planning targets.
