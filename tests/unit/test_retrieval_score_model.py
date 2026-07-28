import pytest
from pydantic import ValidationError

from smc.domain.retrieval_candidate import (
    CandidateGenerationOutcome,
    LexicalCandidateReason,
    LexicalCandidateReasonCode,
    LexicalEvidenceField,
    LexicalEvidenceMatch,
    LexicalRetrievalCandidate,
    RepositoryArtifactProvenance,
    RetrievalCandidateIdentity,
    RetrievalCandidateSource,
)
from smc.domain.retrieval_filter import (
    CandidateFilterDisposition,
    CandidateFilterReason,
    CandidateFilterReasonCode,
    RepositoryCandidateFilterDecision,
)
from smc.domain.retrieval_score import (
    LexicalScore,
    LexicalScoreComponent,
    LexicalScoreComponentCode,
    LexicalScoreDisposition,
    LexicalScoreReasonCode,
    RepositoryCandidateLexicalScoreDecision,
    RepositoryCandidateLexicalScoreResult,
)


def _filter_decision(
    disposition: CandidateFilterDisposition = CandidateFilterDisposition.INCLUDED,
) -> RepositoryCandidateFilterDecision:
    candidate = LexicalRetrievalCandidate(
        identity=RetrievalCandidateIdentity(
            source=RetrievalCandidateSource.REPOSITORY_ARTIFACT,
            value="artifact-1",
        ),
        provenance=RepositoryArtifactProvenance(
            path="src/customer.ts",
            artifact_type="typescript_source",
        ),
        reasons=(
            LexicalCandidateReason(
                code=LexicalCandidateReasonCode.TASK_TEXT_TOKEN_MATCH,
                matches=(
                    LexicalEvidenceMatch(
                        term="customer",
                        fields=(LexicalEvidenceField.PATH,),
                    ),
                ),
                detail="task match",
            ),
        ),
    )
    if disposition is CandidateFilterDisposition.INCLUDED:
        reason = CandidateFilterReason(
            code=CandidateFilterReasonCode.PRODUCTION_ROLE_ALLOWED,
            values=("production",),
            detail="allowed",
        )
    else:
        reason = CandidateFilterReason(
            code=CandidateFilterReasonCode.ROLE_NOT_ALLOWED,
            values=("mock",),
            detail="excluded",
        )
    return RepositoryCandidateFilterDecision(
        candidate=candidate,
        disposition=disposition,
        reasons=(reason,),
    )


def _score() -> LexicalScore:
    component = LexicalScoreComponent(
        code=LexicalScoreComponentCode.TASK_TEXT_MATCH,
        source_reason=LexicalCandidateReasonCode.TASK_TEXT_TOKEN_MATCH,
        matches=(
            LexicalEvidenceMatch(
                term="customer",
                fields=(LexicalEvidenceField.PATH,),
            ),
        ),
        unit_weight=4,
        evidence_count=1,
        points=4,
    )
    return LexicalScore(total=4, components=(component,))


def test_score_contract_is_immutable_and_explains_its_arithmetic() -> None:
    score = _score()

    assert score.total == 4
    assert score.components[0].points == (
        score.components[0].unit_weight * score.components[0].evidence_count
    )
    with pytest.raises(ValidationError):
        score.total = 5


@pytest.mark.parametrize(
    ("update", "message"),
    [
        ({"source_reason": LexicalCandidateReasonCode.STACK_TOKEN_MATCH}, "source reason"),
        ({"evidence_count": 2}, "evidence count"),
        ({"points": 5}, "weight times evidence count"),
    ],
)
def test_component_rejects_inconsistent_explanations(
    update: dict[str, object],
    message: str,
) -> None:
    component = _score().components[0]

    with pytest.raises(ValidationError, match=message):
        LexicalScoreComponent.model_validate({**component.model_dump(), **update})


def test_score_total_and_component_order_are_validated() -> None:
    task_component = _score().components[0]
    stack_component = task_component.model_copy(
        update={
            "code": LexicalScoreComponentCode.STACK_MATCH,
            "source_reason": LexicalCandidateReasonCode.STACK_TOKEN_MATCH,
            "unit_weight": 1,
            "points": 1,
        }
    )

    with pytest.raises(ValidationError, match="deterministic ordering"):
        LexicalScore(total=5, components=(task_component, stack_component))
    with pytest.raises(ValidationError, match="total"):
        LexicalScore(total=6, components=(stack_component, task_component))


def test_excluded_candidate_can_only_be_visible_and_unscored() -> None:
    excluded = _filter_decision(CandidateFilterDisposition.EXCLUDED)
    valid = RepositoryCandidateLexicalScoreDecision(
        filter_decision=excluded,
        disposition=LexicalScoreDisposition.UNSCORED,
        reason=LexicalScoreReasonCode.HARD_FILTER_EXCLUDED,
    )

    assert valid.score is None
    with pytest.raises(ValidationError, match="cannot have a lexical score"):
        RepositoryCandidateLexicalScoreDecision(
            filter_decision=excluded,
            disposition=LexicalScoreDisposition.UNSCORED,
            reason=LexicalScoreReasonCode.HARD_FILTER_EXCLUDED,
            score=_score(),
        )


def test_included_candidate_requires_a_score() -> None:
    with pytest.raises(ValidationError, match="require a lexical score"):
        RepositoryCandidateLexicalScoreDecision(
            filter_decision=_filter_decision(),
            disposition=LexicalScoreDisposition.SCORED,
            reason=LexicalScoreReasonCode.INCLUDED_CANDIDATE_SCORED,
        )


def test_result_preserves_source_outcomes() -> None:
    assert (
        RepositoryCandidateLexicalScoreResult(
            source_outcome=CandidateGenerationOutcome.EMPTY_INDEX
        ).decisions
        == ()
    )

    with pytest.raises(ValidationError, match="requires score decisions"):
        RepositoryCandidateLexicalScoreResult(source_outcome=CandidateGenerationOutcome.MATCHES)
