from pathlib import Path

import pytest
from pydantic import ValidationError

from smc.application.classify_artifacts import ArtifactClassifier
from smc.application.ports.source_repository import (
    SkippedSource,
    SourceDocument,
    SourceEntry,
    SourceScanResult,
    SourceSkipReason,
)
from smc.domain.artifact import (
    ArtifactQuality,
    ArtifactRole,
    OverrideProvenance,
    RepositoryArtifact,
)
from smc.domain.classification import ClassificationOverride
from smc.domain.policies import production_pattern_eligibility


def _document(path: str, text: str) -> SourceDocument:
    return SourceDocument(
        entry=SourceEntry(
            relative_path=path,
            absolute_path=Path("C:/repository") / Path(path),
            size_bytes=len(text.encode()),
        ),
        text=text,
    )


def _classify(path: str, text: str):
    result = ArtifactClassifier().classify(SourceScanResult((_document(path, text),), ()))
    return result[0].classification


@pytest.mark.parametrize(
    ("path", "text", "expected_role", "expected_quality"),
    [
        (
            "src/app/customer.component.ts",
            "export class CustomerComponent {}",
            ArtifactRole.PRODUCTION,
            ArtifactQuality.APPROVED_CANDIDATE,
        ),
        (
            "src/app/customer.component.spec.ts",
            "describe('customer', () => {});",
            ArtifactRole.TEST,
            ArtifactQuality.NEUTRAL,
        ),
        (
            "src/app/mocks/customer.ts",
            "export const CUSTOMERS = [];",
            ArtifactRole.MOCK,
            ArtifactQuality.FORBIDDEN,
        ),
        (
            "src/app/demo/customer.ts",
            "export class CustomerComponent {}",
            ArtifactRole.DEMO,
            ArtifactQuality.FORBIDDEN,
        ),
        (
            "src/app/customer.stories.ts",
            "export default {};",
            ArtifactRole.STORYBOOK,
            ArtifactQuality.FORBIDDEN,
        ),
        (
            "src/generated/customer.ts",
            "export interface Customer {}",
            ArtifactRole.GENERATED,
            ArtifactQuality.FORBIDDEN,
        ),
        (
            "src/main/resources/db/migration/V001__customer.sql",
            "CREATE TABLE customer (id BIGINT);",
            ArtifactRole.MIGRATION,
            ArtifactQuality.NEUTRAL,
        ),
        (
            "angular.json",
            '{"projects": {}}',
            ArtifactRole.CONFIGURATION,
            ArtifactQuality.NEUTRAL,
        ),
        (
            "docs/design.md",
            "# Design",
            ArtifactRole.DOCUMENTATION,
            ArtifactQuality.NEUTRAL,
        ),
        (
            "data/customer.records",
            "customer mockery demonstration",
            ArtifactRole.UNKNOWN,
            ArtifactQuality.UNKNOWN,
        ),
    ],
)
def test_required_roles_have_quality_confidence_and_concrete_reasons(
    path: str,
    text: str,
    expected_role: ArtifactRole,
    expected_quality: ArtifactQuality,
) -> None:
    classification = _classify(path, text)

    assert classification.role is expected_role
    assert classification.quality is expected_quality
    assert 0.0 < classification.confidence <= 1.0
    assert classification.reasons
    assert all(
        reason.code and reason.detail and reason.path == path for reason in classification.reasons
    )


@pytest.mark.parametrize(
    ("path", "text", "expected"),
    [
        (
            "src/generated/customer.component.spec.ts",
            "export class ProductionCustomerComponent {}",
            ArtifactRole.GENERATED,
        ),
        (
            "src/mocks/customer.stories.ts",
            "export class CustomerComponent {}",
            ArtifactRole.STORYBOOK,
        ),
        (
            "src/demo/customer.spec.ts",
            "export class CustomerComponent {}",
            ArtifactRole.DEMO,
        ),
    ],
)
def test_strong_signals_resolve_conflicts_by_explicit_precedence(
    path: str,
    text: str,
    expected: ArtifactRole,
) -> None:
    classification = _classify(path, text)

    assert classification.role is expected
    assert {reason.code for reason in classification.reasons} >= {
        "production_source_structure",
        "role_selected",
    }


def test_comments_and_unrelated_weak_keywords_do_not_create_unsafe_roles() -> None:
    classification = _classify(
        "src/customer/mockery-demonstration.ts",
        """
        // import type { Meta } from '@storybook/angular';
        // mock data demo sample
        export class MockeryDemonstration {}
        """,
    )

    assert classification.role is ArtifactRole.PRODUCTION
    assert not any(
        reason.code.startswith(("mock_", "demo_", "storybook_"))
        for reason in classification.reasons
    )


