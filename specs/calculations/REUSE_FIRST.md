# T-008 reuse-first research

## Existing project skill

`.claude/skills/power-calc-crosscheck/SKILL.md` already defines the required policy:
our deterministic engine owns the product result; an external solver is only independent test evidence.

## GitHub candidates checked

### e2nIEE/pandapower
- Purpose: Python power-system modelling / load-flow tooling.
- Licence checked from repository: BSD 3-Clause.
- Current repository release observed during research: 3.5.5.
- Decision: adopted as an **independent witness only**, pinned to 3.5.5 in `engines/calculations/requirements-crosscheck.lock`.
- It is never imported by production calculation code; CI may install it only for the witness test.

### dss-extensions/OpenDSSDirect.py
- Purpose: Python interface to the DSS-Extensions/OpenDSS engine.
- Licence file contains additional redistribution conditions; package metadata classifies it as `Other/Proprietary License`.
- Decision: do not auto-install under the permissive/LGPL standing grant. It may be reconsidered through an explicit licence review.

## Current slice

No external dependency is needed for the product calculation. The production formula is standard-library deterministic code and the
test suite uses a separately written algebraic oracle. A second optional test now cross-checks the same fixture with pinned pandapower 3.5.5,
asserts the tool version, and accepts only a small solver-vs-approximation tolerance. Tool/version/settings are evidence, never design authority.
