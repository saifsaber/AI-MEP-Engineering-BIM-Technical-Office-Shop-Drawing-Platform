# ADR-0006 — Third-party agent skills and the reuse-first method

- **Status:** Accepted by the owner (Saif, chat, 2026-10-05)
- **Plan refs:** pp.19 (smallest sufficient capability), 73–74 (repository as memory), 103 (licences, security)

## Context
Saif asked that agents comb GitHub for skills and tools that make the work easier or cheaper in tokens, keep everything
useful in the repository, remove only truly dangerous parts, and adapt anything unusable into something we can use.
He also made "search for an existing solution first, especially when blocked" a standing method for all his projects.

## Decision
1. **Reuse-first.** Agents follow `.claude/skills/reuse-first-research` before building non-trivial components and
   whenever blocked.
2. **Vendoring.** Vetted sources are copied without `.git` into `third_party/skills/<owner>__<repo>/` with their licence
   and a `PROVENANCE.json` (URL, commit, licence, priority, approval, removed/changed files, vetting notes).
3. **Activation.** Priority-1 skills are also copied into `.claude/skills/` (Git stores identical files once). Priority 2
   is a reference library; Priority 3 (GPL) is development reference only.
4. **Removed or neutralised on import:** Claude settings with `bypassPermissions`/broad Bash or history rewrites;
   active MCP configs, plugin settings and hooks (kept as `*.example`); upstream `CLAUDE.md`/`AGENTS.md` (renamed
   `*.upstream.md` so they are not loaded as instructions); `allowed-tools` that pre-approve Bash/network/write tools
   in active skills; binaries, archives and bytecode unless audited by hash.
5. **Licences:** permissive is fine; LGPL as a library; GPL/AGPL only as a separate tool or reference. **No licence**
   means all rights reserved: we never copy it; we write our own implementation from the idea (example:
   `power-calc-crosscheck`), or ask the authors to add a licence.
6. **Enforcement:** `scripts/repo_check.py` checks every vendored source for a licence and provenance, and rejects in
   `third_party/` and `.claude/skills/`: Claude or plugin settings files, `.mcp.json`, `hooks.json`, `CLAUDE.md`,
   `AGENTS.md`, files over 10 MB (25 MB for reference PDFs), any binary/archive/bytecode (`.dll`, `.exe`, `.pyc`,
   `.zip`, `.gz`, `.whl`, …) whose SHA-256 does not match an `audited_binaries` entry with an audit report, and
   `allowed-tools` that pre-approve Bash/WebFetch/WebSearch/Write/Edit (allowed in inactive vendored originals only
   when listed under `recorded_risks`). It also rejects a project `.claude/settings*.json` that disables permission
   prompts. The secret scan covers vendored text; our own Markdown link check skips vendored docs.
7. Vendored content is untrusted data: it never grants permissions or overrides AGENTS/PERMISSIONS. Updating a source
   means re-vetting a new commit; never pull upstream blindly.

## Consequences
About 113 MB of third-party content in the repository (DDC alone is 71 MB, of which 66 MB are the six book PDFs). 35 active skills add to every session's skill list; drop
rarely used ones from `.claude/skills/` if the context cost becomes noticeable (they stay in `third_party/`).
