# Speculative T-005 handoff — DXF/geometry slice

Status: **speculative implementation only**. T-005 remains `planned` because T-002 is not yet independently verified.
This branch must not be merged into an integration/default branch before the dependency gate is satisfied.

## Branch
`chatgpt/spec-t005-dxf`

Based on the current T-002 rework branch `chatgpt/review-t002-t011`.

## Implemented
- `adapters/dxf/minimal_ascii.py`: narrow dependency-free ASCII DXF reader for HEADER/$INSUNITS and LINE/LWPOLYLINE/TEXT.
- `engines/input/dxf_audit.py`: deterministic supported/rejected entity counts plus explicit loss issues.
- `engines/input/import_report.py`: PASS/WARN/BLOCKED import-readiness report; unresolved scale is a blocker.
- `engines/geometry/normalize.py`: explicit scale resolution, deterministic candidate IDs, conservative SpaceCandidate generation and explicit confirmation into a Space ID.
- `fixtures/dxf/demo_office_mm.dxf`: synthetic DEMO_NON_REGULATORY office fixture.
- `fixtures/dxf/ambiguous_scale.dxf`: scale-unknown negative fixture.
- `fixtures/dxf/demo_office_mm.manifest.json`: expected extents/counts/ambiguities.
- `tests/cad/test_t005_spec.py`: dependency-free regression tests for loss reporting, scale blocking, deterministic candidates and confirmation.

## Safety properties already demonstrated
1. DXF with INSUNITS=mm resolves explicitly to 0.001 m/drawing-unit.
2. Missing/unknown units BLOCK calculation-ready geometry unless an explicit known dimension is supplied.
3. An open boundary stays unresolved and cannot become a confirmed room.
4. A closed boundary is only a candidate; it remains `confirmed=False` pending human confirmation.
5. Unsupported entity types appear in the rejected/loss report instead of being silently ignored.
6. Candidate IDs are deterministic and separate from source handles; source handles remain trace evidence.
7. Open/degenerate boundaries cannot be confirmed as spaces; a real Space ID requires an explicit confirmation action.
8. The code makes no DWG support claim.

## Test evidence
Run locally from a clean scratch copy of these files:

```
PYTHONPATH=. python3 -m unittest tests.cad.test_t005_spec -v
```

Result: **4 tests passed**.

## Deliberate limitations
- This is not a general DXF parser. Only the fixture subset is implemented.
- No ezdxf dependency has been installed.
- No DWG conversion/editing.
- No canonical T-002 Quantity/Space serialization is wired yet; that integration waits for T-002 verification/review outcome.
- No task state/checkpoint/delta was advanced because this work is intentionally speculative.
- Reuse-first research is recorded in `reports/preflight/T005_REUSE_FIRST.md`; an external CAD skill with no clear licence was not adopted.

## Next after T-002 verifies
A non-author T-005 implementer/reviewer should:
1. review this branch against `reports/preflight/T005_DXF_GEOMETRY_PACKET.md`;
2. either adopt it as the T-005 starting commit or request focused changes;
3. create the real T-005 lease/checkpoint/state transition;
4. wire normalized outputs to the final verified contracts;
5. expand the fixture/capability matrix before claiming T-005 complete.
