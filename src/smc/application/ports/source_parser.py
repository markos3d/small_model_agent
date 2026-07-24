from dataclasses import dataclass
from typing import Protocol

from smc.application.ports.source_repository import SourceDocument, SourceEntry
from smc.domain.parser import ParsedArtifact, ParserWarning, SourceImport
from smc.domain.relationship import ArtifactRelationship


@dataclass(frozen=True)
class ParseResult:
    path: str
    symbols: tuple[str, ...]
    imports: tuple[SourceImport, ...]
    artifacts: tuple[ParsedArtifact, ...]
    relationships: tuple[ArtifactRelationship, ...]
    warnings: tuple[ParserWarning, ...] = ()

    def __post_init__(self) -> None:
        artifact_ids = {artifact.id for artifact in self.artifacts}
        if len(artifact_ids) != len(self.artifacts):
            raise ValueError("parse result artifact identities must be unique")
        if any(
            relationship.source_id not in artifact_ids or relationship.target_id not in artifact_ids
            for relationship in self.relationships
        ):
            raise ValueError("parse result relationships must reference emitted artifacts")
        if tuple(sorted(set(self.symbols))) != self.symbols:
            raise ValueError("parse result symbols must be unique and deterministically ordered")
        if tuple(sorted(set(self.imports), key=_import_key)) != self.imports:
            raise ValueError("parse result imports must be unique and deterministically ordered")
        if tuple(sorted(set(self.artifacts), key=_artifact_key)) != self.artifacts:
            raise ValueError("parse result artifacts must be unique and deterministically ordered")
        if tuple(sorted(set(self.relationships), key=_relationship_key)) != self.relationships:
            raise ValueError(
                "parse result relationships must be unique and deterministically ordered"
            )
        if tuple(sorted(set(self.warnings), key=_warning_key)) != self.warnings:
            raise ValueError("parse result warnings must be unique and deterministically ordered")


class SourceParserPort(Protocol):
    def supports(self, entry: SourceEntry) -> bool: ...

    def parse(self, document: SourceDocument) -> ParseResult: ...


def _import_key(item: SourceImport) -> tuple[str, str, bool]:
    return (item.path, item.module, item.static)


def _artifact_key(item: ParsedArtifact) -> tuple[str, str, str]:
    return (item.path, item.kind.value, item.symbol or "")


def _relationship_key(item: ArtifactRelationship) -> tuple[str, str, str, str]:
    return (item.source_id, item.kind.value, item.target_id, item.reason)


def _warning_key(item: ParserWarning) -> tuple[str, int, int, str, str]:
    return (item.path, item.line or 0, item.column or 0, item.code, item.message)
