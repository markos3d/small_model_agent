from smc.application.classify_task import ClassifyTaskRequest, RuleFirstTaskClassifier
from smc.application.filter_repository_candidates import (
    DeterministicRepositoryCandidateFilter,
    FilterRepositoryCandidatesRequest,
)
from smc.application.generate_lexical_candidates import (
    DeterministicLexicalCandidateGenerator,
    GenerateLexicalCandidatesRequest,
)
from smc.application.score_repository_candidates import (
    DeterministicRepositoryCandidateLexicalScorer,
)
from smc.domain.artifact import (
    ArtifactClassification,
    ArtifactQuality,
    ArtifactRole,
    EvidenceSignal,
    RepositoryArtifact,
)
from smc.domain.retrieval_score import (
    LexicalScoreComponentCode,
    LexicalScoreDisposition,
    LexicalScoreReasonCode,
)


def _artifact(
    identifier: str,
    path: str,
    *,
    artifact_type: str = "typescript_source",
    language: str | None = "typescript",
    symbols: tuple[str, ...] = (),
    role: ArtifactRole = ArtifactRole.PRODUCTION,
    quality: ArtifactQuality = ArtifactQuality.NEUTRAL,
) -> RepositoryArtifact:
    return RepositoryArtifact(
        id=identifier,
        path=path,
        language=language,
        artifact_type=artifact_type,
        classification=ArtifactClassification(
            role=role,
            quality=quality,
            confidence=1.0,
            reasons=(EvidenceSignal(code="fixture", path=path, detail="fixture"),),
        ),
        symbols=symbols,
    )


def _filtered(
    artifacts: tuple[RepositoryArtifact, ...],
    text: str = "Review customer component",
):
    classification = RuleFirstTaskClassifier().classify(
        ClassifyTaskRequest(text=text, known_feature_modules=("customer",))
    )
    generation = DeterministicLexicalCandidateGenerator().generate(
        GenerateLexicalCandidatesRequest(
            text=text,
            classification=classification,
            artifacts=artifacts,
        )
    )
    return DeterministicRepositoryCandidateFilter().filter(
        FilterRepositoryCandidatesRequest(
            classification=classification,
            generation=generation,
            artifacts=tuple(reversed(artifacts)),
        )
    )


def test_scores_only_included_candidates_from_recorded_lexical_evidence() -> None:
    artifacts = (
        _artifact(
            "z-component",
            "src/app/customer/customer.component.ts",
            artifact_type="angular_component",
            symbols=("CustomerComponent",),
        ),
        _artifact(
            "a-mock",
            "src/app/customer/customer.mock.ts",
            role=ArtifactRole.MOCK,
            quality=ArtifactQuality.FORBIDDEN,
        ),
    )

    result = DeterministicRepositoryCandidateLexicalScorer().score(_filtered(artifacts))

    assert [decision.filter_decision.candidate.identity.value for decision in result.decisions] == [
        "a-mock",
        "z-component",
    ]
    excluded, included = result.decisions
    assert excluded.disposition is LexicalScoreDisposition.UNSCORED
    assert excluded.reason is LexicalScoreReasonCode.HARD_FILTER_EXCLUDED
    assert excluded.score is None
    assert excluded.filter_decision.candidate.reasons
    assert included.disposition is LexicalScoreDisposition.SCORED
    assert included.reason is LexicalScoreReasonCode.INCLUDED_CANDIDATE_SCORED
    assert included.score is not None
    assert [(component.code, component.points) for component in included.score.components] == [
        (LexicalScoreComponentCode.ARTIFACT_TARGET_MATCH, 6),
        (LexicalScoreComponentCode.FEATURE_MODULE_MATCH, 6),
        (LexicalScoreComponentCode.STACK_MATCH, 2),
        (LexicalScoreComponentCode.TASK_TEXT_MATCH, 20),
    ]
    assert included.score.total == 34


def test_score_does_not_reorder_candidates_by_total() -> None:
    artifacts = (
        _artifact("a-low", "src/customer.ts"),
        _artifact(
            "z-high",
            "src/customer/customer.component.ts",
            artifact_type="angular_component",
            symbols=("CustomerComponent",),
        ),
    )

    result = DeterministicRepositoryCandidateLexicalScorer().score(_filtered(artifacts))

    scores = [decision.score.total for decision in result.decisions if decision.score]
    assert scores == sorted(scores)
    assert [decision.filter_decision.candidate.identity.value for decision in result.decisions] == [
        "a-low",
        "z-high",
    ]


def test_empty_index_and_no_match_outcomes_pass_through_without_scores() -> None:
    scorer = DeterministicRepositoryCandidateLexicalScorer()
    empty = scorer.score(_filtered(()))
    no_match = scorer.score(
        _filtered(
            (
                _artifact(
                    "orders",
                    "config/orders/invoice.yaml",
                    artifact_type="configuration",
                    language=None,
                ),
            )
        )
    )

    assert empty.source_outcome.value == "empty_index"
    assert no_match.source_outcome.value == "no_match"
    assert empty.decisions == no_match.decisions == ()
