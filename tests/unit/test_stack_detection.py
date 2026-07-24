from pathlib import Path

import pytest
from pydantic import ValidationError

from smc.application.detect_repository_stacks import RepositoryStackDetector
from smc.application.ports.source_repository import (
    SourceDocument,
    SourceEntry,
    SourceScanResult,
)
from smc.domain.stack import (
    StackDetection,
    StackDetectionStatus,
    StackEvidence,
    StackEvidenceKind,
    StackIdentity,
)


def _document(path: str, text: str) -> SourceDocument:
    return SourceDocument(
        entry=SourceEntry(path, Path("repository") / Path(path), len(text.encode("utf-8"))),
        text=text,
    )


def _detect(*documents: SourceDocument) -> tuple[StackDetection, ...]:
    return RepositoryStackDetector().detect(SourceScanResult(documents, ()))


def test_weak_indicators_remain_insufficient_evidence() -> None:
    detections = _detect(
        _document("angular.json", "{}"),
        _document("pom.xml", "<project />"),
        _document(
            "src/main/resources/db/migration/V1__example.sql",
            "CREATE TABLE example(id INT);",
        ),
    )

    assert [item.status for item in detections] == [
        StackDetectionStatus.INSUFFICIENT_EVIDENCE,
        StackDetectionStatus.INSUFFICIENT_EVIDENCE,
        StackDetectionStatus.INSUFFICIENT_EVIDENCE,
    ]
    assert all(item.evidence for item in detections)


def test_unrelated_keyword_occurrences_do_not_detect_stacks() -> None:
    detections = _detect(
        _document(
            "notes.txt",
            "angular.json @angular/core @RestController jdbc:postgresql:// CREATE EXTENSION",
        ),
        _document("not-a-component.ts.txt", "@Component({})"),
        _document("build.txt", "org.postgresql:postgresql spring-boot-starter-web"),
    )

    assert all(
        detection.status is StackDetectionStatus.INSUFFICIENT_EVIDENCE for detection in detections
    )
    assert all(not detection.evidence for detection in detections)


def test_indicators_in_comments_do_not_contribute_evidence() -> None:
    detections = _detect(
        _document("angular.json", "{}"),
        _document(
            "src/app/commented.component.ts",
            "// import { Component } from '@angular/core';\n/* @Component({}) */",
        ),
        _document("pom.xml", "<project />"),
        _document("src/main/java/Commented.java", "// @RestController\nclass Commented {}"),
        _document(
            "src/main/resources/db/migration/V1__commented.sql",
            "-- CREATE TABLE event(payload JSONB);",
        ),
    )

    assert all(
        detection.status is StackDetectionStatus.INSUFFICIENT_EVIDENCE for detection in detections
    )
    assert {item.code for item in detections[0].evidence} == {
        "angular_component_source",
        "angular_workspace_manifest",
    }
    assert {item.code for item in detections[1].evidence} == {"jvm_build_manifest"}
    assert {item.code for item in detections[2].evidence} == {"database_migration_sql"}


def test_angular_requires_two_independent_primary_indicators() -> None:
    angular = _detect(
        _document("package.json", '{"dependencies":{"@angular/core":"19"}}'),
        _document("src/app/example.component.ts", "export class Example {}"),
    )[0]

    assert angular.status is StackDetectionStatus.INSUFFICIENT_EVIDENCE
    assert {item.code for item in angular.evidence} == {
        "angular_component_source",
        "angular_core_dependency",
    }

    detected = _detect(
        _document("package.json", '{"dependencies":{"@angular/core":"19"}}'),
        _document(
            "src/app/example.component.ts",
            "import { Component } from '@angular/core';\n@Component({}) class Example {}",
        ),
    )[0]
    assert detected.status is StackDetectionStatus.DETECTED


@pytest.mark.parametrize("build_name", ["build.gradle", "build.gradle.kts"])
def test_gradle_spring_boot_and_postgresql_driver_are_strong_evidence(
    build_name: str,
) -> None:
    detections = _detect(
        _document(
            build_name,
            """
            plugins { id("org.springframework.boot") version "4.0.0" }
            dependencies { runtimeOnly("org.postgresql:postgresql:42.7.7") }
            """,
        )
    )

    assert detections[1].status is StackDetectionStatus.DETECTED
    assert detections[2].status is StackDetectionStatus.DETECTED


def test_spring_manifest_plus_annotation_is_sufficient_without_boot_dependency() -> None:
    spring = _detect(
        _document("pom.xml", "<project />"),
        _document("src/main/java/ExampleService.java", "@Service class ExampleService {}"),
    )[1]

    assert spring.status is StackDetectionStatus.DETECTED


def test_postgresql_specific_configuration_or_migration_sql_is_sufficient() -> None:
    configured = _detect(
        _document(
            "src/main/resources/application.yaml",
            "spring:\n  datasource:\n    url: jdbc:postgresql://localhost/example\n",
        )
    )[2]
    migration = _detect(
        _document(
            "src/main/resources/db/migration/V1__event.sql",
            "CREATE TABLE event(payload JSONB NOT NULL);",
        )
    )[2]

    assert configured.status is StackDetectionStatus.DETECTED
    assert migration.status is StackDetectionStatus.DETECTED


def test_results_and_evidence_have_deterministic_order() -> None:
    documents = (
        _document("z.component.ts", "import { Component } from '@angular/core';\n@Component({})"),
        _document("angular.json", "{}"),
        _document("package.json", '{"dependencies":{"@angular/core":"1"}}'),
    )

    first = _detect(*documents)
    second = _detect(*reversed(documents))

    assert first == second
    assert [result.stack for result in first] == list(StackIdentity)
    angular_paths = [evidence.path for evidence in first[0].evidence]
    assert angular_paths == sorted(angular_paths)


def test_positive_detection_requires_evidence_and_evidence_paths_are_normalized() -> None:
    with pytest.raises(ValidationError):
        StackDetection(
            stack=StackIdentity.ANGULAR,
            status=StackDetectionStatus.DETECTED,
            reason="invalid positive detection",
        )
    with pytest.raises(ValidationError):
        StackEvidence(
            kind=StackEvidenceKind.MANIFEST,
            code="manifest",
            path=r"src\angular.json",
            detail="invalid path",
        )
