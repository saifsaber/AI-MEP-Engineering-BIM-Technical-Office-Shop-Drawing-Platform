# T-007 reuse-first research

Research date: 2026-10-05.

## GitHub skill sweep

### OpenAEC / Speckle Revit skill package
Repository reviewed: `Impertio-Studio/Speckle-Claude-Skill-Package`.
Licence: MIT.

The Revit connector skill is useful as an AEC interoperability reference, especially for:
- explicit reference-point/coordinate alignment;
- family/type/parameter conversion awareness;
- clear separation between coordination data and native authoring.

A critical limitation in that skill is intentionally carried into this project's decision:
**Speckle receive creates Direct Shapes rather than reconstructing native Revit elements.**
Therefore Speckle is not accepted as proof of this platform's native `PlaceFixture` / readback / rollback behavior.

Decision:
- do not add Speckle as a dependency for T-007;
- do not use a coordination/viewer round-trip as native Revit acceptance evidence;
- preserve a dedicated licensed-host adapter boundary;
- fake/in-memory adapters may test orchestration only and must identify themselves as `SIMULATION_ONLY`.

No external skill was vendored into `.claude/skills` from this task; that path remains under the T-011 security/skills governance.
