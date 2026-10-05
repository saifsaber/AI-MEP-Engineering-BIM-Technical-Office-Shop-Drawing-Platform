# CURRENT_FOCUS

View of [PROJECT_STATE.json](PROJECT_STATE.json) (state_version 2, 2026-10-05). Do not edit by hand once the
aggregator exists.

**Milestone:** M0 · architecture & governance.

**Active**
- T-001 / E-001 · `changes_requested` → rework for review findings R-01..R-14 applied; re-review pending
  ([review](reports/reviews/T-001.md), [handoff](handoffs/T-001.md)).
- T-011 · `in_review` → third-party skills and the reuse-first method; needs an independent security review
  ([handoff](handoffs/T-011.md)).

**Allowed now**
- Independent re-review of T-001/E-001 and security review of T-011 (writes only `reports/reviews/`).
- Preparing owner-decision proposals for D-01..D-08 ([OWNER_DECISIONS.md](docs/decisions/OWNER_DECISIONS.md)).
- Reuse-first research for T-002 (planning only; no implementation before T-001 is verified).

**Blocked, and why**
- T-002 waits for T-001 to be **verified**.
- T-003, T-005, T-006 and T-007 wait for T-002 (p.97). T-004 waits for T-002 and cannot be verified before T-003.
- T-008 waits for T-002 + T-005; T-009 for T-008; T-010 for all of them. E-series follow E-001 → E-002 → …
  (E-009 after E-002).
- Production calculations, DWG, Revit, authority packs and deployment wait for D-01..D-07.
