# CURRENT_FOCUS

View of [PROJECT_STATE.json](PROJECT_STATE.json) (state_version 9, 2026-10-05). Do not edit by hand once the
aggregator exists.

**Milestone:** M0 · architecture & governance.

**Done**
- T-001 / E-001 · `verified`: the plan imported into repository governance
  ([review and re-review](reports/reviews/T-001.md), [handoff](handoffs/T-001.md)).

**Active**
- T-002 · `in_review`: shared contracts in `packages/contracts` and `schemas/contracts/v1`
  ([handoff](handoffs/T-002.md), [ADR-0007](docs/adr/ADR-0007-contracts-and-units.md)). Waiting for the independent review.
- T-011 · `in_review`: the security re-review accepted S-01..S-08 and asked for S-09 (the base-commit check failed
  in CI's shallow clone). S-09..S-12 are fixed and 30 policy probes pass one by one; waiting for the reviewer to
  confirm. S-10 (SECURELOAD restore) stays untested until an AutoCAD host is available
  ([review](reports/reviews/T-011.md), [handoff](handoffs/T-011.md)). Package installs follow grant G-07.

**Blocked, and why**
- T-003, T-005, T-006 and T-007 wait for T-002 to be verified (p.97). T-004 waits for T-002 and cannot be verified
  before T-003.
- T-008 waits for T-002 and T-005. T-009 waits for T-008, and T-010 for all of them.
- E-002 waits for T-002, and E-009 comes after E-002.
- Production calculations, DWG, Revit, authority packs and deployment wait for owner decisions D-01..D-07.
