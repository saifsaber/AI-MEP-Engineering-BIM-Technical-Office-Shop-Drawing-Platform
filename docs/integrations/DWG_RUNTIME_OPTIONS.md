# DWG runtime options

This document is a product-architecture view of the E-009 research. It is not a licence grant.

## Adapter principle

The platform must treat DWG runtimes as replaceable licensed capabilities behind one boundary:

```
inspect(input_file) -> capability/loss report
open(input_file) -> native session
dry_run(commands) -> diff/evidence
apply(commands) -> new output
readback(output) -> native bindings/evidence
reconcile(work_item_or_host_receipt) -> final state
```

Canonical platform object IDs remain independent of:
- AutoCAD handles;
- ODA object IDs;
- APS work-item IDs.

Those values are native bindings/evidence only.

## Supported strategic options

### APS AutoCAD Automation

Best for:
- cloud batch DWG automation;
- scalable, isolated jobs;
- Autodesk-engine execution.

Requires:
- APS application/team;
- current billing/free-tier understanding;
- D-03 cloud-data approval for any non-synthetic file;
- version-pinned Activity/AppBundle/engine.

### Local AutoCAD bridge

Best for:
- private/local customer drawings;
- direct AutoCAD plugin readback;
- workflows requiring desktop-host behavior.

Requires:
- licensed Windows AutoCAD installation;
- signed/hardened plugin deployment;
- monitored worker/lease/reconciliation model;
- host recovery testing.

### ODA Drawings SDK

Best for:
- vendor-neutral server/SaaS DWG access;
- applications that need read/create/edit/save without Autodesk cloud runtime.

Requires:
- appropriate ODA membership/licence;
- explicit redistribution/SaaS rights for the selected tier;
- separate engineering validation against the fixture set.

## No hidden fallback

If a project's allowed DWG runtime is unavailable, unlicensed, disallowed by data policy, or lacks required fidelity, return a typed **BLOCKED** capability result.

Never:
- silently use a different country/customer cloud path;
- rename DXF support as DWG support;
- treat viewing/derivative conversion as edit/round-trip support.
