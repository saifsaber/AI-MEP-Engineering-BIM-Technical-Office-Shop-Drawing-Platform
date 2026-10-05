# TASK_PROTOCOL.md — tasks, leases, checkpoints and state

Source: plan pp.76–78, 90–93; Master Build Prompt pp.113, 118.

## Task files

Each task lives in `tasks/<task-id>/task.json` and is validated against
[schemas/core/task.schema.json](schemas/core/task.schema.json):

`id, objective, requirement_ids, owner, owned_paths, base_commit, dependencies, status, acceptance_tests,
evidence, risk, lease_expires_at, next_action`

Statuses: `planned → ready → in_progress → in_review → (changes_requested →) verified`, or `blocked`.

- `ready` and `in_progress` need all dependencies `verified` (enforced by `scripts/repo_check.py`).
- `verified` needs acceptance evidence on the **actual integration commit**. Only `verified` satisfies dependencies.
- Unknown values are `null`, never a guessed date or invented hash.

## Leases

A lease records `task_id`, owner, paths, `base_commit` and expiry. Overlapping work does not start before ownership
is released or explicitly reassigned by the orchestrator. Lease expiry does **not** permit overwriting running work:
inspect the checkpoint and diff and stop the old owner before reassigning.

## Task packet (what a worker receives)

```yaml
task_id: LIGHT-017
role: LIGHTING AGENT
goal: Revalidate fixture layout after a room revision
base_commit: <verified commit>
depends_on: [GEOMETRY-012, CODES-006]
owned_paths: [engines/design/lighting/revalidate.*]
context_refs: [lighting-spec@3, building-schema@2]
code_baseline: project-baseline-04
acceptance:
  - Preserve fixture object IDs
  - Flag unsupported requirements; invent no limit
  - Recompute impacted results; retain evidence
tests: [golden-room-revision, missing-rule]
checkpoint: tasks/LIGHT-017/checkpoint.json
handoff: handoffs/LIGHT-017.md
```

Every packet also includes the MASTER summary, the relevant state slice and
[security/task-summary.md](security/task-summary.md). "Tests pass" is not enough: the handoff includes the actual
commands, environment versions, results and report paths.

## Checkpoints and state deltas

Before handoff or a context/usage limit, the owning agent writes:

- `tasks/<id>/checkpoint.json`: changed files, running operations, last safe re-entry point. No secrets, no hidden reasoning.
- `tasks/<id>/state-delta.json`: the transition, its evidence, `base_state_version` and a unique `delta_id`.
- `handoffs/<id>.md`: the inherited handoff format (see [AGENTS.md](AGENTS.md)).

A single serialized aggregator owned by the orchestrator validates each delta (schema, lease, dependencies) and
applies it to [PROJECT_STATE.json](PROJECT_STATE.json) with compare-and-swap on `state_version`. It records
`applied_delta_ids` so a delta is never applied twice. If the version changed, it revalidates and never replaces a
newer file. Agents only claim the central state is updated once they get an applied receipt; otherwise the delta stays pending.

[CURRENT_FOCUS.md](CURRENT_FOCUS.md) is a short view of the approved state: what is allowed now, what is blocked and why.
[CHANGELOG.md](CHANGELOG.md) records delivered behaviour and visible changes.

## Before stopping

Save the diff or commit (when allowed), list uncommitted paths without secrets, write what changed, what did not
work and what was tested (command + result), safe log locations, the next smallest step and pending approvals.
A resume never re-installs or re-deploys something that was not approved.

## On resume

Read MASTER → AGENTS/PERMISSIONS → STATE → handoff/task. Check branch, status, diff and commit; rerun recorded
commands in the current environment. Reclaim expired leases safely, then complete the smallest ready dependency.
Never repeat a paid external job or deployment because its response was lost: reconcile by provider job ID and
idempotency key.
