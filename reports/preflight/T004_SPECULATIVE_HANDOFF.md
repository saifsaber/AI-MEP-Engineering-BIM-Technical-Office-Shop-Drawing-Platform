# Speculative T-004 handoff — project workspace UI shell

Status: **speculative implementation only**. T-004 remains `planned` until T-002 is independently verified and cannot be
verified until T-003 is verified.

## Branch
`chatgpt/spec-t004-web-shell`

## Implemented
- React/Vite/TypeScript web shell under `apps/web`.
- Live API client; no hardcoded project/baseline/job/review results. The local API requires `VITE_TENANT_ID`, and uploads derive a stable content-based idempotency key.
- Project selection and explicit loading/error/empty/ready states.
- Stage, baseline and review-gate summary.
- Job list with progress and cancel calls.
- Source-file upload bound to the import endpoint.
- Review findings bound to the review endpoint.
- Draft output list/download bound to the tenant-scoped artifact endpoints; downloads use authenticated fetch rather than unauthenticated direct links.
- Failed jobs expose durable attempt/error evidence and a Retry action using the same job identity.
- Arabic/English direction switching with document-level RTL/LTR.
- Responsive desktop/mobile layout and reduced-motion CSS.
- Draft Playwright tests for empty shell, RTL direction and API-failure honesty.
- Reuse-first research notes in `docs/product/T004_REUSE_NOTES.md`.

## Important honesty boundary
The UI can compile only after the free OSS dependencies in `apps/web/package.json` are installed; their requested versions are pinned exactly in the manifest under the project dependency policy.
No dependency install was performed in this speculative branch, so Playwright/build are **not claimed PASS** yet.

T-004 acceptance still requires:
- binding to the final T-003 real API;
- Playwright E2E against that API;
- empty/loading/blocked/failed/stale states across the real workflows;
- independent Product/UX + accessibility review.

## Next after T-002/T-003 gates
1. Create the real T-004 lease/state transition.
2. Reconcile endpoint paths/types with the verified T-003 API.
3. Pin/vet/install the OSS frontend dependencies under G-07.
4. Run build, typecheck and Playwright desktop/mobile.
5. Add stale-revision and blocked-baseline journeys.
6. Independent UI/UX review before verification.
