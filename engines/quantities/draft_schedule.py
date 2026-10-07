"""Draft XLSX schedule writer for T-009."""
from __future__ import annotations

from pathlib import Path

from services.publishing.model import DependencyUnavailable, DraftSnapshot


def schedule_rows(snapshot: DraftSnapshot) -> list[tuple[str, str, str, float, str]]:
    return [
        (item.object_id, item.category, item.tag, item.quantity, item.unit)
        for item in sorted(snapshot.objects, key=lambda item: (item.category, item.tag, item.object_id))
    ]


def write_xlsx(snapshot: DraftSnapshot, path: str | Path) -> None:
    try:
        import xlsxwriter
    except ImportError as exc:
        raise DependencyUnavailable("XlsxWriter is required for XLSX draft output") from exc

    workbook = xlsxwriter.Workbook(str(path))
    try:
        sheet = workbook.add_worksheet("Schedule")
        draft = workbook.add_format({"bold": True, "font_color": "#9C0006", "bg_color": "#FFC7CE"})
        header = workbook.add_format({"bold": True, "bg_color": "#D9EAF7", "border": 1})
        meta = workbook.add_format({"font_color": "#666666"})

        sheet.merge_range("A1:E1", "DRAFT / NOT FOR ISSUE", draft)
        sheet.write("A2", "Snapshot ID", meta)
        sheet.write_string("B2", snapshot.snapshot_id)
        sheet.write("A3", "Snapshot Hash", meta)
        sheet.write_string("B3", snapshot.digest())
        sheet.write("A4", "Project / Revision", meta)
        sheet.write_string("B4", f"{snapshot.project_id} / {snapshot.revision_id}")

        headers = ["Object ID", "Category", "Tag", "Quantity", "Unit"]
        for col, value in enumerate(headers):
            sheet.write(5, col, value, header)

        for row_index, row in enumerate(schedule_rows(snapshot), start=6):
            for col_index, value in enumerate(row):
                if isinstance(value, str):
                    sheet.write_string(row_index, col_index, value)
                else:
                    sheet.write_number(row_index, col_index, value)

        sheet.freeze_panes(6, 0)
        sheet.autofilter(5, 0, 5 + len(snapshot.objects), 4)
        sheet.set_column("A:A", 24)
        sheet.set_column("B:C", 18)
        sheet.set_column("D:E", 12)
        workbook.set_properties({
            "title": "MEP Platform Draft Schedule",
            "comments": f"DRAFT / NOT FOR ISSUE; snapshot={snapshot.snapshot_id}",
        })
    finally:
        workbook.close()
