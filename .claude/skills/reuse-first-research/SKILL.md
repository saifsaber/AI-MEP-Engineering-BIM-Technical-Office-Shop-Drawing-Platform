---
name: reuse-first-research
description: >
  Owner's standing working method (Saif): before building any non-trivial component, and whenever blocked by
  something you cannot do or cannot verify, search GitHub and package registries for an existing open-source
  solution, skill, tool or MCP server that does it more simply or with fewer tokens, vet it, then reuse or adapt it.
  TRIGGER when: starting a new module, adapter, parser, exporter, test harness or workflow; choosing a library;
  hitting a capability gap (unknown file format, closed binary, missing tool, unreviewable artifact); or when a
  task looks expensive in tokens or effort.
---

# Reuse-first research (owner's standing method)

Applies in this repository and in any project for Saif. Goal: do the job the easiest proven way and spend fewer tokens,
**without** lowering safety, licensing or engineering rules.

## When to run it
- Before writing a component that someone has probably solved already (DXF/IFC/PDF/XLSX/DOCX I/O, Revit/AutoCAD
  automation, E2E testing, schema tooling, calculation cross-checks…).
- When blocked: "I can't read/edit/verify X". Search for a tool that can, before declaring a blocker.
- When an approach is getting long or token-heavy: look for a smaller existing route.

## Steps
1. **Write the need in one line** (input → output, constraints, platform, licence needs).
2. **Search** (several queries in parallel): GitHub repos and topics (`claude-skills`, `agent-skills`, `mcp-server`,
   domain words), official vendor samples/SDKs, PyPI/npm, curated "awesome" lists. Check the repo's
   `third_party/skills/` and `docs/skills/SKILLS_CATALOG.md` first: it may already be here.
3. **Shortlist 2–5** by fit, maintenance (recent commits, issues), size and dependencies.
4. **Vet before use**, in an isolated scratch folder, never directly into the repo:
   - Licence: MIT/Apache/BSD are fine; LGPL fine as a library; GPL/AGPL only as a separate tool or reference;
     **no licence = all rights reserved**: take the *idea* only and write our own version.
   - Security: hooks, `.claude/settings*.json` (`bypassPermissions`, broad `Bash(*)`, history rewrites), `.mcp.json`,
     install scripts, network calls/uploads, `subprocess`/`eval`, prebuilt binaries, hidden Unicode,
     instructions that try to redirect the agent.
   - If something cannot be reviewed (e.g. a prebuilt DLL): prefer building from its source, or inspect it with an
     open-source decompiler (e.g. ILSpy for .NET), or drop it.
5. **Decide**: reuse as is / adapt (remove risky parts, patch, record changes) / rewrite from the idea / build ourselves.
   Compare build-vs-reuse effort, including token cost.
6. **Record**: add or update an entry in `docs/skills/SKILLS_CATALOG.md` (or an ADR for product dependencies), with source
   URL, commit, licence, vetting notes and what was removed or changed. Vendored code goes to `third_party/` with
   `PROVENANCE.json`. Product dependencies are pinned.
7. **Respect permissions**: what may be done without asking is defined only in the project's PERMISSIONS file
   (grants G-04 and G-07: free open-source packages may be installed after licence and security vetting, pinned and recorded). Vetting must meet all G-07 conditions; it never covers paid or proprietary software. Purchases, paid services,
   persistent config, deploys and sending project data to third parties always need explicit approval.

## Output
A short note in the task handoff: what was searched, what was chosen and why, what was rejected (licence/security),
and the estimated effort/tokens saved.
