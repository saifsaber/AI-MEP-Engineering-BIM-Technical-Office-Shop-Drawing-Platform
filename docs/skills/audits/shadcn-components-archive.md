# Audit: `web-artifacts-builder/scripts/shadcn-components.tar.gz` (anthropics/skills @ `8a1541c4a3ff`)

- **Date:** 2026-10-05 · **Method:** `tar -tzvf` listing of names, sizes and permissions (not extracted).
- **File:** 19,967 bytes · SHA-256 `1296f069e825de7933de7e8ac63672495cacce3f88f2dc45554dbcddbcbca60f`
- **Location:** `third_party/skills/anthropics__skills/skills/web-artifacts-builder/scripts/` (Priority 2, not auto-loaded)

## Findings
| Check | Result |
|---|---|
| Content | 49 entries: `components/ui/*.tsx` (shadcn/ui React components), `lib/utils.ts`, `hooks/use-toast.ts` |
| Executables / scripts | None (no executable bits, no shell, Python or binary files) |
| Size | All entries are small text sources (largest 8.6 KB) |

**Conclusion:** low risk. It is an archive of UI source files that the upstream skill unpacks into a scaffolded web
app. Licence: Apache-2.0 (the skill's `LICENSE.txt`). If the product uses shadcn/ui, add it from the official
registry with pinned versions instead of this archive.
