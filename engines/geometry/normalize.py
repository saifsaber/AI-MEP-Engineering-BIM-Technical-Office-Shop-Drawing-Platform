"""Unit/scale normalization and conservative space candidates for T-005."""
from __future__ import annotations

from dataclasses import dataclass
from hashlib import sha256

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
    candidate_id: str
    source_handle: str | None
    closed: bool
    area_m2: float | None
    centroid_m: tuple[float, float] | None
    confirmed: bool
    reason: str


@dataclass(frozen=True)
class ConfirmedSpace:
    object_id: str
    candidate_id: str
    source_handle: str | None
    area_m2: float
    centroid_m: tuple[float, float]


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


def _candidate_id(handle: str | None, vertices: tuple[tuple[float, float], ...]) -> str:
    payload = repr((handle, vertices)).encode("utf-8")
    return "space-candidate:" + sha256(payload).hexdigest()[:20]


def _polygon_centroid(vertices: tuple[tuple[float, float], ...], scale: float) -> tuple[float, float] | None:
    if len(vertices) < 3:
        return None
    area2 = 0.0
    cx = 0.0
    cy = 0.0
    for (x1, y1), (x2, y2) in zip(vertices, vertices[1:] + vertices[:1]):
        cross = x1 * y2 - x2 * y1
        area2 += cross
        cx += (x1 + x2) * cross
        cy += (y1 + y2) * cross
    if abs(area2) <= 1e-12:
        return None
    return ((cx / (3.0 * area2)) * scale, (cy / (3.0 * area2)) * scale)


def space_candidates(doc: DxfDocument, scale: ScaleResolution) -> list[SpaceCandidate]:
    out: list[SpaceCandidate] = []
    for e in doc.entities:
        if e.kind != "LWPOLYLINE" or e.layer != "A-SPACE":
            continue
        closed = bool(e.data.get("closed"))
        verts = tuple(e.data.get("vertices", ()))
        candidate_id = _candidate_id(e.handle, verts)
        if not closed:
            out.append(SpaceCandidate(candidate_id, e.handle, False, None, None, False, "OPEN_BOUNDARY"))
            continue
        area_du2 = _polygon_area(verts)
        if area_du2 <= 0:
            out.append(SpaceCandidate(candidate_id, e.handle, True, None, None, False, "DEGENERATE_BOUNDARY"))
            continue
        area_m2 = area_du2 * scale.metres_per_drawing_unit**2
        centroid = _polygon_centroid(verts, scale.metres_per_drawing_unit)
        out.append(
            SpaceCandidate(
                candidate_id,
                e.handle,
                True,
                area_m2,
                centroid,
                False,
                "AWAITING_HUMAN_CONFIRMATION",
            )
        )
    return out


def confirm_space(candidate: SpaceCandidate, object_id: str) -> ConfirmedSpace:
    if not object_id:
        raise GeometryBlocked("confirmed space requires an object_id")
    if not candidate.closed or candidate.area_m2 is None or candidate.centroid_m is None:
        raise GeometryBlocked("only a valid closed candidate can be confirmed as a space")
    return ConfirmedSpace(
        object_id=object_id,
        candidate_id=candidate.candidate_id,
        source_handle=candidate.source_handle,
        area_m2=candidate.area_m2,
        centroid_m=candidate.centroid_m,
    )
