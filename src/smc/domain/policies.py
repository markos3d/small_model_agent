from dataclasses import dataclass

from smc.domain.artifact import ArtifactQuality, ArtifactRole, RepositoryArtifact
from smc.domain.pattern import Pattern, PatternStatus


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

_PROHIBITED_EVIDENCE_CODES = frozenset(
    prefix.removesuffix("_") for prefix in _PROHIBITED_EVIDENCE_PREFIXES
)

_ELIGIBLE_PRODUCTION_QUALITIES = {
    ArtifactQuality.APPROVED,
    ArtifactQuality.APPROVED_CANDIDATE,
}


def production_pattern_eligibility(artifact: RepositoryArtifact) -> EligibilityDecision:
    classification = artifact.classification
    if classification.role in _PROHIBITED_PRODUCTION_ROLES:
        return EligibilityDecision(
            False,
            f"role '{classification.role.value}' is not eligible for production patterns",
        )
    safety_reason = min(
        (
            reason
            for reason in classification.reasons
            if reason.code in _PROHIBITED_EVIDENCE_CODES
            or reason.code.startswith(_PROHIBITED_EVIDENCE_PREFIXES)
        ),
        key=lambda reason: (reason.code, reason.path, reason.detail),
        default=None,
    )
    if safety_reason is not None:
        return EligibilityDecision(
            False,
            f"safety evidence '{safety_reason.code}' is not eligible for production patterns",
        )
    if classification.quality not in _ELIGIBLE_PRODUCTION_QUALITIES:
        return EligibilityDecision(
            False,
            f"quality '{classification.quality.value}' is not eligible for production patterns",
        )
    return EligibilityDecision(True, "artifact satisfies the production-pattern safety policy")


def default_pattern_eligibility(pattern: Pattern) -> EligibilityDecision:
    if pattern.status is not PatternStatus.APPROVED:
        return EligibilityDecision(
            False,
            f"status '{pattern.status.value}' is not eligible for normal pattern selection",
        )
    return EligibilityDecision(True, "pattern is approved for normal pattern selection")
