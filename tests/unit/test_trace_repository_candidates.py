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
from smc.domain.retrieval_trace import (
    RepositoryCandidateRetrievalTrace,
    RetrievalTraceOutcomeCode,
    RetrievalTraceReasonCode,
    RetrievalTraceStageCode,
)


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


def _trace(
    artifacts: tuple[RepositoryArtifact, ...],
) -> tuple[RepositoryCandidateRetrievalTrace, TraceRepositoryCandidatesRequest]:
    classification = RuleFirstTaskClassifier().classify(
        ClassifyTaskRequest(
            text="Review customer component",
            known_feature_modules=("customer",),
        )
    )
    generation = DeterministicLexicalCandidateGenerator().generate(
        GenerateLexicalCandidatesRequest(
            text="Review customer component",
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
    request = TraceRepositoryCandidatesRequest(
        classification=classification,
        candidate_generation=generation,
        hard_filtering=filtering,
        lexical_scoring=scoring,
        lexical_ranking=ranking,
    )
    return DeterministicRepositoryCandidateRetrievalTracer().trace(request), request


def test_trace_preserves_the_complete_decision_chain_without_changing_rank() -> None:
    trace, request = _trace(
        (
            _artifact("production", "src/customer/customer.component.ts"),
            _artifact(
                "mock",
                "src/customer/customer.mock.ts",
                role=ArtifactRole.MOCK,
                quality=ArtifactQuality.FORBIDDEN,
            ),
        )
    )

    assert trace.classification is request.classification
    assert trace.candidate_generation is request.candidate_generation
    assert trace.hard_filtering is request.hard_filtering
    assert trace.lexical_scoring is request.lexical_scoring
    assert trace.lexical_ranking is request.lexical_ranking
    assert [decision.rank for decision in trace.lexical_ranking.decisions] == [1, None]


def test_trace_uses_closed_canonically_ordered_stage_explanations() -> None:
    trace, _ = _trace((_artifact("production", "src/customer/customer.component.ts"),))

    assert tuple(stage.stage for stage in trace.stages) == tuple(RetrievalTraceStageCode)
    assert tuple(stage.outcome for stage in trace.stages) == (
        RetrievalTraceOutcomeCode.COMPLETED,
        RetrievalTraceOutcomeCode.MATCHES,
        RetrievalTraceOutcomeCode.MATCHES,
        RetrievalTraceOutcomeCode.MATCHES,
        RetrievalTraceOutcomeCode.MATCHES,
    )
    assert trace.stages[-1].reason is RetrievalTraceReasonCode.LEXICAL_RANK_DECISIONS_PRESERVED


def test_trace_is_immutable_and_rejects_a_disconnected_or_reordered_chain() -> None:
    first, _ = _trace((_artifact("first", "src/customer/first.component.ts"),))
    second, _ = _trace((_artifact("second", "src/customer/second.component.ts"),))

    with pytest.raises(ValidationError):
        first.stages = ()
    with pytest.raises(ValidationError, match="hard filtering must preserve"):
        RepositoryCandidateRetrievalTrace(
            **{
                **first.model_dump(),
                "hard_filtering": second.hard_filtering,
            }
        )
    with pytest.raises(ValidationError, match="lexical scoring must preserve"):
        RepositoryCandidateRetrievalTrace(
            **{
                **first.model_dump(),
                "lexical_scoring": second.lexical_scoring,
            }
        )
    with pytest.raises(ValidationError, match="lexical ranking must preserve"):
        RepositoryCandidateRetrievalTrace(
            **{
                **first.model_dump(),
                "lexical_ranking": second.lexical_ranking,
            }
        )
    with pytest.raises(ValidationError, match="canonical complete ordering"):
        RepositoryCandidateRetrievalTrace(
            **{
                **first.model_dump(),
                "stages": tuple(reversed(first.stages)),
            }
        )


@pytest.mark.parametrize(
    ("artifacts", "expected_outcome", "expected_reason"),
    (
        (
            (),
            RetrievalTraceOutcomeCode.EMPTY_INDEX,
            RetrievalTraceReasonCode.EMPTY_INDEX_PRESERVED,
        ),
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
            RetrievalTraceOutcomeCode.NO_MATCH,
            RetrievalTraceReasonCode.NO_MATCH_PRESERVED,
        ),
    ),
)
def test_trace_explicitly_preserves_non_match_outcomes(
    artifacts: tuple[RepositoryArtifact, ...],
    expected_outcome: RetrievalTraceOutcomeCode,
    expected_reason: RetrievalTraceReasonCode,
) -> None:
    trace, _ = _trace(artifacts)

    assert trace.outcome is expected_outcome
    assert trace.stages[1].reason is expected_reason
    assert all(stage.outcome is expected_outcome for stage in trace.stages[1:])
    assert trace.lexical_ranking.decisions == ()
