# ADR-0001 — Source plan v2.0 and repository-as-memory governance

- **Status:** Proposed (2026-10-05)
- **Plan refs:** pp.2–3, 73–78, 90–93, 109–110, 125

## Context
Saif supplied the 125-page Arabic Master Plan v2.0 as the build handoff. It supersedes v1.0 (kept as history, never
overriding current requirements). Work must continue across different agents and vendors without relying on chat history.

## Decision
- Store the original PDF unmodified in `docs/source-plan/` with its SHA-256 (`f8b768c8…2e2e`).
- Extract requirements to `requirements/requirements.json` (REQ-C01..C33 consolidated + REQ-001..014 traceability).
  `requirements/COVERAGE.md` is generated from it.
- Use the governance files the plan names (MASTER, AGENTS, PERMISSIONS, TASK_PROTOCOL, CONTEXT_INDEX,
  CURRENT_FOCUS, CHANGELOG, ROADMAP, PROJECT_STATE.json), task folders and dated handoffs.
- Enforce them with a stdlib-only checker, `scripts/repo_check.py`, run in CI.
- Use the existing repository `AI-MEP-Engineering-BIM-Technical-Office-Shop-Drawing-Platform`. The plan's suggested
  name `ai-mep-platform` is not adopted, because creating a new remote needs explicit authorisation.

## Consequences
Any later change goes through CHANGELOG, an ADR and requirements coverage with an impact note. Requirements are never
deleted silently, and tests are never relaxed to make completion easier.
