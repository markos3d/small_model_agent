from __future__ import annotations

from collections.abc import Iterable

import tree_sitter_java
from tree_sitter import Language, Node, Parser, Tree

from smc.application.ports.source_parser import ParseResult
from smc.application.ports.source_repository import SourceDocument, SourceEntry
from smc.domain.artifact import _validate_repository_relative_path
from smc.domain.parser import (
    ImportBinding,
    JavaArtifactMetadata,
    JavaInjectionCandidate,
    ParsedArtifact,
    ParsedArtifactKind,
    ParserWarning,
    SourceImport,
    stable_artifact_id,
)
from smc.domain.relationship import ArtifactRelationship, RelationshipKind

_DECLARATION_TYPES = {
    "annotation_type_declaration",
    "class_declaration",
    "enum_declaration",
    "interface_declaration",
    "record_declaration",
}
_ANNOTATION_NODE_TYPES = {"annotation", "marker_annotation"}
_SPRING_ANNOTATIONS = {
    "org.springframework.stereotype.Controller": ParsedArtifactKind.SPRING_CONTROLLER,
    "org.springframework.web.bind.annotation.RestController": (
        ParsedArtifactKind.SPRING_CONTROLLER
    ),
    "org.springframework.stereotype.Service": ParsedArtifactKind.SPRING_SERVICE,
    "org.springframework.stereotype.Repository": ParsedArtifactKind.SPRING_REPOSITORY,
    "jakarta.persistence.Entity": ParsedArtifactKind.JPA_ENTITY,
    "javax.persistence.Entity": ParsedArtifactKind.JPA_ENTITY,
}
_AUTOWIRED_ANNOTATION = "org.springframework.beans.factory.annotation.Autowired"
_LOMBOK_CONSTRUCTOR_ANNOTATIONS = {
    "lombok.AllArgsConstructor",
    "lombok.RequiredArgsConstructor",
}
_REFERENCE_TYPE_NODES = {
    "array_type",
    "generic_type",
    "scoped_type_identifier",
    "type_identifier",
}


class JavaSpringParser:
    """Tree-sitter Java parser with deterministic Spring and JPA analysis."""

    def __init__(self, protected_paths: Iterable[str]) -> None:
        normalized = tuple(sorted(set(protected_paths)))
        for path in normalized:
            _validate_repository_relative_path(path, label="protected parser path")
        self._protected_paths = frozenset(normalized)
        self._parser = Parser(Language(tree_sitter_java.language()))

    def supports(self, entry: SourceEntry) -> bool:
        return entry.relative_path.casefold().endswith(".java")

    def parse(self, document: SourceDocument) -> ParseResult:
        path = document.relative_path
        if path not in self._protected_paths:
            raise ValueError(f"parser input is not a protected scanned document: {path}")
        if not self.supports(document.entry):
            raise ValueError(f"unsupported Java source: {path}")

        source = document.text.encode("utf-8")
        source_artifact = _artifact(
            path,
            ParsedArtifactKind.JAVA_SOURCE,
            java=JavaArtifactMetadata(),
        )
        try:
            tree = self._parser.parse(source)
            return self._analyze(path, source, tree, source_artifact)
        except Exception as exc:
            warning = ParserWarning(
                path=path,
                code="java_parser_failure",
                message=f"Java parser failed safely: {type(exc).__name__}: {exc}",
            )
            return ParseResult(
                path=path,
                symbols=(),
                imports=(),
                artifacts=(source_artifact,),
                relationships=(),
                warnings=(warning,),
            )

    def _analyze(
        self,
        path: str,
        source: bytes,
        tree: Tree,
        source_artifact: ParsedArtifact,
    ) -> ParseResult:
        root = tree.root_node
        package = _package_name(root, source)
        imports = _source_imports(path, root, source)
        declarations = tuple(
            node for node in root.named_children if node.type in _DECLARATION_TYPES
        )
        symbols = tuple(
            sorted(
                {
                    _text(name, source)
                    for declaration in declarations
                    if (name := declaration.child_by_field_name("name")) is not None
                }
            )
        )
        java_metadata = JavaArtifactMetadata(package=package)
        source_artifact = source_artifact.model_copy(
            update={"symbols": symbols, "java": java_metadata}
        )
        artifacts: list[ParsedArtifact] = [source_artifact]
        relationships: list[ArtifactRelationship] = []
        warnings: list[ParserWarning] = []

        if root.has_error:
            warnings.append(_syntax_warning(path, root))

        for declaration in declarations:
            name = declaration.child_by_field_name("name")
            if name is None:
                continue
            symbol = _text(name, source)
            annotations = _declaration_annotations(declaration, source)
            kinds = {
                kind
                for annotation in annotations
                if (
                    kind := _spring_artifact_kind(
                        annotation,
                        imports,
                    )
                )
                is not None
            }
            injection_candidates: tuple[JavaInjectionCandidate, ...] = ()
            if ParsedArtifactKind.SPRING_CONTROLLER in kinds:
                injection_candidates, constructor_warnings = _constructor_injections(
                    path,
                    declaration,
                    symbol,
                    annotations,
                    imports,
                    source,
                )
                warnings.extend(constructor_warnings)

            for kind in sorted(kinds, key=lambda item: item.value):
                artifact = _artifact(
                    path,
                    kind,
                    symbol=symbol,
                    java=JavaArtifactMetadata(
                        package=package,
                        injection_candidates=(
                            injection_candidates
                            if kind is ParsedArtifactKind.SPRING_CONTROLLER
                            else ()
                        ),
                    ),
                )
                artifacts.append(artifact)
                relationships.append(
                    ArtifactRelationship(
                        source_id=source_artifact.id,
                        target_id=artifact.id,
                        kind=RelationshipKind.DECLARES,
                        confidence=1.0,
                        reason=(
                            f"Java source {path} declares {kind.value} symbol {symbol} "
                            "from a statically resolved annotation"
                        ),
                    )
                )

        return ParseResult(
            path=path,
            symbols=symbols,
            imports=imports,
            artifacts=tuple(sorted(set(artifacts), key=_artifact_key)),
            relationships=tuple(sorted(set(relationships), key=_relationship_key)),
            warnings=tuple(sorted(set(warnings), key=_warning_key)),
        )


