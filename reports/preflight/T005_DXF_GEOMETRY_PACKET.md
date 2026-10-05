# T-005 preflight packet — Synthetic DXF and geometry

Status: **preflight only; T-005 remains planned until T-002 is verified.**

## Goal
Prove a loss-aware, unit-aware DXF ingestion path using only synthetic DEMO_NON_REGULATORY files. No DWG claim.

## First fixture
Create one simple office floor with:
- known outer dimensions;
- 3–5 closed candidate rooms plus one intentionally open boundary;
- doors/openings represented by an agreed simple entity pattern;
- text labels including one ambiguous/missing label;
- one known reference dimension for scale confirmation;
- at least one unsupported or intentionally rejected entity type;
- explicit drawing units plus a second fixture with missing/ambiguous scale.

Keep a machine-readable fixture manifest beside the DXF: expected extents, entity counts, known spaces and deliberate ambiguities.

## Pipeline
1. immutable SourceFile fact (hash, format, source units);
2. entity inventory and capability classification: supported / converted / rejected;
3. source coordinate system + transform record;
4. scale/unit confirmation;
5. primitive geometry normalization;
6. candidate boundary detection;
7. candidate Space proposals with confidence/evidence refs;
8. human confirmation flag before a candidate becomes a confirmed space.

## Safety rules
- Unknown/ambiguous scale blocks calculation-ready geometry.
- A closed polyline is not automatically a room if semantic evidence conflicts.
- An open boundary is never silently closed.
- Text proximity alone never merges entities or creates certainty.
- Source handles/references are evidence; canonical object IDs remain platform identity.
- All lengths are explicit `Quantity` values with geometric/modeled basis as appropriate.

## Suggested commit sequence
1. **T005-A fixture + manifest**.
2. **T005-B DXF inventory/audit** with deterministic counts and hash.
3. **T005-C units/transform gate** with known-dimension confirmation.
4. **T005-D conservative space candidates**.
5. **T005-E loss report + negative fixtures**.
6. Independent CAD/geometry review.

## Tests
- fixture manifest matches actual known extents/counts;
- mm/m scaling resolves to the same normalized geometry;
- missing scale => BLOCKED, not guessed;
- open boundary => unresolved candidate, not confirmed room;
- unsupported entity appears in rejected/loss report;
- source entity references survive normalization;
- deterministic re-import produces the same normalized IDs/references for unchanged input.

## Deferred
- DWG conversion/editing;
- Autodesk/ODA/DDC paid/native paths (D-04);
- real customer drawings;
- automatic room certainty from heuristic geometry.
