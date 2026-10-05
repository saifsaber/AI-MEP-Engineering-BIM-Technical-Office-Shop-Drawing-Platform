# Speculative T-009 handoff — consistent draft DXF/PDF/XLSX package

Status: **speculative implementation only**. T-009 remains `planned` until T-008 verifies.

## Branch
`chatgpt/spec-t009-draft-publishing`, based on `chatgpt/spec-t008-calc-demo`.

## Implemented
- project-owned `DraftSnapshot`, `DraftObject`, artifact and package-manifest models;
- duplicate object IDs blocked at snapshot boundary;
- deterministic snapshot hash;
- every artifact record carries the same snapshot ID/hash/object count;
- draft-only package invariant; non-draft/issued content is rejected here;
- DXF writer with visible DRAFT watermark and canonical object IDs stored as XDATA;
- PDF summary with visible DRAFT / NOT FOR ISSUE watermark;
- XLSX schedule with visible DRAFT / NOT FOR ISSUE header;
- SHA-256 and byte size for every artifact;
- pinned writer dependency proposal and reuse-first notes;
- versioned template semantic-vs-visual change detection: visual-only keeps the calculation run; semantic change requires a new run;
- pure manifest/template tests plus optional writer integration/reopen tests.

## Honesty boundary
The writer dependencies are intentionally **not installed** in this branch. Therefore:
- pure manifest logic may be reviewed/tested without third-party packages;
- actual DXF/PDF/XLSX generation/reopen is not claimed PASS yet;
- the optional integration test is explicitly skipped until the pinned dependencies are installed under the real task lease.

This task produces draft artifacts only. It does not satisfy the T-002 non-draft issue evidence gate and cannot submit anything to an authority.

## Next after T-008 verifies
1. create the real T-009 lease/state transition;
2. vet/install the pinned MIT/BSD writer dependencies under G-07;
3. run writer integration/reopen tests;
4. bind the snapshot to verified T-002/T-008 objects/results;
5. confirm counts and snapshot IDs across all files;
6. preserve template semantic hashes in the final package context so semantic migrations cannot reuse stale calculation runs;
7. independent documentation/QA review before T-009 verification.
