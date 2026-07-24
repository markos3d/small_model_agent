from pathlib import Path

from smc.adapters.filesystem.repository_source import FilesystemSourceRepository
from smc.application.classify_artifacts import ArtifactClassifier
from smc.application.incremental_fingerprints import IncrementalFingerprintPlanner
from smc.domain.artifact import ArtifactQuality, ArtifactRole, RepositoryArtifact
from smc.domain.policies import production_pattern_eligibility

FIXTURE_ROOT = Path(__file__).parents[1] / "fixtures/angular_spring_repository"


def test_every_protected_fixture_source_has_a_deterministic_classification() -> None:
    repository = FilesystemSourceRepository(FIXTURE_ROOT)
    classifier = ArtifactClassifier()
    first_scan = repository.scan()
    first = classifier.classify(first_scan)
    second_scan = repository.scan()
    second = classifier.classify(second_scan)

    assert first == second
    assert [item.path for item in first] == sorted(
        document.relative_path for document in first_scan.documents
    )
    assert len(first) == len(first_scan.documents)
    assert all(item.classification.reasons for item in first)
    assert all(item.classification.confidence > 0 for item in first)


def test_fixture_classifies_all_specialized_roles_and_deprecated_quality() -> None:
    results = {
        item.path: item.classification
        for item in ArtifactClassifier().classify(FilesystemSourceRepository(FIXTURE_ROOT).scan())
    }

    assert results["src/app/customer/customer-table.component.ts"].role is ArtifactRole.PRODUCTION
    assert results["src/app/customer/customer-table.component.spec.ts"].role is ArtifactRole.TEST
    assert results["src/app/customer/mocks/customer.mock.ts"].role is ArtifactRole.MOCK
    assert results["src/app/customer/demo/customer-demo.component.ts"].role is ArtifactRole.DEMO
    assert (
        results["src/app/customer/customer-table.component.stories.ts"].role
        is ArtifactRole.STORYBOOK
    )
    assert results["src/app/generated/api.ts"].role is ArtifactRole.GENERATED
    assert (
        results["src/main/resources/db/migration/V001__customers.sql"].role
        is ArtifactRole.MIGRATION
    )
    assert results["angular.json"].role is ArtifactRole.CONFIGURATION
    assert results["src/app/legacy/legacy-customer.component.ts"].quality is (
        ArtifactQuality.DISCOURAGED
    )


def test_incremental_unchanged_fixture_scan_keeps_classification_identical() -> None:
    repository = FilesystemSourceRepository(FIXTURE_ROOT)
    planner = IncrementalFingerprintPlanner()
    classifier = ArtifactClassifier()
    initial_scan = repository.scan()
    initial_plan = planner.plan(initial_scan)
    unchanged_scan = repository.scan()
    unchanged_plan = planner.plan(unchanged_scan, initial_plan.fingerprints)

    assert unchanged_plan.documents_to_parse == ()
    assert classifier.classify(initial_scan) == classifier.classify(unchanged_scan)


def test_fixture_safety_roles_and_deprecated_sources_are_ineligible() -> None:
    classified = ArtifactClassifier().classify(FilesystemSourceRepository(FIXTURE_ROOT).scan())
    prohibited_paths = {
        "src/app/customer/customer-table.component.spec.ts",
        "src/app/customer/customer-table.component.stories.ts",
        "src/app/customer/mocks/customer.mock.ts",
        "src/app/customer/demo/customer-demo.component.ts",
        "src/app/generated/api.ts",
        "src/app/legacy/legacy-customer.component.ts",
        "src/test/java/example/customer/CustomerControllerTest.java",
    }

    for result in classified:
        if result.path not in prohibited_paths:
            continue
        artifact = RepositoryArtifact(
            id=result.path,
            path=result.path,
            artifact_type="source",
            classification=result.classification,
        )
        assert not production_pattern_eligibility(artifact).eligible
