from __future__ import annotations

from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field, model_validator

from smc.domain.retrieval_candidate import CandidateGenerationOutcome, lexical_candidate_sort_key
from smc.domain.retrieval_score import (
    LexicalScoreDisposition,
    RepositoryCandidateLexicalScoreDecision,
)


class LexicalRankDisposition(StrEnum):
    RANKED = "ranked"
    UNRANKED = "unranked"


class LexicalRankReasonCode(StrEnum):
    HARD_FILTER_EXCLUDED = "hard_filter_excluded"
    SCORED_CANDIDATE_RANKED = "scored_candidate_ranked"


class LexicalRankTieBreakerCode(StrEnum):
    CANONICAL_CANDIDATE_KEY = "canonical_candidate_key"


class RepositoryCandidateLexicalRankDecision(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    score_decision: RepositoryCandidateLexicalScoreDecision
    disposition: LexicalRankDisposition
    reason: LexicalRankReasonCode
    rank: int | None = Field(default=None, gt=0)
    tie_breaker: LexicalRankTieBreakerCode | None = None

    @model_validator(mode="after")
    def validate_disposition(self) -> RepositoryCandidateLexicalRankDecision:
        scored = self.score_decision.disposition is LexicalScoreDisposition.SCORED
        if scored:
            if self.disposition is not LexicalRankDisposition.RANKED:
                raise ValueError("scored candidates must be ranked")
            if self.reason is not LexicalRankReasonCode.SCORED_CANDIDATE_RANKED:
                raise ValueError("scored candidates require the ranked reason")
            if self.rank is None:
                raise ValueError("ranked candidates require a rank")
            if self.tie_breaker is not LexicalRankTieBreakerCode.CANONICAL_CANDIDATE_KEY:
                raise ValueError("ranked candidates require the canonical tie-breaker")
        else:
            if self.disposition is not LexicalRankDisposition.UNRANKED:
                raise ValueError("unscored candidates must remain unranked")
            if self.reason is not LexicalRankReasonCode.HARD_FILTER_EXCLUDED:
                raise ValueError("unscored candidates require the hard-filter reason")
            if self.rank is not None:
                raise ValueError("unscored candidates cannot have a rank")
            if self.tie_breaker is not None:
                raise ValueError("unscored candidates cannot have a ranking tie-breaker")
        return self


class RepositoryCandidateLexicalRankResult(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    source_outcome: CandidateGenerationOutcome
    decisions: tuple[RepositoryCandidateLexicalRankDecision, ...] = ()

    @model_validator(mode="after")
    def validate_decisions(self) -> RepositoryCandidateLexicalRankResult:
        if self.source_outcome is CandidateGenerationOutcome.MATCHES and not self.decisions:
            raise ValueError("matching candidate generation requires rank decisions")
        if self.source_outcome is not CandidateGenerationOutcome.MATCHES and self.decisions:
            raise ValueError("non-match candidate generation cannot have rank decisions")

        identities = tuple(
            decision.score_decision.filter_decision.candidate.identity
            for decision in self.decisions
        )
        if len(set(identities)) != len(identities):
            raise ValueError("rank decisions must have unique candidate identities")

        ranked = tuple(
            decision
            for decision in self.decisions
            if decision.disposition is LexicalRankDisposition.RANKED
        )
        unranked = tuple(
            decision
            for decision in self.decisions
            if decision.disposition is LexicalRankDisposition.UNRANKED
        )
        if self.decisions != ranked + unranked:
            raise ValueError("ranked candidates must precede unranked candidates")
        if tuple(decision.rank for decision in ranked) != tuple(range(1, len(ranked) + 1)):
            raise ValueError("ranked candidates must have contiguous ranks")
        if ranked != tuple(sorted(ranked, key=repository_candidate_lexical_rank_sort_key)):
            raise ValueError("ranked candidates must use deterministic lexical ranking")
        if unranked != tuple(sorted(unranked, key=repository_candidate_unranked_decision_sort_key)):
            raise ValueError("unranked candidates must use deterministic candidate ordering")
        return self


def repository_candidate_lexical_rank_sort_key(
    decision: RepositoryCandidateLexicalRankDecision,
) -> tuple[int, str, str, str]:
    return repository_candidate_lexical_score_rank_key(decision.score_decision)


def repository_candidate_lexical_score_rank_key(
    decision: RepositoryCandidateLexicalScoreDecision,
) -> tuple[int, str, str, str]:
    score = decision.score
    if score is None:
        raise ValueError("only scored candidates have a lexical ranking key")
    candidate_key = lexical_candidate_sort_key(decision.filter_decision.candidate)
    return -score.total, *candidate_key


def repository_candidate_unranked_decision_sort_key(
    decision: RepositoryCandidateLexicalRankDecision,
) -> tuple[str, str, str]:
    return lexical_candidate_sort_key(decision.score_decision.filter_decision.candidate)
