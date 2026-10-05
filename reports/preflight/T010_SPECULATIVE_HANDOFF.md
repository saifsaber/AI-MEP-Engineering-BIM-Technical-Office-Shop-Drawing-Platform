# Speculative T-010 handoff — first-cycle integration gate

Status: **speculative integration only**. No T-010/E-008/E-010 task state is advanced because upstream tasks are not yet independently verified.

## Integration branch
`chatgpt/spec-t010-integration`

The branch is based on the T-005 → T-008 → T-009 chain and additionally assembles the isolated T-003, T-004, T-006 and T-007
speculative lanes. It is intentionally separate from `main` and the Claude working branch.

## Integration evidence prepared

### Dependency-free vertical slice
`tests/e2e/test_speculative_vertical_slice.py` exercises one synthetic project across:
- T-003 durable project/revision/job state;
- T-005 DXF audit, explicit units/scale and conservative spaces;
- T-006 DEMO_NON_REGULATORY rule evaluation;
- T-007 deterministic family/content preflight without claiming a native Revit run;
- T-008 golden calculation and geometry-driven route recalculation;
- T-009 one-snapshot draft package-manifest consistency.

A second negative test proves an unverified rule cannot become PASS and ambiguous geometry cannot gain an invented scale.

### Browser path prepared, not yet executed
- T-003 now contains a speculative FastAPI boundary with tenant scoping, revision conflict handling, durable jobs and idempotent source uploads.
- `tests/e2e/browser_smoke.py` creates a real durable project through that API, loads it in the T-004 UI, confirms missing baseline/review capabilities fail closed, then checks RTL switching.

No test-only HTTP bridge remains in the primary browser path.

## Gates that remain open
- T-002/E-002 non-author re-review.
- Independent reviews/adoption of T-003..T-009 speculative PRs.
- Frontend/browser dependency installation + actual Playwright run.
- Production API contract and real auth.
- Native Revit host evidence.
- Real DWG path/licence decision.
- Real jurisdiction/code baseline + accountable engineer.
- Writer dependency install/reopen evidence for DXF/PDF/XLSX.
- Independent T-010/E-010 review after integration is based on verified upstream commits.

## Correct next move when Claude returns
1. Review/verify T-002 + E-002 first.
2. Adopt/rebase the downstream PRs through their proper leases/reviews; do not rebuild them.
3. Recreate this integration branch from the resulting verified heads if any upstream SHA changes.
4. Run the dependency-free vertical slice.
5. Install only vetted/pinned free dependencies allowed by G-07 and run browser/writer tests.
6. Record actual pass/fail evidence tied to the final integration commit.
7. Only then send T-010/E-010 to a non-author independent reviewer.