@pytest.mark.parametrize(
    "path",
    [
        "src/main/java/example/customer/CustomerService.java",
        "src/main/java/com/example/customer/CustomerService.java",
    ],
)
def test_java_example_package_namespace_is_not_demo_code(path: str) -> None:
    classification = _classify(
        path,
        """
        package example.customer;
        import org.springframework.stereotype.Service;
        @Service public class CustomerService {}
        """,
    )

    assert classification.role is ArtifactRole.PRODUCTION
    assert classification.quality is ArtifactQuality.APPROVED_CANDIDATE
    assert not any(reason.code == "demo_path" for reason in classification.reasons)


def test_valid_manual_override_has_visible_provenance_and_deterministic_results() -> None:
    scan = SourceScanResult((_document("src/customer.ts", "export class Customer {}"),), ())
    override = ClassificationOverride(
        path="src/customer.ts",
        role=ArtifactRole.DOCUMENTATION,
        quality=ArtifactQuality.APPROVED,
        provenance=OverrideProvenance(
            source=".smc/classifications.yaml",
            author="architecture-team",
            reason="canonical annotated example",
        ),
    )
    classifier = ArtifactClassifier()

    first = classifier.classify(scan, (override,))
    second = classifier.classify(scan, (override,))

    assert first == second
    classification = first[0].classification
    assert classification.role is ArtifactRole.DOCUMENTATION
    assert classification.quality is ArtifactQuality.APPROVED
    assert classification.override_provenance == override.provenance
    assert {reason.code for reason in classification.reasons} >= {
        "manual_override_role",
        "manual_override_quality",
        "manual_override_provenance",
    }


def test_override_cannot_make_retained_generated_evidence_eligible() -> None:
    path = "src/generated/customer.ts"
    scan = SourceScanResult((_document(path, "export class Customer {}"),), ())
    override = ClassificationOverride(
        path=path,
        role=ArtifactRole.PRODUCTION,
        quality=ArtifactQuality.APPROVED,
        provenance=OverrideProvenance(
            source=".smc/classifications.yaml",
            reason="reviewed source",
        ),
    )
    classified = ArtifactClassifier().classify(scan, (override,))[0]
    artifact = RepositoryArtifact(
        id="artifact-1",
        path=path,
        artifact_type="source",
        classification=classified.classification,
    )

    assert classified.classification.role is ArtifactRole.PRODUCTION
    assert any(reason.code == "generated_path" for reason in classified.classification.reasons)
    assert not production_pattern_eligibility(artifact).eligible


def test_invalid_and_internally_inconsistent_overrides_are_rejected() -> None:
    provenance = OverrideProvenance(source=".smc/classifications.yaml", reason="review")
    with pytest.raises(ValidationError, match="must set role or quality"):
        ClassificationOverride(path="src/customer.ts", provenance=provenance)
    with pytest.raises(ValidationError, match="unsafe roles"):
        ClassificationOverride(
            path="src/customer.spec.ts",
            role=ArtifactRole.TEST,
            quality=ArtifactQuality.APPROVED_CANDIDATE,
            provenance=provenance,
        )
    with pytest.raises(ValidationError, match="normalized"):
        ClassificationOverride(
            path="../customer.ts",
            role=ArtifactRole.PRODUCTION,
            provenance=provenance,
        )


def test_unmatched_and_duplicate_override_paths_are_rejected() -> None:
    scan = SourceScanResult((_document("src/customer.ts", "export class Customer {}"),), ())
    override = ClassificationOverride(
        path="src/missing.ts",
        role=ArtifactRole.PRODUCTION,
        provenance=OverrideProvenance(source="test", reason="typo"),
    )
    with pytest.raises(ValueError, match="unclassified paths"):
        ArtifactClassifier().classify(scan, (override,))

    matching = override.model_copy(update={"path": "src/customer.ts"})
    with pytest.raises(ValueError, match="duplicate"):
        ArtifactClassifier().classify(scan, (matching, matching))


def test_only_protected_documents_are_classified_and_output_is_sorted() -> None:
    scan = SourceScanResult(
        (
            _document("z.ts", "export const Z = 1;"),
            _document("a.ts", "export const A = 1;"),
        ),
        (
            SkippedSource(
                "ignored.ts",
                SourceSkipReason.SMCIGNORE,
                "excluded by .smcignore",
            ),
        ),
    )

    first = ArtifactClassifier().classify(scan)
    second = ArtifactClassifier().classify(scan)

    assert first == second
    assert [item.path for item in first] == ["a.ts", "z.ts"]
    assert "ignored.ts" not in {item.path for item in first}
