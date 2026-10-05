# DWG: what can read it, what can really edit it (input for D-04 / E-009)

DWG is Autodesk's closed binary format. An AI model cannot edit DWG bytes directly. It has to drive a tool that can.
Plan rule (p.31): reading, displaying, writing and plotting are **four separate capabilities**, each needing its own
evidence. ezdxf is DXF only, not a DWG converter.

| Path | Read DWG | Write editable DWG | Plot | Licence / cost | Runs on | Notes |
|---|---|---|---|---|---|---|
| LibreDWG `dwg2dxf` → ezdxf (skill `dwg-views`) | Yes (some loss on proxies/new features) | No (LibreDWG's DXF→DWG writer is experimental) | No | GPL-3 binary as a separate process; free | Linux, Windows | Good for **input audit**: layers, blocks, title block, texts, dimensions, scale. Pin version and checksum |
| Local AutoCAD `accoreconsole` (skill `cad-edit`, AutoCAD .NET skill) | Yes | **Yes**, native | Yes (PDF sets) | Needs Saif's AutoCAD/AutoCAD LT 2024+ licence | Windows worker | Plan's "Local AutoCAD bridge": signed host, paired job allowlist, never a public port |
| Autodesk APS Design Automation for AutoCAD | Yes | **Yes**, native | Yes | Paid cloud credits; data leaves to Autodesk | Cloud | Plan's first suggested option if the data policy (D-03) allows |
| ODA Drawings SDK | Yes | **Yes** | Yes | Commercial licence; SaaS/redistribution terms must be reviewed | Linux, Windows | Third option after a licence review |
| DDC converters (DwgExporter, RvtExporter, RVT2IFCconverter, DgnExporter) from [cad2data](https://github.com/datadrivenconstruction/cad2data-Revit-IFC-DWG-DGN-pipeline-with-conversion-validation-qto) | Yes (DWG, also **RVT without Revit**, DGN) → Excel/IFC/PDF | No (export to data/IFC, not DWG authoring) | DWG sheets → PDF | Closed-source, built on ODA. Free tier is personal/research only; **commercial/SaaS needs a paid DDC licence** | Windows, Linux | Fast way to read client RVT/DWG into data for input audit and QTO. Price against ODA directly |

**Recommended sequence (pending D-04):**
1. Now: DXF end to end (T-005), plus `dwg-views` read-only DWG audit on sample files.
2. E-009 spike: one round-trip (open → add electrical layer/blocks → save → reopen → plot) with **local AutoCAD**
   if Saif has a licence, otherwise APS. Record loss and an entity-count report.
3. Choose the production path by ADR. Until then the UI shows DWG export as `blocked`, never as a fake success.
