"""Draft PDF summary writer for T-009."""
from __future__ import annotations

from pathlib import Path

from services.publishing.model import DependencyUnavailable, DraftSnapshot


def write_pdf(snapshot: DraftSnapshot, path: str | Path) -> None:
    try:
        from reportlab.lib.pagesizes import A4
        from reportlab.pdfgen import canvas
    except ImportError as exc:
        raise DependencyUnavailable("ReportLab is required for PDF draft output") from exc

    c = canvas.Canvas(str(path), pagesize=A4)
    width, height = A4
    c.setTitle("MEP Platform Draft Package")
    c.setSubject(f"DRAFT / NOT FOR ISSUE; snapshot={snapshot.snapshot_id}")

    c.saveState()
    c.setFillGray(0.88)
    c.setFont("Helvetica-Bold", 40)
    c.translate(width / 2, height / 2)
    c.rotate(35)
    c.drawCentredString(0, 0, "DRAFT / NOT FOR ISSUE")
    c.restoreState()

    y = height - 56
    c.setFillGray(0)
    c.setFont("Helvetica-Bold", 16)
    c.drawString(44, y, "MEP Engineering Platform — Draft Summary")
    y -= 24
    c.setFont("Helvetica", 9)
    c.drawString(44, y, f"Project: {snapshot.project_id}")
    y -= 14
    c.drawString(44, y, f"Revision: {snapshot.revision_id}")
    y -= 14
    c.drawString(44, y, f"Snapshot: {snapshot.snapshot_id}")
    y -= 14
    c.drawString(44, y, f"Snapshot hash: {snapshot.digest()}")
    y -= 24

    c.setFont("Helvetica-Bold", 9)
    c.drawString(44, y, "Object ID")
    c.drawString(210, y, "Category")
    c.drawString(330, y, "Tag")
    c.drawRightString(500, y, "Quantity")
    y -= 14

    c.setFont("Helvetica", 8)
    for item in sorted(snapshot.objects, key=lambda x: x.object_id):
        if y < 56:
            c.showPage()
            y = height - 56
            c.setFont("Helvetica", 8)
        c.drawString(44, y, item.object_id[:30])
        c.drawString(210, y, item.category[:18])
        c.drawString(330, y, item.tag[:22])
        c.drawRightString(500, y, f"{item.quantity:g} {item.unit}")
        y -= 12

    c.save()
