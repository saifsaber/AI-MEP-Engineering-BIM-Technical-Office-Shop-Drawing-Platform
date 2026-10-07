# T-009 reuse-first research

The draft-output layer was researched before implementation.

| Capability | Candidate | Licence | Decision |
|---|---|---|---|
| DXF write/reopen | `mozman/ezdxf` | MIT | Use as the draft DXF adapter; pin 1.4.4 |
| XLSX write | `jmcnamara/XlsxWriter` | BSD-2-Clause | Use as schedule writer; pin 3.2.9 |
| PDF write | ReportLab open-source toolkit | BSD | Use as simple draft summary writer; pin 5.0.1 |
| PDF page/text verification | `py-pdf/pypdf` | BSD-3-Clause | Test-only independent reopen oracle; pin 6.19.0 |

These libraries are only serialization adapters. Canonical snapshot identity, object IDs, counts, package-manifest consistency,
draft/issue policy and hashes remain project-owned logic.

No package was installed by this speculative branch. The pinned versions are recorded in
`services/publishing/requirements-draft.lock` for the future real T-009 lease under G-07.

The v2 re-review used these pinned writers and pypdf to verify every PDF page and full object IDs. PyPI
reported no advisories for the four direct pins on 2026-10-07. The writer dependency closure is not yet hash-locked;
production adoption still needs a complete lock and independent security review.
