from pathlib import Path

from smc.adapters.filesystem.repository_source import FilesystemSourceRepository
from smc.adapters.parsers.java_parser import JavaSpringParser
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


def _document(path: str, text: str) -> SourceDocument:
    return SourceDocument(
        SourceEntry(path, Path("repository") / Path(path), len(text.encode("utf-8"))),
        text,
    )


def _run(
    scan: SourceScanResult,
    *,
    previous_results: tuple[ParseResult, ...] = (),
    previous_fingerprints=(),
):
    plan = IncrementalFingerprintPlanner().plan(scan, previous_fingerprints)
    protected_paths = tuple(document.relative_path for document in scan.documents)
    parsers = (
        TypeScriptAngularParser(protected_paths),
        JavaSpringParser(protected_paths),
    )
    return plan, IncrementalSourceParser().run(
        plan,
        parsers,
        previous_results=previous_results,
    )


def test_fixture_detects_spring_jpa_and_constructor_injection_without_breaking_angular() -> None:
    scan = FilesystemSourceRepository(FIXTURE_ROOT).scan()
    _, parsed = _run(scan)
    kinds_by_symbol = {
        artifact.symbol: artifact.kind
        for artifact in parsed.artifacts
        if artifact.symbol is not None
    }
    by_id = {artifact.id: artifact for artifact in parsed.artifacts}

    assert kinds_by_symbol["CustomerController"] is ParsedArtifactKind.SPRING_CONTROLLER
    assert kinds_by_symbol["CustomerService"] is ParsedArtifactKind.SPRING_SERVICE
    assert kinds_by_symbol["CustomerRepository"] is ParsedArtifactKind.SPRING_REPOSITORY
    assert kinds_by_symbol["Customer"] is ParsedArtifactKind.JPA_ENTITY
    injection = next(
        relationship
        for relationship in parsed.relationships
        if relationship.kind is RelationshipKind.INJECTS
        and by_id[relationship.source_id].symbol == "CustomerController"
    )
    assert by_id[injection.target_id].symbol == "CustomerService"
    assert injection.confidence == 1.0
    assert "same package example.customer" in injection.reason
    assert any(
        artifact.kind is ParsedArtifactKind.ANGULAR_COMPONENT for artifact in parsed.artifacts
    )


def test_fixture_parse_is_deterministic_valid_and_reports_partial_java_cases() -> None:
    scan = FilesystemSourceRepository(FIXTURE_ROOT).scan()
    _, first = _run(scan)
    _, second = _run(scan)

    assert first == second
    artifact_ids = {artifact.id for artifact in first.artifacts}
    assert all(
        relationship.source_id in artifact_ids and relationship.target_id in artifact_ids
        for relationship in first.relationships
    )
    assert {(warning.path, warning.code) for warning in first.warnings} >= {
        (
            "src/main/java/example/customer/BrokenController.java",
            "java_syntax_error",
        ),
        (
            "src/main/java/example/customer/UnresolvedController.java",
            "unresolved_constructor_injection",
        ),
    }


def test_java_incremental_work_is_limited_to_new_and_changed_files() -> None:
    controller = _document(
        "src/main/java/example/Controller.java",
        """
        package example;
        import org.springframework.web.bind.annotation.RestController;
        @RestController class Controller { Controller(Service service) {} }
        """,
    )
    service = _document(
        "src/main/java/example/Service.java",
        """
        package example;
        import org.springframework.stereotype.Service;
        @Service class Service {}
        """,
    )
    scan = SourceScanResult((controller, service), ())
    initial_plan = IncrementalFingerprintPlanner().plan(scan)
    delegate = JavaSpringParser(document.relative_path for document in scan.documents)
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
    changed_service = _document(service.relative_path, service.text + "\n")
    changed_scan = SourceScanResult((controller, changed_service), ())
    changed_plan = IncrementalFingerprintPlanner().plan(
        changed_scan,
        initial_plan.fingerprints,
    )
    changed = runner.run(
        changed_plan,
        (parser,),
        previous_results=initial.file_results,
    )

    assert parser.paths == [
        "src/main/java/example/Controller.java",
        "src/main/java/example/Service.java",
        "src/main/java/example/Service.java",
    ]
    assert unchanged == initial
    assert any(item.kind is RelationshipKind.INJECTS for item in changed.relationships)


