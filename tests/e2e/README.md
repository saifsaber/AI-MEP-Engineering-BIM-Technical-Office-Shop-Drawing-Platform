# Speculative T-010 integration runbook

This runbook is evidence-oriented. Do not convert a skipped/unavailable command into PASS.

## 1. Dependency-free vertical slice

From the repository root:

```bash
PYTHONPATH=. python3 -m unittest tests.e2e.test_speculative_vertical_slice -v
```

Expected tests:
- one synthetic project crosses platform → DXF/scale → demo rules → BIM preflight → calculation/recalc → draft manifest;
- unverified rule and ambiguous geometry remain blocking.

No third-party package is required for this command.

## 2. Existing lane unit tests

```bash
PYTHONPATH=. python3 -m unittest \
  tests.integration.test_platform_core \
  tests.cad.test_t005_spec \
  tests.rules.test_demo_rules \
  tests.revit.test_t007_spec \
  tests.calculations.test_calc_demo_001 \
  tests.sheets.test_draft_manifest -v
```

The optional writer test is separate because it needs the pinned output libraries.

## 3. Draft writer integration

Only after the G-07 dependency record is accepted for the real T-009 lease:

```bash
python3 -m venv .venv-publishing
.venv-publishing/bin/python -m pip install -r services/publishing/requirements-draft.lock
PYTHONPATH=. .venv-publishing/bin/python -m unittest tests.sheets.test_draft_writers_optional -v
```

Record installed package versions and licences. The generated files are drafts only.

## 4. Browser smoke

The browser test needs the vetted speculative FastAPI + frontend dependencies and Playwright. Start the real T-003 API candidate and Vite with explicit local tenant/API configuration:

```bash
python3 -m venv .venv-api
.venv-api/bin/python -m pip install -r services/api/requirements-api.lock
MEP_API_DB_PATH=/tmp/mep-spec-e2e.sqlite MEP_API_CORS_ORIGINS=http://127.0.0.1:5173 .venv-api/bin/uvicorn services.api.app:app --host 127.0.0.1 --port 8000

# second shell
cd apps/web
npm ci
VITE_API_BASE_URL=http://127.0.0.1:8000 VITE_TENANT_ID=tenant-demo npm run dev
```

Then, from the repository root in a browser-test environment:

```bash
python3 tests/e2e/browser_smoke.py
```

Or use the repository's `webapp-testing` server helper after first running its `--help`, as required by that skill.

Required browser evidence:
- the smoke script creates a durable project through the real speculative FastAPI candidate and the UI loads that same project;
- missing baseline/review capabilities remain visibly blocked rather than becoming fake PASS;
- tenant-scoped API calls succeed only with the configured local tenant;
- direction switches to RTL;
- screenshot captured;
- console/network errors reviewed.

## 5. What cannot become PASS here

- real Revit place/readback/rollback without a licensed host;
- DWG authoring/round-trip without the approved native path;
- real code/jurisdiction compliance without verified sources + accountable engineer;
- non-draft/issued delivery without QA and authorised approval evidence;
- deployment or merge-to-main without Saif's explicit approval.

## Current execution status

Prepared on the speculative integration branch. At authoring time the model's local container could not clone the private GitHub repository
(no GitHub network/auth in that container), so the commands above are **NOT RUN locally** unless a later handoff records actual output.
GitHub's existing repository workflows are checked separately.
