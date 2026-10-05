# ADR-0004 — Unified Check envelope

- **Status:** Proposed
- **Plan refs:** pp.29, 45, 50, 111

## Decision
Codes, Calculations, QA, BIM and Submission all use one envelope. No engine invents its own enum.

```json
{"check_id": "chk-demo", "object_ids": ["circuit-1"],
 "outcome": "BLOCKED", "verification": "UNVERIFIED", "freshness": "CURRENT", "conflict": "NONE",
 "required_for_issue": true, "reason_code": "CODE_VERIFICATION_REQUIRED",
 "baseline_set_id": "baseline-demo", "input_revision": "r7", "evidence_refs": []}
```

- `outcome` = PASS | FAIL | NOT_EVALUATED | BLOCKED | NOT_APPLICABLE
- `verification` = VERIFIED | UNVERIFIED | REQUIRES_REVIEW
- `freshness` = CURRENT | STALE
- `conflict` = NONE | RESOLVED | UNRESOLVED

## Mapping rules
- Unverified source → BLOCKED + UNVERIFIED + `CODE_VERIFICATION_REQUIRED`; never an inferred PASS.
- Conflicting rule → BLOCKED + conflict UNRESOLVED.
- Input changed after a passing run → keep the historical outcome, set `freshness=STALE`; not acceptable for issue.
- Engine does not cover the case → NOT_EVALUATED (not NOT_APPLICABLE, which needs approved applicability evidence).
- **Gate** passes only when every required check is CURRENT + VERIFIED + no unresolved conflict, and PASS or a
  justified NOT_APPLICABLE, with the required approvals.
- Package completeness is a separate check set, never averaged with engineering checks. Task, rule-candidate and
  submission status enums stay separate from the check outcome.

## Tests (T-002)
Cross-engine serialization, rejection of unknown enum values, every combination that must block an issue, and
approval invalidation when inputs or baseline change.
