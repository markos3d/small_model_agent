from typing import Protocol

from smc.domain.pattern import Pattern


class PatternSourcePort(Protocol):
    def load(self) -> tuple[Pattern, ...]: ...
