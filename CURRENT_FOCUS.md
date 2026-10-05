# CURRENT_FOCUS

View of [PROJECT_STATE.json](PROJECT_STATE.json) (state_version 6, 2026-10-05). Do not edit by hand once the
aggregator exists.

**Milestone:** M0 · architecture & governance.

**Done**
- T-001 / E-001 · `verified`: the plan imported into repository governance
  ([review and re-review](reports/reviews/T-001.md), [handoff](handoffs/T-001.md)).

**Active**
- T-011 · `changes_requested`: security review findings S-01..S-08 plus T-001 follow-ups R-15..R-17
  ([review](reports/reviews/T-011.md), [handoff](handoffs/T-011.md)).

**Ready**
- T-002: shared contracts (object, stage, quantity, connector, baseline, command, trace, Check envelope).
  It needs Saif's answer on the scope of grant G-04 before it installs a test framework (S-04).

**Blocked, and why**
- T-003, T-005, T-006 and T-007 wait for T-002 (p.97). T-004 waits for T-002 and cannot be verified before T-003.
- T-008 waits for T-002 + T-005; T-009 for T-008; T-010 for all of them. E-002 waits for T-002; E-009 after E-002.
- Production calculations, DWG, Revit, authority packs and deployment wait for D-01..D-07.
