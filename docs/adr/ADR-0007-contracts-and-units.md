# ADR-0007 — Shared contracts: Pydantic source, published JSON Schema, closed unit table

- **Status:** Proposed (T-002, 2026-10-05); reviewed at the M0 exit with ADR-0002..0005
- **Plan refs:** pp.24–29, 36–37, 42, 111; requirements REQ-C01, C02, C03, C05, C08, C09, C22, C28

## Context
T-002 must fix typed, versioned contracts before dependent modules start (p.111): canonical object with lifecycle
facets, quantities with units and basis, connectors, baseline set, BIM command/result, change set and events, engine
envelopes, Check envelope, trace record, and the first platform entities (E-002).

## Reuse-first research (G-04)
| Need | Candidates looked at | Decision |
|---|---|---|
| Typed models + JSON Schema | Pydantic v2 built-in `model_json_schema` | **Use** (already chosen in ADR-0002) |
| TypeScript types for the web app | pydantic-to-typescript / json-schema-to-typescript | **Later (T-004)**, generated from the published schemas |
| Units | pint + pydantic-pint | **Rejected for contracts**: W, VA and var share one physical dimension in pint and convert silently, and pint has no notion of basis (route vs loop length, line-to-line vs line-to-neutral). The plan requires keeping them apart (p.24) |
| Breaking-change detection | json-schema-diff-validator (npm), Rust/Java crates | **Small in-repo check** (`export.breaking_changes`): our rules are few, and it avoids a second toolchain in CI |

## Decision
1. **Authoring source:** Pydantic v2 models in `packages/contracts/src/mep_contracts/` (frozen, `extra="forbid"`).
2. **Published contract:** JSON Schema exported to `schemas/contracts/v1/*.schema.json` (20 schemas). CI runs
   `python -m mep_contracts.export --check`: committed schemas must match the models; removing or narrowing fields,
   making fields required, or removing enum values/definitions is **breaking** and needs a new major version folder
   plus consumer migration. Additive optional fields are allowed. This deviates from p.78's "schemas first, generated
   consumers" wording only in direction (model → schema); the schema remains the published, versioned artifact.
3. **Quantities:** closed unit table; `Quantity(value, unit, basis)`; basis required for length, voltage and power;
   W/VA/var are separate dimensions; non-finite values rejected; conductor cross-sections use mm² as base unit.
4. **Rules carried by the contracts (tested):** Check envelope consistency and the issue gate (ADR-0004); identity is
   preserved by `evolve`, splits record lineage, deletion is a tombstone; As-Built needs evidence and a verifier; native
   IDs are bindings; BIM commands are validated against model context (host, level, family approval/type, circuit
   voltage/phases, model revision); dry runs never change the revision; applied results need readback evidence;
   professional engine runs need a pinned baseline and never use the demo rule pack; blocked runs return no results;
   impact counts come from unique IDs and are unknown (not zero) when comparison failed; class A trace steps never call AI.
5. **No engineering limits are invented** in the contracts: voltage compatibility is exact nominal equality.

## Dependencies (grant G-07: free, open-source, vetted, pinned)
| Package | Version | Licence | Use |
|---|---|---|---|
| pydantic | 2.13.5 | MIT | runtime |
| pydantic_core | 2.46.5 | MIT | runtime (pydantic) |
| annotated-types | 0.8.0 | MIT | runtime (pydantic) |
| typing-extensions | 4.16.0 | PSF-2.0 | runtime (pydantic) |
| typing-inspection | 0.4.4 | MIT | runtime (pydantic) |
| pytest | 9.1.1 | MIT | tests |
| pluggy | 1.6.0 | MIT | tests |
| iniconfig | 2.3.0 | MIT | tests |
| packaging | 26.3 | Apache-2.0 OR BSD-2-Clause | tests |
| Pygments | 2.21.0 | BSD-2-Clause | tests |

Exact versions: `packages/contracts/requirements-dev.lock`.

## Consequences
Downstream tasks (T-003…T-009) import these models or validate against the published schemas. Changing a contract
goes through the Architect/integrator and this compatibility check (AGENTS.md rule 3).

## Independent-review hardening (T2-R01..R04)

The first independent review tightened four unsafe representable states without adding engineering limits:
- active/apparent power facts must share a basis, and a supplied power factor must agree with P/S;
- electrical model-context voltage quantities and phase counts are validated at the boundary;
- a non-draft artifact must carry manifest, QA-check and authorised-approval references;
- baseline component identities and workflow version cannot be empty.

The workflow layer remains responsible for proving QA freshness and approval authority; the contract only prevents an
issued/non-draft artifact from existing with no evidence references at all.
