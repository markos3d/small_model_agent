from dataclasses import dataclass

from smc.domain.artifact import ArtifactQuality, ArtifactRole, RepositoryArtifact
from smc.domain.pattern import Pattern, PatternStatus
from smc.domain.retrieval_filter import (
    ArtifactHardFilterDecision,
    CandidateFilterDisposition,
    CandidateFilterReason,
    CandidateFilterReasonCode,
    candidate_filter_reason_sort_key,
)
from smc.domain.task_classification import TaskArtifactTarget, TaskClassification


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

_HARD_FILTER_UNSAFE_ROLES = {
    ArtifactRole.TEST,
    ArtifactRole.MOCK,
    ArtifactRole.DEMO,
    ArtifactRole.STORYBOOK,
    ArtifactRole.GENERATED,
    ArtifactRole.CONFIGURATION,
    ArtifactRole.DOCUMENTATION,
    ArtifactRole.UNKNOWN,
}

_HARD_FILTER_UNSAFE_QUALITIES = {
    ArtifactQuality.DISCOURAGED,
    ArtifactQuality.FORBIDDEN,
    ArtifactQuality.UNKNOWN,
}


def production_pattern_eligibility(artifact: RepositoryArtifact) -> EligibilityDecision:
    classification = artifact.classification
    if classification.role in _PROHIBITED_PRODUCTION_ROLES:
        return EligibilityDecision(
            False,
            f"role '{classification.role.value}' is not eligible for production patterns",
        )
    safety_codes = _artifact_safety_evidence_codes(artifact)
    if safety_codes:
        return EligibilityDecision(
            False,
            f"safety evidence '{safety_codes[0]}' is not eligible for production patterns",
        )
    if classification.quality not in _ELIGIBLE_PRODUCTION_QUALITIES:
        return EligibilityDecision(
            False,
            f"quality '{classification.quality.value}' is not eligible for production patterns",
        )
    return EligibilityDecision(True, "artifact satisfies the production-pattern safety policy")


def planning_source_eligibility(
    artifact: RepositoryArtifact, *, migration_evidence: bool = False
) -> EligibilityDecision:
    """Admit safe migration evidence only for an explicitly scoped read-only task.

    Reading existing SQL does not approve it as a reusable production pattern.
    """
    if artifact.classification.role is not ArtifactRole.MIGRATION:
        return production_pattern_eligibility(artifact)
    if not migration_evidence:
        return EligibilityDecision(False, "migration evidence requires explicit task scope")
    if _artifact_safety_evidence_codes(artifact):
        return EligibilityDecision(False, "classification safety evidence excludes migration")
    if artifact.classification.quality not in (
        ArtifactQuality.APPROVED,
        ArtifactQuality.APPROVED_CANDIDATE,
        ArtifactQuality.NEUTRAL,
    ):
        return EligibilityDecision(False, "migration quality is not eligible for planning evidence")
    return EligibilityDecision(True, "safe migration evidence for an explicitly scoped task")


def repository_artifact_hard_filter(
    artifact: RepositoryArtifact,
    classification: TaskClassification,
) -> ArtifactHardFilterDecision:
    """Apply pre-scoring safety rules without inferring unsupported task exceptions."""

    artifact_classification = artifact.classification
    exclusion_reasons: list[CandidateFilterReason] = []

    if artifact_classification.role in _HARD_FILTER_UNSAFE_ROLES:
        exclusion_reasons.append(
            _filter_reason(
                CandidateFilterReasonCode.ROLE_NOT_ALLOWED,
                (artifact_classification.role.value,),
                "artifact role is not allowed by the current task-sensitive filter policy",
            )
        )
    elif (
        artifact_classification.role is ArtifactRole.MIGRATION
        and classification.artifact_target is not TaskArtifactTarget.MIGRATION
    ):
        exclusion_reasons.append(
            _filter_reason(
                CandidateFilterReasonCode.ROLE_NOT_ALLOWED,
                (ArtifactRole.MIGRATION.value,),
                "migration artifacts require an explicit classified migration target",
            )
        )

    safety_codes = _artifact_safety_evidence_codes(artifact)
    if safety_codes:
        exclusion_reasons.append(
            _filter_reason(
                CandidateFilterReasonCode.SAFETY_EVIDENCE_NOT_ALLOWED,
                safety_codes,
                "classification safety evidence excludes the artifact before scoring",
            )
        )

    if artifact_classification.quality in _HARD_FILTER_UNSAFE_QUALITIES:
        exclusion_reasons.append(
            _filter_reason(
                CandidateFilterReasonCode.QUALITY_NOT_ALLOWED,
                (artifact_classification.quality.value,),
                "artifact quality is not allowed by the pre-scoring safety policy",
            )
        )

    if exclusion_reasons:
        return ArtifactHardFilterDecision(
            disposition=CandidateFilterDisposition.EXCLUDED,
            reasons=tuple(sorted(exclusion_reasons, key=candidate_filter_reason_sort_key)),
        )

    if artifact_classification.role is ArtifactRole.MIGRATION:
        reason = _filter_reason(
            CandidateFilterReasonCode.MIGRATION_TARGET_ALLOWED,
            (ArtifactRole.MIGRATION.value,),
            "migration role is allowed for the explicitly classified migration target",
        )
    else:
        reason = _filter_reason(
            CandidateFilterReasonCode.PRODUCTION_ROLE_ALLOWED,
            (ArtifactRole.PRODUCTION.value,),
            "production role satisfies the repository-artifact hard filter",
        )
    return ArtifactHardFilterDecision(
        disposition=CandidateFilterDisposition.INCLUDED,
        reasons=(reason,),
    )


def default_pattern_eligibility(pattern: Pattern) -> EligibilityDecision:
    if pattern.status is not PatternStatus.APPROVED:
        return EligibilityDecision(
            False,
            f"status '{pattern.status.value}' is not eligible for normal pattern selection",
        )
    return EligibilityDecision(True, "pattern is approved for normal pattern selection")


def _artifact_safety_evidence_codes(artifact: RepositoryArtifact) -> tuple[str, ...]:
    return tuple(
        sorted(
            {
                reason.code
                for reason in artifact.classification.reasons
                if reason.code in _PROHIBITED_EVIDENCE_CODES
                or reason.code.startswith(_PROHIBITED_EVIDENCE_PREFIXES)
            }
        )
    )


def _filter_reason(
    code: CandidateFilterReasonCode,
    values: tuple[str, ...],
    detail: str,
) -> CandidateFilterReason:
    return CandidateFilterReason(code=code, values=values, detail=detail)
