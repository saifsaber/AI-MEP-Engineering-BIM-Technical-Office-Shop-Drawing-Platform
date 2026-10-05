"""Deterministic capability/loss audit for the narrow T-005 DXF preflight."""
from __future__ import annotations

from collections import Counter
from dataclasses import dataclass

from adapters.dxf.minimal_ascii import DxfDocument

SUPPORTED = {"LINE", "LWPOLYLINE", "TEXT"}


@dataclass(frozen=True)
class Audit:
    counts: dict[str, int]
    supported: dict[str, int]
    rejected: dict[str, int]


def audit(doc: DxfDocument) -> Audit:
    counts = Counter(e.kind for e in doc.entities)
    supported = {k: v for k, v in sorted(counts.items()) if k in SUPPORTED}
    rejected = {k: v for k, v in sorted(counts.items()) if k not in SUPPORTED}
    return Audit(counts=dict(sorted(counts.items())), supported=supported, rejected=rejected)
