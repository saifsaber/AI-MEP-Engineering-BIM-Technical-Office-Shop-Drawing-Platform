# Speculative integration evidence — 2026-10-05

This is execution evidence for the speculative downstream implementation. It is **not** task verification and does not bypass T-002/dependency/non-author review gates.

## Green integration head

Reviewed CI head: `690e740bb8236a8c07f45a32488558b57ef38ca5`

GitHub Actions:

- `speculative-slice` run **37359595626** — SUCCESS
  - dependency-free — SUCCESS
  - api-contract — SUCCESS
  - draft-writers — SUCCESS
  - cross-tool-witness — SUCCESS
  - browser-e2e — SUCCESS
- `contracts` run **37359602072** — SUCCESS
- `repo-check` run **37359602319** — SUCCESS

A duplicate contracts/repo-check trigger on the same head also succeeded.

## What actually executed

### dependency-free
Executed:
- durable platform/restart/job semantics;
- workflow DAG/version/class/trace tests;
- synthetic DXF audit/scale/space confirmation;
- DEMO_NON_REGULATORY rules/baseline/jurisdiction/two-gate tests;
- BIM/content + SIMULATION_ONLY host orchestration tests;
- CALC-DEMO-001;
- publishing manifest/template-version tests;
- full Python vertical integration slice.

### api-contract
Installed the pinned local API dependency set and executed FastAPI contract tests including tenant isolation, revisions,
idempotent upload/job behavior, retry semantics and hash-verified artifact listing/download.

### draft-writers
Installed pinned:
- ezdxf 1.4.4
- XlsxWriter 3.2.9
- ReportLab 5.0.1

Generated DXF/PDF/XLSX and reopened/validated them.

### cross-tool-witness
Installed pinned pandapower 3.5.5 and independently cross-checked CALC-DEMO-001 with AC load flow.

### browser-e2e
Executed on GitHub Actions with Chromium:
1. installed pinned API + publishing dependencies;
2. ran the one-click demo twice;
3. proved first run SUCCEEDED and second run REUSED the same job/artifact identities;
4. started the real speculative FastAPI boundary;
5. installed frontend dependencies/Chromium;
6. built TypeScript/Vite production bundle successfully;
7. ran Playwright desktop + mobile journeys successfully.

The browser suite covers project loading, fail-closed review state, draft output visibility/download, upload/durable job behavior,
retry/cancel identity behavior and RTL switching.

## Defects found and fixed by CI

The first browser attempts exposed real defects:
1. missing Vite/CSS type declarations — fixed with `src/vite-env.d.ts`;
2. Vite loopback binding mismatch — fixed by explicitly binding `127.0.0.1` in Vite and Playwright;
3. migration-history test expected only two migrations after workflow/trace migration was added — corrected.

The final head above is green after those fixes.

## What this evidence does NOT prove

- T-002 is not yet independently verified.
- No downstream task is formally verified solely because this CI is green.
- SIMULATION_ONLY Revit adapter is not licensed/native Revit evidence.
- No native DWG round-trip exists yet; see PR #10.
- No real jurisdiction/code compliance has been enabled.
- No professional issue/approval/deployment/main merge is authorised.
