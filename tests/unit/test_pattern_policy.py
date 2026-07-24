import pytest

from smc.domain.artifact import (
    ArtifactClassification,
    ArtifactQuality,
    ArtifactRole,
    EvidenceSignal,
    RepositoryArtifact,
)
from smc.domain.policies import production_pattern_eligibility


def artifact(
    role: ArtifactRole,
    quality: ArtifactQuality,
    reason: str = "classified",
) -> RepositoryArtifact:
    return RepositoryArtifact(
        id="artifact-1",
        path="src/example.ts",
        artifact_type="source",
        classification=ArtifactClassification(
            role=role,
            quality=quality,
            confidence=1.0,
            reasons=(EvidenceSignal(code=reason, path="src/example.ts", detail="test evidence"),),
        ),
    )


@pytest.mark.parametrize(
    "role",
    [
        ArtifactRole.TEST,
        ArtifactRole.MOCK,
        ArtifactRole.DEMO,
        ArtifactRole.STORYBOOK,
        ArtifactRole.GENERATED,
    ],
)
def test_prohibited_roles_are_never_production_patterns(role: ArtifactRole) -> None:
    decision = production_pattern_eligibility(artifact(role, ArtifactQuality.APPROVED))
    assert not decision.eligible


def test_unknown_role_is_never_a_production_pattern() -> None:
    decision = production_pattern_eligibility(
        artifact(ArtifactRole.UNKNOWN, ArtifactQuality.NEUTRAL)
    )
    assert not decision.eligible


@pytest.mark.parametrize(
    "quality",
    [
        ArtifactQuality.DISCOURAGED,
        ArtifactQuality.FORBIDDEN,
        ArtifactQuality.UNKNOWN,
    ],
)
def test_unsafe_quality_is_never_a_production_pattern(quality: ArtifactQuality) -> None:
    decision = production_pattern_eligibility(artifact(ArtifactRole.PRODUCTION, quality))
    assert not decision.eligible


def test_deprecated_evidence_blocks_production_pattern() -> None:
    decision = production_pattern_eligibility(
        artifact(ArtifactRole.PRODUCTION, ArtifactQuality.APPROVED, reason="deprecated_path")
    )
    assert not decision.eligible


def test_approved_production_artifact_is_eligible() -> None:
    decision = production_pattern_eligibility(
        artifact(ArtifactRole.PRODUCTION, ArtifactQuality.APPROVED)
    )
    assert decision.eligible
