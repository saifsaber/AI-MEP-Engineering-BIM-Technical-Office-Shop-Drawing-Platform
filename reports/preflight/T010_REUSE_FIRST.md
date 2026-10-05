# T-010 reuse-first research

Status: speculative integration research only.

## Existing project skill selected

The repository already has `.claude/skills/webapp-testing`. Its useful pattern is:
- manage frontend/backend server lifecycle explicitly;
- wait for the dynamic page to reach `networkidle`;
- inspect/use semantic selectors;
- run Chromium headless;
- capture browser evidence;
- never treat a server start or static source inspection as proof that the UI journey works.

That is sufficient for the current integration gate; no new orchestration framework is needed.

## Integration strategy

The downstream speculative lanes were developed on isolated branches to preserve dependency/review boundaries. T-010 uses a separate
integration branch that assembles their source without merging to `main`.

Two levels of evidence are kept separate:
1. **dependency-free vertical integration test**: project persistence → DXF audit/scale → synthetic rules → BIM/content preflight →
   deterministic calculation/recalc → draft manifest;
2. **browser test**: React UI → the speculative T-003 FastAPI boundary → durable Store. This remains NOT RUN until the pinned API/browser/frontend
   dependencies are installed in the real integration lease.

The browser path uses the real local API candidate, not a fake bridge. Even a browser success cannot close native Revit, real-code, real-DWG or engineering-signoff gates.
