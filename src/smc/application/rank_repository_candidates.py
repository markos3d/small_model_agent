"""Deterministic ranking over repository-candidate lexical score decisions."""

from __future__ import annotations

from smc.domain.retrieval_rank import (
    LexicalRankDisposition,
    LexicalRankReasonCode,
    LexicalRankTieBreakerCode,
    RepositoryCandidateLexicalRankDecision,
    RepositoryCandidateLexicalRankResult,
    repository_candidate_lexical_score_rank_key,
    repository_candidate_unranked_decision_sort_key,
)
from smc.domain.retrieval_score import (
    LexicalScoreDisposition,
    RepositoryCandidateLexicalScoreDecision,
    RepositoryCandidateLexicalScoreResult,
)


class DeterministicRepositoryCandidateLexicalRanker:
    """Rank scored inclusions without admitting or ranking exclusions."""

    def rank(
        self,
        scored: RepositoryCandidateLexicalScoreResult,
    ) -> RepositoryCandidateLexicalRankResult:
        ranked = [
            _ranked_decision(decision, rank=position)
            for position, decision in enumerate(
                sorted(
                    (
                        decision
                        for decision in scored.decisions
                        if decision.disposition is LexicalScoreDisposition.SCORED
                    ),
                    key=repository_candidate_lexical_score_rank_key,
                ),
                start=1,
            )
        ]
        unranked = sorted(
            (
                _unranked_decision(decision)
                for decision in scored.decisions
                if decision.disposition is LexicalScoreDisposition.UNSCORED
            ),
            key=repository_candidate_unranked_decision_sort_key,
        )
        return RepositoryCandidateLexicalRankResult(
            source_outcome=scored.source_outcome,
            decisions=tuple(ranked + unranked),
        )


def _ranked_decision(
    decision: RepositoryCandidateLexicalScoreDecision,
    *,
    rank: int,
) -> RepositoryCandidateLexicalRankDecision:
    return RepositoryCandidateLexicalRankDecision(
        score_decision=decision,
        disposition=LexicalRankDisposition.RANKED,
        reason=LexicalRankReasonCode.SCORED_CANDIDATE_RANKED,
        rank=rank,
        tie_breaker=LexicalRankTieBreakerCode.CANONICAL_CANDIDATE_KEY,
    )


def _unranked_decision(
    decision: RepositoryCandidateLexicalScoreDecision,
) -> RepositoryCandidateLexicalRankDecision:
    return RepositoryCandidateLexicalRankDecision(
        score_decision=decision,
        disposition=LexicalRankDisposition.UNRANKED,
        reason=LexicalRankReasonCode.HARD_FILTER_EXCLUDED,
    )
