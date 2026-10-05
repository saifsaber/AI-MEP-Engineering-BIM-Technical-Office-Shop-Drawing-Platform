# Speculative T-008 handoff — CALC-DEMO-001 and distribution continuity

Status: **speculative implementation only**. T-008 remains `planned` because T-002 and T-005 are not independently verified.

## Branch
`chatgpt/spec-t008-calc-demo`, based on `chatgpt/spec-t005-dxf`.

## Implemented
- `engines/calculations/radial_lv.py`: deterministic balanced 3-phase current/voltage-drop software fixture calculation.
- typed BLOCKED result for missing/invalid data; never zero/NaN substitution.
- input fingerprint for reproducibility.
- route-only recalculation preserving circuit identity and marking schedule/BOQ/issue gate stale.
- `engines/design/distribution/assignment.py`: idempotent load assignment and duplicate cross-circuit blocking.
- `specs/calculations/CALC-DEMO-001.md`: formula, bases, fixture values and honesty boundary.
- `tests/calculations/test_calc_demo_001.py`: seven tests including an independently written algebraic oracle.
- reuse-first assessment of pandapower/OpenDSSDirect.py;
- pinned pandapower 3.5.5 independent AC load-flow witness test, isolated from production calculation code.

## Golden values
The fixture reproduces T-008 acceptance:
- `I = 16.037507477 A` within 1e-6.
- `dV = 1.048432210 V` within 1e-6.

No voltage-drop compliance limit is evaluated; the fixture has no verified jurisdiction/code limit.

## Deliberate limitations
- CALC-DEMO-001 is software evidence only.
- No conductor sizing, ampacity, protection, fault or selectivity result is produced.
- The authoring branch does not make pandapower a production dependency; it is installed only in a dedicated witness CI job.
- Final Check/EngineResult serialization waits for T-002 verification and the real T-008 lease.
- T-005 geometry is inherited only as speculative dependency work, not verified evidence.

## Next after dependencies verify
1. create the real T-008 lease/state transition;
2. reconcile result types with final T-002 Check/EngineResult contracts;
3. feed verified T-005 route length rather than a direct fixture number;
4. retain pinned pandapower as an independent cross-tool witness and archive its exact version/settings with evidence;
5. add boundary/negative/golden cases and independent engineering review before verification.
