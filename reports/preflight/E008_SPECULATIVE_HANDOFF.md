# Speculative E-008 handoff — one-click demo + restart/cancel/retry/browser evidence

Status: **speculative integration evidence only**. E-008 remains planned until E-003/E-004/E-007 are formally verified/adopted.

## One-click demo

`scripts/speculative_one_click_demo.py` executes the synthetic electrical vertical slice in one command:

1. creates/reuses the tenant/project/revision in durable storage;
2. creates/reuses one idempotent durable job;
3. audits the synthetic DXF and resolves scale;
4. confirms only valid closed space candidates;
5. evaluates verified DEMO_NON_REGULATORY rules;
6. calculates the synthetic circuit using geometry-derived route length;
7. creates one immutable draft snapshot;
8. writes DXF/PDF/XLSX;
9. exposes the three outputs through the tenant-scoped artifact index;
10. marks the durable job succeeded.

A second identical invocation must return `REUSED`, the same job ID and the same three artifact identities rather than duplicating work.

## Browser journey

The real integration browser path:
- runs the speculative FastAPI boundary;
- opens the one-click project through the React UI;
- shows the output files in Draft Outputs;
- downloads an artifact through authenticated tenant-scoped fetch;
- uploads the synthetic DXF through the UI and observes the durable `input-audit` job;
- keeps baseline/review capability failures visibly BLOCKED;
- switches English/LTR → Arabic/RTL.

Separate mocked Playwright coverage verifies FAILED/RUNNING jobs invoke Retry/Cancel on the same durable job IDs.

## Resilience evidence

Backend/integration tests cover:
- project survives Store/service re-open;
- job idempotency;
- lease conflict/reclaim;
- fail/retry across Store restart;
- retry attempt cap → BLOCKED;
- cancel idempotency;
- no duplicate identity on API retry.

## Output safety

Artifact API behavior:
- tenant/project scoped;
- manifest project identity checked;
- package-relative paths cannot escape the package root;
- SHA-256 + byte size verified before listing/download;
- tampering yields a typed conflict rather than serving altered bytes.

All outputs remain `DRAFT / NOT FOR ISSUE`.

## Remaining formal gates

- upstream task verification/rebase on reviewed SHAs;
- final green browser execution on the reviewed integration commit;
- independent E-010/T-010 review;
- no native DWG/Revit/real-code claims are unlocked by this demo.