def _artifact(
    path: str,
    kind: ParsedArtifactKind,
    *,
    symbol: str | None = None,
    java: JavaArtifactMetadata,
) -> ParsedArtifact:
    return ParsedArtifact(
        id=stable_artifact_id(path, kind, symbol),
        path=path,
        kind=kind,
        language="java",
        symbol=symbol,
        java=java,
    )


def _package_name(root: Node, source: bytes) -> str | None:
    declaration = next(
        (child for child in root.named_children if child.type == "package_declaration"),
        None,
    )
    if declaration is None:
        return None
    name = next(
        (
            child
            for child in declaration.named_children
            if child.type in {"identifier", "scoped_identifier"}
        ),
        None,
    )
    return _text(name, source) if name is not None else None


def _source_imports(path: str, root: Node, source: bytes) -> tuple[SourceImport, ...]:
    bindings_by_import: dict[tuple[str, bool], set[ImportBinding]] = {}
    for declaration in root.named_children:
        if declaration.type != "import_declaration":
            continue
        name = next(
            (
                child
                for child in declaration.named_children
                if child.type in {"identifier", "scoped_identifier"}
            ),
            None,
        )
        if name is None:
            continue
        module = _text(name, source)
        wildcard = any(child.type == "asterisk" for child in declaration.children)
        if wildcard:
            module = f"{module}.*"
        static = any(child.type == "static" for child in declaration.children)
        imported_name = "*" if wildcard else module.rsplit(".", 1)[-1]
        bindings_by_import.setdefault((module, static), set()).add(
            ImportBinding(imported_name=imported_name, local_name=imported_name)
        )

    return tuple(
        SourceImport(
            path=path,
            module=module,
            bindings=tuple(
                sorted(
                    bindings,
                    key=lambda item: (
                        item.imported_name,
                        item.local_name,
                        item.type_only,
                    ),
                )
            ),
            static=static,
        )
        for (module, static), bindings in sorted(
            bindings_by_import.items(),
            key=lambda item: (item[0][0], item[0][1]),
        )
    )


def _declaration_annotations(declaration: Node, source: bytes) -> tuple[str, ...]:
    modifiers = next(
        (child for child in declaration.named_children if child.type == "modifiers"),
        None,
    )
    if modifiers is None:
        return ()
    return tuple(
        sorted(
            {
                _text(name, source)
                for annotation in modifiers.named_children
                if annotation.type in _ANNOTATION_NODE_TYPES
                if (name := annotation.child_by_field_name("name")) is not None
            }
        )
    )


def _spring_artifact_kind(
    annotation: str,
    imports: tuple[SourceImport, ...],
) -> ParsedArtifactKind | None:
    resolved = _resolve_annotation(annotation, imports, frozenset(_SPRING_ANNOTATIONS))
    return _SPRING_ANNOTATIONS.get(resolved) if resolved is not None else None


