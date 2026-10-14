from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass

from smc.application.incremental_fingerprints import IncrementalScanPlan
from smc.application.java_import_relationships import java_import_relationships
from smc.application.ports.source_parser import ParseResult, SourceParserPort
from smc.domain.artifact import RepositoryArtifact
from smc.domain.classification import ClassifiedSource
from smc.domain.parser import (
    ParsedArtifact,
    ParsedArtifactKind,
    ParserWarning,
    SourceImport,
    stable_artifact_id,
)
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
    represented_paths: set[str] = set()
    for item in parsed.artifacts:
        classification = classification_by_path.get(item.path)
        if classification is None:
            raise ValueError(f"parsed artifact has no source classification: {item.path}")
        represented_paths.add(item.path)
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
    for path in sorted(classification_by_path.keys() - represented_paths):
        artifacts.append(
            RepositoryArtifact(
                id=stable_artifact_id(path, ParsedArtifactKind.SOURCE_FILE),
                path=path,
                artifact_type=ParsedArtifactKind.SOURCE_FILE.value,
                classification=classification_by_path[path],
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
            key=lambda item: (item.path, item.module, item.static),
        )
    )
    relationships = {
        relationship
        for result in file_results
        for relationship in result.relationships
        if relationship.source_id in artifact_ids and relationship.target_id in artifact_ids
    }
    warnings = {warning for result in file_results for warning in result.warnings}
    relationships.update(java_import_relationships(artifacts, imports))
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

    services_by_qualified_name: dict[str, list[ParsedArtifact]] = {}
    for service in (
        artifact for artifact in artifacts if artifact.kind is ParsedArtifactKind.SPRING_SERVICE
    ):
        assert service.java is not None
        assert service.symbol is not None
        qualified_name = (
            f"{service.java.package}.{service.symbol}"
            if service.java.package is not None
            else service.symbol
        )
        services_by_qualified_name.setdefault(qualified_name, []).append(service)

    for controller in (
        artifact for artifact in artifacts if artifact.kind is ParsedArtifactKind.SPRING_CONTROLLER
    ):
        assert controller.java is not None
        assert controller.symbol is not None
        for candidate in controller.java.injection_candidates:
            matches, evidence = _injected_service_matches(
                controller,
                candidate.type_name,
                imports_by_path.get(controller.path, ()),
                services_by_qualified_name,
            )
            if len(matches) == 1:
                service = matches[0]
                relationships.add(
                    ArtifactRelationship(
                        source_id=controller.id,
                        target_id=service.id,
                        kind=RelationshipKind.INJECTS,
                        confidence=1.0,
                        reason=(
                            f"Spring controller {controller.symbol} constructor parameter "
                            f"{candidate.type_name} resolves via {evidence} to parsed service "
                            f"{service.symbol} at {service.path}"
                        ),
                    )
                )
                continue
            if matches:
                detail = ", ".join(
                    f"{item.symbol} at {item.path}" for item in sorted(matches, key=_artifact_key)
                )
                warnings.add(
                    ParserWarning(
                        path=controller.path,
                        code="ambiguous_constructor_injection_target",
                        message=(
                            f"Constructor-injected type {candidate.type_name!r} resolves to "
                            f"multiple parsed Spring services ({detail}); no relationship "
                            "was emitted"
                        ),
                        line=candidate.line,
                        column=candidate.column,
                    )
                )
                continue
            warnings.add(
                ParserWarning(
                    path=controller.path,
                    code="unresolved_constructor_injection",
                    message=(
                        f"Constructor-injected type {candidate.type_name!r} did not resolve "
                        "to a protected parsed Spring service; no relationship was emitted"
                    ),
                    line=candidate.line,
                    column=candidate.column,
                )
            )

    return RepositoryParseResult(
        file_results=file_results,
        artifacts=artifacts,
        imports=imports,
        relationships=_merge_import_relationships(relationships),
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


def _injected_service_matches(
    controller: ParsedArtifact,
    type_name: str,
    imports: tuple[SourceImport, ...],
    services: dict[str, list[ParsedArtifact]],
) -> tuple[tuple[ParsedArtifact, ...], str]:
    assert controller.java is not None
    qualified_names: set[str] = set()
    evidence: list[str] = []
    if "." in type_name:
        qualified_names.add(type_name)
        evidence.append("a fully qualified parameter type")
    else:
        for source_import in imports:
            if source_import.static:
                continue
            if source_import.module.endswith(f".{type_name}"):
                qualified_names.add(source_import.module)
                evidence.append(f"explicit import {source_import.module}")
            elif source_import.module.endswith(".*"):
                qualified_names.add(f"{source_import.module[:-2]}.{type_name}")
                evidence.append(f"wildcard import {source_import.module}")
        qualified_names.add(
            f"{controller.java.package}.{type_name}"
            if controller.java.package is not None
            else type_name
        )
        evidence.append(
            f"same package {controller.java.package}"
            if controller.java.package is not None
            else "the default package"
        )

    matches = tuple(
        sorted(
            {
                artifact
                for qualified_name in qualified_names
                for artifact in services.get(qualified_name, ())
            },
            key=_artifact_key,
        )
    )
    return matches, " or ".join(sorted(set(evidence)))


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
            or previous.java != item.java
        ):
            raise ValueError(f"conflicting parsed artifact identity: {item.id}")
        by_id[item.id] = previous.model_copy(
            update={"symbols": tuple(sorted(set((*previous.symbols, *item.symbols))))}
        )
    return tuple(sorted(by_id.values(), key=_artifact_key))


def _artifact_key(item: ParsedArtifact) -> tuple[str, str, str]:
    return (item.path, item.kind.value, item.symbol or "")


def _merge_import_relationships(
    relationships: Iterable[ArtifactRelationship],
) -> tuple[ArtifactRelationship, ...]:
    """One import edge may have multiple spellings of the same resolved target.

    Merge explanations only for equally confident import edges. Other kinds and
    conflicting confidence remain subject to the strict snapshot validation.
    File-level parse results retain every original import for cached scans.
    """
    groups: dict[tuple[str, str, float], list[ArtifactRelationship]] = {}
    merged: list[ArtifactRelationship] = []
    for item in relationships:
        if item.kind is RelationshipKind.IMPORTS:
            groups.setdefault((item.source_id, item.target_id, item.confidence), []).append(item)
        else:
            merged.append(item)
    for items in groups.values():
        merged.append(
            items[0].model_copy(
                update={"reason": "; ".join(sorted({item.reason for item in items}))}
            )
        )
    return tuple(sorted(merged, key=_relationship_key))


def _relationship_key(item: ArtifactRelationship) -> tuple[str, str, str, str]:
    return (item.source_id, item.kind.value, item.target_id, item.reason)


def _warning_key(item: ParserWarning) -> tuple[str, int, int, str, str]:
    return (item.path, item.line or 0, item.column or 0, item.code, item.message)
