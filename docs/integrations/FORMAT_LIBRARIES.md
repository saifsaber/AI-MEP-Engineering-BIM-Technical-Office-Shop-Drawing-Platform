# How the product will read and write each format (candidates, not installed)

**Skills** help the coding agent *build* the product. The product's own import/export comes from **libraries and
native hosts inside the product code**, added as pinned dependencies by the task that needs them, after approval
([PERMISSIONS.md](../../PERMISSIONS.md)). Licences must be re-verified when each one is selected (ADR).

| Format | Read | Write | Candidate in product | Licence (verify) | Milestone |
|---|---|---|---|---|---|
| DXF | yes | yes | ezdxf | MIT | M2 (T-005, E-007) |
| DWG | yes | yes, native | Read: LibreDWG `dwg2dxf` (separate process). Write/plot: local AutoCAD, APS Automation or ODA SDK | GPL-3 tool / Autodesk or ODA licence | M5 (D-04, E-009); see [DWG_PATHS.md](DWG_PATHS.md) |
| XLSX / CSV | yes | yes | openpyxl; Python `csv` | MIT / stdlib | M2 (E-007) |
| PDF | yes (text/vector) | yes (sheets, reports) | A PDF writer (e.g. ReportLab or WeasyPrint); pdfplumber/pypdf for reading | BSD / MIT | M2 (E-007), M5 sheets |
| DOCX (letters, reports, forms) | yes | yes | python-docx | MIT | M6 authority packages. **New:** the plan lists letters and forms (p.52) but not DOCX as a format; added at Saif's request, pending an ADR |
| IFC | yes | yes | IfcOpenShell | LGPL-3.0 | M0 contracts, M4/M7 |
| RVT / RFA | yes | yes | Only Autodesk Revit can author these: C# add-in via Revit API on a licensed Revit host | Revit licence | M4 (T-007, D-04/D-08) |
| NWC / NWD | — | yes | Revit's Navisworks exporter (check it is available first) / Navisworks | Autodesk licences | M7 |
| DWF | — | yes | Export through AutoCAD/Revit when an authority asks for it | Autodesk licences | M6+ (only if required) |

## Power-system tools (PowerMCP, MIT)

[Power-Agent/PowerMCP](https://github.com/Power-Agent/PowerMCP) @ `1abddc4341b2` is a set of MCP servers that let an
AI agent drive grid-analysis software: pandapower, OpenDSS, ANDES, PyPSA, Egret and others (open source), plus
PowerWorld, PSS/E, PSLF, PSCAD and PowerFactory (commercial, need their own licences).

- It targets utility transmission/distribution studies, not building LV design. The product's calculation engine
  stays our own deterministic code (plan p.57–58).
- **Useful for:** (1) a developer/test tool to cross-check our short-circuit and load-flow results against
  pandapower/OpenDSS (the plan's "cross-tool comparison", p.58); (2) later, M8A power-quality and protection studies.
- MCP is an agent interface. If pandapower or OpenDSS end up inside the product, they are called directly as
  pinned libraries from deterministic engines, not via an AI agent.
