# Next-wave preflight — after T-002 verification

Status: **planning only**. This file does not start, verify or unblock any task. T-003/T-005/T-006/T-007/E-002 remain dependency-gated by T-002.

Prepared from the current source of truth: MASTER, AGENTS, PERMISSIONS, ROADMAP, PROJECT_STATE, ADR-0002/0003/0007,
the current T-002 review/rework, and task definitions.

## 1. Immediate review gate: T-002 + E-002

The historical pattern in this repository is role-separated review: the implementer hands off, an INDEPENDENT REVIEW AGENT
reads the diff/evidence without editing, findings go back to the author, and the reviewer re-checks the rework. T-001 was reviewed
together with E-001. Use the same pattern here.

A non-author reviewer should review **T-002 together with E-002**, because E-002's Project/Revision/Space/Load/Job/Artifact
contracts were delivered inside T-002 and its task explicitly says so.

Reviewer input:
- base implementation: `fa0cb32`
- review: `reports/reviews/T-002.md`
- rework head: current PR head
- handoff: `handoffs/T-002.md`
- ADR: `docs/adr/ADR-0007-contracts-and-units.md`
- contract source/tests/schemas under `packages/contracts` and `schemas/contracts/v1`

Minimum re-review:
1. Re-check T2-R01: active/apparent power basis and PF consistency.
2. Re-check T2-R02: malformed voltage/phases cannot enter ModelContext.
3. Re-check T2-R03: non-draft Artifact cannot exist without manifest + QA refs + approval refs.
4. Re-check T2-R04: approved baseline component identities cannot be empty.
5. Run/confirm: pytest contracts, schema export --check, mutation check, repo-check, GitHub CI.
6. Check E-002 acceptance: Project/Revision/Space/Load/Job/Artifact schemas + units/revision-conflict behavior.
7. If clean, record the re-review and apply **separate, evidence-backed state transitions for T-002 and E-002**.
8. Do not let the rework author self-approve.

## 2. Parallel launch wave after T-002 verifies

The first safe implementation wave is four independent lanes. Use separate branches/worktrees and leases; do not share owned paths.

### Lane A — T-003 Platform foundation
Owner roles: BACKEND PLATFORM + SECURITY.

Owned paths:
- `services/api/`
- `db/migrations/`
- `workers/`
- `tests/integration/`

First bounded slice:
- local-only modular-monolith API;
- Project + Revision persistence from the published contracts;
- tenant/project scoped repository layer;
- persisted Job ledger with idempotency key, lease/heartbeat, retry/cancel states;
- transactional outbox skeleton;
- append-only trace/event persistence skeleton;
- restart test proving a project/job survives process restart.

Do **not** choose production hosting while D-03 is pending. Local development is allowed; production deployment is not.

Acceptance focus:
- project survives restart;
- cross-tenant access is denied even when IDs are guessed;
- retry/cancel does not duplicate a job;
- no in-memory-only job queue.

### Lane B — T-005 Synthetic DXF / geometry
Owner roles: CAD/DWG ENGINE + GEOMETRY/BUILDING UNDERSTANDING.

Owned paths:
- `fixtures/dxf/`
- `engines/input/`
- `engines/geometry/`
- `adapters/dxf/`
- `tests/cad/`

First bounded slice:
- create a synthetic `DEMO_NON_REGULATORY` office DXF with known dimensions and units;
- input audit that records supported/converted/rejected entity counts;
- explicit source-unit + transform model;
- scale confirmation from a known dimension;
- ambiguous/unknown scale must BLOCK downstream calculation;
- conservative space extraction: proposals may be produced, but no automatic false room certainty.

Use DXF only. Do not claim DWG support while D-04 is pending.

### Lane C — T-006 Demo codes/authority contracts
Owner roles: CODES/JURISDICTION + AUTHORITY SUBMISSION.

Owned paths:
- `rules/`
- `jurisdictions/`
- `authorities/`
- `engines/rules/`
- `schemas/rules/`

First bounded slice:
- one synthetic `DEMO_NON_REGULATORY` jurisdiction/profile;
- requirement hierarchy + conflict representation;
- immutable demo baseline linkage;
- CODE_VERIFICATION_REQUIRED behavior for unverified/fake clauses;
- separate engineering-compliance gate vs package-completeness gate;
- unsupported jurisdiction: upload/exploration allowed, professional claim blocked.

Do not create a real Saudi/UAE/Egypt code pack while D-01/D-07 are pending.

### Lane D — T-007 BIM/content validator + host gate
Owner roles: BIM/REVIT ENGINE + REVIT FAMILY/CONTENT.

Owned paths:
- `engines/bim/`
- `adapters/revit/`
- `domain/content/`
- `schemas/families/`
- `tests/revit/`

First bounded slice:
- content/family manifest schema;
- family/version/type/host/connector validation around the existing BimCommand contracts;
- deterministic intent -> command validation layer;
- dry-run/readback/rollback interfaces;
- explicit native-host capability gate.

The contract/unit-test portion may proceed after T-002. The real Revit host spike remains BLOCKED until D-04/licensed host is available.
A missing host must be reported as BLOCKED, never simulated as a PASS.

## 3. E-002 after T-002

E-002 is not a second implementation of the same contracts. Its implementation is already inside T-002. After the independent
T-002/E-002 review:
- verify E-002 if its own acceptance evidence is satisfied;
- otherwise create only the missing electrical-journey schema detail as a focused rework;
- do not duplicate Project/Revision/Space/Load/Job/Artifact models under `schemas/core` if that would create competing canonical contracts.

## 4. Merge/integration order

No merge to `main` without Saif's explicit approval.

Within working branches:
1. non-author review closes T-002 (+ E-002 if justified);
2. launch T-003/T-005/T-006/T-007 on separate branches/leases;
3. integrate only through reviewed contracts;
4. T-004 may begin after T-002 but cannot verify until T-003 verifies;
5. T-008 waits for T-005; later gates remain unchanged.

## 5. Stop conditions

Stop the affected lane rather than guessing when:
- a contract change would be breaking;
- task-owned paths overlap;
- a real authority/code baseline is needed;
- a paid/proprietary dependency or licensed native host is needed;
- customer files would leave the approved environment;
- a professional engineering approval is required.

Synthetic/local work can continue independently under the standing grants.
