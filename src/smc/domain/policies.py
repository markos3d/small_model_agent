from dataclasses import dataclass

from smc.domain.artifact import ArtifactQuality, ArtifactRole, RepositoryArtifact


@dataclass(frozen=True)
class EligibilityDecision:
    eligible: bool
    reason: str


_PROHIBITED_PRODUCTION_ROLES = {
    ArtifactRole.TEST,
    ArtifactRole.MOCK,
    ArtifactRole.DEMO,
    ArtifactRole.STORYBOOK,
    ArtifactRole.GENERATED,
    ArtifactRole.UNKNOWN,
}

_PROHIBITED_EVIDENCE_PREFIXES = (
    "generated_",
    "storybook_",
    "mock_",
    "demo_",
    "test_",
    "deprecated_",
)


def production_pattern_eligibility(artifact: RepositoryArtifact) -> EligibilityDecision:
    classification = artifact.classification
    if classification.role in _PROHIBITED_PRODUCTION_ROLES:
        return EligibilityDecision(
            False,
            f"role '{classification.role.value}' is not eligible for production patterns",
        )
    safety_reason = next(
        (
            reason
            for reason in classification.reasons
            if reason.code.startswith(_PROHIBITED_EVIDENCE_PREFIXES)
        ),
        None,
    )
    if safety_reason is not None:
        return EligibilityDecision(
            False,
            f"safety evidence '{safety_reason.code}' is not eligible for production patterns",
        )
    if classification.quality in {
        ArtifactQuality.DISCOURAGED,
        ArtifactQuality.FORBIDDEN,
        ArtifactQuality.UNKNOWN,
    }:
        return EligibilityDecision(
            False,
            f"quality '{classification.quality.value}' is not eligible for production patterns",
        )
    return EligibilityDecision(True, "artifact satisfies the production-pattern safety policy")
