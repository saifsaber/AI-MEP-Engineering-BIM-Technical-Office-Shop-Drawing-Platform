# T-009 reuse-first research

The draft-output layer was researched before implementation.

| Capability | Candidate | Licence | Decision |
|---|---|---|---|
| DXF write/reopen | `mozman/ezdxf` | MIT | Use as the draft DXF adapter; pin 1.4.4 |
| XLSX write | `jmcnamara/XlsxWriter` | BSD-2-Clause | Use as schedule writer; pin 3.2.9 |
| PDF write | ReportLab open-source toolkit | BSD | Use as simple draft summary writer; pin 5.0.1 |

These libraries are only serialization adapters. Canonical snapshot identity, object IDs, counts, package-manifest consistency,
draft/issue policy and hashes remain project-owned logic.

No package was installed by this speculative branch. The pinned versions are recorded in
`services/publishing/requirements-draft.lock` for the future real T-009 lease under G-07.
