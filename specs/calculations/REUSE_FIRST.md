# T-008 reuse-first research

## Existing project skill

`.claude/skills/power-calc-crosscheck/SKILL.md` already defines the required policy:
our deterministic engine owns the product result; an external solver is only independent test evidence.

## GitHub candidates checked

### e2nIEE/pandapower
- Purpose: Python power-system modelling / load-flow tooling.
- Licence checked from repository: BSD 3-Clause.
- Current repository release observed during research: 3.5.5.
- Decision: good future independent witness under G-07 after pin/security review. Do not call it from production calculation code.

### dss-extensions/OpenDSSDirect.py
- Purpose: Python interface to the DSS-Extensions/OpenDSS engine.
- Licence file contains additional redistribution conditions; package metadata classifies it as `Other/Proprietary License`.
- Decision: do not auto-install under the permissive/LGPL standing grant. It may be reconsidered through an explicit licence review.

## Current slice

No external dependency is needed for CALC-DEMO-001. The production formula is standard-library deterministic code and the
test suite uses a separately written algebraic oracle. A future real T-008 lease should additionally cross-check the exported
network with a pinned pandapower version and store tool/version/settings as evidence.
