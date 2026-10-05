# Speculative T-007 handoff — BIM/content preflight

Status: **speculative implementation only**. T-007 remains `planned` until T-002 is independently verified.

## Implemented
- `domain/content/manifest.py`: family/content manifest model with content identity, GUID, version, approval state, supported host matrix, types, parameter bindings, connector data and content hash.
- `engines/bim/content_validator.py`: deterministic preflight for content version, approval, Revit host version, type membership, parameter binding and circuit compatibility.
- `adapters/revit/capability.py`: explicit native-host capability gate.
- `adapters/revit/host_interface.py`: native-host protocol plus SIMULATION_ONLY in-memory adapter for dry-run/apply/readback/rollback orchestration tests.
- `reports/preflight/T007_REUSE_FIRST.md`: GitHub skill research and the explicit decision that Speckle/Direct Shape coordination cannot count as native Revit authoring evidence.
- `schemas/families/FamilyContentManifest.schema.json`: strict manifest schema.
- `tests/revit/test_t007_spec.py`: six dependency-free regression tests.

## Demonstrated behavior
1. Valid content request can pass the deterministic preflight.
2. Wrong content version is rejected; display-name similarity cannot substitute for content identity.
3. Type/instance parameter binding mismatch is rejected.
4. Voltage basis/phase mismatch is rejected.
5. Unapproved content and unsupported Revit host versions are rejected.
6. Missing/unlicensed Revit host reports BLOCKED and is never treated as native PASS.
7. Fake dry-run preserves model hash/revision.
8. Fake apply/readback/rollback proves orchestration semantics while carrying `SIMULATION_ONLY` evidence.
9. Even an adapter that reports host availability cannot satisfy acceptance unless its evidence class is `NATIVE_REVIT`.

## Test evidence
Local scratch run:

```
PYTHONPATH=. python3 -m unittest tests.revit.test_t007_spec -v
```

Result: **6 tests passed**.

## Deliberate limitations
- No Revit SDK/API call was made.
- Speckle was reviewed as an MIT interoperability reference but deliberately not adopted as native-authoring evidence because its Revit receive path creates Direct Shapes rather than reconstructing native editable elements.
- No licensed host evidence exists.
- This layer currently mirrors only the content-specific validation around the canonical BimCommand; after T-002 verification it must integrate with the verified command/check contracts rather than fork them.
- The schema is a speculative domain schema, not yet a published canonical contract version.
- No T-007 state/lease/checkpoint/delta was advanced.

## Next after T-002 verification
Create the real T-007 lease, reconcile the manifest/preflight with the verified BimCommand/Check contracts, then run the native host spike only when
a licensed Revit host is available/approved. A fake adapter may test orchestration but cannot satisfy place/readback/rollback acceptance.
