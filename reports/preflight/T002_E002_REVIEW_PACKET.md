# Non-author re-review packet — T-002 + E-002

Use this in a **sequential isolated reviewer session**. The reviewer must not be the author of the ChatGPT rework.

## Review target
Base reviewed implementation: `fa0cb32`.
Rework branch/PR: `chatgpt/review-t002-t011` / PR #1.
Original findings: `reports/reviews/T-002.md`.

## Reviewer must not edit implementation
Read the diff and evidence, run checks, then write findings/verdict only. If changes are needed, return them to an implementer.

## Re-check T2-R01
Try:
- P and S same basis with PF = P/S -> valid;
- P and S different bases -> invalid;
- P/S contradicts supplied PF -> invalid;
- P > S -> invalid;
- PF-only path remains valid without inventing apparent power.

## Re-check T2-R02
Try:
- CircuitInfo with power quantity in voltage -> invalid at model construction;
- phases 0/4/9 -> invalid;
- FamilyInfo missing connector data -> still representable and later produces CONNECTOR_DATA_MISSING;
- wrong-dimension connector voltage -> invalid at boundary.

## Re-check T2-R03
Try:
- draft Artifact without manifest/QA/approval -> valid;
- non-draft missing any of manifest/QA/approval -> invalid;
- non-draft with all evidence refs -> valid.
Do not claim these references are current/authorised merely because they exist; that is a later workflow gate.

## Re-check T2-R04
All baseline component IDs and workflow version must reject empty strings.

## Required commands/evidence
- contract pytest suite;
- schema export --check;
- mutation check;
- repo_check;
- GitHub contracts + repo-check workflow on reviewed head.

## E-002 bundled review
Confirm its acceptance is already supplied by T-002:
- Project/Revision/Space/Load/Job/Artifact contracts exist and publish schemas;
- units are explicit and invalid dimensions reject;
- revision conflict/immutability semantics required by the E-002 scope are represented/tested.

If E-002 has no missing owned-path deliverable that would create a second competing canonical schema, review it together with T-002
and apply its own state transition/evidence. Do not duplicate the contracts solely to populate `schemas/core`.
