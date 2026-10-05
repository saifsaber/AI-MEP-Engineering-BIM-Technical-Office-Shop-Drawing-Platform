# AI MEP Engineering, BIM, Technical Office & Shop Drawing Platform

**منصة هندسة MEP و BIM والمكتب الفني والشوب دروينج بالذكاء الاصطناعي**

One connected product for the MEP work cycle: design → calculations → BIM → Technical Office → coordination →
shop drawings → authority submissions → issue → As-Built. A browser application and deterministic engines run on one
canonical engineering model, with AI as a bounded assistant inside versioned workflows.

## Status

**Milestone M0 (architecture & governance): active.** Governance/bootstrap and repository-security work are verified;
shared contracts are in independent re-review after targeted hardening. **No web application, backend service or
engineering calculation engine exists yet.** See [CURRENT_FOCUS.md](CURRENT_FOCUS.md) and [ROADMAP.md](ROADMAP.md).

## Start here

| If you are… | Read |
|---|---|
| Saif (owner) | [Owner decisions D-01..D-08](docs/decisions/OWNER_DECISIONS.md), [ROADMAP.md](ROADMAP.md) |
| Any agent or developer | [MASTER.md](MASTER.md) → [AGENTS.md](AGENTS.md) → [PERMISSIONS.md](PERMISSIONS.md) → [PROJECT_STATE.json](PROJECT_STATE.json) |
| Looking for a requirement | [requirements/COVERAGE.md](requirements/COVERAGE.md) |
| Looking for the original plan | [docs/source-plan/](docs/source-plan/SOURCE_PLAN.md) |

## Checks

Needs Python 3.11 and nothing else:

```bash
python3 scripts/repo_check.py            # validate governance files, schemas, task graph, links, source hash
python3 scripts/repo_check.py --render   # regenerate requirements/COVERAGE.md after editing requirements.json
```

CI runs the same check on every push ([.github/workflows/repo-check.yml](.github/workflows/repo-check.yml)).

## Expectations and limits

- Results from the demo rule pack are `DEMO_NON_REGULATORY` and never count as code compliance.
- No jurisdiction is supported professionally until its sources are licensed, verified and reviewed by an
  accountable engineer (Saudi Arabia first, then UAE, then Egypt).
- DWG, Revit, Navisworks and AI provider integrations need licences and approvals that are still pending.
