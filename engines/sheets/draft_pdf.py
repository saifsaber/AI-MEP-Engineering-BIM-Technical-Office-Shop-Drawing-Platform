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

    def page_header() -> float:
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
        for line in (f"Project: {snapshot.project_id}", f"Revision: {snapshot.revision_id}",
                     f"Snapshot: {snapshot.snapshot_id}", f"Snapshot hash: {snapshot.digest()}"):
            c.drawString(44, y, line)
            y -= 14
        y -= 10
        c.setFont("Helvetica-Bold", 9)
        c.drawString(44, y, "Object ID")
        c.drawString(280, y, "Category / Tag / Quantity")
        c.setFont("Helvetica", 8)
        return y - 14

    y = page_header()
    for item in sorted(snapshot.objects, key=lambda x: x.object_id):
        if y < 56:
            c.showPage()
            y = page_header()
        c.drawString(44, y, item.object_id)
        c.drawString(280, y, f"{item.category[:18]} / {item.tag[:22]} / {item.quantity:g} {item.unit}")
        y -= 12

    c.save()
