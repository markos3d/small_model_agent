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
}


def production_pattern_eligibility(artifact: RepositoryArtifact) -> EligibilityDecision:
    classification = artifact.classification
    if classification.role in _PROHIBITED_PRODUCTION_ROLES:
        return EligibilityDecision(
            False,
            f"role '{classification.role.value}' is not eligible for production patterns",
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
    if any(reason.code == "deprecated" for reason in classification.reasons):
        return EligibilityDecision(False, "deprecated artifacts are not eligible")
    return EligibilityDecision(True, "artifact satisfies the production-pattern safety policy")
