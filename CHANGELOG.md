# Changelog

All notable changes to this repository. Behaviour changes link their requirement IDs.

## 2026-10-05 — Third-party skills vendored, reuse-first method

### Added
- `third_party/skills/`: 12 vetted open-source sources (≈50 MB) with licences and `PROVENANCE.json`; removed a
  `bypassPermissions` settings file, a history-rewriting settings file, an active `.mcp.json` (kept as example), a
  prebuilt unreviewable DLL, and large book files (ADR-0006).
- `.claude/skills/`: 33 Priority-1 skills (IfcOpenShell, Revit API, AutoCAD .NET, DWG read/edit, Playwright, code
  review) plus our own `reuse-first-research` and `power-calc-crosscheck`.
- AGENTS.md "Reuse-first working method"; ADR-0006; `repo_check.py` vendored-content policy checks.

### Pending
- Three small patches to vendored skills (blocked by the session permission check).
- `dynblock.dll` audited (low risk, see `docs/skills/audits/dynblock-dll.md`); restoring it was blocked by the session permission check.

## 2026-10-05 — Skills catalog and DWG paths

### Added
- `docs/skills/SKILLS_CATALOG.md`: 13 GitHub skill sources vetted (licence, hooks, settings, scripts, network,
  injection, hidden Unicode), ranked into priorities 1–3 plus not-copyable sources.
- `docs/integrations/DWG_PATHS.md`: which tools can read vs really edit DWG; input for D-04/E-009.
- `docs/integrations/FORMAT_LIBRARIES.md`: candidate product libraries per format (incl. DOCX at Saif's request, pending ADR) and PowerMCP (MIT) assessment; PowerMCP added to the skills catalog.

### Not done
- Copying the skills into the repository was blocked by the session permission check; it waits for Saif's approval.

## 2026-10-05 — M0 bootstrap (T-001 / E-001, in review)

### Added
- Source plan v2.0 PDF, unmodified, with its SHA-256 record (`docs/source-plan/`).
- Governance files: MASTER, AGENTS, PERMISSIONS, TASK_PROTOCOL, CONTEXT_INDEX, CURRENT_FOCUS, ROADMAP,
  schema-validated PROJECT_STATE.json (REQ-C21, REQ-C31).
- Requirements map: 33 consolidated (REQ-C01..C33) and 14 traceability (REQ-001..014) requirements, with a generated
  coverage table (REQ-C30, REQ-C33).
- 31-role build registry (REQ-C19), 36-module registry (REQ-C28), architecture overview, ADR-0001..0005 (Proposed).
- Owner decisions D-01..D-08 and risk register; security summary for task packets.
- First-cycle task files T-001..T-010 and E-001..E-010 with dependencies, owned paths and acceptance tests (REQ-C29).
- `scripts/repo_check.py` (stdlib only) and a CI workflow running it.

### Not done
- No application code, engines or adapters yet. Nothing is verified.
