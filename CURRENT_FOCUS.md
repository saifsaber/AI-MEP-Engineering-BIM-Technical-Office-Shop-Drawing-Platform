# CURRENT_FOCUS

View of [PROJECT_STATE.json](PROJECT_STATE.json) (state_version 11, 2026-10-05). Do not edit by hand once the
aggregator exists.

**Milestone:** M0 · architecture & governance.

**Done**
- T-001 / E-001 · `verified`: the plan imported into repository governance
  ([review and re-review](reports/reviews/T-001.md), [handoff](handoffs/T-001.md)).
- T-011 · `verified`: third-party skills, reuse-first policy and repository-security hardening. The final independent
  confirmation verifies S-09 on the current implementation. The cad-edit SECURELOAD restore remains explicitly
  untested on a licensed AutoCAD host and is not production-host evidence
  ([review](reports/reviews/T-011.md), [handoff](handoffs/T-011.md)).

**Active**
- T-002 · `in_review`: the first independent review found T2-R01..R04 (power-fact consistency, electrical context
  validation, issued-artifact evidence, and non-empty baseline identities). The rework is committed and the contracts
  workflow is green; a **non-author re-review** is required before verification
  ([review](reports/reviews/T-002.md), [handoff](handoffs/T-002.md), [ADR-0007](docs/adr/ADR-0007-contracts-and-units.md)).

**Blocked, and why**
- T-003, T-005, T-006 and T-007 wait for T-002 to be verified. T-004 waits for T-002 and cannot be verified before T-003.
- T-008 waits for T-002 and T-005. T-009 waits for T-008, and T-010 for all of them.
- E-002 waits for T-002, and E-009 comes after E-002.
- Production calculations, DWG, Revit, authority packs and deployment wait for the applicable owner decisions and
  verified baselines/hosts.
