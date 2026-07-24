from pathlib import Path

from smc.adapters.filesystem.repository_source import FilesystemSourceRepository
from smc.application.detect_repository_stacks import RepositoryStackDetector
from smc.application.incremental_fingerprints import IncrementalFingerprintPlanner
from smc.domain.stack import StackDetectionStatus, StackIdentity

FIXTURE_ROOT = Path(__file__).parents[1] / "fixtures/angular_spring_repository"


def _write(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")


def test_fixture_detects_all_supported_stacks_with_concrete_normalized_evidence() -> None:
    detections = RepositoryStackDetector().detect(FilesystemSourceRepository(FIXTURE_ROOT).scan())

    assert [detection.stack for detection in detections] == list(StackIdentity)
    assert all(detection.status is StackDetectionStatus.DETECTED for detection in detections)
    assert all(detection.evidence for detection in detections)
    assert all(
        "\\" not in evidence.path and not Path(evidence.path).is_absolute()
        for detection in detections
        for evidence in detection.evidence
    )


def test_unchanged_protected_scans_produce_identical_detections() -> None:
    repository = FilesystemSourceRepository(FIXTURE_ROOT)
    detector = RepositoryStackDetector()
    planner = IncrementalFingerprintPlanner()

    first_scan = repository.scan()
    initial_plan = planner.plan(first_scan)
    second_scan = repository.scan()
    unchanged_plan = planner.plan(second_scan, initial_plan.fingerprints)

    assert unchanged_plan.documents_to_parse == ()
    assert detector.detect(first_scan) == detector.detect(second_scan)


def test_ignored_and_skipped_sources_cannot_contribute_evidence(tmp_path: Path) -> None:
    _write(tmp_path / ".smcignore", "ignored/\n")
    _write(tmp_path / "readme.txt", "unrelated repository")
    _write(tmp_path / "ignored/angular.json", "{}")
    _write(
        tmp_path / "ignored/package.json",
        '{"dependencies":{"@angular/core":"1"}}',
    )
    _write(
        tmp_path / "ignored/pom.xml",
        """
        <project><dependencies>
          <dependency><groupId>org.springframework.boot</groupId>
            <artifactId>spring-boot-starter-web</artifactId></dependency>
          <dependency><groupId>org.postgresql</groupId>
            <artifactId>postgresql</artifactId></dependency>
        </dependencies></project>
        """,
    )
    _write(
        tmp_path / "oversized.component.ts",
        "import { Component } from '@angular/core'; @Component({})" + ("x" * 200),
    )
    (tmp_path / "binary.java").write_bytes(b"@RestController\x00")
    (tmp_path / "invalid.properties").write_bytes(b"jdbc:postgresql://localhost/db\xff")

    scan = FilesystemSourceRepository(tmp_path, max_file_size_bytes=128).scan()
    detections = RepositoryStackDetector().detect(scan)

    assert all(
        detection.status is StackDetectionStatus.INSUFFICIENT_EVIDENCE for detection in detections
    )
    assert all(not detection.evidence for detection in detections)
