import pytest
from pydantic import ValidationError

from smc.application.classify_task import ClassifyTaskRequest, RuleFirstTaskClassifier
from smc.application.explain_repository_candidates import (
    DeterministicRepositoryCandidateRetrievalExplainer,
)
from smc.application.filter_repository_candidates import (
    DeterministicRepositoryCandidateFilter,
    FilterRepositoryCandidatesRequest,
)
from smc.application.generate_lexical_candidates import (
    DeterministicLexicalCandidateGenerator,
    GenerateLexicalCandidatesRequest,
)
from smc.application.rank_repository_candidates import (
    DeterministicRepositoryCandidateLexicalRanker,
)
from smc.application.score_repository_candidates import (
    DeterministicRepositoryCandidateLexicalScorer,
)
from smc.application.trace_repository_candidates import (
    DeterministicRepositoryCandidateRetrievalTracer,
    TraceRepositoryCandidatesRequest,
)
from smc.domain.artifact import (
    ArtifactClassification,
    ArtifactQuality,
    ArtifactRole,
    EvidenceSignal,
    RepositoryArtifact,
)
from smc.domain.retrieval_explanation import (
    RepositoryCandidateExplanationOutput,
    RepositoryCandidateRetrievalExplanation,
    RetrievalExplanationOutputCode,
    RetrievalExplanationReasonCode,
)
from smc.domain.retrieval_trace import RetrievalTraceOutcomeCode, RetrievalTraceStageCode


def _artifact(
    identifier: str,
    path: str,
    *,
    role: ArtifactRole = ArtifactRole.PRODUCTION,
    quality: ArtifactQuality = ArtifactQuality.NEUTRAL,
    symbols: tuple[str, ...] = ("CustomerComponent",),
    artifact_type: str = "angular_component",
    language: str | None = "typescript",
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


def _explanation(
    artifacts: tuple[RepositoryArtifact, ...],
    *,
    text: str = "Review customer component",
) -> RepositoryCandidateRetrievalExplanation:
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
    filtering = DeterministicRepositoryCandidateFilter().filter(
        FilterRepositoryCandidatesRequest(
            classification=classification,
            generation=generation,
            artifacts=tuple(reversed(artifacts)),
        )
    )
    scoring = DeterministicRepositoryCandidateLexicalScorer().score(filtering)
    ranking = DeterministicRepositoryCandidateLexicalRanker().rank(scoring)
    trace = DeterministicRepositoryCandidateRetrievalTracer().trace(
        TraceRepositoryCandidatesRequest(
            classification=classification,
            candidate_generation=generation,
            hard_filtering=filtering,
            lexical_scoring=scoring,
            lexical_ranking=ranking,
        )
    )
    return DeterministicRepositoryCandidateRetrievalExplainer().explain(trace)


def test_explanation_preserves_trace_stages_and_complete_rank_decisions() -> None:
    explanation = _explanation(
        (
            _artifact("lower", "src/customer.ts"),
            _artifact("higher", "src/customer/customer.component.ts"),
            _artifact(
                "mock",
                "src/customer/customer.mock.ts",
                role=ArtifactRole.MOCK,
                quality=ArtifactQuality.FORBIDDEN,
            ),
        )
    )

    assert explanation.outcome is RetrievalTraceOutcomeCode.MATCHES
    assert explanation.stage_explanations == explanation.trace.stages
    assert tuple(stage.stage for stage in explanation.stage_explanations) == tuple(
        RetrievalTraceStageCode
    )
    assert [output.decision.rank for output in explanation.ranked_included_candidates] == [1, 2]
    assert [
        output.decision.score_decision.filter_decision.candidate.identity.value
        for output in explanation.excluded_candidates
    ] == ["mock"]
    assert all(
        output.output is RetrievalExplanationOutputCode.RANKED_INCLUDED_CANDIDATE
        and output.reason is RetrievalExplanationReasonCode.LEXICAL_RANK_PRESERVED
        for output in explanation.ranked_included_candidates
    )
    excluded = explanation.excluded_candidates[0]
    assert excluded.output is RetrievalExplanationOutputCode.EXCLUDED_CANDIDATE
    assert excluded.reason is RetrievalExplanationReasonCode.HARD_FILTER_EXCLUSION_PRESERVED
    assert excluded.decision.score_decision.filter_decision.candidate.reasons
    assert excluded.decision.score_decision.filter_decision.reasons
    assert excluded.decision.score_decision.score is None


def test_explanation_is_immutable_and_rejects_missing_reordered_or_altered_views() -> None:
    explanation = _explanation(
        (
            _artifact("a", "src/a/customer.component.ts"),
            _artifact("b", "src/b/customer.component.ts"),
            _artifact(
                "mock",
                "src/customer/customer.mock.ts",
                role=ArtifactRole.MOCK,
                quality=ArtifactQuality.FORBIDDEN,
            ),
        )
    )

    with pytest.raises(ValidationError):
        explanation.ranked_included_candidates = ()
    with pytest.raises(ValidationError, match="every included rank decision"):
        RepositoryCandidateRetrievalExplanation(
            **{
                **explanation.model_dump(),
                "ranked_included_candidates": tuple(
                    reversed(explanation.ranked_included_candidates)
                ),
            }
        )
    with pytest.raises(ValidationError, match="every excluded rank decision"):
        RepositoryCandidateRetrievalExplanation(
            **{
                **explanation.model_dump(),
                "excluded_candidates": (),
            }
        )
    with pytest.raises(ValidationError, match="complete canonical trace stages"):
        RepositoryCandidateRetrievalExplanation(
            **{
                **explanation.model_dump(),
                "stage_explanations": explanation.stage_explanations[:-1],
            }
        )
    with pytest.raises(ValidationError, match="outcome must preserve"):
        RepositoryCandidateRetrievalExplanation(
            **{
                **explanation.model_dump(),
                "outcome": RetrievalTraceOutcomeCode.NO_MATCH,
            }
        )
    first = explanation.ranked_included_candidates[0]
    with pytest.raises(ValidationError, match="preserve the rank decision"):
        RepositoryCandidateExplanationOutput(
            output=RetrievalExplanationOutputCode.EXCLUDED_CANDIDATE,
            reason=RetrievalExplanationReasonCode.HARD_FILTER_EXCLUSION_PRESERVED,
            decision=first.decision,
        )


@pytest.mark.parametrize(
    ("artifacts", "text", "expected_outcome"),
    (
        ((), "Review customer component", RetrievalTraceOutcomeCode.EMPTY_INDEX),
        (
            (
                _artifact(
                    "orders",
                    "config/orders/invoice.yaml",
                    symbols=("Invoice",),
                    artifact_type="configuration",
                    language=None,
                ),
            ),
            "Review customer component",
            RetrievalTraceOutcomeCode.NO_MATCH,
        ),
    ),
)
def test_explanation_preserves_non_match_outcomes_with_empty_candidate_views(
    artifacts: tuple[RepositoryArtifact, ...],
    text: str,
    expected_outcome: RetrievalTraceOutcomeCode,
) -> None:
    explanation = _explanation(artifacts, text=text)

    assert explanation.outcome is expected_outcome
    assert explanation.ranked_included_candidates == ()
    assert explanation.excluded_candidates == ()
