from __future__ import annotations

import ast
import posixpath
from collections.abc import Iterable
from dataclasses import dataclass

import tree_sitter_typescript
from tree_sitter import Language, Node, Parser, Tree

from smc.application.ports.source_parser import ParseResult
from smc.application.ports.source_repository import SourceDocument, SourceEntry
from smc.domain.artifact import _validate_repository_relative_path
from smc.domain.parser import (
    AngularArtifactMetadata,
    ImportBinding,
    ParsedArtifact,
    ParsedArtifactKind,
    ParserWarning,
    SourceImport,
    stable_artifact_id,
)
from smc.domain.relationship import ArtifactRelationship, RelationshipKind

_DECLARATION_TYPES = {
    "class_declaration",
    "enum_declaration",
    "function_declaration",
    "generator_function_declaration",
    "interface_declaration",
    "type_alias_declaration",
}
_SCRIPT_SUFFIXES = (".ts", ".tsx")
_IMPORT_TARGET_SUFFIXES = (".ts", ".tsx", ".js", ".jsx")


@dataclass(frozen=True)
class _DecoratorImport:
    imported_name: str
    local_name: str
    namespace: bool = False


class TypeScriptAngularParser:
    """Tree-sitter TypeScript parser with deterministic Angular analysis."""

    def __init__(self, protected_paths: Iterable[str]) -> None:
        normalized = tuple(sorted(set(protected_paths)))
        for path in normalized:
            _validate_repository_relative_path(path, label="protected parser path")
        self._protected_paths = frozenset(normalized)
        self._typescript_parser = Parser(Language(tree_sitter_typescript.language_typescript()))
        self._tsx_parser = Parser(Language(tree_sitter_typescript.language_tsx()))

    def supports(self, entry: SourceEntry) -> bool:
        path = entry.relative_path.casefold()
        return path.endswith(_SCRIPT_SUFFIXES)

    def parse(self, document: SourceDocument) -> ParseResult:
        path = document.relative_path
        if path not in self._protected_paths:
            raise ValueError(f"parser input is not a protected scanned document: {path}")
        if not self.supports(document.entry):
            raise ValueError(f"unsupported TypeScript source: {path}")

        source = document.text.encode("utf-8")
        source_artifact = _artifact(
            path,
            ParsedArtifactKind.TYPESCRIPT_SOURCE,
            language="typescript",
        )
        try:
            parser = (
                self._tsx_parser if path.casefold().endswith(".tsx") else self._typescript_parser
            )
            tree = parser.parse(source)
            return self._analyze(path, source, tree, source_artifact)
        except Exception as exc:
            warning = ParserWarning(
                path=path,
                code="typescript_parser_failure",
                message=f"TypeScript parser failed safely: {type(exc).__name__}: {exc}",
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
        symbols = tuple(sorted(_declared_symbols(root, source)))
        imports = _source_imports(path, root, source, self._protected_paths)
        angular_imports = _angular_decorator_imports(imports)
        artifacts: list[ParsedArtifact] = [
            source_artifact.model_copy(update={"symbols": symbols}),
        ]
        relationships: list[ArtifactRelationship] = []
        warnings: list[ParserWarning] = []

        if root.has_error:
            warnings.append(_syntax_warning(path, root))

        components: dict[str, ParsedArtifact] = {}
        modules: list[ParsedArtifact] = []
        for class_node in _nodes_of_type(root, "class_declaration"):
            symbol_node = class_node.child_by_field_name("name")
            if symbol_node is None:
                continue
            symbol = _text(symbol_node, source)
            decorators = _class_decorators(class_node)
            for decorator in decorators:
                decorator_name, metadata = _decorator_call(decorator, source)
                angular_name = _resolve_angular_decorator(decorator_name, angular_imports)
                if angular_name == "Component" and metadata is not None:
                    component, component_relationships, component_warnings, targets = (
                        self._component(
                            path,
                            symbol,
                            metadata,
                            source,
                            source_artifact.id,
                        )
                    )
                    components[symbol] = component
                    artifacts.extend((component, *targets))
                    relationships.extend(component_relationships)
                    warnings.extend(component_warnings)
                elif angular_name == "NgModule" and metadata is not None:
                    module, module_warnings = _ng_module(
                        path,
                        symbol,
                        metadata,
                        source,
                    )
                    modules.append(module)
                    artifacts.append(module)
                    warnings.extend(module_warnings)
                    relationships.append(
                        ArtifactRelationship(
                            source_id=source_artifact.id,
                            target_id=module.id,
                            kind=RelationshipKind.DECLARES,
                            confidence=1.0,
                            reason=f"{path} declares Angular NgModule {symbol}",
                        )
                    )

        for source_import in imports:
            if source_import.resolved_path is None:
                continue
            target = _artifact(
                source_import.resolved_path,
                ParsedArtifactKind.TYPESCRIPT_SOURCE,
                language="typescript",
            )
            artifacts.append(target)
            relationships.append(
                ArtifactRelationship(
                    source_id=source_artifact.id,
                    target_id=target.id,
                    kind=RelationshipKind.IMPORTS,
                    confidence=1.0,
                    reason=(
                        f"{path} statically imports {source_import.module!r} "
                        f"as {source_import.resolved_path}"
                    ),
                )
            )

        for module in modules:
            assert module.angular is not None
            for declared_symbol in module.angular.declared_symbols:
                local_component = components.get(declared_symbol)
                if local_component is not None:
                    relationships.append(
                        ArtifactRelationship(
                            source_id=module.id,
                            target_id=local_component.id,
                            kind=RelationshipKind.DECLARES,
                            confidence=1.0,
                            reason=(
                                f"NgModule {module.symbol} statically declares "
                                f"component {declared_symbol} in {path}"
                            ),
                        )
                    )

        return ParseResult(
            path=path,
            symbols=symbols,
            imports=imports,
            artifacts=_unique_artifacts(artifacts),
            relationships=tuple(sorted(set(relationships), key=_relationship_key)),
            warnings=tuple(sorted(set(warnings), key=_warning_key)),
        )

    def _component(
        self,
        path: str,
        symbol: str,
        metadata: Node,
        source: bytes,
        source_artifact_id: str,
    ) -> tuple[
        ParsedArtifact,
        tuple[ArtifactRelationship, ...],
        tuple[ParserWarning, ...],
        tuple[ParsedArtifact, ...],
    ]:
        properties = _object_properties(metadata, source)
        selector = _static_string(properties.get("selector"), source)
        standalone_node = properties.get("standalone")
        standalone = _static_boolean(standalone_node, source)
        inline_template = properties.get("template") is not None
        inline_style_count = _static_inline_style_count(properties.get("styles"), source)
        component = _artifact(
            path,
            ParsedArtifactKind.ANGULAR_COMPONENT,
            language="typescript",
            symbol=symbol,
            angular=AngularArtifactMetadata(
                selector=selector,
                standalone=standalone,
                inline_template=inline_template,
                inline_style_count=inline_style_count,
            ),
        )
        relationships: list[ArtifactRelationship] = [
            ArtifactRelationship(
                source_id=source_artifact_id,
                target_id=component.id,
                kind=RelationshipKind.DECLARES,
                confidence=1.0,
                reason=f"{path} declares Angular component {symbol}",
            )
        ]
        warnings: list[ParserWarning] = []
        targets: list[ParsedArtifact] = []
        if standalone_node is not None and standalone is None:
            warnings.append(
                _metadata_warning(
                    path,
                    standalone_node,
                    "unsupported_standalone_value",
                    "standalone must be a static boolean; its value remains unresolved",
                )
            )

        template_node = properties.get("templateUrl")
        if template_node is not None:
            reference = _static_string(template_node, source)
            if reference is None:
                warnings.append(
                    _metadata_warning(
                        path,
                        template_node,
                        "unsupported_template_url",
                        "templateUrl must be a static string; no relationship was emitted",
                    )
                )
            else:
                self._link_external(
                    path,
                    component,
                    reference,
                    ParsedArtifactKind.ANGULAR_TEMPLATE,
                    RelationshipKind.USES_TEMPLATE,
                    "templateUrl",
                    template_node,
                    relationships,
                    warnings,
                    targets,
                )

        style_references: list[tuple[str, Node, str]] = []
        style_url_node = properties.get("styleUrl")
        if style_url_node is not None:
            reference = _static_string(style_url_node, source)
            if reference is None:
                warnings.append(
                    _metadata_warning(
                        path,
                        style_url_node,
                        "unsupported_style_url",
                        "styleUrl must be a static string; no relationship was emitted",
                    )
                )
            else:
                style_references.append((reference, style_url_node, "styleUrl"))

        style_urls_node = properties.get("styleUrls")
        if style_urls_node is not None:
            if style_urls_node.type != "array":
                warnings.append(
                    _metadata_warning(
                        path,
                        style_urls_node,
                        "unsupported_style_urls",
                        "styleUrls must be a static string array; no relationship was emitted",
                    )
                )
            else:
                for item in style_urls_node.named_children:
                    reference = _static_string(item, source)
                    if reference is None:
                        warnings.append(
                            _metadata_warning(
                                path,
                                item,
                                "unsupported_style_url",
                                "styleUrls entries must be static strings; entry was ignored",
                            )
                        )
                    else:
                        style_references.append((reference, item, "styleUrls"))

        for reference, node, property_name in sorted(
            set(style_references),
            key=lambda item: (item[0], item[2], item[1].start_byte),
        ):
            self._link_external(
                path,
                component,
                reference,
                ParsedArtifactKind.STYLESHEET,
                RelationshipKind.USES_STYLE,
                property_name,
                node,
                relationships,
                warnings,
                targets,
            )

        return (
            component,
            tuple(relationships),
            tuple(warnings),
            tuple(targets),
        )

    def _link_external(
        self,
        source_path: str,
        component: ParsedArtifact,
        reference: str,
        target_kind: ParsedArtifactKind,
        relationship_kind: RelationshipKind,
        property_name: str,
        node: Node,
        relationships: list[ArtifactRelationship],
        warnings: list[ParserWarning],
        targets: list[ParsedArtifact],
    ) -> None:
        resolved = _resolve_repository_reference(source_path, reference)
        if resolved is None:
            warnings.append(
                _metadata_warning(
                    source_path,
                    node,
                    "relationship_outside_repository",
                    f"{property_name} reference {reference!r} escapes the repository root",
                )
            )
            return
        if resolved not in self._protected_paths:
            warnings.append(
                _metadata_warning(
                    source_path,
                    node,
                    "relationship_target_unavailable",
                    (
                        f"{property_name} reference {reference!r} resolved to {resolved!r}, "
                        "which is not a protected readable scanned document"
                    ),
                )
            )
            return

        target = _artifact(
            resolved,
            target_kind,
            language="html" if target_kind is ParsedArtifactKind.ANGULAR_TEMPLATE else None,
        )
        targets.append(target)
        relationships.append(
            ArtifactRelationship(
                source_id=component.id,
                target_id=target.id,
                kind=relationship_kind,
                confidence=1.0,
                reason=(
                    f"Angular {property_name} in {source_path} statically resolves "
                    f"{reference!r} to {resolved}"
                ),
            )
        )


def _artifact(
    path: str,
    kind: ParsedArtifactKind,
    *,
    language: str | None = None,
    symbol: str | None = None,
    angular: AngularArtifactMetadata | None = None,
) -> ParsedArtifact:
    return ParsedArtifact(
        id=stable_artifact_id(path, kind, symbol),
        path=path,
        kind=kind,
        language=language,
        symbol=symbol,
        angular=angular,
    )


def _declared_symbols(root: Node, source: bytes) -> set[str]:
    symbols: set[str] = set()
    for statement in root.named_children:
        declaration = statement.child_by_field_name("declaration")
        candidate = declaration if declaration is not None else statement
        if candidate.type in _DECLARATION_TYPES:
            name = candidate.child_by_field_name("name")
            if name is not None:
                symbols.add(_text(name, source))
        if candidate.type in {"lexical_declaration", "variable_declaration"}:
            for declarator in _nodes_of_type(candidate, "variable_declarator"):
                name = declarator.child_by_field_name("name")
                if name is not None and name.type == "identifier":
                    symbols.add(_text(name, source))
    return symbols


def _source_imports(
    path: str,
    root: Node,
    source: bytes,
    protected_paths: frozenset[str],
) -> tuple[SourceImport, ...]:
    by_module: dict[str, set[ImportBinding]] = {}
    for statement in root.named_children:
        if statement.type != "import_statement":
            continue
        source_node = statement.child_by_field_name("source")
        module = _static_string(source_node, source) if source_node is not None else None
        if module is None:
            continue
        bindings = by_module.setdefault(module, set())
        clause = next(
            (child for child in statement.named_children if child.type == "import_clause"),
            None,
        )
        if clause is None:
            continue
        statement_type_only = any(child.type == "type" for child in statement.children)
        for child in clause.named_children:
            if child.type == "identifier":
                local_name = _text(child, source)
                bindings.add(
                    ImportBinding(
                        imported_name="default",
                        local_name=local_name,
                        type_only=statement_type_only,
                    )
                )
            elif child.type == "namespace_import":
                identifier = next(
                    (item for item in child.named_children if item.type == "identifier"),
                    None,
                )
                if identifier is not None:
                    bindings.add(
                        ImportBinding(
                            imported_name="*",
                            local_name=_text(identifier, source),
                            type_only=statement_type_only,
                        )
                    )
            elif child.type == "named_imports":
                for specifier in child.named_children:
                    if specifier.type != "import_specifier":
                        continue
                    name = specifier.child_by_field_name("name")
                    alias = specifier.child_by_field_name("alias")
                    if name is None:
                        continue
                    imported_name = _text(name, source)
                    local_name = _text(alias, source) if alias is not None else imported_name
                    bindings.add(
                        ImportBinding(
                            imported_name=imported_name,
                            local_name=local_name,
                            type_only=statement_type_only
                            or any(item.type == "type" for item in specifier.children),
                        )
                    )

    result = []
    for module, bindings in by_module.items():
        resolved = _resolve_import(path, module, protected_paths)
        result.append(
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
                resolved_path=resolved,
            )
        )
    return tuple(sorted(result, key=lambda item: (item.path, item.module)))


