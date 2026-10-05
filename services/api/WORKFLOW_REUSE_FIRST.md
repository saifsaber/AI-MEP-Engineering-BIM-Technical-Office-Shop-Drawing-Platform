# T-003 workflow reuse-first research

Research date: 2026-10-05.

## Libraries checked

- `pytransitions/transitions` — MIT. Mature state-machine library.
- `temporalio/sdk-python` — MIT. Durable distributed workflow runtime.

## Decision

Do not add either dependency to the M1 skeleton yet.

The current acceptance needs a small deterministic, versioned workflow validator plus durable run/trace facts:
- reject cycles;
- reject missing tools/dependencies/failure paths;
- class A can never invoke an AI tool;
- a running workflow pins an immutable workflow version;
- trace and engineering-decision facts are append-only and queryable.

Those semantics are small enough to own directly and keep reviewable. Temporal remains a future option if cross-service timers,
long-running orchestration or scale justify it; adopting it later must preserve the same version/trace contracts.

No external workflow skill/library is treated as engineering authority.
