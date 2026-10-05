"""Project stages and file formats (plan p.17, p.33).

`ProjectStage.IFC_DESIGN` ("Issued for Construction" design) and `FileFormat.IFC` (Industry Foundation Classes) are
separate fields and are never inferred from each other.
"""
from __future__ import annotations

from enum import Enum


class ProjectStage(str, Enum):
    CONCEPT = "CONCEPT"
    SCHEMATIC_DESIGN = "SCHEMATIC_DESIGN"
    DETAILED_DESIGN = "DETAILED_DESIGN"
    TENDER = "TENDER"
    IFC_DESIGN = "IFC_DESIGN"  # Issued for Construction (a stage), not the IFC file format
    TECHNICAL_OFFICE = "TECHNICAL_OFFICE"
    SHOP_DRAWING = "SHOP_DRAWING"
    CONSTRUCTION = "CONSTRUCTION"
    AS_BUILT = "AS_BUILT"


STAGE_ORDER: tuple[ProjectStage, ...] = tuple(ProjectStage)


class FileFormat(str, Enum):
    DWG = "DWG"
    DXF = "DXF"
    RVT = "RVT"
    RFA = "RFA"
    IFC = "IFC"
    NWC = "NWC"
    NWD = "NWD"
    PDF = "PDF"
    XLSX = "XLSX"
    CSV = "CSV"
    DWF = "DWF"
    DOCX = "DOCX"  # letters/forms; added at the owner's request, pending ADR (docs/integrations/FORMAT_LIBRARIES.md)
