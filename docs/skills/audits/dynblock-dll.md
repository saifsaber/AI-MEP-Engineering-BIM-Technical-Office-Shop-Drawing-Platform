# Audit: `cad-edit/dotnet/dynblock/bin/dynblock.dll` (xy425yi/claude-cad-skill @ `54c95bc1fd90`)

- **Date:** 2026-10-05 · **Method:** metadata inspection with [dnfile](https://github.com/malwarefrank/dnfile) 0.18.0 (MIT),
  following the reuse-first method. Not a full IL decompilation.
- **File:** 12,800 bytes · SHA-256 `9521bc8e53b5c45a8773d4519466e031c687cad39ff3dd944393ed192224de52`
- **Upstream path:** `skills/cad-edit/dotnet/dynblock/bin/dynblock.dll` in https://github.com/xy425yi/claude-cad-skill at commit `54c95bc1fd90`

## Findings
| Check | Result |
|---|---|
| Assembly references | `System.Runtime`, `System.Collections`, `Acdbmgd`, `accoremgd` (AutoCAD 2027 / R26) only |
| Network, file system, processes, reflection loading | **None**: no `System.Net`, `System.IO`, `System.Diagnostics.Process` or `Assembly.Load` type references |
| Native calls (P/Invoke / ImplMap) | **None** |
| Embedded resources | **None** |
| Types | `Dyn`, `Tbl` (same as `Dyn.cs`, `Tbl.cs`) |
| Methods | 24, **identical set** to the shipped source (`A, Args, ColW, Cols, DelCols, DelRows, DynAllowed, DynGet, DynReset, DynSet, DynUpdate, Get, GetText, I, InsRow, Log, Ref, Regen, RowH, Rows, Set, SetRowH, SetVal, XrefPath`) |
| External calls | AutoCAD transactions, block/table/dynamic-block properties, xref path, editor messages, `Convert` |

**Conclusion:** low risk. It does what its source says: AutoLISP functions for dynamic blocks, tables and xref paths
inside AutoCAD. It targets AutoCAD 2027; other releases need a rebuild from `Dyn.cs`/`Tbl.cs` anyway.

## Status
Restoring the binary into the repository was blocked by the session's automatic permission check. To restore:
download it from the upstream path above, check that its SHA-256 equals the value above, and add it to
`third_party/skills/xy425yi__claude-cad-skill/skills/cad-edit/dotnet/dynblock/bin/` and
`.claude/skills/cad-edit/dotnet/dynblock/bin/`. Our policy already allows it: `PROVENANCE.json` lists the path and hash under
`audited_binaries`, and `scripts/repo_check.py` accepts a vendored binary only if its SHA-256 matches an audited entry.
A second restore attempt, made with Saif's explicit approval, was also blocked by the session's permission check. For full assurance, decompile with ILSpy (MIT) and diff against the source, or
build from source for the target AutoCAD release.
