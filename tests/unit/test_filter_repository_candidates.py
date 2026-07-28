import pytest
from pydantic import ValidationError

from smc.application.classify_task import ClassifyTaskRequest, RuleFirstTaskClassifier
from smc.application.filter_repository_candidates import (
    DeterministicRepositoryCandidateFilter,
    FilterRepositoryCandidatesRequest,
)
from smc.application.generate_lexical_candidates import (
    DeterministicLexicalCandidateGenerator,
    GenerateLexicalCandidatesRequest,
)
from smc.domain.artifact import (
    ArtifactClassification,
    ArtifactQuality,
    ArtifactRole,
    EvidenceSignal,
    RepositoryArtifact,
)
from smc.domain.retrieval_candidate import CandidateGenerationOutcome
from smc.domain.retrieval_filter import (
    CandidateFilterDisposition,
    CandidateFilterReasonCode,
)


def _artifact(
    identifier: str,
    *,
    path: str | None = None,
    symbols: tuple[str, ...] = ("CustomerArtifact",),
    language: str | None = "typescript",
    artifact_type: str = "typescript_source",
    role: ArtifactRole = ArtifactRole.PRODUCTION,
    quality: ArtifactQuality = ArtifactQuality.APPROVED_CANDIDATE,
    reason_codes: tuple[str, ...] = ("fixture",),
) -> RepositoryArtifact:
    artifact_path = path or f"src/customer/{identifier}.ts"
    return RepositoryArtifact(
        id=identifier,
        path=artifact_path,
        language=language,
        artifact_type=artifact_type,
        classification=ArtifactClassification(
            role=role,
            quality=quality,
            confidence=1.0,
            reasons=tuple(
                EvidenceSignal(code=code, path=artifact_path, detail=f"{code} evidence")
                for code in reason_codes
            ),
        ),
        symbols=symbols,
    )


def _classification(text: str = "Review customer component"):
    return RuleFirstTaskClassifier().classify(
        ClassifyTaskRequest(text=text, known_feature_modules=("customer",))
    )


def _request(
    artifacts: tuple[RepositoryArtifact, ...],
    *,
    text: str = "Review customer component",
) -> FilterRepositoryCandidatesRequest:
    classification = _classification(text)
    generation = DeterministicLexicalCandidateGenerator().generate(
        GenerateLexicalCandidatesRequest(
            text=text,
            classification=classification,
            artifacts=artifacts,
        )
    )
    return FilterRepositoryCandidatesRequest(
        classification=classification,
        generation=generation,
        artifacts=tuple(reversed(artifacts)),
    )


def test_includes_safe_production_and_keeps_unsafe_matches_as_excluded_decisions() -> None:
    artifacts = (
        _artifact("z-production"),
        _artifact(
            "a-mock",
            role=ArtifactRole.MOCK,
            quality=ArtifactQuality.FORBIDDEN,
        ),
    )

    result = DeterministicRepositoryCandidateFilter().filter(_request(artifacts))

    assert [decision.candidate.identity.value for decision in result.decisions] == [
        "a-mock",
        "z-production",
    ]
    excluded, included = result.decisions
    assert excluded.disposition is CandidateFilterDisposition.EXCLUDED
    assert [reason.code for reason in excluded.reasons] == [
        CandidateFilterReasonCode.QUALITY_NOT_ALLOWED,
        CandidateFilterReasonCode.ROLE_NOT_ALLOWED,
    ]
    assert excluded.candidate.reasons
    assert included.disposition is CandidateFilterDisposition.INCLUDED
    assert included.reasons[0].code is CandidateFilterReasonCode.PRODUCTION_ROLE_ALLOWED


@pytest.mark.parametrize(
    "role",
    [
        ArtifactRole.TEST,
        ArtifactRole.MOCK,
        ArtifactRole.DEMO,
        ArtifactRole.STORYBOOK,
        ArtifactRole.GENERATED,
        ArtifactRole.CONFIGURATION,
        ArtifactRole.DOCUMENTATION,
        ArtifactRole.UNKNOWN,
    ],
)
def test_non_production_roles_remain_excluded_without_explicit_task_scope(
    role: ArtifactRole,
) -> None:
    quality = ArtifactQuality.UNKNOWN if role is ArtifactRole.UNKNOWN else ArtifactQuality.NEUTRAL
    result = DeterministicRepositoryCandidateFilter().filter(
        _request((_artifact("candidate", role=role, quality=quality),))
    )

    assert result.decisions[0].disposition is CandidateFilterDisposition.EXCLUDED
    assert CandidateFilterReasonCode.ROLE_NOT_ALLOWED in {
        reason.code for reason in result.decisions[0].reasons
    }