def _angular_decorator_imports(
    imports: tuple[SourceImport, ...],
) -> tuple[_DecoratorImport, ...]:
    result: list[_DecoratorImport] = []
    for source_import in imports:
        if source_import.module != "@angular/core":
            continue
        for binding in source_import.bindings:
            if binding.type_only:
                continue
            if binding.imported_name in {"Component", "NgModule"}:
                result.append(_DecoratorImport(binding.imported_name, binding.local_name))
            elif binding.imported_name == "*":
                result.append(_DecoratorImport("*", binding.local_name, namespace=True))
    return tuple(sorted(set(result), key=lambda item: (item.imported_name, item.local_name)))


def _class_decorators(class_node: Node) -> tuple[Node, ...]:
    decorators = [child for child in class_node.children if child.type == "decorator"]
    parent = class_node.parent
    if parent is not None and parent.type == "export_statement":
        decorators.extend(child for child in parent.children if child.type == "decorator")
    return tuple(sorted(set(decorators), key=lambda node: node.start_byte))


def _decorator_call(decorator: Node, source: bytes) -> tuple[str | None, Node | None]:
    call = next(
        (node for node in decorator.named_children if node.type == "call_expression"),
        None,
    )
    if call is None:
        return None, None
    function = call.child_by_field_name("function")
    arguments = call.child_by_field_name("arguments")
    if function is None or arguments is None:
        return None, None
    name = _text(function, source)
    metadata = next(
        (child for child in arguments.named_children if child.type == "object"),
        None,
    )
    return name, metadata


