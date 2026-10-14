"""Transient parser boundaries over the exact source read for a planning request."""

from dataclasses import dataclass


@dataclass(frozen=True)
class PlanningRegion:
    name: str
    start_line: int
    body_start_line: int
    end_line: int

    def __post_init__(self) -> None:
        if not self.name or not 0 < self.start_line <= self.body_start_line <= self.end_line:
            raise ValueError("invalid planning region")
