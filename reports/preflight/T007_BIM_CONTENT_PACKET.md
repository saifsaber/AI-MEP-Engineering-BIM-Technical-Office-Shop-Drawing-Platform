# T-007 preflight packet — BIM command/content validator

Status: **preflight only. Native Revit execution remains host/licence-gated.**

## Goal
Build the deterministic content-manifest and command-validation layer around the T-002 BimCommand contracts, while keeping
real Revit execution behind an explicit capability gate.

## Contract-side work that can start after T-002
- FamilyContentManifest with family/version/type identifiers;
- supported Revit host/version matrix fields;
- type vs instance parameter declarations;
- connector definitions (domain, voltage basis, phases, direction);
- hosting requirements;
- approved/experimental state and content hash;
- deterministic resolver from intent/content ID to BimCommand fields;
- command preflight aggregation using the existing Check envelope.

## Mandatory negative cases
- same display name but wrong family GUID/content ID;
- requested type not present in family version;
- type/instance parameter binding mismatch;
- incompatible voltage basis/value/phases;
- deleted/missing host;
- stale model revision;
- unsupported Revit host version;
- unapproved content version.

## Native host interface
Define an adapter boundary only; do not fabricate execution:
```
validate(command, snapshot) -> findings
dry_run(command) -> BimCommandResult
apply(command) -> BimCommandResult
readback(command_id/native_binding) -> evidence
rollback(receipt) -> result
```

If no licensed host is available, native tests return/report BLOCKED_HOST_UNAVAILABLE and the task cannot claim the native
place/readback/rollback acceptance has passed.

## Suggested commit sequence
1. **T007-A family/content manifest schemas**.
2. **T007-B resolver + deterministic validation**.
3. **T007-C capability matrix / host gate**.
4. **T007-D fake adapter for contract tests only**, clearly labelled and never used as host evidence.
5. **T007-E licensed-host spike** only after D-04/host approval.
6. Independent BIM/security review.

## Keep separate
- Existing T-002 BimCommand models remain canonical; do not fork them.
- A fake adapter may test orchestration but cannot satisfy the real-host acceptance criterion.
- Do not add Revit SDK/package installs until the licence/host path is authorised.
