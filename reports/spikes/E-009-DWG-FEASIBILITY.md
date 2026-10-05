# E-009 — DWG feasibility spike

Status: **speculative research only**. No licensed native tool was installed or executed. E-009 remains dependency/owner-decision gated.

## Objective

Provide either:
1. native DWG round-trip evidence, or
2. a named blocker plus a concrete runtime/licensing alternative.

This spike currently satisfies **(2)** only.

## Named blockers

Native round-trip evidence is currently blocked by all of the following:

- **D-04 is pending**: Saif has not yet selected APS Automation vs local AutoCAD bridge vs ODA Drawings SDK.
- No approved paid licence/spend has been authorised for a DWG runtime.
- No APS application credentials or approved Autodesk team/billing context have been provided.
- No licensed local AutoCAD host has been assigned to this project.
- No approved customer DWG sample has been supplied; the repository must not assume rights to customer drawings.
- D-03 customer-data handling is also pending, so customer files cannot be sent to a cloud automation service by assumption.

Therefore this branch must not claim DWG read/write/round-trip PASS.

## Reuse-first / GitHub research

### Autodesk Platform Services — AutoCAD Automation API

Official APS documentation states that the Automation API can run Autodesk core products in the cloud; the AutoCAD Automation API can run custom add-ins/scripts to create, modify or process DWG files.

Official/public sample repositories found:
- `autodesk-platform-services/aps-design-automation-dotnet`
- `autodesk-platform-services/aps-design-automation-nodejs`
- legacy MIT sample `Autodesk-Forge/learn.forge.designautomation`
- legacy MIT example `Autodesk-Forge/forge-listlayers-designautomation`

Useful reusable patterns:
- AppBundle/Activity/WorkItem split;
- run a custom AutoCAD CRX/.NET command in the Autodesk engine;
- upload input → execute deterministic command → download result;
- inspect work-item logs and preserve engine/activity versions as evidence.

Do not copy old samples blindly: several legacy examples target older AutoCAD/.NET versions. Reuse architecture and current APS documentation, then pin a current engine during the real spike.

Current business-model note:
- APS moved paid APIs, including Automation, to a two-tier/free-plus-paid model.
- Automation API usage is rated; current exact account/team pricing must be read from the live APS pricing/account context at implementation time.
- This means a real spike needs an APS app + approved billing/data path, not just code.

### Open Design Alliance — Drawings SDK

Official ODA material states Drawings SDK can:
- access DWG/DGN data;
- create/edit standard DWG objects;
- save to supported DWG versions.

ODA pricing/membership material states:
- DWG is included in the standard SDK membership offerings;
- Web/SaaS use is permitted under Sustaining/Founding-level licensing;
- current public pricing shows a Sustaining tier with first-year and recurring annual fees; exact order/contract terms must be confirmed before adoption.

Implication:
- technically suitable for vendor-neutral DWG read/edit/save;
- not a free/open-source runtime;
- cannot be installed or redistributed until licensing is explicitly approved.

### Local AutoCAD bridge

Autodesk AutoCAD exposes .NET/ObjectARX/AutoLISP APIs and is the most direct native local-host option.

Advantages:
- customer files can remain on the approved workstation/network;
- true AutoCAD-native read/edit/save behavior;
- ideal for host-level round-trip/readback tests.

Constraints:
- requires a licensed Windows AutoCAD host and a compliant named-user/Flex/subscription setup;
- unattended/server-style use must be reviewed against the selected Autodesk licensing model rather than assumed;
- operational scaling is harder than APS;
- host hardening, plugin signing, SECURELOAD behavior and recovery must be tested on the real machine.

## Decision matrix

| Path | Native DWG engine | SaaS fit | Keeps files local | Licence/spend gate | Best fit |
|---|---|---:|---:|---|---|
| APS AutoCAD Automation | Autodesk AutoCAD cloud engine | Strong | No | APS billing + D-03/D-04 | cloud batch automation |
| Local AutoCAD bridge | Installed AutoCAD | Limited / host-managed | Yes | AutoCAD licence + Windows host + D-04 | local/private customer data |
| ODA Drawings SDK | ODA DWG engine | Strong with proper membership | Can | ODA membership + D-04 | vendor-neutral SaaS/runtime |

## Recommended decision rule

Do not pick a single universal DWG engine yet.

1. If Saif approves cloud processing for the first project and APS credentials/billing are available, run the **first synthetic spike on APS AutoCAD Automation** because it gives Autodesk-engine evidence without maintaining a desktop host.
2. If project/customer data must remain local, use a **local AutoCAD bridge** and keep APS disabled for those files.
3. Consider **ODA Drawings SDK** if vendor-neutral SaaS processing becomes a product requirement and the membership cost/licence terms are acceptable.

The platform adapter contract should remain vendor-neutral so projects can choose the allowed runtime per data policy.

## Minimum real spike protocol

Use a synthetic or explicitly licensed DWG only.

Input fixture must contain:
- 2–3 layers;
- LINE/LWPOLYLINE/TEXT;
- one block definition + insertion;
- XData or a simple custom identifier where supported;
- a known dimension/coordinate;
- one deliberately unsupported/edge feature if the chosen runtime has a documented limitation.

Evidence steps:

1. Hash the original file.
2. Open with the selected native runtime.
3. Enumerate layers/entities/handles and record engine/version.
4. Add one deterministic marker entity on a dedicated test layer.
5. Save as a **new output file**; never overwrite the fixture.
6. Reopen the output with the same runtime.
7. Verify:
   - marker exists;
   - original expected entities still exist;
   - selected IDs/handles are traced as native bindings only, never global platform identity;
   - known coordinates/units remain correct;
   - unsupported/lost content is reported.
8. Store input/output hashes + execution log + runtime version.
9. Keep the source file unchanged so rollback is trivially provable at the file boundary.

Pass criteria:
- read → edit → save → reopen evidence is complete;
- no silent entity-loss in the supported fixture scope;
- output is a valid DWG for the chosen engine;
- no fabricated PASS for features not exercised.

## Security / data rules

- No Autodesk/ODA credentials in Git.
- Use short-lived/signed file transfer where the selected runtime supports it.
- Keep tenant/project context with every work item.
- Use caller-stable idempotency keys to avoid duplicate paid work items.
- Persist engine/activity/plugin versions and work-item IDs.
- Cloud upload is prohibited for real customer data until D-03 explicitly allows it.
- A viewer/derivative conversion is not DWG authoring evidence.

## Current verdict

**BLOCKED — native DWG round-trip not yet authorised/executed.**

The blocker is specific and actionable: select D-04 + data policy, approve the required runtime/licence, then execute the protocol above.

Until then:
- DXF remains the implemented/open software path;
- DWG capability must be surfaced as BLOCKED, never silently converted into a PASS.
