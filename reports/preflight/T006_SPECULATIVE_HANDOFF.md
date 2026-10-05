# Speculative T-006 handoff — demo rules / authority gates

Status: **speculative implementation only**. T-006 remains `planned` until T-002 is independently verified.

## Implemented
- `engines/rules/evaluator.py`: deterministic synthetic-only rule evaluation, source-kind trace, conflict escalation and separate engineering/package gates.
- `engines/rules/baseline_registry.py`: immutable versioned rule-pack snapshot/replay behavior.
- `engines/rules/jurisdiction.py`: explicit supported/demo/unsupported jurisdiction resolution with no fallback.
- `rules/demo/DEMO_NON_REGULATORY.json`: explicitly fictional, non-professional rule pack.
- `jurisdictions/demo/DEMO-LAB-01.json`: fictional demo jurisdiction.
- `authorities/demo/UTILITY-DEMO.json` and `FIRE-DEMO.json`: two independent fictional submission-package profiles.
- `schemas/rules/demo_rule_pack.schema.json`: strict JSON Schema for the demo pack.
- `tests/rules/test_demo_rules.py`: dependency-free regression tests covering compatible rules, source-traced conflicts, anti-hallucination, immutable replay, no-fallback jurisdiction and two-gate readiness.

## Demonstrated behavior
1. Two compatible synthetic rules can pass together.
2. Contradictory mandatory min/max conditions block with `REQUIREMENT_CONFLICT`; there is no last-wins behavior.
3. An unverified/fake clause yields `CODE_VERIFICATION_REQUIRED`.
4. Missing facts yield `MISSING_INPUT`; missing is never treated as zero.
5. Completing UTILITY-DEMO does not make FIRE-DEMO ready.
6. The pack and jurisdiction explicitly forbid professional-use claims.
7. Client-vs-authority mandatory conflicts carry source trace and require manual resolution/waiver; no last-wins precedence exists.
8. An APPROVED demo baseline is content-hashed, replayable and immutable at the same version.
9. Unsupported jurisdiction returns `UNSUPPORTED_JURISDICTION`; it never falls back to the demo or another country.
10. Engineering compliance and authority package completeness remain separate gates; one cannot average away the other.

## Test evidence
Local scratch run:

```
PYTHONPATH=. python3 -m unittest tests.rules.test_demo_rules -v
```

Result: **6 tests passed**.

## Deliberate limitations
- No real Saudi/UAE/Egypt code, clause, utility or Civil Defence requirement is included.
- No professional compliance claim is possible.
- The evaluator currently uses a small internal Finding model; after T-002 verifies it must be adapted to emit the canonical Check envelope.
- The hierarchy intentionally does not invent a full law/code/authority/client priority table; only the source-of-truth invariant is enforced: mandatory conflicts block and authority obligations are never silently overridden.
- Real baseline approval remains gated by D-01 and D-07.
- No task status/checkpoint/delta was advanced.

## Next after T-002 verification
A non-author T-006 worker/reviewer should adopt or revise this branch, create the real task lease, integrate findings with the verified
Check/Baseline contracts, and expand source/baseline replay tests without adding any real jurisdiction pack until owner/engineer decisions exist.
