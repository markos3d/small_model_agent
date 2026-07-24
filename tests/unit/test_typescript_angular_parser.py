from pathlib import Path

import pytest

from smc.adapters.parsers.typescript_parser import TypeScriptAngularParser
from smc.application.ports.source_repository import SourceDocument, SourceEntry
from smc.domain.parser import ParsedArtifactKind, stable_artifact_id
from smc.domain.relationship import RelationshipKind


def _document(path: str, text: str) -> SourceDocument:
    return SourceDocument(
        SourceEntry(path, Path("repository") / Path(path), len(text.encode("utf-8"))),
        text,
    )


def _parse(
    text: str,
    *,
    path: str = "src/example.component.ts",
    targets: tuple[str, ...] = (),
):
    document = _document(path, text)
    parser = TypeScriptAngularParser((path, *targets))
    return parser.parse(document)


def test_supports_typescript_and_tsx_only() -> None:
    parser = TypeScriptAngularParser(("src/example.ts",))

    assert parser.supports(_document("src/example.ts", "").entry)
    assert parser.supports(_document("src/example.tsx", "").entry)
    assert not parser.supports(_document("src/example.js", "").entry)
    assert not parser.supports(_document("src/example.html", "").entry)


def test_tsx_uses_the_tsx_grammar() -> None:
    result = _parse(
        "export const View = () => <section>Customer</section>;",
        path="src/view.tsx",
    )

    assert result.symbols == ("View",)
    assert not any(warning.code == "typescript_syntax_error" for warning in result.warnings)


def test_extracts_declared_typescript_symbols_and_static_imports() -> None:
    result = _parse(
        """
        import DefaultApi, { type Customer, Mapper as CustomerMapper } from './api';
        import DefaultApi, { type Customer, Mapper as CustomerMapper } from './api';
        import './setup';
        export interface Query {}
        export type CustomerId = string;
        export enum State { Active }
        export class CustomerTable {}
        export function filterCustomers() {}
        export const pageSize = 20, pageIndex = 0;
        """,
        path="src/customer.ts",
        targets=("src/api.ts", "src/setup.ts"),
    )

    assert result.symbols == (
        "CustomerId",
        "CustomerTable",
        "Query",
        "State",
        "filterCustomers",
        "pageIndex",
        "pageSize",
    )
    assert [(item.module, item.resolved_path) for item in result.imports] == [
        ("./api", "src/api.ts"),
        ("./setup", "src/setup.ts"),
    ]
    assert [
        (binding.imported_name, binding.local_name, binding.type_only)
        for binding in result.imports[0].bindings
    ] == [
        ("Customer", "Customer", True),
        ("Mapper", "CustomerMapper", False),
        ("default", "DefaultApi", False),
    ]
    assert [item.kind for item in result.relationships] == [
        RelationshipKind.IMPORTS,
        RelationshipKind.IMPORTS,
    ]


def test_detects_aliased_standalone_component_and_external_relationships() -> None:
    result = _parse(
        """
        import { Component as AngularComponent } from '@angular/core';
        @AngularComponent({
          selector: 'app-example',
          standalone: true,
          templateUrl: './example.component.html',
          styleUrl: './example.component.scss'
        })
        export class ExampleComponent {}
        """,
        targets=(
            "src/example.component.html",
            "src/example.component.scss",
        ),
    )

    component = next(
        item for item in result.artifacts if item.kind is ParsedArtifactKind.ANGULAR_COMPONENT
    )
    assert component.symbol == "ExampleComponent"
    assert component.angular is not None
    assert component.angular.selector == "app-example"
    assert component.angular.standalone is True
    assert {
        (
            relationship.kind,
            next(
                artifact.path
                for artifact in result.artifacts
                if artifact.id == relationship.target_id
            ),
        )
        for relationship in result.relationships
        if relationship.kind in {RelationshipKind.USES_TEMPLATE, RelationshipKind.USES_STYLE}
    } == {
        (RelationshipKind.USES_TEMPLATE, "src/example.component.html"),
        (RelationshipKind.USES_STYLE, "src/example.component.scss"),
    }


