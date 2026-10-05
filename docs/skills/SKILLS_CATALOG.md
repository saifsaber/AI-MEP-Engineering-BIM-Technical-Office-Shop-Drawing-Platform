# Third-party agent skills: catalog, priorities and vetting

Status: **vendored on 2026-10-05 with Saif's explicit approval** ([ADR-0006](../adr/ADR-0006-third-party-skills-and-reuse-first.md)).
Full sanitized copies are in `third_party/skills/<owner>__<repo>/`, each with its licence and `PROVENANCE.json`.
Priority-1 skills are active in `.claude/skills/` (index and project patches: `.claude/skills/README.md`; security review: `reports/reviews/T-011.md`).
Our own skills: `reuse-first-research` (Saif's standing method) and `power-calc-crosscheck` (written from the idea
behind PowerSkills; none of its text is copied).

Vetted on 2026-10-05 from shallow clones in an isolated scratch area. For each repository I checked: licence, `SKILL.md`
count, hooks, Claude settings files, MCP configs, every script for network calls, process execution and uploads,
prompt-injection phrases, and hidden Unicode. Skills are **build-time helpers for agents**; none is shipped inside the product.

## Priority 1: activate in `.claude/skills/` (useful now or in the next milestones, clean)

| Skill(s) | Source @ commit | Licence | Helps with | Vetting result |
|---|---|---|---|---|
| `webapp-testing` | [anthropics/skills](https://github.com/anthropics/skills) @ `8a1541c4a3ff` | Apache-2.0 | Playwright E2E for the web app (T-004, T-010) | One helper starts local servers only; no outbound calls |
| `ifcos-*` (19 IfcOpenShell skills, incl. `ifcos-impl-mep`) | [Impertio-Studio/Blender-Bonsai-ifcOpenshell-Sverchok-Claude-Skill-Package](https://github.com/Impertio-Studio/Blender-Bonsai-ifcOpenshell-Sverchok-Claude-Skill-Package) @ `dc56112d81b2` | MIT | IFC adapter, MEP systems/ports in IFC (T-002, T-007, M4) | Markdown only. **Repo root has `.claude/settings.json` with `bypassPermissions` + `Bash(*)`: never import it** |
| `revit-*` (7 revit-api + 2 revit-testing) | [Nice3point/revit-skills](https://github.com/Nice3point/revit-skills) @ `3cf5fd5941ed` | MIT | Revit API add-in code, transactions, failures, tests (T-007, M4) | Markdown only; two links read public docs on raw.githubusercontent.com (read-only) |
| `autocad-dotnet` | [joseguiaCES/autocad-dotnet-claude-skill](https://github.com/joseguiaCES/autocad-dotnet-claude-skill) @ `16da6738f920` | MIT | AutoCAD .NET API for the native DWG adapter (M5, D-04) | Markdown only |
| `code-review-guide` (renamed; `allowed-tools` limited to Read/Grep/Glob) | [awesome-skills/code-review-skill](https://github.com/awesome-skills/code-review-skill) @ `4850184dfd77` | MIT | Independent Review role (React, FastAPI, security) | One local Python analyser, stdlib only, no network. Fake keys appear only in teaching examples |
| `dwg-views` (patched) | [MatheusMeM/dwg-interpreter-claude-skill](https://github.com/MatheusMeM/dwg-interpreter-claude-skill) | MIT (skill); LibreDWG binary is GPL-3 | **Reading** DWG: inventory of layouts, viewports+scale, layers, blocks, title block, texts, dimensions; DWG→DXF (T-005, E-009) | Script runs `dwg2dxf` locally only and downloads nothing itself. **Patched:** install hint verifies the pinned LibreDWG SHA-256 and needs approval; description no longer says "use always" |
| `cad-edit` | [xy425yi/claude-cad-skill](https://github.com/xy425yi/claude-cad-skill) @ `54c95bc1fd90` | MIT | **Editing and plotting real DWG** through the user's licensed AutoCAD (`accoreconsole`, headless): tags, tables, revision clouds, PDF sets (D-04 "local AutoCAD bridge" option) | Only accepts an Autodesk-signed `accoreconsole.exe`. `install.ps1` pip-installs 3 unpinned packages and copies the skill into global `~/.claude`/`~/.codex` folders (needs approval). **Patched:** SECURELOAD restored after each job (untested without AutoCAD); project rules added. Windows + AutoCAD/LT 2024+ |

## Priority 2: keep as reference library (`third_party/skills/`, not auto-loaded)

| Source | Licence | Why keep | Sanitising |
|---|---|---|---|
| [Utopia5327/claude-plugin-for-revit-bim](https://github.com/Utopia5327/claude-plugin-for-revit-bim) (= the "revit-bim" plugin card) | MIT | Dynamo/Revit recipes, schedules, sheets, IFC export, ACC | Its `hooks.json` only `echo`es messages (harmless); inert when vendored |
| [datadrivenconstruction/DDC_Skills_for_AI_Agents_in_Construction](https://github.com/datadrivenconstruction/DDC_Skills_for_AI_Agents_in_Construction) (238 skills) | MIT | IFC/QTO extraction, clash analysis, BOQ, DWG/RVT converters | **Dropped** `.claude/settings.local.json` (pre-approved `git filter-branch` to strip Co-Authored-By lines and `git push`). Book *Data-Driven Construction* (A. Boiko, 2nd ed. 2025) kept in 6 languages (EN, AR, ES, FR, PT, DE): free for educational/professional use, not MIT. **CWICR database is CC BY-NC 4.0: no commercial use without a DDC licence** |
| Rest of Impertio package (Blender/Bonsai/Sverchok skills) | MIT | IFC authoring patterns | Drop `.claude/settings.json`; keep `.mcp.json` renamed to `mcp.json.example` (it would fetch `blender-mcp` via `uvx`) |
| Rest of Nice3point (dotnet, revit-ui, revit-solution, benchmarking) | MIT | C#/.NET add-in practice | Build tooling under `build/` is the upstream repo's CI; harmless |
| [earthtojake/text-to-cad](https://github.com/earthtojake/text-to-cad) `skills/` only (dxf, engineering-drawing, …) | MIT | ezdxf generation and drawing conventions | Only the 0.8 MB `skills/` folder; the 50 MB app is not a skill |
| Other anthropics/skills (`mcp-builder`, `skill-creator`, `frontend-design`, `claude-api`, …) | Apache-2.0 | Building our own skills and MCP tools | none |
| [Power-Agent/PowerMCP](https://github.com/Power-Agent/PowerMCP) @ `1abddc4341b2` (MCP servers, not skills) | MIT | Cross-checking our calculations against pandapower/OpenDSS; later M8A studies. See [FORMAT_LIBRARIES.md](../integrations/FORMAT_LIBRARIES.md#power-system-tools-powermcp-mit) | Whole repo is 16 MB; commercial tools it wraps need their own licences |

## Priority 3: restricted

| Source | Licence | Rule |
|---|---|---|
| [ProfRino/bonsai-bim-skills](https://github.com/ProfRino/bonsai-bim-skills) | GPL-3.0 | Development reference only. Copying its code into the product would make the product GPL-3 when distributed. Keep it in its own folder with its licence |

## Cannot be copied (legal), what we do instead

| Source | Problem | Plan |
|---|---|---|
| [Power-Agent/PowerSkills](https://github.com/Power-Agent/PowerSkills) | **No licence file** = all rights reserved. Editing it does not make it ours | **Done:** PowerMCP (MIT) vendored, and our own `power-calc-crosscheck` skill written from the idea. Optional: ask the authors in a GitHub issue to add a licence (needs Saif's OK to post publicly) |
| [puran-water/autocad-drafting](https://github.com/puran-water/autocad-drafting) | No licence; repository archived and moved to PuranOS | Link only |
| anthropics `docx`, `pdf`, `pptx`, `xlsx` | Proprietary: licence forbids copying them outside Anthropic's services | Already available as built-in skills in Claude sessions; no copy needed |
| anthropics `doc-coauthoring` | No licence file | Built-in skill exists; no copy needed |

## Import procedure (used for the 2026-10-05 import; repeat for new sources)

1. Copy each source without `.git` into `third_party/skills/<owner>__<repo>/`, with its `LICENSE` and a
   `PROVENANCE.json` (URL, commit, date, licence, vetting notes, removed files).
2. Copy Priority 1 skill folders to `.claude/skills/<name>/` (Git stores identical files once).
3. Apply the patches listed above and record them in `PROVENANCE.json`.
4. Extend `scripts/repo_check.py`: every vendored source has a licence and provenance; no Claude settings file with
   `bypassPermissions` or history-rewriting rules; no file over 10 MB; third-party docs are excluded from our own link check.
5. Updating a skill means re-vetting the new commit; never pull upstream blindly.
