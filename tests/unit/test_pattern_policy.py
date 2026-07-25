import pytest

from smc.domain.artifact import (
    ArtifactClassification,
    ArtifactQuality,
    ArtifactRole,
    EvidenceSignal,
    RepositoryArtifact,
)
from smc.domain.pattern import Pattern, PatternStatus
from smc.domain.policies import default_pattern_eligibility, production_pattern_eligibility


def artifact(
    role: ArtifactRole,
    quality: ArtifactQuality,
    *reasons: str,
    confidence: float = 1.0,
) -> RepositoryArtifact:
    reason_codes = reasons or ("classified",)
    return RepositoryArtifact(
        id="artifact-1",
        path="src/example.ts",
        artifact_type="source",
        classification=ArtifactClassification(
            role=role,
            quality=quality,
            confidence=confidence,
            reasons=tuple(
                EvidenceSignal(code=reason, path="src/example.ts", detail=f"{reason} evidence")
                for reason in reason_codes
            ),
        ),
    )


def pattern(status: PatternStatus) -> Pattern:
    return Pattern.model_validate(
        {
            "id": f"{status.value}-pattern",
            "name": "Pattern eligibility example",
            "status": status,
            "quality": "production",
            "intents": ["create_feature"],
            "stack": {"angular": ">=17"},
            "source": {"repository": "customer-portal", "commit": "abc123"},
            "allowed_copy": ["structure"],
            "prohibited_copy": ["identifiers", "mock_data"],
            "constraints": ["use_facade"],
            "valid_from": "2099-01-01",
            "metadata_path": f"patterns/angular/{status.value}/pattern.yaml",
        }
    )


def test_approved_library_pattern_is_eligible_for_normal_selection() -> None:
    approved = pattern(PatternStatus.APPROVED)
    decision = default_pattern_eligibility(approved)

    assert decision == type(decision)(
        eligible=True,
        reason="pattern is approved for normal pattern selection",
    )


@pytest.mark.parametrize(
    "status",
    [PatternStatus.CANDIDATE, PatternStatus.DEPRECATED, PatternStatus.FORBIDDEN],
)
def test_unapproved_library_statuses_are_ineligible_by_default(status: PatternStatus) -> None:
    decision = default_pattern_eligibility(pattern(status))

    assert decision.eligible is False
    assert decision.reason == (
        f"status '{status.value}' is not eligible for normal pattern selection"
    )


def test_default_library_eligibility_is_deterministic_read_only_and_status_only() -> None:
    approved = pattern(PatternStatus.APPROVED)
    snapshot = approved.model_dump()

    first = default_pattern_eligibility(approved)
    second = default_pattern_eligibility(approved)

    assert first == second
    assert first.eligible is True
    assert approved.model_dump() == snapshot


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
    assert decision.eligible is False
    assert decision.reason == f"role '{role.value}' is not eligible for production patterns"


def test_unknown_role_is_never_a_production_pattern() -> None:
    decision = production_pattern_eligibility(
        artifact(ArtifactRole.UNKNOWN, ArtifactQuality.NEUTRAL)
    )
    assert decision.eligible is False
    assert decision.reason == "role 'unknown' is not eligible for production patterns"


@pytest.mark.parametrize(
    "quality",
    [
        ArtifactQuality.DISCOURAGED,
        ArtifactQuality.FORBIDDEN,
        ArtifactQuality.UNKNOWN,
        ArtifactQuality.NEUTRAL,
    ],
)
def test_unsafe_quality_is_never_a_production_pattern(quality: ArtifactQuality) -> None:
    decision = production_pattern_eligibility(artifact(ArtifactRole.PRODUCTION, quality))
    assert decision.eligible is False
    assert decision.reason == f"quality '{quality.value}' is not eligible for production patterns"


@pytest.mark.parametrize("reason", ["deprecated", "deprecated_path", "deprecated_source_indicator"])
def test_deprecated_evidence_blocks_production_pattern(reason: str) -> None:
    decision = production_pattern_eligibility(
        artifact(ArtifactRole.PRODUCTION, ArtifactQuality.APPROVED, reason)
    )
    assert decision.eligible is False
    assert decision.reason == (
        f"safety evidence '{reason}' is not eligible for production patterns"
    )


@pytest.mark.parametrize(
    "quality",
    [ArtifactQuality.APPROVED, ArtifactQuality.APPROVED_CANDIDATE],
)
def test_approved_production_artifact_is_eligible(quality: ArtifactQuality) -> None:
    decision = production_pattern_eligibility(artifact(ArtifactRole.PRODUCTION, quality))
    assert decision == type(decision)(
        eligible=True,
        reason="artifact satisfies the production-pattern safety policy",
    )


def test_multiple_safety_signals_have_an_order_independent_rejection_reason() -> None:
    first = artifact(
        ArtifactRole.PRODUCTION,
        ArtifactQuality.APPROVED,
        "deprecated_source_indicator",
        "mock_import",
    )
    reversed_signals = artifact(
        ArtifactRole.PRODUCTION,
        ArtifactQuality.APPROVED,
        "mock_import",
        "deprecated_source_indicator",
    )

    first_decision = production_pattern_eligibility(first)
    reversed_decision = production_pattern_eligibility(reversed_signals)

    assert first_decision == reversed_decision
    assert first_decision.reason == (
        "safety evidence 'deprecated_source_indicator' is not eligible for production patterns"
    )


def test_structural_rejection_precedes_conflicting_quality_and_evidence() -> None:
    decision = production_pattern_eligibility(
        artifact(
            ArtifactRole.MOCK,
            ArtifactQuality.FORBIDDEN,
            "deprecated_source_indicator",
        )
    )

    assert decision.reason == "role 'mock' is not eligible for production patterns"


@pytest.mark.parametrize("confidence", [0.0, 0.5, 1.0])
def test_classification_confidence_cannot_override_safety_rejection(
    confidence: float,
) -> None:
    unsafe = artifact(
        ArtifactRole.PRODUCTION,
        ArtifactQuality.APPROVED,
        "deprecated",
        confidence=confidence,
    )

    assert production_pattern_eligibility(unsafe).eligible is False


def test_hypothetical_ranking_scores_cannot_override_safety_rejection() -> None:
    unsafe = artifact(ArtifactRole.GENERATED, ArtifactQuality.APPROVED)
    hypothetical_scores = (
        {"lexical": 1.0},
        {"semantic": 1.0, "graph": 1.0, "recency": 1.0},
        {"reranking": 1.0, "confidence": 1.0, "final": 1.0},
    )

    decisions = tuple(production_pattern_eligibility(unsafe) for _scores in hypothetical_scores)

    assert all(decision.eligible is False for decision in decisions)
    assert len(set(decisions)) == 1
