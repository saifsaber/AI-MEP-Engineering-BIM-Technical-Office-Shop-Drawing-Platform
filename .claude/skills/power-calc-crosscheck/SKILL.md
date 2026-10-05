---
name: power-calc-crosscheck
description: >
  Cross-check this project's deterministic electrical calculation results (load flow, voltage drop, short circuit) on
  a low-voltage building network against an independent open-source tool (pandapower or OpenDSS, optionally driven
  through the vendored PowerMCP servers), as test evidence. TRIGGER when: writing or reviewing calculation-engine
  tests, building golden cases, investigating a numerical disagreement, or preparing calculation evidence for review.
  Never use it to produce design results or limits.
---

# Independent calculation cross-check (plan pp.57–58: "cross-tool comparison")

Original project skill, written for this repository. It adapts general ideas seen in public power-system agent
material (do the simple base case first, map observations to actions) and copies no third-party text.

## Rules
- The product's numbers come from **our** engine. The external tool is a witness for tests, never a source of design
  values, limits or missing inputs.
- Expected values for golden tests must not be produced by calling the function under test (plan p.88).
- Thresholds (voltage-drop limits, fault ratings) come only from the pinned, verified project baseline. Without one,
  report `NOT_EVALUATED` / `CODE_VERIFICATION_REQUIRED` and compare numbers only.
- pandapower/OpenDSS are not installed by default. Installing them or running PowerMCP follows PERMISSIONS
  (grant G-07: free open-source packages after vetting, pinned and recorded); vetting must meet all G-07 conditions. PowerMCP is in
  `third_party/skills/power-agent__powermcp/` (MIT).

## Steps (simplest first)
1. **Export the case** from one calculation snapshot: source impedance or fault level, buses, cables (R, X per km,
   length, basis), loads (P, Q or PF, phases). Units in SI with an explicit basis. Note the snapshot hash.
2. **Build the equivalent network** in the external tool. Check bus/branch/load counts match the snapshot exactly.
3. **Base case first**: run a balanced load flow. Compare total load, branch currents and bus voltages before any fault study.
4. **Then advanced studies**, only if the base case agrees: per-circuit voltage drop along the route, then
   short-circuit currents for the supported cases.
5. **Compare** with tolerances written in the test policy (absolute and relative per metric, with a reason).
   Store both results, the tool name, version and settings in the evidence folder of the task.

## Observation → action
| Observation | Action |
|---|---|
| Element counts differ between snapshot and external model | Fix the export; do not compare results yet |
| Base load flow totals disagree beyond tolerance | Open a defect on load aggregation/units; stop advanced studies |
| External solver does not converge | Check topology (cycles, disconnected buses, missing source) before blaming either tool |
| Voltage drop disagrees, currents agree | Check route length basis (route vs conductor loop), R/X units, power factor sign |
| Fault current disagrees | Check source impedance assumption, cable impedance temperature basis, method differences; document, don't tune |
| Input missing (fault level, earthing system, cable data) | Our engine must return `BLOCKED` with the missing field; raise an RFI. Never fill it from the external tool |
| Results agree within tolerance | Attach as evidence; it supports, but does not replace, independent engineering review |
