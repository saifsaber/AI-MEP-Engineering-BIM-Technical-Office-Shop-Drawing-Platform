# T-010 speculative integration handoff

This is **not** the formal verified T-010 handoff. It records speculative work that must be rebuilt/rebased on verified upstream heads before T-010 can close.

## Branch and upstream map

Integration branch: `chatgpt/spec-t010-integration`.

It assembles:
- T-003 candidate: PR #5 / `chatgpt/spec-t003-platform-core`
- T-004 candidate: PR #6 / `chatgpt/spec-t004-web-shell`
- T-005 candidate: PR #2 / `chatgpt/spec-t005-dxf`
- T-006 candidate: PR #3 / `chatgpt/spec-t006-demo-rules`
- T-007 candidate: PR #4 / `chatgpt/spec-t007-bim-content`
- T-008 candidate: PR #7 / `chatgpt/spec-t008-calc-demo`
- T-009 candidate: PR #8 / `chatgpt/spec-t009-draft-publishing`

All remain speculative until their dependency/review gates are satisfied.

## Added by T-010 preflight

- `tests/e2e/test_speculative_vertical_slice.py`
- `tests/e2e/browser_smoke.py`
- `tests/e2e/README.md`
- `reports/preflight/T010_REUSE_FIRST.md`
- `reports/preflight/T010_SPECULATIVE_HANDOFF.md`

## Test status

The vertical/unit/browser commands are documented in `tests/e2e/README.md`. The browser path now uses the real speculative T-003 FastAPI candidate rather than a test-only API bridge.
Do not infer PASS from source review. The current authoring container could not clone this private repository, so local integrated execution
was not available there. Existing GitHub repo-check/contracts workflows are separate governance/contract evidence, not T-010 E2E evidence.

## Safe re-entry

After T-002/E-002 and downstream PR reviews:
1. recreate/rebase this branch using the reviewed upstream SHAs;
2. run the dependency-free suite first;
3. install only vetted pinned dependencies under G-07;
4. run writer and browser tests;
5. attach exact logs/screenshots/artifact hashes;
6. send the final integration commit to a non-author T-010/E-010 reviewer.

No merge to main, deployment, issue or engineering sign-off is authorised by this handoff.
