from pathlib import Path

from smc.adapters.filesystem.repository_source import FilesystemSourceRepository
from smc.adapters.parsers.typescript_parser import TypeScriptAngularParser
from smc.application.classify_artifacts import ArtifactClassifier
from smc.application.incremental_fingerprints import IncrementalFingerprintPlanner
from smc.application.parse_sources import (
    IncrementalSourceParser,
    materialize_repository_artifacts,
)
from smc.application.ports.source_parser import ParseResult
from smc.application.ports.source_repository import SourceDocument, SourceEntry, SourceScanResult
from smc.domain.artifact import ArtifactRole
from smc.domain.parser import ParsedArtifactKind
from smc.domain.policies import production_pattern_eligibility
from smc.domain.relationship import RelationshipKind

FIXTURE_ROOT = Path(__file__).parents[1] / "fixtures/angular_spring_repository"


def _fixture_parse():
    scan = FilesystemSourceRepository(FIXTURE_ROOT).scan()
    plan = IncrementalFingerprintPlanner().plan(scan)
    parser = TypeScriptAngularParser(document.relative_path for document in scan.documents)
    return scan, plan, IncrementalSourceParser().run(plan, (parser,))


def _document(path: str, text: str) -> SourceDocument:
    return SourceDocument(
        SourceEntry(path, Path("repository") / Path(path), len(text.encode("utf-8"))),
        text,
    )


def test_fixture_components_link_templates_styles_and_ng_module_declarations() -> None:
    _, _, parsed = _fixture_parse()
    by_id = {artifact.id: artifact for artifact in parsed.artifacts}
    relationships = {
        (
            by_id[item.source_id].path,
            by_id[item.source_id].symbol,
            item.kind,
            by_id[item.target_id].path,
            by_id[item.target_id].symbol,
        )
        for item in parsed.relationships
    }

    assert (
        "src/app/customer/customer-table.component.ts",
        "CustomerTableComponent",
        RelationshipKind.USES_TEMPLATE,
        "src/app/customer/customer-table.component.html",
        None,
    ) in relationships
    assert (
        "src/app/customer/customer-table.component.ts",
        "CustomerTableComponent",
        RelationshipKind.USES_STYLE,
        "src/app/customer/customer-table.component.scss",
        None,
    ) in relationships
    assert (
        "src/app/customer/customer.module.ts",
        "CustomerModule",
        RelationshipKind.DECLARES,
        "src/app/customer/customer-summary.component.ts",
        "CustomerSummaryComponent",
    ) in relationships

    summary_styles = sorted(
        target_path
        for source_path, source_symbol, kind, target_path, _ in relationships
        if source_path == "src/app/customer/customer-summary.component.ts"
        and source_symbol == "CustomerSummaryComponent"
        and kind is RelationshipKind.USES_STYLE
    )
    assert summary_styles == [
        "src/app/customer/customer-summary.component.css",
        "src/app/customer/customer-summary.component.scss",
    ]
    summary = next(
        artifact
        for artifact in parsed.artifacts
        if artifact.kind is ParsedArtifactKind.ANGULAR_COMPONENT
        and artifact.symbol == "CustomerSummaryComponent"
    )
    assert summary.angular is not None
    assert summary.angular.standalone is None
    assert summary.angular.inline_template


def test_fixture_parse_is_deterministic_and_all_relationship_endpoints_exist() -> None:
    _, _, first = _fixture_parse()
    _, _, second = _fixture_parse()

    assert first == second
    artifact_ids = {artifact.id for artifact in first.artifacts}
    assert all(
        item.source_id in artifact_ids and item.target_id in artifact_ids
        for item in first.relationships
    )
    assert [item.path for item in first.artifacts] == sorted(item.path for item in first.artifacts)
    assert "ignored-source/ignored.ts" not in {artifact.path for artifact in first.artifacts}
    assert {(warning.path, warning.code) for warning in first.warnings} >= {
        (
            "src/app/customer/broken.component.ts",
            "typescript_syntax_error",
        ),
        (
            "src/app/customer/unresolved.component.ts",
            "unsupported_template_url",
        ),
        (
            "src/app/customer/unresolved.component.ts",
            "relationship_target_unavailable",
        ),
    }
    unresolved_component_id = next(
        artifact.id for artifact in first.artifacts if artifact.symbol == "UnresolvedComponent"
    )
    assert not any(
        relationship.source_id == unresolved_component_id
        and relationship.kind in {RelationshipKind.USES_TEMPLATE, RelationshipKind.USES_STYLE}
        for relationship in first.relationships
    )


