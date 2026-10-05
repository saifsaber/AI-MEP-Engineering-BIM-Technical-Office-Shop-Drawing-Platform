# Speculative first-cycle E2E runbook

Do not convert a skipped/unavailable command into PASS.

## One-click vertical demo

After installing the pinned API and publishing dependencies:

```bash
python -m pip install -r services/api/requirements-api.lock
python -m pip install -r services/publishing/requirements-draft.lock

PYTHONPATH=. python scripts/speculative_one_click_demo.py \
  --db /tmp/mep-demo.sqlite \
  --artifact-root /tmp/mep-demo-artifacts \
  --tenant tenant-demo \
  --project project-demo-e2e
```

Run the exact command again. The first run must report `SUCCEEDED`; the second must report `REUSED` with the same job ID and the same three artifact IDs.

## Dependency-free vertical suite

```bash
PYTHONPATH=. python3 -m unittest \
  tests.integration.test_platform_core \
  tests.integration.test_workflow_engine \
  tests.cad.test_t005_spec \
  tests.rules.test_demo_rules \
  tests.revit.test_t007_spec \
  tests.calculations.test_calc_demo_001 \
  tests.sheets.test_draft_manifest \
  tests.sheets.test_template_versioning \
  tests.e2e.test_speculative_vertical_slice -v
```

## Draft writer integration

```bash
python -m pip install -r services/publishing/requirements-draft.lock
PYTHONPATH=. python3 -m unittest tests.sheets.test_draft_writers_optional -v
```

## Independent calculation witness

```bash
python -m pip install -r engines/calculations/requirements-crosscheck.lock
PYTHONPATH=. python3 -m unittest tests.calculations.test_pandapower_witness -v
```

pandapower is witness evidence only, never a production calculation dependency.

## Real API + browser

Prepare the same database/artifact root with the one-click demo, then start:

```bash
MEP_API_DB_PATH=/tmp/mep-demo.sqlite \
MEP_ARTIFACT_ROOT=/tmp/mep-demo-artifacts \
MEP_API_CORS_ORIGINS=http://127.0.0.1:5173 \
python -m uvicorn services.api.app:app --host 127.0.0.1 --port 8000

# second shell
cd apps/web
npm install --no-audit --no-fund
npx playwright install chromium
VITE_API_BASE_URL=http://127.0.0.1:8000 \
VITE_TENANT_ID=tenant-demo \
npm run test:e2e
```

Required evidence:
- frontend build/typecheck succeeds;
- one-click project visible;
- 3 draft outputs visible;
- authenticated download completes;
- synthetic DXF upload creates durable job;
- missing baseline/review remains BLOCKED;
- retry/cancel controls preserve job IDs;
- RTL switch succeeds on desktop/mobile.

## Cannot become PASS here

- native Revit place/readback/rollback without licensed Revit evidence;
- DWG round-trip without the selected licensed D-04 runtime;
- professional code compliance without D-01/D-07 verified baseline/reviewer;
- non-draft issue without snapshot-bound QA + authorised human approval.
