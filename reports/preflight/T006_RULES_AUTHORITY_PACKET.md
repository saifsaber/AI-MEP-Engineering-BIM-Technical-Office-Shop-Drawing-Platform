# T-006 preflight packet — Demo rules / jurisdiction / authority

Status: **preflight only. No real code or authority pack is authorised while D-01/D-07 are pending.**

## Goal
Build the contracts and deterministic behavior for a synthetic DEMO_NON_REGULATORY jurisdiction and two independent gates:
engineering compliance vs submission-package completeness.

## Demo-only entities
- JurisdictionProfile
- RulePack / RuleDefinition
- SourceRef / VerificationStatus
- RequirementCondition
- RequirementConflict
- AuthorityProfile
- PackageRequirement
- PackageCheck
- baseline linkage to the T-002 BaselineSet/Check contracts

No synthetic rule may use wording that could be mistaken for a real Saudi/UAE/Egypt legal/code requirement.

## Required behavior
1. Unknown jurisdiction can explore/upload but cannot enter professional mode.
2. Unverified source/fake clause produces `CODE_VERIFICATION_REQUIRED` and blocks the affected gate.
3. Requirement precedence is explicit; no "last one wins".
4. Compatible conditions combine; conflicting mandatory conditions produce a conflict requiring resolution.
5. Approved baseline references are immutable/versioned.
6. Engineering compliance and authority package completeness are separate gate results.
7. Completing one authority package never marks another package ready.

## First demo scenario
Use a fictional jurisdiction ID such as `DEMO-LAB-01`.
Create:
- two compatible synthetic rules;
- one deliberate client-vs-demo-authority conflict;
- one fake/unverified clause;
- two independent fictional packages ("UTILITY-DEMO", "FIRE-DEMO") with different required artifacts.

Expected:
- compatible rules both apply;
- conflict blocks;
- fake clause => CODE_VERIFICATION_REQUIRED;
- UTILITY-DEMO complete does not make FIRE-DEMO complete.

## Suggested commit sequence
1. **T006-A schemas/entities**.
2. **T006-B deterministic applicability/conflict evaluator**.
3. **T006-C verification-state + Check envelope integration**.
4. **T006-D two package gates**.
5. **T006-E baseline immutability/replay tests**.
6. Independent codes/security review (not a professional code sign-off).

## Deferred / blocked
- named real authority;
- real code edition/clause text;
- professional compliance claims;
- authority approval;
- any licensed/proprietary code database.
