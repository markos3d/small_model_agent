from dataclasses import dataclass
from typing import Protocol

from smc.application.ports.source_repository import SourceEntry
from smc.domain.relationship import ArtifactRelationship


@dataclass(frozen=True)
class ParseResult:
    symbols: tuple[str, ...]
    relationships: tuple[ArtifactRelationship, ...]
    warnings: tuple[str, ...] = ()


class SourceParserPort(Protocol):
    def supports(self, entry: SourceEntry) -> bool: ...

    def parse(self, entry: SourceEntry, content: str) -> ParseResult: ...