def test_incremental_runner_reuses_unchanged_results_without_parser_work() -> None:
    scan = SourceScanResult(
        (
            _document(
                "src/example.ts",
                "export class Example {}",
            ),
        ),
        (),
    )
    initial_plan = IncrementalFingerprintPlanner().plan(scan)
    delegate = TypeScriptAngularParser(("src/example.ts",))
    parser = _CountingParser(delegate)
    runner = IncrementalSourceParser()

    initial = runner.run(initial_plan, (parser,))
    unchanged_plan = IncrementalFingerprintPlanner().plan(
        scan,
        initial_plan.fingerprints,
    )
    unchanged = runner.run(
        unchanged_plan,
        (parser,),
        previous_results=initial.file_results,
    )

    assert parser.paths == ["src/example.ts"]
    assert unchanged == initial


def test_incremental_reuse_removes_relationship_to_deleted_protected_target() -> None:
    component_text = """
        import { Component } from '@angular/core';
        @Component({ templateUrl: './example.html' })
        export class ExampleComponent {}
    """
    component = _document("src/example.ts", component_text)
    template = _document("src/example.html", "<p>example</p>")
    initial_scan = SourceScanResult((component, template), ())
    initial_plan = IncrementalFingerprintPlanner().plan(initial_scan)
    runner = IncrementalSourceParser()
    initial = runner.run(
        initial_plan,
        (TypeScriptAngularParser(("src/example.ts", "src/example.html")),),
    )
    assert any(
        relationship.kind is RelationshipKind.USES_TEMPLATE
        for relationship in initial.relationships
    )

    deleted_scan = SourceScanResult((component,), ())
    deleted_plan = IncrementalFingerprintPlanner().plan(
        deleted_scan,
        initial_plan.fingerprints,
    )
    reused = runner.run(
        deleted_plan,
        (TypeScriptAngularParser(("src/example.ts",)),),
        previous_results=initial.file_results,
    )

    assert not any(
        relationship.kind is RelationshipKind.USES_TEMPLATE for relationship in reused.relationships
    )
    assert "src/example.html" not in {artifact.path for artifact in reused.artifacts}
    assert any(
        warning.code == "relationship_target_no_longer_available" for warning in reused.warnings
    )


def test_unsafe_angular_artifact_keeps_classification_and_is_ineligible() -> None:
    path = "src/mocks/customer.component.ts"
    document = _document(
        path,
        """
        import { Component } from '@angular/core';
        @Component({ standalone: true })
        export class CustomerComponent {}
        """,
    )
    scan = SourceScanResult((document,), ())
    plan = IncrementalFingerprintPlanner().plan(scan)
    parsed = IncrementalSourceParser().run(
        plan,
        (TypeScriptAngularParser((path,)),),
    )
    classifications = ArtifactClassifier().classify(scan)
    artifacts = materialize_repository_artifacts(parsed, classifications)
    component = next(
        artifact
        for artifact in artifacts
        if artifact.artifact_type == ParsedArtifactKind.ANGULAR_COMPONENT.value
    )

    assert component.classification.role is ArtifactRole.MOCK
    assert not production_pattern_eligibility(component).eligible


class _CountingParser:
    def __init__(self, delegate: TypeScriptAngularParser) -> None:
        self._delegate = delegate
        self.paths: list[str] = []

    def supports(self, entry: SourceEntry) -> bool:
        return self._delegate.supports(entry)

    def parse(self, document: SourceDocument) -> ParseResult:
        self.paths.append(document.relative_path)
        return self._delegate.parse(document)