def _resolve_angular_decorator(
    decorator_name: str | None,
    imports: tuple[_DecoratorImport, ...],
) -> str | None:
    if decorator_name is None:
        return None
    for item in imports:
        if item.namespace:
            prefix = f"{item.local_name}."
            if decorator_name.startswith(prefix):
                candidate = decorator_name[len(prefix) :]
                return candidate if candidate in {"Component", "NgModule"} else None
        elif decorator_name == item.local_name:
            return item.imported_name
    return None


def _object_properties(node: Node, source: bytes) -> dict[str, Node]:
    properties: dict[str, Node] = {}
    for child in node.named_children:
        if child.type != "pair":
            continue
        key = child.child_by_field_name("key")
        value = child.child_by_field_name("value")
        if key is None or value is None:
            continue
        if key.type in {"property_identifier", "identifier"}:
            properties.setdefault(_text(key, source), value)
        elif key.type == "string":
            static_key = _static_string(key, source)
            if static_key is not None:
                properties.setdefault(static_key, value)
    return properties


def _ng_module(
    path: str,
    symbol: str,
    metadata: Node,
    source: bytes,
) -> tuple[ParsedArtifact, tuple[ParserWarning, ...]]:
    properties = _object_properties(metadata, source)
    declarations = properties.get("declarations")
    symbols: set[str] = set()
    warnings: list[ParserWarning] = []
    if declarations is not None:
        if declarations.type != "array":
            warnings.append(
                _metadata_warning(
                    path,
                    declarations,
                    "unsupported_ng_module_declarations",
                    "NgModule declarations must be a static identifier array",
                )
            )
        else:
            for item in declarations.named_children:
                if item.type == "identifier":
                    symbols.add(_text(item, source))
                else:
                    warnings.append(
                        _metadata_warning(
                            path,
                            item,
                            "unsupported_ng_module_declaration",
                            "NgModule declaration entry is not a static identifier",
                        )
                    )
    artifact = _artifact(
        path,
        ParsedArtifactKind.ANGULAR_NG_MODULE,
        language="typescript",
        symbol=symbol,
        angular=AngularArtifactMetadata(declared_symbols=tuple(sorted(symbols))),
    )
    return artifact, tuple(warnings)


