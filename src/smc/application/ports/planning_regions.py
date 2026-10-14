"""Optional structural evidence over already verified planning source text."""

from typing import Protocol

from smc.domain.planning_region import PlanningRegion


class PlanningRegionProvider(Protocol):
    def regions(self, path: str, text: str) -> tuple[PlanningRegion, ...]: ...
