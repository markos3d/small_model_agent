from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass

from smc.application.incremental_fingerprints import IncrementalScanPlan
from smc.application.ports.source_parser import ParseResult, SourceParserPort
from smc.domain.artifact import RepositoryArtifact
from smc.domain.classification import ClassifiedSource
from smc.domain.parser import ParsedArtifact, ParsedArtifactKind, ParserWarning, SourceImport
from smc.domain.relationship import ArtifactRelationship, RelationshipKind


@dataclass(frozen=True)
class RepositoryParseResult:
    file_results: tuple[ParseResult, ...]
    artifacts: tuple[ParsedArtifact, ...]
    imports: tuple[SourceImport, ...]
    relationships: tuple[ArtifactRelationship, ...]
    warnings: tuple[ParserWarning, ...]

    def __post_init__(self) -> None:
        artifact_ids = {artifact.id for artifact in self.artifacts}
        if len(artifact_ids) != len(self.artifacts):
            raise ValueError("repository parse artifact identities must be unique")
        if any(
            relationship.source_id not in artifact_ids or relationship.target_id not in artifact_ids
            for relationship in self.relationships
        ):
            raise ValueError("repository relationships must reference valid artifact identities")


class IncrementalSourceParser:
    """Run parsers only for protected new/changed documents and reuse prior results."""

    def run(
        self,
        plan: IncrementalScanPlan,
        parsers: tuple[SourceParserPort, ...],
        previous_results: tuple[ParseResult, ...] = (),
    ) -> RepositoryParseResult:
        active_paths = {fingerprint.path for fingerprint in plan.fingerprints}
        results = {
            result.path: result for result in previous_results if result.path in active_paths
        }
        if len(results) != len(
            [result for result in previous_results if result.path in active_paths]
        ):
            raise ValueError("previous parser results contain duplicate active paths")

        for document in plan.documents_to_parse:
            supported = tuple(parser for parser in parsers if parser.supports(document.entry))
            if len(supported) > 1:
                raise ValueError(f"multiple source parsers support {document.relative_path}")
            if supported:
                results[document.relative_path] = supported[0].parse(document)
            else:
                results.pop(document.relative_path, None)

        protected_paths = frozenset(active_paths)
        file_results = tuple(
            _sanitize_result(results[path], protected_paths) for path in sorted(results)
        )
        return _combine(file_results, active_paths=protected_paths)


def materialize_repository_artifacts(
    parsed: RepositoryParseResult,
    classifications: tuple[ClassifiedSource, ...],
) -> tuple[RepositoryArtifact, ...]:
    """Apply source-path classifications without allowing parsing to alter safety."""

    classification_by_path = {item.path: item.classification for item in classifications}
    if len(classification_by_path) != len(classifications):
        raise ValueError("classifications contain duplicate paths")
    artifacts: list[RepositoryArtifact] = []
    for item in parsed.artifacts:
        classification = classification_by_path.get(item.path)
        if classification is None:
            raise ValueError(f"parsed artifact has no source classification: {item.path}")
        symbols = item.symbols
        if item.symbol is not None:
            symbols = tuple(sorted(set((*symbols, item.symbol))))
        artifacts.append(
            RepositoryArtifact(
                id=item.id,
                path=item.path,
                language=item.language,
                artifact_type=item.kind.value,
                classification=classification,
                symbols=symbols,
            )
        )
    return tuple(sorted(artifacts, key=lambda item: (item.path, item.artifact_type, item.id)))