def _resolve_import(
    source_path: str,
    module: str,
    protected_paths: frozenset[str],
) -> str | None:
    if not module.startswith("."):
        return None
    base = _resolve_repository_reference(source_path, module)
    if base is None:
        return None
    candidates = [base]
    if not base.endswith(_IMPORT_TARGET_SUFFIXES):
        candidates.extend(f"{base}{suffix}" for suffix in _IMPORT_TARGET_SUFFIXES)
        candidates.extend(f"{base}/index{suffix}" for suffix in _IMPORT_TARGET_SUFFIXES)
    return next((candidate for candidate in candidates if candidate in protected_paths), None)


def _resolve_repository_reference(source_path: str, reference: str) -> str | None:
    if not reference or reference.startswith("/") or "\\" in reference:
        return None
    resolved = posixpath.normpath(posixpath.join(posixpath.dirname(source_path), reference))
    if resolved in {"", ".", ".."} or resolved.startswith("../") or resolved.startswith("/"):
        return None
    return resolved


def _static_string(node: Node | None, source: bytes) -> str | None:
    if node is None or node.type != "string":
        return None
    raw = _text(node, source)
    try:
        value = ast.literal_eval(raw)
    except (SyntaxError, ValueError):
        return None
    return value if isinstance(value, str) else None


