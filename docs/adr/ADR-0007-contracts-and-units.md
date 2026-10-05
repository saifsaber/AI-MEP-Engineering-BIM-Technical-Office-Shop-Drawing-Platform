# ADR-0007 — Shared contracts: Pydantic source, published JSON Schema, closed unit table

- **Status:** Proposed (T-002, 2026-10-05; revised after review `reports/reviews/T-002.md`); reviewed at the M0 exit
  with ADR-0002..0005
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
| Validating the published schemas | jsonschema (Python, MIT), ajv (npm) | **jsonschema** for the parity tests: same toolchain as the models |
| Dependency licence/advisory check | pip-audit, OSV API | **Small stdlib script** (`tools/dependency_audit.py`) over the PyPI JSON API, the same advisory data pip-audit's PyPI service uses; api.osv.dev is not reachable from this environment, and pip-audit pulls in about ten packages |

## Decision
1. **Authoring source:** Pydantic v2 models in `packages/contracts/src/mep_contracts/` (frozen, `extra="forbid"`).
2. **Published contract:** JSON Schema 2020-12 exported to `schemas/contracts/v1/*.schema.json` (21 schemas). CI runs
   `python -m mep_contracts.export --check`: the committed schemas must match the models, and a breaking change needs a
   new major version folder plus consumer migration. This deviates from p.78's "schemas first, generated consumers"
   wording only in direction (model → schema); the schema remains the published, versioned artifact.
3. **Compatibility mode: BACKWARD.** Stored records and events are read by newer code, so every document valid under an
   older v1 schema must stay valid, with the same meaning, under a newer one.
   - Breaking: removing a property, making one required, narrowing a type (also in list items, map values and
     `anyOf` branches), removing enum values, changing a `const` or a **default** (e.g. `dry_run` true → false),
     tightening a constraint (pattern, format, length, range, item count, `additionalProperties`) and adding a rule.
   - Allowed: adding an optional property, widening a type, adding an enum value, making a property optional, removing
     a rule. Consumers are therefore upgraded before producers.
   - **v1 is frozen when T-002 is verified.** Before that it is unreleased, and the review rework reshaped it once
     (the detector reported 76 breaking differences against `001fb59`; none had consumers).
4. **Cross-field rules are published too** (`_schema.py`, `if`/`then` in `allOf`). The Check envelope, the per-unit
   basis, non-negative magnitudes, command operations and results, engine run status, As-Built evidence, baselines,
   traces, loads, revisions, artifacts and jobs are enforced by the published schemas as well as by Python
   (`tests/test_json_schema_parity.py`). **Python-only** (JSON Schema cannot compare two fields or convert units):
   P ≤ S and P = PF × S for loads; `supersedes_revision` earlier than `revision`; a new `after_revision` for APPLIED
   and none for ROLLED_BACK; change-set target ≠ base; unique native bindings; and everything that needs model context
   (`validate_command`), history (`evolve`, `split`, `replace`, `restore`) or several documents (`evaluate_gate`).
5. **Quantities:** closed unit table (`unit` and `basis` are enums in the schema); `Quantity(value, unit, basis)`;
   basis required for length, voltage and power; W/VA/var are separate dimensions; values are real numbers (not text
   or booleans) and finite; conductor cross-sections use mm²; `mOhm` is milliohm. Physically non-negative magnitudes
   are rejected when negative: area, cross-section, apparent power, illuminance, luminous flux, colour temperature,
   frequency, route/conductor-loop/allowance lengths, rated/connected active power. These are physical invariants,
   not engineering limits; signed bases (modeled elevation, measured power, reactive power) keep their sign.
6. **Rules carried by the contracts (tested, mutation-checked):**
   - **Check envelope (ADR-0004):** UNVERIFIED → BLOCKED + `CODE_VERIFICATION_REQUIRED`; an unresolved conflict →
     BLOCKED; NOT_APPLICABLE needs evidence; a required check names its gate and objects. The gate is evaluated per
     gate (engineering compliance or package completeness, never averaged) for one revision, baseline set and input
     snapshot; approvals bound to other inputs are invalidated.
   - **Objects:** identity and category are preserved by `evolve`, which never undeletes or moves stage or lifecycle
     backwards. A semantic change drops approvals and needs re-verification of As-Built. `split` and `replace` create
     new identities with lineage, close the parent, and never copy loads, approvals, As-Built data or native
     bindings. Native IDs are bindings.
   - **BIM commands:** validated against model context (model, revision, element, host, level, family and type,
     circuit voltage and phases), and they fail closed for every operation that sets a circuit. Dry run is the
     default. Results follow status rules, including `rollback_status`.
   - **Engine runs:** professional runs need a pinned baseline and never use a demo rule pack (flag or name). Results
     are typed (a quantity, non-numeric text or a check). Provenance records method, catalog and limitations. A blocked
     run returns no results, and a completed run carries no blocker.
   - **Change sets:** impact counts come from unique IDs and are unknown (not zero) when comparison failed. A change
     set is bound to its base revision and records rejections.
   - **Traces and platform entities:** class A trace steps never call AI. Issued revisions and artifacts carry their
     approvals.
7. **No engineering limits are invented** in the contracts: voltage compatibility is exact nominal equality, and the
   power factor is never assumed.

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
| jsonschema | 4.26.0 | MIT | tests (validates the published schemas) |
| jsonschema-specifications | 2025.9.1 | MIT | tests (jsonschema) |
| referencing | 0.37.0 | MIT | tests (jsonschema) |
| attrs | 26.1.0 | MIT | tests (jsonschema) |
| rpds-py | 2026.9.1 | MIT | tests (jsonschema) |
| setuptools | 84.0.0 | MIT | build only (`pyproject.toml`); 80.9.0 was replaced because PyPI lists PYSEC-2026-3447 / GHSA-h35f-9h28-mq5c, fixed in 83.0.0 |

- **Exact versions and hashes:** `packages/contracts/requirements-dev.lock` (SHA-256 of every release file). CI
  installs with `pip install --require-hashes`.
- **Security vetting:** `tools/dependency_audit.py` reports licence and known advisories for every lock and build pin.
  On 2026-10-05 it reported 0 advisories. CI runs it, so a new advisory fails the build.

## Consequences
Downstream tasks (T-003…T-009) import these models or validate against the published schemas. Changing a contract
goes through the Architect/integrator and this compatibility check (AGENTS.md rule 3). Non-Python producers must
validate against the published schemas and must not rely on them for the Python-only rules listed in decision 4; a
service boundary that accepts such documents validates them through this package.