def _resolve_annotation(
    annotation: str,
    imports: tuple[SourceImport, ...],
    supported: frozenset[str],
) -> str | None:
    if "." in annotation:
        return annotation if annotation in supported else None

    candidates: set[str] = set()
    for source_import in imports:
        if source_import.static:
            continue
        if source_import.module.endswith(f".{annotation}"):
            candidates.add(source_import.module)
        elif source_import.module.endswith(".*"):
            candidate = f"{source_import.module[:-2]}.{annotation}"
            if candidate in supported:
                candidates.add(candidate)
    candidates.intersection_update(supported)
    return next(iter(candidates)) if len(candidates) == 1 else None


def _constructor_injections(
    path: str,
    declaration: Node,
    symbol: str,
    declaration_annotations: tuple[str, ...],
    imports: tuple[SourceImport, ...],
    source: bytes,
) -> tuple[tuple[JavaInjectionCandidate, ...], tuple[ParserWarning, ...]]:
    body = declaration.child_by_field_name("body")
    if body is None:
        return (), ()
    constructors = tuple(
        child
        for child in body.named_children
        if child.type == "constructor_declaration"
        and (name := child.child_by_field_name("name")) is not None
        and _text(name, source) == symbol
    )
    warnings: list[ParserWarning] = []
    selected: Node | None = None
    if len(constructors) == 1:
        selected = constructors[0]
    elif len(constructors) > 1:
        autowired = tuple(
            constructor
            for constructor in constructors
            if any(
                _resolve_annotation(
                    annotation,
                    imports,
                    frozenset({_AUTOWIRED_ANNOTATION}),
                )
                == _AUTOWIRED_ANNOTATION
                for annotation in _declaration_annotations(constructor, source)
            )
        )
        if len(autowired) == 1:
            selected = autowired[0]
        else:
            warnings.append(
                _node_warning(
                    path,
                    declaration,
                    "ambiguous_constructor_injection",
                    (
                        f"Spring controller {symbol} has multiple constructors without one "
                        "unambiguously imported @Autowired constructor; no injection "
                        "relationships were emitted"
                    ),
                )
            )
    else:
        lombok = tuple(
            annotation
            for annotation in declaration_annotations
            if _resolve_annotation(
                annotation,
                imports,
                frozenset(_LOMBOK_CONSTRUCTOR_ANNOTATIONS),
            )
            in _LOMBOK_CONSTRUCTOR_ANNOTATIONS
        )
        if lombok:
            warnings.append(
                _node_warning(
                    path,
                    declaration,
                    "unsupported_lombok_constructor_injection",
                    (
                        f"Spring controller {symbol} relies on Lombok-generated constructor "
                        "semantics; add an explicit constructor for deterministic injection "
                        "linking"
                    ),
                )
            )

    if selected is None:
        return (), tuple(warnings)
    parameters = selected.child_by_field_name("parameters")
    if parameters is None:
        return (), tuple(warnings)

    candidates: set[JavaInjectionCandidate] = set()
    for parameter in parameters.named_children:
        if parameter.type not in {"formal_parameter", "spread_parameter"}:
            continue
        type_node = parameter.child_by_field_name("type")
        if type_node is None or type_node.type not in _REFERENCE_TYPE_NODES:
            continue
        row, column = type_node.start_point
        candidates.add(
            JavaInjectionCandidate(
                type_name=_text(type_node, source),
                line=row + 1,
                column=column + 1,
            )
        )
    return (
        tuple(
            sorted(
                candidates,
                key=lambda item: (item.type_name, item.line, item.column),
            )
        ),
        tuple(warnings),
    )


def _syntax_warning(path: str, root: Node) -> ParserWarning:
    problem = next(
        (node for node in _walk(root) if node.type == "ERROR" or node.is_missing),
        root,
    )
    return _node_warning(
        path,
        problem,
        "java_syntax_error",
        "Java contains malformed or unsupported syntax; safe partial parser results were retained",
    )


def _node_warning(path: str, node: Node, code: str, message: str) -> ParserWarning:
    row, column = node.start_point
    return ParserWarning(
        path=path,
        code=code,
        message=message,
        line=row + 1,
        column=column + 1,
    )


def _walk(root: Node) -> Iterable[Node]:
    stack = [root]
    while stack:
        node = stack.pop()
        yield node
        stack.extend(reversed(node.named_children))


def _text(node: Node, source: bytes) -> str:
    return source[node.start_byte : node.end_byte].decode("utf-8")


def _artifact_key(item: ParsedArtifact) -> tuple[str, str, str]:
    return (item.path, item.kind.value, item.symbol or "")


def _relationship_key(item: ArtifactRelationship) -> tuple[str, str, str, str]:
    return (item.source_id, item.kind.value, item.target_id, item.reason)


def _warning_key(item: ParserWarning) -> tuple[str, int, int, str, str]:
    return (item.path, item.line or 0, item.column or 0, item.code, item.message)
