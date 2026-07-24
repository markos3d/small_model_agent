from pathlib import Path

import pytest

from smc.adapters.parsers.java_parser import JavaSpringParser
from smc.application.ports.source_repository import SourceDocument, SourceEntry
from smc.domain.parser import ParsedArtifactKind, stable_artifact_id
from smc.domain.relationship import RelationshipKind


def _document(path: str, text: str) -> SourceDocument:
    return SourceDocument(
        SourceEntry(path, Path("repository") / Path(path), len(text.encode("utf-8"))),
        text,
    )


def _parse(text: str, *, path: str = "src/main/java/example/Example.java"):
    document = _document(path, text)
    return JavaSpringParser((path,)).parse(document)


def test_supports_java_only_and_rejects_unprotected_input() -> None:
    parser = JavaSpringParser(("src/Example.java",))

    assert parser.supports(_document("src/Example.java", "").entry)
    assert parser.supports(_document("src/EXAMPLE.JAVA", "").entry)
    assert not parser.supports(_document("src/example.kt", "").entry)
    with pytest.raises(ValueError, match="not a protected scanned document"):
        parser.parse(_document("src/Other.java", "class Other {}"))


def test_extracts_top_level_java_symbols_and_deduplicated_import_forms() -> None:
    result = _parse(
        """
        package example;
        import java.util.List;
        import java.util.List;
        import java.util.*;
        import static java.util.Collections.emptyList;
        import static java.util.Collections.*;

        class Example {}
        interface Query {}
        enum State { ACTIVE }
        record Customer(long id) {}
        @interface Audited {}
        """
    )

    assert result.symbols == ("Audited", "Customer", "Example", "Query", "State")
    assert [
        (item.module, item.static, tuple(binding.imported_name for binding in item.bindings))
        for item in result.imports
    ] == [
        ("java.util.*", False, ("*",)),
        ("java.util.Collections.*", True, ("*",)),
        ("java.util.Collections.emptyList", True, ("emptyList",)),
        ("java.util.List", False, ("List",)),
    ]
    source = next(
        artifact for artifact in result.artifacts if artifact.kind is ParsedArtifactKind.JAVA_SOURCE
    )
    assert source.id == stable_artifact_id(
        "src/main/java/example/Example.java",
        ParsedArtifactKind.JAVA_SOURCE,
    )
    assert source.symbols == result.symbols


def test_detects_imported_and_fully_qualified_spring_and_jpa_annotations() -> None:
    result = _parse(
        """
        package example;
        import org.springframework.web.bind.annotation.RestController;
        import org.springframework.stereotype.Controller;
        import org.springframework.stereotype.Service;
        import org.springframework.stereotype.Repository;
        import jakarta.persistence.Entity;

        @RestController class ApiController {}
        @Controller class PageController {}
        @Service @Service class CustomerService {}
        @Repository class CustomerRepository {}
        @Entity class Customer {}
        @javax.persistence.Entity class LegacyCustomer {}
        """
    )

    detected = {
        (artifact.kind, artifact.symbol)
        for artifact in result.artifacts
        if artifact.kind is not ParsedArtifactKind.JAVA_SOURCE
    }
    assert detected == {
        (ParsedArtifactKind.SPRING_CONTROLLER, "ApiController"),
        (ParsedArtifactKind.SPRING_CONTROLLER, "PageController"),
        (ParsedArtifactKind.SPRING_SERVICE, "CustomerService"),
        (ParsedArtifactKind.SPRING_REPOSITORY, "CustomerRepository"),
        (ParsedArtifactKind.JPA_ENTITY, "Customer"),
        (ParsedArtifactKind.JPA_ENTITY, "LegacyCustomer"),
    }
    assert len(result.artifacts) == len(set(result.artifacts))
    assert all(
        relationship.kind is RelationshipKind.DECLARES for relationship in result.relationships
    )


def test_comments_strings_and_unresolved_annotation_names_do_not_create_artifacts() -> None:
    result = _parse(
        """
        package example;
        // @RestController class FakeController {}
        class Plain {
            String text = "@Service class FakeService {}";
        }
        @Service
        class UnresolvedService {}
        """
    )

    assert result.symbols == ("Plain", "UnresolvedService")
    assert [artifact.kind for artifact in result.artifacts] == [ParsedArtifactKind.JAVA_SOURCE]


def test_malformed_java_retains_partial_results_and_actionable_location() -> None:
    result = _parse(
        """
        package example;
        import org.springframework.stereotype.Service;
        @Service class UsefulService {}
        class Broken {
        """
    )

    assert "UsefulService" in result.symbols
    assert any(
        artifact.kind is ParsedArtifactKind.SPRING_SERVICE and artifact.symbol == "UsefulService"
        for artifact in result.artifacts
    )
    warning = next(warning for warning in result.warnings if warning.code == "java_syntax_error")
    assert warning.line is not None
    assert warning.column is not None
    assert "partial parser results" in warning.message


def test_multiple_unannotated_constructors_and_lombok_are_actionable() -> None:
    ambiguous = _parse(
        """
        package example;
        import org.springframework.web.bind.annotation.RestController;
        @RestController class Example {
            Example() {}
            Example(CustomerService service) {}
        }
        """
    )
    lombok = _parse(
        """
        package example;
        import lombok.RequiredArgsConstructor;
        import org.springframework.web.bind.annotation.RestController;
        @RestController @RequiredArgsConstructor
        class Example {
            private final CustomerService service;
        }
        """
    )

    assert {warning.code for warning in ambiguous.warnings} == {"ambiguous_constructor_injection"}
    assert {warning.code for warning in lombok.warnings} == {
        "unsupported_lombok_constructor_injection"
    }
    assert all(
        not artifact.java or not artifact.java.injection_candidates
        for artifact in (*ambiguous.artifacts, *lombok.artifacts)
    )


def test_one_imported_autowired_constructor_is_selected_unambiguously() -> None:
    result = _parse(
        """
        package example;
        import org.springframework.beans.factory.annotation.Autowired;
        import org.springframework.web.bind.annotation.RestController;
        @RestController class Example {
            Example() {}
            @Autowired Example(CustomerService service) {}
        }
        """
    )

    controller = next(
        artifact
        for artifact in result.artifacts
        if artifact.kind is ParsedArtifactKind.SPRING_CONTROLLER
    )
    assert controller.java is not None
    assert [candidate.type_name for candidate in controller.java.injection_candidates] == [
        "CustomerService"
    ]
    assert not result.warnings
