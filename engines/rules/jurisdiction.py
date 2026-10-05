"""No-fallback jurisdiction resolution for the T-006 demo slice."""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class JurisdictionProfile:
    jurisdiction_id: str
    rule_pack_id: str
    non_regulatory_demo: bool
    professional_mode_allowed: bool


@dataclass(frozen=True)
class JurisdictionResolution:
    supported: bool
    profile: JurisdictionProfile | None
    code: str


class JurisdictionRegistry:
    def __init__(self, profiles: tuple[JurisdictionProfile, ...]) -> None:
        self._profiles = {profile.jurisdiction_id: profile for profile in profiles}

    def resolve(self, jurisdiction_id: str) -> JurisdictionResolution:
        profile = self._profiles.get(jurisdiction_id)
        if profile is None:
            return JurisdictionResolution(False, None, "UNSUPPORTED_JURISDICTION")
        if not profile.professional_mode_allowed:
            return JurisdictionResolution(True, profile, "NON_REGULATORY_DEMO_ONLY")
        return JurisdictionResolution(True, profile, "SUPPORTED")
