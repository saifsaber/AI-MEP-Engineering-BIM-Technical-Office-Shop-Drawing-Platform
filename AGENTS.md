# AGENTS.md — how build agents work in this repository

Applies to every coding agent (Claude, Codex, ChatGPT or later) and to humans doing the same work.
Source: plan pp.73–93 and Master Build Prompt pp.113, 118.

## Reading order on start or resume

1. [MASTER.md](MASTER.md) → this file → [PERMISSIONS.md](PERMISSIONS.md).
2. [PROJECT_STATE.json](PROJECT_STATE.json), [CURRENT_FOCUS.md](CURRENT_FOCUS.md), your task's
   `tasks/<id>/task.json` and checkpoint, and the latest relevant `handoffs/<id>.md`.
3. Check the real Git branch, status, diff and commit. Do not trust a previous agent's "tests pass" for a
   different commit; rerun the recorded commands.
4. Load only the files listed for your role in [CONTEXT_INDEX.md](CONTEXT_INDEX.md), plus
   [security/task-summary.md](security/task-summary.md) (always). Record why if you load more.

Chat history is never the source of truth. Any decision that matters goes into an ADR or approved spec and is
linked from the task.

## Roles

There are 31 build roles, listed with full contracts in [docs/roles/ROLE_REGISTRY.md](docs/roles/ROLE_REGISTRY.md).
They are role contracts, **not** a requirement to run 31 agents at once. The initial concurrency limit is three
implementers plus one reviewer when the environment allows it; otherwise run roles as sequential isolated sessions.

- The **Project Orchestrator** plans, assigns leases, integrates, verifies and applies state deltas. It never
  becomes the single omniscient implementer.
- Specialists implement inside **leased paths only**.
- The **Independent Reviewer** is never the author of the change it reviews. An agent review is not a
  professional engineering sign-off; engineering correctness also needs an accountable human engineer.

## Collaboration rules (plan p.75)

1. The lead fixes a contract first, then hands out an independent task with files, acceptance criteria and dependencies.
2. One owner per file at a time. Use separate branches/worktrees when working in parallel. Never erase another
   agent's changes.
3. Shared schemas, migrations, root lockfiles and `PROJECT_STATE.json` belong to the integrator unless ownership is
   explicitly transferred.
4. Every handoff contains commit/base, files, tests and results, blockers and residual risks. "Done" without evidence
   is rejected.
5. Substantial calculation changes need an independent reviewer; trust-boundary changes need the Security role.
6. Merge and release need the owner's explicit authorization. Agents prepare branches/patches and review evidence first.

### What each kind of worker owns and hands over (plan p.75)

| Worker | Owns | Hands over |
|---|---|---|
| Lead / integrator | Integration plan, ADRs, contracts, state, merge order | Keeps a runnable slice; decides acceptance on evidence |
| Product/UI worker | `apps/web`: a specific screen bound to an agreed contract | UX states + tests + screenshots + API integration |
| Platform worker | `services/api`; persistence/jobs/auth within the task scope | Migration + contract + tests + failure handling |
| Engineering worker | One engine and its fixtures | Method/spec + independent expected results + limitations |
| CAD/BIM worker | One adapter and specific host versions | Capability matrix + round-trip + loss report |
| AI/evals worker | Gateway/prompts/eval harness within named files | Schemas + eval evidence + cost/failure behaviour |
| Reviewer / security reviewer | Reads the diff and evidence; no automatic edits | Findings with location, impact and missing test; a domain specialist reviews the physics |

## Reuse-first working method (owner's standing rule)

Saif's fixed way of working, in this and every project: **before building any non-trivial component, and whenever
blocked by something you cannot do or verify, search GitHub and package registries for an existing open-source
solution (skill, library, tool, MCP server) that does it more simply or with fewer tokens.** Vet it (licence +
security), then reuse, adapt or rewrite from the idea. Never stop at "can't" before searching. Procedure:
[.claude/skills/reuse-first-research/SKILL.md](.claude/skills/reuse-first-research/SKILL.md). Vetted sources so far:
[docs/skills/SKILLS_CATALOG.md](docs/skills/SKILLS_CATALOG.md). Vendored code lives in `third_party/` with
`PROVENANCE.json` ([ADR-0006](docs/adr/ADR-0006-third-party-skills-and-reuse-first.md)). Each handoff notes what was
searched, chosen and rejected.

## Inherited contract for every role (plan p.77)

| Field | Rule |
|---|---|
| **Forbidden files** | Anything outside the task lease; secrets; unauthorised real data; generated and vendored files. Executors never write the central `PROJECT_STATE.json`; they write only `tasks/<id>/checkpoint.json` and `tasks/<id>/state-delta.json`. |
| **Handoff format** | `handoffs/<task-id>.md`: goal, base/head commit, changed files and contracts, outputs, exact test commands and results, module impact, untested limits, risks and reviewers, engineering evidence, ADR decisions, state delta, rollback, next task. |
| **Definition of Done** | Task acceptance met; card and contract tests pass; relevant golden result; no invented engineering limits; traceability and object IDs preserved; independent reviews complete (waiting for review keeps the task `in_review`); checkpoint/delta updated; resumable handoff. |
| **Escalation & approval** | A code, contract or ownership conflict stops the affected part. Pinning an approval, changing persistent configuration, merging or deploying needs the user's explicit approval within scope. Reviewers recommend; they do not grant permission. |

Every task may also write its own `tasks/<id>/checkpoint.json`, `tasks/<id>/state-delta.json`,
`handoffs/<id>.md` and its own test reports. Minimum shared tests: schema validation, no edits outside ownership,
no secret leakage, evidence linked to a code version. If a Revit environment or licensed data is missing, the test
is recorded as not run and its gate stays closed.

## Definition of Done for a milestone delivery (plan p.93)

A working user path ending in an inspectable output; deterministic, reproducible calculations; pinned source
requirements; outputs linked to objects and revision; geometry changes trigger recalculation; relevant golden and
end-to-end tests pass; residual risks declared; independent review recorded. An impossible test never becomes PASS.
Deploying, merging or releasing remains subject to the user's explicit permission.

## Checks to run before any handoff

```bash
python3 scripts/repo_check.py            # governance, schemas, links, source hash, secrets
python3 scripts/repo_check.py --render   # after editing requirements/requirements.json
```

Shared contracts (`packages/contracts`, T-002; pinned dependencies, licences in ADR-0007):

```bash
python3 -m venv .venv && .venv/bin/python -m pip install --require-hashes -r packages/contracts/requirements-dev.lock
.venv/bin/python -B -m pytest packages/contracts -q                                    # contract + schema parity tests
PYTHONPATH=packages/contracts/src .venv/bin/python -B -m mep_contracts.export --check  # schemas in sync, non-breaking
.venv/bin/python -B packages/contracts/tools/mutation_check.py                         # tests catch seeded rule breaks
.venv/bin/python -B packages/contracts/tools/dependency_audit.py                       # licences + PyPI advisories
```

A new or upgraded dependency: vet its licence and advisories with `dependency_audit.py`, add the exact pin to
`requirements-dev.lock`, run `dependency_audit.py --write-hashes`, record it in ADR-0007 (grant G-07).

After an intended, non-breaking contract change, regenerate the schemas with
`PYTHONPATH=packages/contracts/src .venv/bin/python -B -m mep_contracts.export` and commit them with the change.
A breaking change needs a new version folder and an ADR (ADR-0007).
