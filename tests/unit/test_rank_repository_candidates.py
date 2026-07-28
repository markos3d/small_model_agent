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
from smc.domain.artifact import (
    ArtifactClassification,
    ArtifactQuality,
    ArtifactRole,
    EvidenceSignal,
    RepositoryArtifact,
)
from smc.domain.retrieval_rank import (
    LexicalRankDisposition,
    LexicalRankReasonCode,
    LexicalRankTieBreakerCode,
    RepositoryCandidateLexicalRankDecision,
    RepositoryCandidateLexicalRankResult,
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


def _scored(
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
    filtered = DeterministicRepositoryCandidateFilter().filter(
        FilterRepositoryCandidatesRequest(
            classification=classification,
            generation=generation,
            artifacts=tuple(reversed(artifacts)),
        )
    )
    return DeterministicRepositoryCandidateLexicalScorer().score(filtered)


def test_ranks_scored_candidates_by_descending_total_and_keeps_rank_distinct() -> None:
    scored = _scored(
        (
            _artifact("a-low", "src/customer.ts"),
            _artifact(
                "z-high",
                "src/customer/customer.component.ts",
                artifact_type="angular_component",
                symbols=("CustomerComponent",),
            ),
        )
    )

    result = DeterministicRepositoryCandidateLexicalRanker().rank(scored)

    assert [
        decision.score_decision.filter_decision.candidate.identity.value
        for decision in result.decisions
    ] == ["z-high", "a-low"]
    assert [decision.rank for decision in result.decisions] == [1, 2]
    assert [
        decision.score_decision.score.total
        for decision in result.decisions
        if decision.score_decision.score is not None
    ] == [34, 9]
    assert all(
        decision.tie_breaker is LexicalRankTieBreakerCode.CANONICAL_CANDIDATE_KEY
        for decision in result.decisions
    )


def test_equal_totals_use_the_canonical_candidate_key_regardless_of_input_order() -> None:
    artifacts = (
        _artifact("z-customer", "src/z/customer.ts"),
        _artifact("a-customer", "src/a/customer.ts"),
    )
    ranker = DeterministicRepositoryCandidateLexicalRanker()

    forward = ranker.rank(_scored(artifacts))
    reverse = ranker.rank(_scored(tuple(reversed(artifacts))))

    assert forward == reverse
    assert [
        decision.score_decision.filter_decision.candidate.identity.value
        for decision in forward.decisions
    ] == ["a-customer", "z-customer"]
    assert [
        decision.score_decision.score.total
        for decision in forward.decisions
        if decision.score_decision.score is not None
    ] == [9, 9]


def test_excluded_candidates_remain_visible_after_ranked_set_and_cannot_receive_rank() -> None:
    scored = _scored(
        (
            _artifact("production", "src/customer.ts"),
            _artifact(
                "mock",
                "src/customer/customer.component.mock.ts",
                artifact_type="angular_component",
                symbols=("CustomerComponent",),
                role=ArtifactRole.MOCK,
                quality=ArtifactQuality.FORBIDDEN,
            ),
        )
    )

    result = DeterministicRepositoryCandidateLexicalRanker().rank(scored)
    ranked, excluded = result.decisions

    assert ranked.disposition is LexicalRankDisposition.RANKED
    assert ranked.reason is LexicalRankReasonCode.SCORED_CANDIDATE_RANKED
    assert excluded.disposition is LexicalRankDisposition.UNRANKED
    assert excluded.reason is LexicalRankReasonCode.HARD_FILTER_EXCLUDED
    assert excluded.rank is excluded.tie_breaker is None
    assert excluded.score_decision.score is None
    assert excluded.score_decision.filter_decision.candidate.reasons

    with pytest.raises(ValidationError, match="cannot have a rank"):
        RepositoryCandidateLexicalRankDecision.model_validate({**excluded.model_dump(), "rank": 2})


def test_rank_contract_validates_contiguous_order_and_is_immutable() -> None:
    result = DeterministicRepositoryCandidateLexicalRanker().rank(
        _scored(
            (
                _artifact("a", "src/a/customer.ts"),
                _artifact("b", "src/b/customer.ts"),
            )
        )
    )

    with pytest.raises(ValidationError):
        result.decisions = ()
    with pytest.raises(ValidationError, match="contiguous ranks"):
        RepositoryCandidateLexicalRankResult(
            source_outcome=result.source_outcome,
            decisions=(
                result.decisions[0],
                result.decisions[1].model_copy(update={"rank": 3}),
            ),
        )
    with pytest.raises(ValidationError, match="deterministic lexical ranking"):
        RepositoryCandidateLexicalRankResult(
            source_outcome=result.source_outcome,
            decisions=(
                result.decisions[0].model_copy(
                    update={"score_decision": result.decisions[1].score_decision}
                ),
                result.decisions[1].model_copy(
                    update={"score_decision": result.decisions[0].score_decision}
                ),
            ),
        )


def test_empty_index_and_no_match_outcomes_pass_through_without_ranks() -> None:
    ranker = DeterministicRepositoryCandidateLexicalRanker()
    empty = ranker.rank(_scored(()))
    no_match = ranker.rank(
        _scored(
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