def _combine(
    file_results: tuple[ParseResult, ...],
    *,
    active_paths: frozenset[str],
) -> RepositoryParseResult:
    artifacts = _unique_artifacts(
        artifact
        for result in file_results
        for artifact in result.artifacts
        if artifact.path in active_paths
    )
    artifact_ids = {artifact.id for artifact in artifacts}
    imports = tuple(
        sorted(
            {
                source_import.model_copy(
                    update={
                        "resolved_path": (
                            source_import.resolved_path
                            if source_import.resolved_path in active_paths
                            else None
                        )
                    }
                )
                for result in file_results
                for source_import in result.imports
            },
            key=lambda item: (item.path, item.module),
        )
    )
    relationships = {
        relationship
        for result in file_results
        for relationship in result.relationships
        if relationship.source_id in artifact_ids and relationship.target_id in artifact_ids
    }
    warnings = {warning for result in file_results for warning in result.warnings}
    for result in file_results:
        for relationship in result.relationships:
            if (
                relationship.source_id not in artifact_ids
                or relationship.target_id not in artifact_ids
            ):
                warnings.add(
                    ParserWarning(
                        path=result.path,
                        code="relationship_target_no_longer_available",
                        message=(
                            "A previously parsed relationship was removed because an endpoint "
                            "is no longer a protected readable scanned document"
                        ),
                    )
                )

    artifact_by_component = {
        (artifact.path, artifact.symbol): artifact
        for artifact in artifacts
        if artifact.kind is ParsedArtifactKind.ANGULAR_COMPONENT
    }
    imports_by_path = {result.path: result.imports for result in file_results}
    for module in (
        artifact for artifact in artifacts if artifact.kind is ParsedArtifactKind.ANGULAR_NG_MODULE
    ):
        assert module.angular is not None
        for local_symbol in module.angular.declared_symbols:
            component = artifact_by_component.get((module.path, local_symbol))
            if component is None:
                component = _imported_component(
                    module.path,
                    local_symbol,
                    imports_by_path.get(module.path, ()),
                    artifact_by_component,
                )
            if component is None:
                warnings.add(
                    ParserWarning(
                        path=module.path,
                        code="unresolved_ng_module_declaration",
                        message=(
                            f"NgModule {module.symbol} declaration {local_symbol!r} "
                            "did not resolve to a parsed Angular component"
                        ),
                    )
                )
                continue
            relationships.add(
                ArtifactRelationship(
                    source_id=module.id,
                    target_id=component.id,
                    kind=RelationshipKind.DECLARES,
                    confidence=1.0,
                    reason=(
                        f"NgModule {module.symbol} statically declares Angular component "
                        f"{component.symbol} from {component.path}"
                    ),
                )
            )

    return RepositoryParseResult(
        file_results=file_results,
        artifacts=artifacts,
        imports=imports,
        relationships=tuple(sorted(relationships, key=_relationship_key)),
        warnings=tuple(sorted(warnings, key=_warning_key)),
    )


def _sanitize_result(
    result: ParseResult,
    active_paths: frozenset[str],
) -> ParseResult:
    artifacts = tuple(artifact for artifact in result.artifacts if artifact.path in active_paths)
    artifact_ids = {artifact.id for artifact in artifacts}
    removed_relationship = any(
        relationship.source_id not in artifact_ids or relationship.target_id not in artifact_ids
        for relationship in result.relationships
    )
    relationships = tuple(
        relationship
        for relationship in result.relationships
        if relationship.source_id in artifact_ids and relationship.target_id in artifact_ids
    )
    imports = tuple(
        source_import.model_copy(
            update={
                "resolved_path": (
                    source_import.resolved_path
                    if source_import.resolved_path in active_paths
                    else None
                )
            }
        )
        for source_import in result.imports
    )
    warnings = result.warnings
    if removed_relationship:
        warnings = tuple(
            sorted(
                {
                    *warnings,
                    ParserWarning(
                        path=result.path,
                        code="relationship_target_no_longer_available",
                        message=(
                            "A previously parsed relationship was removed because an endpoint "
                            "is no longer a protected readable scanned document"
                        ),
                    ),
                },
                key=_warning_key,
            )
        )
    return ParseResult(
        path=result.path,
        symbols=result.symbols,
        imports=imports,
        artifacts=artifacts,
        relationships=relationships,
        warnings=warnings,
    )


def _imported_component(
    module_path: str,
    local_symbol: str,
    imports: tuple[SourceImport, ...],
    components: dict[tuple[str, str | None], ParsedArtifact],
) -> ParsedArtifact | None:
    for source_import in imports:
        if source_import.resolved_path is None:
            continue
        for binding in source_import.bindings:
            if binding.local_name != local_symbol:
                continue
            if binding.imported_name == "default":
                matches = [
                    artifact
                    for (path, _), artifact in components.items()
                    if path == source_import.resolved_path
                ]
                if len(matches) == 1:
                    return matches[0]
            else:
                component = components.get((source_import.resolved_path, binding.imported_name))
                if component is not None:
                    return component
    return None


def _unique_artifacts(items: Iterable[ParsedArtifact]) -> tuple[ParsedArtifact, ...]:
    by_id: dict[str, ParsedArtifact] = {}
    for item in items:
        previous = by_id.get(item.id)
        if previous is None:
            by_id[item.id] = item
            continue
        if (
            previous.path != item.path
            or previous.kind is not item.kind
            or previous.language != item.language
            or previous.symbol != item.symbol
            or previous.angular != item.angular
        ):
            raise ValueError(f"conflicting parsed artifact identity: {item.id}")
        by_id[item.id] = previous.model_copy(
            update={"symbols": tuple(sorted(set((*previous.symbols, *item.symbols))))}
        )
    return tuple(sorted(by_id.values(), key=_artifact_key))


def _artifact_key(item: ParsedArtifact) -> tuple[str, str, str]:
    return (item.path, item.kind.value, item.symbol or "")


def _relationship_key(item: ArtifactRelationship) -> tuple[str, str, str, str]:
    return (item.source_id, item.kind.value, item.target_id, item.reason)


def _warning_key(item: ParserWarning) -> tuple[str, int, int, str, str]:
    return (item.path, item.line or 0, item.column or 0, item.code, item.message)
