"""Draft DXF writer for T-009 using canonical object IDs as XDATA."""
from __future__ import annotations

from pathlib import Path

from services.publishing.model import DependencyUnavailable, DraftSnapshot


def write_dxf(snapshot: DraftSnapshot, path: str | Path) -> None:
    try:
        import ezdxf
    except ImportError as exc:
        raise DependencyUnavailable("ezdxf is required for DXF draft output") from exc

    doc = ezdxf.new("R2018", setup=True)
    if "MEP_PLATFORM" not in doc.appids:
        doc.appids.new("MEP_PLATFORM")
    if "DRAFT-WATERMARK" not in doc.layers:
        doc.layers.add("DRAFT-WATERMARK", color=1)
    if "MEP-OBJECTS" not in doc.layers:
        doc.layers.add("MEP-OBJECTS", color=5)

    msp = doc.modelspace()
    watermark = msp.add_text(
        "DRAFT / NOT FOR ISSUE",
        height=0.5,
        dxfattribs={"layer": "DRAFT-WATERMARK"},
    )
    watermark.set_placement((0, 0))

    meta = msp.add_text(
        f"SNAPSHOT {snapshot.snapshot_id} | REV {snapshot.revision_id}",
        height=0.2,
        dxfattribs={"layer": "DRAFT-WATERMARK"},
    )
    meta.set_placement((0, -0.8))

    fallback_x = 0.0
    fallback_y = -2.0
    for item in sorted(snapshot.objects, key=lambda x: x.object_id):
        x = item.x_m if item.x_m is not None else fallback_x
        y = item.y_m if item.y_m is not None else fallback_y
        point = msp.add_point((x, y), dxfattribs={"layer": "MEP-OBJECTS"})
        point.set_xdata("MEP_PLATFORM", [
            (1000, item.object_id),
            (1000, snapshot.snapshot_id),
            (1000, snapshot.revision_id),
        ])
        label = msp.add_text(
            f"{item.tag} [{item.object_id}]",
            height=0.16,
            dxfattribs={"layer": "MEP-OBJECTS"},
        )
        label.set_placement((x + 0.15, y + 0.15))
        label.set_xdata("MEP_PLATFORM", [
            (1000, item.object_id),
            (1000, snapshot.snapshot_id),
        ])
        fallback_y -= 0.5

    doc.header["$PROJECTNAME"] = snapshot.project_id
    doc.header["$CUSTOMPROPERTYTAG"] = "MEP_SNAPSHOT"
    doc.header["$CUSTOMPROPERTY"] = snapshot.snapshot_id
    doc.saveas(str(path))
