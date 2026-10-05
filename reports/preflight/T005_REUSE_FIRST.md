# T-005 reuse-first research

Research date: 2026-10-05.

## Existing project references

The repository already contains vetted CAD/DWG-related skills under `.claude/skills`. Their standing rule applies here:
source handles and native IDs are evidence/bindings, not canonical platform identity, and unsupported entities/losses must be reported.

## GitHub sweep

### newfie-stack/cad-skills-library
- Useful subject matter: CAD drafting patterns, geometry conventions and schema-first validation.
- A clear repository licence file was **not found** during review.
- Decision: do not vendor, copy or derive code/text from it. Only general CAD principles already independently present in this project are followed.

### ezdxf
- Already reviewed elsewhere in this project as MIT and selected for T-009 draft DXF writing.
- Decision for T-005: **do not add it yet**. The narrow synthetic import fixture is intentionally parsed by the dependency-free reader so
  capability/loss behavior is completely visible. A future production DXF adapter may use a vetted pinned ezdxf version behind the same audit contract.

## Resulting implementation rules

- import capability/loss report is explicit;
- scale must come from DXF units or explicit known-dimension evidence;
- unsupported entities never disappear silently;
- space proposals receive deterministic candidate IDs separate from source handles;
- open/degenerate candidates cannot be confirmed;
- a real Space object ID appears only after explicit confirmation.
