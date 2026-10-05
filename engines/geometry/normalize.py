"""Unit/scale normalization and conservative space candidates for T-005."""
from __future__ import annotations

from dataclasses import dataclass

from adapters.dxf.minimal_ascii import DxfDocument

INSUNITS_TO_METRES = {
    4: 0.001,
    5: 0.01,
    6: 1.0,
}


class GeometryBlocked(ValueError):
    pass


@dataclass(frozen=True)
class ScaleResolution:
    metres_per_drawing_unit: float
    source: str


@dataclass(frozen=True)
class SpaceCandidate:
    source_handle: str | None
    closed: bool
    area_m2: float | None
    confirmed: bool
    reason: str


def resolve_scale(doc: DxfDocument, known_dimension: tuple[float, float] | None = None) -> ScaleResolution:
    """Resolve scale from INSUNITS or explicit known-dimension evidence."""
    if doc.insunits in INSUNITS_TO_METRES:
        return ScaleResolution(INSUNITS_TO_METRES[doc.insunits], f"INSUNITS:{doc.insunits}")
    if known_dimension is not None:
        drawing, real_m = known_dimension
        if drawing <= 0 or real_m <= 0:
            raise GeometryBlocked("known dimension values must be positive")
        return ScaleResolution(real_m / drawing, "KNOWN_DIMENSION")
    raise GeometryBlocked("DXF scale/units are unknown; calculation-ready geometry is BLOCKED")


def _polygon_area(vertices: tuple[tuple[float, float], ...]) -> float:
    if len(vertices) < 3:
        return 0.0
    total = 0.0
    for (x1, y1), (x2, y2) in zip(vertices, vertices[1:] + vertices[:1]):
        total += x1 * y2 - x2 * y1
    return abs(total) / 2.0


def space_candidates(doc: DxfDocument, scale: ScaleResolution) -> list[SpaceCandidate]:
    out: list[SpaceCandidate] = []
    for e in doc.entities:
        if e.kind != "LWPOLYLINE" or e.layer != "A-SPACE":
            continue
        closed = bool(e.data.get("closed"))
        verts = tuple(e.data.get("vertices", ()))
        if not closed:
            out.append(SpaceCandidate(e.handle, False, None, False, "OPEN_BOUNDARY"))
            continue
        area_du2 = _polygon_area(verts)
        if area_du2 <= 0:
            out.append(SpaceCandidate(e.handle, True, None, False, "DEGENERATE_BOUNDARY"))
            continue
        area_m2 = area_du2 * scale.metres_per_drawing_unit**2
        out.append(SpaceCandidate(e.handle, True, area_m2, False, "AWAITING_HUMAN_CONFIRMATION"))
    return out
