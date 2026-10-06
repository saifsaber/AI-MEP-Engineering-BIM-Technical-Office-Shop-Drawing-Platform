"""Tiny, dependency-free ASCII DXF reader for the T-005 synthetic preflight.

This is deliberately narrow: it understands HEADER/$INSUNITS plus LINE,
LWPOLYLINE and TEXT from the ENTITIES section. It is not a general DXF parser
and must never be advertised as DWG support or production DXF coverage.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Iterable


@dataclass(frozen=True)
class Entity:
    kind: str
    handle: str | None
    layer: str
    data: dict[str, object] = field(default_factory=dict)


@dataclass(frozen=True)
class DxfDocument:
    insunits: int | None
    entities: tuple[Entity, ...]


def _pairs(lines: Iterable[str]) -> list[tuple[int, str]]:
    raw = [line.rstrip("\r\n") for line in lines]
    if len(raw) % 2:
        raise ValueError("ASCII DXF must contain code/value pairs")
    out: list[tuple[int, str]] = []
    for i in range(0, len(raw), 2):
        try:
            code = int(raw[i].strip())
        except ValueError as exc:
            raise ValueError(f"invalid DXF group code at line {i + 1}: {raw[i]!r}") from exc
        out.append((code, raw[i + 1].strip()))
    return out


def read_ascii_dxf(path: str | Path) -> DxfDocument:
    pairs = _pairs(Path(path).read_text(encoding="utf-8", errors="strict").splitlines())
    insunits: int | None = None
    entities: list[Entity] = []
    section: str | None = None
    i = 0
    while i < len(pairs):
        code, value = pairs[i]
        if code == 0 and value == "SECTION" and i + 1 < len(pairs) and pairs[i + 1][0] == 2:
            section = pairs[i + 1][1]
            i += 2
            continue
        if code == 0 and value == "ENDSEC":
            section = None
            i += 1
            continue
        if section == "HEADER" and code == 9 and value == "$INSUNITS":
            if i + 1 < len(pairs) and pairs[i + 1][0] == 70:
                insunits = int(pairs[i + 1][1])
                i += 2
                continue
        if section == "ENTITIES" and code == 0 and value not in {"ENDSEC", "EOF"}:
            kind = value
            j = i + 1
            groups: list[tuple[int, str]] = []
            while j < len(pairs) and pairs[j][0] != 0:
                groups.append(pairs[j])
                j += 1
            entities.append(_entity(kind, groups))
            i = j
            continue
        i += 1
    return DxfDocument(insunits=insunits, entities=tuple(entities))


def _first(groups: list[tuple[int, str]], code: int, default: str | None = None) -> str | None:
    for c, v in groups:
        if c == code:
            return v
    return default


def _entity(kind: str, groups: list[tuple[int, str]]) -> Entity:
    handle = _first(groups, 5)
    layer = _first(groups, 8, "0") or "0"
    data: dict[str, object] = {}
    if kind == "LINE":
        data = {
            "start": (float(_first(groups, 10, "0")), float(_first(groups, 20, "0"))),
            "end": (float(_first(groups, 11, "0")), float(_first(groups, 21, "0"))),
        }
    elif kind == "TEXT":
        data = {
            "point": (float(_first(groups, 10, "0")), float(_first(groups, 20, "0"))),
            "text": _first(groups, 1, "") or "",
        }
    elif kind == "LWPOLYLINE":
        closed = bool(int(_first(groups, 70, "0") or "0") & 1)
        vertices: list[tuple[float, float]] = []
        x: float | None = None
        for c, v in groups:
            if c == 10:
                x = float(v)
            elif c == 20 and x is not None:
                vertices.append((x, float(v)))
                x = None
        data = {"closed": closed, "vertices": tuple(vertices)}
    else:
        data = {"raw_group_count": len(groups)}
    return Entity(kind=kind, handle=handle, layer=layer, data=data)