@pytest.mark.parametrize(
    "quality",
    [
        ArtifactQuality.DISCOURAGED,
        ArtifactQuality.FORBIDDEN,
        ArtifactQuality.UNKNOWN,
    ],
)
def test_unsafe_quality_is_excluded_before_scoring(quality: ArtifactQuality) -> None:
    result = DeterministicRepositoryCandidateFilter().filter(
        _request((_artifact("candidate", quality=quality),))
    )

    decision = result.decisions[0]
    assert decision.disposition is CandidateFilterDisposition.EXCLUDED
    assert [reason.code for reason in decision.reasons] == [
        CandidateFilterReasonCode.QUALITY_NOT_ALLOWED
    ]


@pytest.mark.parametrize("quality", [ArtifactQuality.NEUTRAL, ArtifactQuality.APPROVED])
def test_safe_production_quality_is_not_used_as_a_score(quality: ArtifactQuality) -> None:
    decision = (
        DeterministicRepositoryCandidateFilter()
        .filter(_request((_artifact("candidate", quality=quality),)))
        .decisions[0]
    )

    assert decision.disposition is CandidateFilterDisposition.INCLUDED
    assert decision.reasons[0].values == ("production",)


def test_retained_deprecated_or_generated_evidence_excludes_production_override() -> None:
    artifacts = (
        _artifact("deprecated", reason_codes=("deprecated_source_indicator",)),
        _artifact("generated", reason_codes=("generated_path",)),
    )

    result = DeterministicRepositoryCandidateFilter().filter(_request(artifacts))

    assert all(
        decision.disposition is CandidateFilterDisposition.EXCLUDED for decision in result.decisions
    )
    assert [reason.values for decision in result.decisions for reason in decision.reasons] == [
        ("deprecated_source_indicator",),
        ("generated_path",),
    ]


def test_migration_requires_and_accepts_explicit_classified_migration_target() -> None:
    migration = _artifact(
        "customer-migration",
        role=ArtifactRole.MIGRATION,
        quality=ArtifactQuality.NEUTRAL,
    )

    ordinary = DeterministicRepositoryCandidateFilter().filter(_request((migration,)))
    targeted = DeterministicRepositoryCandidateFilter().filter(
        _request((migration,), text="Review customer migration")
    )

    assert ordinary.decisions[0].disposition is CandidateFilterDisposition.EXCLUDED
    assert targeted.decisions[0].disposition is CandidateFilterDisposition.INCLUDED
    assert (
        targeted.decisions[0].reasons[0].code is CandidateFilterReasonCode.MIGRATION_TARGET_ALLOWED
    )


def test_empty_generation_remains_an_explicit_empty_filter_result() -> None:
    result = DeterministicRepositoryCandidateFilter().filter(_request(()))

    assert result.source_outcome is CandidateGenerationOutcome.EMPTY_INDEX
    assert result.decisions == ()


def test_no_match_generation_remains_distinct_from_an_empty_index() -> None:
    artifact = _artifact(
        "orders",
        path="src/orders/invoice.ts",
        symbols=("Invoice",),
        language=None,
        artifact_type="configuration",
    )

    result = DeterministicRepositoryCandidateFilter().filter(_request((artifact,)))

    assert result.source_outcome is CandidateGenerationOutcome.NO_MATCH
    assert result.decisions == ()


def test_missing_artifact_and_mismatched_provenance_are_rejected() -> None:
    artifact = _artifact("candidate")
    request = _request((artifact,))

    with pytest.raises(ValueError, match="no indexed repository artifact"):
        FilterRepositoryCandidatesRequest(
            classification=request.classification,
            generation=request.generation,
            artifacts=(),
        )

    changed_artifact = artifact.model_copy(update={"artifact_type": "angular_component"})
    with pytest.raises(ValueError, match="provenance does not match"):
        FilterRepositoryCandidatesRequest(
            classification=request.classification,
            generation=request.generation,
            artifacts=(changed_artifact,),
        )


def test_filter_models_reject_mutation() -> None:
    result = DeterministicRepositoryCandidateFilter().filter(_request((_artifact("candidate"),)))

    with pytest.raises(ValidationError):
        result.decisions[0].disposition = CandidateFilterDisposition.EXCLUDED