def test_style_urls_are_deduplicated_and_ordered_by_normalized_target() -> None:
    result = _parse(
        """
        import { Component } from '@angular/core';
        @Component({
          styleUrls: ['./z.scss', './a.css', './z.scss']
        })
        export class ExampleComponent {}
        """,
        targets=("src/z.scss", "src/a.css"),
    )

    targets = {artifact.id: artifact.path for artifact in result.artifacts}
    style_paths = [
        targets[relationship.target_id]
        for relationship in result.relationships
        if relationship.kind is RelationshipKind.USES_STYLE
    ]
    assert style_paths == ["src/a.css", "src/z.scss"]


def test_missing_outside_and_dynamic_metadata_warn_without_fabricated_edges() -> None:
    result = _parse(
        """
        import { Component } from '@angular/core';
        const templatePath = './dynamic.html';
        const isStandalone = environment.standalone;
        @Component({
          standalone: isStandalone,
          templateUrl: templatePath,
          styleUrl: '../../../outside.scss',
          styleUrls: ['./missing.scss', dynamicStyle]
        })
        export class ExampleComponent {}
        """
    )

    assert not any(
        item.kind in {RelationshipKind.USES_TEMPLATE, RelationshipKind.USES_STYLE}
        for item in result.relationships
    )
    assert {warning.code for warning in result.warnings} == {
        "relationship_outside_repository",
        "relationship_target_unavailable",
        "unsupported_standalone_value",
        "unsupported_style_url",
        "unsupported_template_url",
    }


def test_inline_template_and_styles_are_metadata_without_external_edges() -> None:
    result = _parse(
        """
        import { Component } from '@angular/core';
        @Component({
          template: `<p>inline</p>`,
          styles: [':host { display: block }', `.x { color: red }`]
        })
        export class InlineComponent {}
        """
    )

    component = next(
        item for item in result.artifacts if item.kind is ParsedArtifactKind.ANGULAR_COMPONENT
    )
    assert component.angular is not None
    assert component.angular.inline_template
    assert component.angular.inline_style_count == 2
    assert not any(
        relationship.kind in {RelationshipKind.USES_TEMPLATE, RelationshipKind.USES_STYLE}
        for relationship in result.relationships
    )


def test_comments_and_arbitrary_strings_do_not_create_angular_results() -> None:
    result = _parse(
        """
        // import { Component } from '@angular/core';
        // @Component({ templateUrl: './false.html' })
        const example = "@Component({ styleUrl: './false.scss' })";
        export class PlainClass {}
        """
    )

    assert result.symbols == ("PlainClass", "example")
    assert result.imports == ()
    assert {artifact.kind for artifact in result.artifacts} == {
        ParsedArtifactKind.TYPESCRIPT_SOURCE
    }
    assert result.relationships == ()


def test_malformed_typescript_returns_actionable_partial_warning_repeatably() -> None:
    document = _document(
        "src/broken.ts",
        "export class RetainedSymbol {}\nexport class Broken { method( {",
    )
    parser = TypeScriptAngularParser(("src/broken.ts",))

    first = parser.parse(document)
    second = parser.parse(document)

    assert first == second
    assert "RetainedSymbol" in first.symbols
    warning = next(item for item in first.warnings if item.code == "typescript_syntax_error")
    assert warning.line is not None
    assert warning.column is not None
    assert "partial" in warning.message


def test_parser_rejects_documents_not_in_protected_scan() -> None:
    parser = TypeScriptAngularParser(("src/protected.ts",))

    with pytest.raises(ValueError, match="not a protected"):
        parser.parse(_document("src/ignored.ts", "export class Ignored {}"))


def test_stable_artifact_identity_depends_on_path_kind_and_symbol_not_content() -> None:
    first = stable_artifact_id(
        "src/example.ts",
        ParsedArtifactKind.ANGULAR_COMPONENT,
        "ExampleComponent",
    )
    second = stable_artifact_id(
        "src/example.ts",
        ParsedArtifactKind.ANGULAR_COMPONENT,
        "ExampleComponent",
    )

    assert first == second
    assert first != stable_artifact_id(
        "src/example.ts",
        ParsedArtifactKind.TYPESCRIPT_SOURCE,
    )
