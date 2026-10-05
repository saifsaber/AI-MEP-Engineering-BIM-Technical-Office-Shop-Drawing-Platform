# Claude return handoff — speculative downstream build

This file is a navigation aid. Repository task/state rules remain authoritative.

## First action — do not skip

Perform the prepared **non-author re-review of T-002 + E-002** from PR #1 / `reports/preflight/T002_E002_REVIEW_PACKET.md`.

ChatGPT authored the T2-R01..R04 rework, so ChatGPT did not self-verify it.

If T-002 fails re-review, fix/rebase affected downstream work before adoption.
If T-002 passes, apply the normal state protocol and proceed to the candidate PRs below.

## Candidate PR map

| PR | Candidate | Branch | Role after T-002 |
|---:|---|---|---|
| #5 | T-003 | `chatgpt/spec-t003-platform-core` | platform/API/workflow/artifact core |
| #6 | T-004 | `chatgpt/spec-t004-web-shell` | React workspace + real API UX |
| #2 | T-005 | `chatgpt/spec-t005-dxf` | synthetic DXF/geometry/import gate |
| #3 | T-006 | `chatgpt/spec-t006-demo-rules` | demo rules/jurisdiction/authority |
| #4 | T-007 | `chatgpt/spec-t007-bim-content` | BIM/content/native-host boundary |
| #7 | T-008 | `chatgpt/spec-t008-calc-demo` | calculation/distribution + witness |
| #8 | T-009 | `chatgpt/spec-t009-draft-publishing` | draft DXF/PDF/XLSX |
| #9 | T-010/E-008 integration | `chatgpt/spec-t010-integration` | assembled vertical slice/evidence |
| #10 | E-009 | `chatgpt/spec-e009-dwg-feasibility` | DWG blocker/runtime proposal only |

Do not accept PRs blindly. Create the proper task leases/state transitions, inspect their diffs/evidence, and adopt/rebase them in dependency order.

## Strong integration evidence

The assembled integration head `690e740bb8236a8c07f45a32488558b57ef38ca5` is green:

- speculative-slice run 37359595626 — SUCCESS
- contracts run 37359602072 — SUCCESS
- repo-check run 37359602319 — SUCCESS

See `reports/preflight/INTEGRATION_EVIDENCE_2026-10-05.md`.

This means the candidate implementation has executed successfully as a coherent synthetic slice. It does not replace independent review.

## Review/adoption order

Suggested dependency-safe order after T-002/E-002 verifies:

1. T-003 / E-003
2. T-005 / E-005
3. T-006
4. T-007 (validator/content parts; native host remains BLOCKED)
5. T-008 / E-006
6. T-009 / E-007
7. T-004 / E-004 (final verification still depends on real T-003 API)
8. E-008 / T-010 assembled integration
9. E-009 remains a separate BLOCKED feasibility path until D-04
10. independent E-010/T-010 review

Parallel review is fine where task ownership/dependencies allow, but preserve the repository lease/path protocol.

## Explicit blockers still valid

- D-01: first real country/authority/code editions.
- D-03: production hosting/customer data policy.
- D-04: DWG runtime/licence.
- D-07: accountable engineer.
- licensed Revit host for native evidence.
- non-draft issue requires current QA + authorised human approval.

## Never infer from the green demo

Do not claim:
- DWG support;
- native Revit authoring PASS;
- Saudi/UAE/Egypt compliance;
- production readiness;
- professional approval;
- main/deployment approval.

The green demo proves software behavior for the synthetic/non-regulatory slice only.
