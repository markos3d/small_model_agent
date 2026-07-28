from typing import Protocol

from smc.domain.pattern import Pattern


class PatternProposalSupportPort(Protocol):
    """Read-only filesystem and serialization support for proposal previews."""

    def destination_exists(self, relative_path: str) -> bool: ...

    def render_metadata(self, pattern: Pattern) -> str: ...