def test_deleted_service_removes_stale_injection_and_warns() -> None:
    controller = _document(
        "src/main/java/example/Controller.java",
        """
        package example;
        import org.springframework.web.bind.annotation.RestController;
        @RestController class Controller { Controller(Service service) {} }
        """,
    )
    service = _document(
        "src/main/java/example/Service.java",
        """
        package example;
        import org.springframework.stereotype.Service;
        @Service class Service {}
        """,
    )
    initial_scan = SourceScanResult((controller, service), ())
    initial_plan, initial = _run(initial_scan)
    deleted_scan = SourceScanResult((controller,), ())
    _, deleted = _run(
        deleted_scan,
        previous_results=initial.file_results,
        previous_fingerprints=initial_plan.fingerprints,
    )

    assert not any(item.kind is RelationshipKind.INJECTS for item in deleted.relationships)
    assert any(warning.code == "unresolved_constructor_injection" for warning in deleted.warnings)


def test_ambiguous_injected_services_warn_without_fabricated_relationship() -> None:
    documents = (
        _document(
            "src/main/java/api/Controller.java",
            """
            package api;
            import one.CustomerService;
            import two.CustomerService;
            import org.springframework.web.bind.annotation.RestController;
            @RestController class Controller {
                Controller(CustomerService service) {}
            }
            """,
        ),
        _document(
            "src/main/java/one/CustomerService.java",
            """
            package one;
            import org.springframework.stereotype.Service;
            @Service class CustomerService {}
            """,
        ),
        _document(
            "src/main/java/two/CustomerService.java",
            """
            package two;
            import org.springframework.stereotype.Service;
            @Service class CustomerService {}
            """,
        ),
    )
    _, parsed = _run(SourceScanResult(documents, ()))

    assert not any(item.kind is RelationshipKind.INJECTS for item in parsed.relationships)
    assert any(
        warning.code == "ambiguous_constructor_injection_target" for warning in parsed.warnings
    )


def test_ignored_java_cannot_contribute_and_unsafe_spring_artifact_stays_ineligible(
    tmp_path: Path,
) -> None:
    (tmp_path / ".gitignore").write_text("ignored/\n", encoding="utf-8")
    ignored = tmp_path / "ignored/IgnoredService.java"
    ignored.parent.mkdir(parents=True)
    ignored.write_text(
        """
        import org.springframework.stereotype.Service;
        @Service class IgnoredService {}
        """,
        encoding="utf-8",
    )
    unsafe = tmp_path / "src/mocks/UnsafeService.java"
    unsafe.parent.mkdir(parents=True)
    unsafe.write_text(
        """
        import org.springframework.stereotype.Service;
        @Service class UnsafeService {}
        """,
        encoding="utf-8",
    )
    controller = tmp_path / "src/Controller.java"
    controller.write_text(
        """
        import org.springframework.web.bind.annotation.RestController;
        @RestController class Controller {
            Controller(IgnoredService service) {}
        }
        """,
        encoding="utf-8",
    )
    scan = FilesystemSourceRepository(tmp_path).scan()
    _, parsed = _run(scan)
    materialized = materialize_repository_artifacts(
        parsed,
        ArtifactClassifier().classify(scan),
    )

    assert "ignored/IgnoredService.java" not in {artifact.path for artifact in parsed.artifacts}
    assert any(warning.code == "unresolved_constructor_injection" for warning in parsed.warnings)
    service = next(
        artifact
        for artifact in materialized
        if artifact.artifact_type == ParsedArtifactKind.SPRING_SERVICE.value
    )
    assert service.classification.role is ArtifactRole.MOCK
    assert not production_pattern_eligibility(service).eligible


class _CountingParser:
    def __init__(self, delegate: JavaSpringParser) -> None:
        self._delegate = delegate
        self.paths: list[str] = []

    def supports(self, entry: SourceEntry) -> bool:
        return self._delegate.supports(entry)

    def parse(self, document: SourceDocument) -> ParseResult:
        self.paths.append(document.relative_path)
        return self._delegate.parse(document)
