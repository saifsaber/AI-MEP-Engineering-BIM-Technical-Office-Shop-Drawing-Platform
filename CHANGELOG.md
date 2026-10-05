# Changelog

All notable changes to this repository. Behaviour changes link their requirement IDs.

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