def _static_boolean(node: Node | None, source: bytes) -> bool | None:
    if node is None:
        return None
    value = _text(node, source)
    if node.type == "true" and value == "true":
        return True
    if node.type == "false" and value == "false":
        return False
    return None


def _static_inline_style_count(node: Node | None, source: bytes) -> int:
    if node is None:
        return 0
    if node.type != "array":
        return 0
    return sum(child.type in {"string", "template_string"} for child in node.named_children)


def _syntax_warning(path: str, root: Node) -> ParserWarning:
    problem = next(
        (node for node in _walk(root) if node.type == "ERROR" or node.is_missing),
        root,
    )
    row, column = problem.start_point
    return ParserWarning(
        path=path,
        code="typescript_syntax_error",
        message=(
            "TypeScript contains malformed or unsupported syntax; "
            "safe partial parser results were retained"
        ),
        line=row + 1,
        column=column + 1,
    )


def _metadata_warning(
    path: str,
    node: Node,
    code: str,
    message: str,
) -> ParserWarning:
    row, column = node.start_point
    return ParserWarning(
        path=path,
        code=code,
        message=message,
        line=row + 1,
        column=column + 1,
    )


def _nodes_of_type(root: Node, node_type: str) -> Iterable[Node]:
    return (node for node in _walk(root) if node.type == node_type)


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


def _relationship_key(item: ArtifactRelationship) -> tuple[str, str, str, str]:
    return (item.source_id, item.kind.value, item.target_id, item.reason)


def _warning_key(item: ParserWarning) -> tuple[str, int, int, str, str]:
    return (item.path, item.line or 0, item.column or 0, item.code, item.message)
