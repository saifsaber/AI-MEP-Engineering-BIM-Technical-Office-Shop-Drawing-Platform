# Changelog

## 2026-10-05 — Independent review continuation (ChatGPT handoff)

- T-011: independent confirmation of S-09 recorded; repository/security scope marked verified. The licensed-AutoCAD
  SECURELOAD host test remains explicitly untested and cannot be cited as production evidence.
- T-002: independent review found four contract gaps (T2-R01..R04). Rework now enforces power-basis/PF consistency,
  electrical context validation, non-draft artifact QA/approval evidence, and non-empty baseline component identities.
  Regression tests and affected published schemas were updated. The contracts CI is green; non-author re-review remains.
- Work is isolated on branch `chatgpt/review-t002-t011`; nothing was merged to `main`.

All notable changes to this repository. Behaviour changes link their requirement IDs.

## 2026-10-05 — T-011 re-review fixes (S-09..S-12)

- `repo_check.py` no longer fails in CI's shallow clone: base commits are checked only with full history (warning
  otherwise), and the repo-check workflow fetches full history. Secret and link scans read the files git would commit.
- Hardening: vendored symlinks, binaries found by magic bytes, instruction files in any case, risky frontmatter
  (`*`, hooks, permissionMode), project hooks/allow rules/MCP enablement/root `.mcp.json`, agents and commands.
- `scripts/repo_check_probes.py` (run in CI): 30 policy violations seeded one at a time, all caught; 2 controls pass.
- `cad-edit`: SECURELOAD restored with the same command, plus a marker and warnings (untested on a host).

## 2026-10-05 — T-002 shared contracts (in review)

- `packages/contracts` (`mep-contracts` 0.1.0): Pydantic v2 models for the engineering object and its facets, stage
  vs file format, `Quantity(value, unit, basis)`, connectors, baseline set, BIM command/result, change set and events,
  engine request/result, Check envelope and issue gate, trace record, and the first platform entities
  (REQ-C01, C02, C03, C04, C05, C08, C09, C22, C28).
- `schemas/contracts/v1`: 20 published JSON Schemas; CI fails on drift or breaking changes (ADR-0007).
- 70 tests and a mutation check (8/8 seeded rule breaks caught); no engineering limits invented (exact nominal
  voltage match, no assumed power factor).
- Free, open-source dependencies pinned under grant G-07 (`requirements-dev.lock`, licences in ADR-0007).

## 2026-10-05 — T-011 security rework (S-01..S-08)

- Active skills hardened: `code-review-guide` no longer pre-approves Bash/WebFetch; `cad-edit` restores SECURELOAD and
  forbids unapproved installs; `dwg-views` description patched; stray `.pyc` removed; `.gitignore` added.
- Upstream `CLAUDE.md`/`AGENTS.md` renamed `*.upstream.md`; plugin settings/hooks kept as `*.example`; archive audited.
- `repo_check.py` hardened (vendored risks, evidence files, real commits, role owners, lease overlap, delta sequencing).
- S-04 (scope of G-04 for installing packages) answered by the owner: grant G-07.

## 2026-10-05 — T-001/E-001 verified

- Independent re-review at `5b80862` returned `verified` (`reports/reviews/T-001.md`). T-002 is `ready`.
- Handoff test table and the ordered state deltas (state_version 6) corrected (R-16).
- T-011 security review returned `changes_requested` (`reports/reviews/T-011.md`).

## 2026-10-05 — T-001 rework after independent review (R-01..R-14)

### Changed
- MASTER §3: missing Master Build Prompt invariants added (manual locks, issue approval, shop ≠ As-Built, examples
  are not rules, lighting ≠ photometric verification, codes only from the central engine, defect incidents).
- Requirements: every entry has an owner role and planned tests; M8A/B/C; corrected pages and wording; two-way links.
- Task order per p.97 (T-006 after T-002; E-009 after E-002; T-004 verification waits for T-003).
- `repo_check.py`: stricter status, evidence, requirement and state rules; secret scan covers vendored text
  (13 seeded defects all caught).
- ROADMAP final-delivery checklists (pp.107, 108, 114); AGENTS p.75 worker table; owner-decision cost/evidence columns.
- Post-T-001 skills work registered as task T-011 with its own handoff and delta.

## 2026-10-05 — Third-party skills vendored, reuse-first method

### Added
- `third_party/skills/`: 12 vetted open-source sources (≈113 MB after the book PDFs) with licences and `PROVENANCE.json`; removed a
  `bypassPermissions` settings file, a history-rewriting settings file, an active `.mcp.json` (kept as example), a
  prebuilt unreviewable DLL, and large book files (ADR-0006).
- `.claude/skills/`: 33 Priority-1 skills (IfcOpenShell, Revit API, AutoCAD .NET, DWG read/edit, Playwright, code
  review) plus our own `reuse-first-research` and `power-calc-crosscheck`.
- AGENTS.md "Reuse-first working method"; ADR-0006; `repo_check.py` vendored-content policy checks.

### Added later the same day
- `dynblock.dll` audited with dnfile (only AutoCAD APIs; methods match source) and restored with a hash check
  (`docs/skills/audits/dynblock-dll.md`). `repo_check.py` accepts a vendored binary only if its SHA-256 matches an
  `audited_binaries` entry; reference PDFs may be up to 25 MB.
- DDC book *Data-Driven Construction* in English, Arabic, Spanish, French, Portuguese and German (internal reference;
  free for educational/professional use, author keeps copyright). CWICR database flagged CC BY-NC 4.0 (non-commercial).
- Patched active skills: `code-review-guide` name; `dwg-views` install verifies the LibreDWG 0.14 SHA-256 and adds Linux steps.
- DDC converters (RVT/DWG/DGN/IFC, ODA-based, commercial licence needed) recorded as a D-04 option.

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
