"""Unit/transform normalization and conservative space candidates for T-005."""
from __future__ import annotations

from dataclasses import dataclass
from hashlib import sha256
import math

from adapters.dxf.minimal_ascii import DxfDocument
from mep_contracts.core import Space
from mep_contracts.quantities import Quantity

INSUNITS_TO_METRES = {
    4: 0.001,  # mm
    5: 0.01,   # cm
    6: 1.0,    # m
}


class GeometryBlocked(ValueError):
    pass


@dataclass(frozen=True)
class Transform2D:
    metres_per_drawing_unit: float
    rotation_degrees: float = 0.0
    translation_m: tuple[float, float] = (0.0, 0.0)

    def __post_init__(self) -> None:
        if not math.isfinite(self.metres_per_drawing_unit) or self.metres_per_drawing_unit <= 0:
            raise GeometryBlocked("transform scale must be finite and positive")
        if not math.isfinite(self.rotation_degrees):
            raise GeometryBlocked("transform rotation must be finite")
        if len(self.translation_m) != 2 or not all(math.isfinite(v) for v in self.translation_m):
            raise GeometryBlocked("transform translation needs two finite metre values")

    def apply(self, point: tuple[float, float]) -> tuple[float, float]:
        x = point[0] * self.metres_per_drawing_unit
        y = point[1] * self.metres_per_drawing_unit
        theta = math.radians(self.rotation_degrees)
        xr = x * math.cos(theta) - y * math.sin(theta)
        yr = x * math.sin(theta) + y * math.cos(theta)
        return xr + self.translation_m[0], yr + self.translation_m[1]


@dataclass(frozen=True)
class ScaleResolution:
    transform: Transform2D
    source: str

    @property
    def metres_per_drawing_unit(self) -> float:
        return self.transform.metres_per_drawing_unit


@dataclass(frozen=True)
class SpaceCandidate:
    candidate_id: str
    source_handle: str | None
    closed: bool
    area_m2: float | None
    centroid_m: tuple[float, float] | None
    confirmed: bool
    reason: str


def resolve_scale(
    doc: DxfDocument,
    known_dimension: tuple[float, float] | None = None,
    *,
    rotation_degrees: float = 0.0,
    translation_m: tuple[float, float] = (0.0, 0.0),
) -> ScaleResolution:
    """Resolve one explicit drawing-to-metre transform.

    Scale comes only from DXF INSUNITS or explicit known-dimension evidence.
    Rotation and translation are never inferred silently.
    """
    if doc.insunits in INSUNITS_TO_METRES:
        return ScaleResolution(
            Transform2D(
                INSUNITS_TO_METRES[doc.insunits],
                rotation_degrees=rotation_degrees,
                translation_m=translation_m,
            ),
            f"INSUNITS:{doc.insunits}",
        )
    if known_dimension is not None:
        drawing, real_m = known_dimension
        if drawing <= 0 or real_m <= 0:
            raise GeometryBlocked("known dimension values must be positive")
        return ScaleResolution(
            Transform2D(
                real_m / drawing,
                rotation_degrees=rotation_degrees,
                translation_m=translation_m,
            ),
            "KNOWN_DIMENSION",
        )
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


def _polygon_centroid(vertices: tuple[tuple[float, float], ...]) -> tuple[float, float] | None:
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
    return cx / (3.0 * area2), cy / (3.0 * area2)


def space_candidates(doc: DxfDocument, scale: ScaleResolution) -> list[SpaceCandidate]:
    out: list[SpaceCandidate] = []
    for entity in doc.entities:
        if entity.kind != "LWPOLYLINE" or entity.layer != "A-SPACE":
            continue
        closed = bool(entity.data.get("closed"))
        vertices = tuple(entity.data.get("vertices", ()))
        candidate_id = _candidate_id(entity.handle, vertices)
        if not closed:
            out.append(SpaceCandidate(candidate_id, entity.handle, False, None, None, False, "OPEN_BOUNDARY"))
            continue
        area_du2 = _polygon_area(vertices)
        centroid_du = _polygon_centroid(vertices)
        if area_du2 <= 0 or centroid_du is None:
            out.append(SpaceCandidate(candidate_id, entity.handle, True, None, None, False, "DEGENERATE_BOUNDARY"))
            continue
        area_m2 = area_du2 * scale.metres_per_drawing_unit**2
        centroid_m = scale.transform.apply(centroid_du)
        out.append(
            SpaceCandidate(
                candidate_id, entity.handle, True, area_m2, centroid_m, False,
                "AWAITING_HUMAN_CONFIRMATION",
            )
        )
    return out


def confirm_space(
    candidate: SpaceCandidate,
    *,
    space_id: str,
    project_id: str,
    revision_id: str,
    level_id: str,
    name: str | None = None,
    use: str | None = None,
) -> Space:
    """Turn a reviewed candidate into the canonical T-002 Space contract."""
    if not space_id or not project_id or not revision_id or not level_id:
        raise GeometryBlocked("confirmed space needs space/project/revision/level identifiers")
    if not candidate.closed or candidate.area_m2 is None or candidate.centroid_m is None:
        raise GeometryBlocked("only a valid closed candidate can be confirmed as a space")

    source_refs = [candidate.candidate_id]
    if candidate.source_handle:
        source_refs.append(f"dxf-handle:{candidate.source_handle}")

    return Space(
        space_id=space_id,
        project_id=project_id,
        revision_id=revision_id,
        level_id=level_id,
        name=name,
        use=use,
        area=Quantity(value=candidate.area_m2, unit="m2"),
        boundary_ref=candidate.candidate_id,
        confirmed=True,
        source_refs=source_refs,
    )
