# CURRENT_FOCUS

View of [PROJECT_STATE.json](PROJECT_STATE.json) (state_version 12, 2026-10-05). Do not edit by hand once the
aggregator exists.

**Milestone:** M0 · architecture & governance.

**Done**
- T-001 / E-001 · `verified`: the plan imported into repository governance
  ([review and re-review](reports/reviews/T-001.md), [handoff](handoffs/T-001.md)).
- T-011 · `verified`: vetted third-party skills, reuse-first method, vendored-content checks
  ([reviews](reports/reviews/T-011.md), [handoff](handoffs/T-011.md)). Open: S-10 (`cad-edit` SECURELOAD restore is
  untested on a licensed AutoCAD host, so do not use it on real drawings yet) and the low follow-ups S-14/S-15.

**Active**
- T-002 · `in_review` (second round): all review findings C-01..C-15 are reworked. Circuit validation now fails closed,
  `split` allocates loads and closes the parent, and the gate is bound to revision, baseline and approvals. The
  published schemas carry the cross-field rules. 233 tests, 69/69 mutants killed, 0 dependency advisories.
  Waiting for the re-review ([report](reports/reviews/T-002.md), [handoff](handoffs/T-002.md),
  [ADR-0007](docs/adr/ADR-0007-contracts-and-units.md)).

**Blocked, and why**
- T-003, T-005, T-006 and T-007 wait for T-002 to be verified (p.97). T-004 waits for T-002 and cannot be verified
  before T-003.
- T-008 waits for T-002 and T-005. T-009 waits for T-008, and T-010 for all of them.
- E-002 waits for T-002, and E-009 comes after E-002.
- Production calculations, DWG, Revit, authority packs and deployment wait for owner decisions D-01..D-07.
